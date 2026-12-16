"""Creates/Updates types in python controller when schema is updated.

Design goal:
    - Developer should be able to see schema in same file.
    - Type checkers should assist with field names and basic validation in same file.
    - `get_doc` outside of same file without explicit annotation is out of scope.
    - Customizations like change of fieldtype and addition of fields are out of scope.
"""

import ast
import inspect
import json
from keyword import iskeyword
from pathlib import Path
import textwrap
import tokenize
from typing import Any, Final

import click
import frappe
from frappe.core.doctype.docfield.docfield import DocField
from frappe.core.doctype.doctype.doctype import DocType
from frappe.modules.utils import load_doctype_module
import inflect
import structlog

from frappe_ristretto.field_types import NON_NULLABLE_TYPES, TYPES_DICT

logger = structlog.get_logger(__name__)


class TypeExportError(Exception):
    """The exporter generated code that does not parse, so it wrote nothing."""


# The hook an app sets to True in its hooks.py to have the types of its DocTypes exported.
EXPORT_TYPES_HOOK: Final = "ristretto_export_types"
field_template = "{field}: {type}"

# `fmt: off` keeps formatters such as ruff and Black from rewrapping the generated code,
# which the next export would write back.
type_code_block_template = """# begin: auto-generated types
# This code is auto-generated. Do not modify anything in this block.
# fmt: off

if TYPE_CHECKING:{imports}{fields}{ristretto_code_block}
# fmt: on
# end: auto-generated types"""

global_imports_block_template = """# isort: off
# begin: global imports
# This code is auto-generated. Do not modify anything in this block.
# fmt: off

{global_imports}

# fmt: on
# end: global imports
# isort: on"""

select_enum_block_template = """{declaration}
{fields}
"""

doctype_types_file_template = """# This file is auto-generated. Do not modify anything in this file.

from enum import StrEnum


{enum_definitions}"""


class TypeExporter:
    def __init__(self, doc: DocType) -> None:
        self.doc = doc
        self.doctype = doc.name
        self.controller = _standard_controller(self.doctype, doc.module)
        self.controller_module = self.controller.__module__
        self.field_types: dict[str, str] = {}

        self.global_imports: set[str] = {"from typing import TYPE_CHECKING"}
        self.type_check_imports: set[str] = set()
        self.enum_definitions: set[str] = set()
        # Names the controller's own code binds at its top level, which a Select Enum's import
        # mustn't take.
        self.controller_names: set[str] = set()
        self.indent = "\t"
        self.controller_path = Path(inspect.getfile(self.controller))
        self.types_file_path = (
            self.controller_path.parent
            / f"{self.doctype.lower().replace('-', '_').replace(' ', '_')}_types.py"
        )

    def export_types(self) -> None:
        self._guess_indentation()
        self.controller_names = _top_level_names(self.controller_path.read_text())
        new_code = self._generate_code()
        new_global_imports_code = self._generate_global_imports_code()
        # Check the Enum file before writing anything, so a bad Select option leaves both
        # the controller and the Enum file as they were.
        if self.enum_definitions and not self._validate_code(self._enum_file_content()):
            raise TypeExportError(f"Failed to generate valid code while exporting types for {self.doctype}")
        self._replace_or_add_code(new_code, new_global_imports_code)
        self._export_enums()

    def _export_enums(self) -> None:
        """
        Exports enums into a separate file in the same directory as the controller.
        The naming convention followed for the file is {doctype_name}_types.py
        """
        if not self.enum_definitions:
            return

        with self.types_file_path.open("w") as enum_file:
            enum_file.write(self._enum_file_content())

    def _enum_file_content(self) -> str:
        return doctype_types_file_template.format(enum_definitions="\n\n".join(sorted(self.enum_definitions)))

    def _replace_or_add_code(self, new_code: str, new_global_imports_code: str) -> None:
        # The controller's own class name: Frappe drops spaces and hyphens from the DocType name.
        class_name = self.controller.__name__

        code = self.controller_path.read_text()

        first_line, *_, last_line = new_code.splitlines()
        if first_line in code and last_line in code:  # Replace
            existing_block_start = code.find(first_line)
            existing_block_end = code.find(last_line) + len(last_line)

            code = code[:existing_block_start] + new_code + code[existing_block_end:]
        # Add after the class line.
        elif (class_body_start := _class_body_start(code, class_name)) is not None:
            code = code[:class_body_start] + new_code + "\n" + code[class_body_start:]

        first_line, *_, last_line = new_global_imports_code.splitlines()

        if first_line in code and last_line in code:  # Replace
            existing_block_start = code.find(first_line)
            existing_block_end = code.find(last_line) + len(last_line)

            code = code[:existing_block_start] + new_global_imports_code + code[existing_block_end:]
        # Add after the imports.
        elif (imports_end := _imports_end(code, class_name)) is not None:
            if imports_end:
                code = code[:imports_end] + "\n\n" + new_global_imports_code + code[imports_end:]
            else:  # At the top of the file.
                code = new_global_imports_code + "\n\n\n" + code

        if self._validate_code(code):
            self.controller_path.write_text(code)
        else:
            raise TypeExportError(f"Failed to generate valid code while exporting types for {self.doctype}")

    def _generate_code(self) -> str:
        self.field_types["name"] = "str"

        for field in self.doc.fields:
            if iskeyword(field.fieldname):
                continue
            if python_type := self._map_fieldtype(field):
                self.field_types[field.fieldname] = python_type

        if self.doc.istable:
            for parent_field in ("parent", "parentfield", "parenttype"):
                self.field_types[parent_field] = "str"

        if self.doc.autoname == "autoincrement":
            self.field_types["name"] = "int | None"

        imports = self._create_type_check_imports_block()
        fields_code_block = self._create_fields_code_block()
        ristretto_code_block = self._create_ristretto_code_block()

        return textwrap.indent(
            type_code_block_template.format(
                imports="\n" + textwrap.indent(imports, self.indent) if imports else "",
                fields="\n" + textwrap.indent(fields_code_block, self.indent),
                ristretto_code_block="\n\n" + ristretto_code_block,
            ),
            self.indent,
        )

    def _generate_global_imports_code(self) -> str:
        return global_imports_block_template.format(
            enum_definitions="\n\n".join(
                [f"{enum_def}  # noqa" for enum_def in sorted(self.enum_definitions)]
            ),
            global_imports="\n".join([f"{imp}  # noqa" for imp in sorted(self.global_imports)]),
        )

    def _create_fields_code_block(self) -> str:
        return "\n".join(
            sorted(
                [
                    field_template.format(field=field, type=typehint)
                    for field, typehint in self.field_types.items()
                ]
            )
        )

    def _create_type_check_imports_block(self) -> str:
        return "\n".join(sorted(self.type_check_imports))

    def _create_ristretto_code_block(self) -> str:
        return f'_doctype: str = "{self.doctype}"'

    def _create_global_imports_block(self) -> str:
        return "\n".join(sorted(self.global_imports))

    def _get_doctype_imports(self, doctype: str) -> tuple[str, str]:
        controller = _standard_controller(doctype, frappe.db.get_value("DocType", doctype, "module"))
        return f"from {controller.__module__} import {controller.__name__}", controller.__name__

    def _map_fieldtype(self, field: DocField) -> str | None:
        fieldtype = field.fieldtype.replace(" ", "")
        field_definition = ""

        if fieldtype == "Select":
            enum_name, enum_definition = self._build_select_enum(field)
            local_name = self._select_enum_local_name(enum_name)
            field_definition += local_name
            self.enum_definitions.add(enum_definition)
            enum_import = f"from {self.controller_module.lower()}_types import {enum_name}"
            if local_name != enum_name:
                enum_import += f" as {local_name}"
            self.global_imports.add(enum_import)
        elif TYPES_DICT.get(fieldtype):
            field_definition += TYPES_DICT[fieldtype]["type"]
        else:
            return None

        if "import_stmt" in TYPES_DICT[fieldtype]:
            import_stmt = TYPES_DICT[fieldtype].get("import_stmt")
            if TYPES_DICT[fieldtype]["type_check_only"] is True:
                if import_stmt:
                    self.type_check_imports.add(import_stmt)
            else:
                if import_stmt:
                    self.global_imports.add(import_stmt)

        if parameter_definition := self._generic_parameters(field):
            field_definition += parameter_definition

        # This awkward check is here to limit the scope of the change to just the case when it's a not required field and empty string is an option.
        # FIXME: This should be revisited when we figure out what to do for the case of Not required fields and without empty string as an option.
        if self._is_nullable(field) or (
            fieldtype == "Select" and not field.reqd and "_Empty" in enum_definition
        ):
            field_definition += " | None"

        return field_definition

    def _is_nullable(self, field: DocField) -> bool:
        """If value can be `None`"""

        if field.fieldtype in NON_NULLABLE_TYPES:
            return False

        return not bool(field.reqd)

    def _build_select_option_name(self, option: str) -> str:
        p = inflect.engine()
        option_parts = [
            str(p.number_to_words(part)).title() if part.isdigit() else part for part in option.split()
        ]
        formatted_option = " ".join(option_parts)
        # Remove invalid characters for Python identifiers: parentheses, brackets, special chars
        invalid_chars = "()[]{}!@#$%^&*+=|\\:;\"'<>,.?/~`"
        cleaned_option = formatted_option.strip()
        for char in invalid_chars:
            cleaned_option = cleaned_option.replace(char, "")
        name = cleaned_option.replace(" ", "").replace("_", "").replace("-", "")
        # Keep only characters a Python identifier can hold.
        name = "".join(char for char in name if f"x{char}".isidentifier()) or "Option"
        if name[0].isdigit():
            name = f"_{name}"
        # `mro` is a keyword to Enum, which refuses it as a member name.
        if iskeyword(name) or name == "mro":
            name = f"{name}_"
        return name

    def _build_select_enum_name(self, field: DocField) -> str:
        # List of generic names that might need prefixing
        generic_names = {
            "status",
            "type",
            "name",
            "value",
            "category",
            "number",
            "id",
            "date",
            "description",
            "outcome",
        }
        enum_name = str(field.fieldname.replace("_", " ").replace("-", " ").title().replace(" ", ""))
        if enum_name.lower() in generic_names:
            # Spaces and hyphens dropped, as in the controller's class name.
            enum_name = f"{field.parent.title().replace(' ', '').replace('-', '')}{enum_name}"
        return enum_name

    def _select_enum_local_name(self, enum_name: str) -> str:
        """The Enum's name in the controller: prefixed with the class name, and numbered if
        needed, when the controller's own code already uses its name."""
        if enum_name not in self.controller_names:
            return enum_name
        local_name = prefixed = f"{self.controller.__name__}{enum_name}"
        number = 2
        while local_name in self.controller_names:
            local_name, number = f"{prefixed}{number}", number + 1
        return local_name

    def _build_select_enum(self, field: DocField) -> tuple[str, str]:
        enum_name = self._build_select_enum_name(field)

        # If options is None, set it to an empty string otherwise the following code will break
        # while trying to split the options by newline.
        if field.options is None:
            field.options = ""

        raw_options = [option.strip() for option in field.options.split("\n")]  # nosemgrep
        values: list[str] = []
        for option in raw_options:
            # A required field can't be empty, so it gets no `_Empty` member.
            if option == "" and field.reqd:
                continue
            # A repeated option would only be an alias.
            if option not in values:
                values.append(option)
        # Options whose names collide are numbered; the last keeps the plain name.
        names: dict[str, str] = {}
        for value in reversed(values):
            name = "_Empty" if value == "" else self._build_select_option_name(value)
            unique_name, number = name, 2
            while unique_name in names.values():
                unique_name, number = f"{name}{number}", number + 1
            names[value] = unique_name
        # json.dumps writes a double-quoted string literal Python reads back unchanged.
        members = [f"{names[value]} = {json.dumps(value, ensure_ascii=False)}" for value in values]
        return enum_name, select_enum_block_template.format(
            declaration=f"class {enum_name}(StrEnum):",
            fields=textwrap.indent("\n".join(members or ["pass"]), self.indent),
        )

    def _generic_parameters(self, field: DocField) -> str | None:
        """If field is container type then return element type."""
        if field.fieldtype in ("Table", "Table MultiSelect"):
            doctype = field.options
            if not doctype:
                return None

            import_statment, cls_name = self._get_doctype_imports(doctype)
            self.type_check_imports.add(import_statment)
            return f"[{cls_name}]"

        return None

    @staticmethod
    def _validate_code(code: str) -> bool:
        """Make sure whatever code Frappe adds dynamically is valid python."""
        try:
            ast.parse(code)
            return True
        except Exception:
            frappe.msgprint(frappe._("Failed to export python type hints"), alert=True)
            return False

    def _guess_indentation(
        self,
    ) -> None:
        from token import INDENT

        with self.controller_path.open() as f:
            for token in tokenize.generate_tokens(f.readline):
                if token.type == INDENT:
                    if "\t" in token.string:
                        self.indent = "\t"
                    else:
                        # TODO: any other custom indent not supported
                        # Ideally this should be longest common substring but I don't l33tc0de.
                        # If someone really needs it, add support via hooks.
                        self.indent = " " * 4
                    break


def _standard_controller(doctype: str, module: str) -> type:
    """The controller class in the DocType's own app, not one `override_doctype_class` puts in its place."""
    controller: type = getattr(
        load_doctype_module(doctype, module), doctype.replace(" ", "").replace("-", "")
    )
    return controller


def _line_offset(code: str, line: int) -> int:
    """The offset in `code` where 1-based `line` starts."""
    return sum(len(text) for text in code.splitlines(keepends=True)[: line - 1])


def _line_end(code: str, line: int) -> int:
    """The offset where 1-based `line` ends, before its newline."""
    text = code.splitlines(keepends=True)[line - 1]
    return _line_offset(code, line) + len(text.rstrip("\r\n"))


def _parse(code: str) -> ast.Module | None:
    try:
        return ast.parse(code)
    except SyntaxError:
        return None


def _top_level_names(code: str) -> set[str]:
    """The names the module binds outside its generated imports block: imports, classes,
    functions and assignments, including those under a top-level `if` or `try`."""
    if not (tree := _parse(code)):
        return set()
    lines = code.splitlines()
    begin, end = "# begin: global imports", "# end: global imports"
    generated = (
        range(lines.index(begin) + 1, lines.index(end) + 1) if begin in lines and end in lines else range(0)
    )
    names: set[str] = set()
    statements = list(tree.body)
    while statements:
        node = statements.pop()
        if node.lineno in generated:
            continue
        if isinstance(node, ast.If | ast.Try):
            statements += [*node.body, *node.orelse]
            if isinstance(node, ast.Try):
                statements += [*node.finalbody, *(s for h in node.handlers for s in h.body)]
        elif isinstance(node, ast.Import | ast.ImportFrom):
            names |= {alias.asname or alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            names.add(node.name)
        elif isinstance(node, ast.Assign | ast.AnnAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names |= {
                n.id
                for t in targets
                for n in ast.walk(t)
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
            }
    return names


def _find_class(tree: ast.Module, class_name: str) -> ast.ClassDef | None:
    return next(
        (node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name), None
    )


def _class_body_start(code: str, class_name: str) -> int | None:
    """The offset of the line after the `class ...:` line, which can span several lines.

    None when the code doesn't parse or has no such class at its top level.
    """
    if not (tree := _parse(code)) or not (class_def := _find_class(tree, class_name)):
        return None
    # The header ends at the first colon outside brackets, from the `class` keyword on.
    depth = 0
    for token in tokenize.generate_tokens(iter(code.splitlines(keepends=True)).__next__):
        if token.start[0] < class_def.lineno or token.type != tokenize.OP:
            continue
        if token.string in "([{":
            depth += 1
        elif token.string in ")]}":
            depth -= 1
        elif token.string == ":" and depth == 0:
            return _line_offset(code, token.end[0] + 1)
    return None


def _imports_end(code: str, class_name: str) -> int | None:
    """The end of the last top-level import above the class (the class uses them), else of the
    module docstring, else 0. None when the code doesn't parse."""
    if not (tree := _parse(code)):
        return None
    class_def = _find_class(tree, class_name)
    above_class = [node for node in tree.body if not class_def or node.lineno < class_def.lineno]
    imports = [node for node in above_class if isinstance(node, ast.Import | ast.ImportFrom)]
    last: ast.stmt
    if imports:
        last = imports[-1]
    elif ast.get_docstring(tree) is not None:
        last = tree.body[0]
    else:
        return 0
    assert last.end_lineno is not None
    return _line_end(code, last.end_lineno)


def doctype_on_update(doc: Any, method: str | None = None) -> None:
    # As Frappe's own exporter: only where Frappe writes DocType files itself (developer mode,
    # or allow_doctype_export), and not while it syncs DocTypes from their JSON, as
    # install-app, migrate and reload_doc do.
    if not (frappe.conf.developer_mode or frappe.flags.allow_doctype_export):
        return
    if frappe.flags.in_import:
        return
    command_ctx = click.get_current_context(silent=True)
    if command_ctx and command_ctx.command.name == "migrate":
        return
    TypeExporter(doc).export_types()


def export_types_if_enabled(doc: Any, method: str | None = None) -> None:
    """Exports the types of a saved DocType whose app sets `ristretto_export_types = True`.

    frappe_ristretto's hooks.py runs this each time any DocType is saved.
    """
    if not _app_exports_types(doc):
        return
    try:
        doctype_on_update(doc, method)
    except TypeExportError as e:
        # The save goes through; _validate_code has already alerted the developer.
        logger.warning("ristretto.types_export_failed", doctype=doc.name, error=str(e))


def _app_exports_types(doc: Any) -> bool:
    # A custom DocType has no controller of its own to write to.
    if doc.custom:
        return False
    app = frappe.local.module_app.get(frappe.scrub(doc.module))
    return bool(app) and any(frappe.get_hooks(EXPORT_TYPES_HOOK, app_name=app))
