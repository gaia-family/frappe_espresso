"""Tests for frappe_ristretto.types_exporter and frappe_ristretto.field_types.

The exporter tests create DocTypes in a throwaway "Test Module" of the test app and compare the
exporter's output with the expected files in `types_exporter_test_files`. Creating a standard
DocType writes its files only in developer mode, so the test site needs `developer_mode` set.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from enum import StrEnum
import os
from pathlib import Path
import shutil
from typing import Any
from unittest.mock import patch

import click
import frappe
from frappe.cache_manager import clear_controller_cache
from frappe.model import no_value_fields
from frappe.model.base_document import get_controller
from frappe.model.document import Document
from frappe.tests.utils import FrappeTestCase

from frappe_ristretto.field_types import NON_NULLABLE_TYPES, TYPES_DICT
from frappe_ristretto.types_exporter import (
    TypeExporter,
    TypeExportError,
    doctype_on_update,
    export_types_if_enabled,
)
from ristretto_test_app.tests.types_exporter_test_files.base_doctype import get_doctype_metadata
from ristretto_test_app.tests.types_exporter_test_files.doctype_with_link_type import (
    get_doctype_metadata as get_link_doctype_metadata,
)

FIXTURES = Path(__file__).parent / "types_exporter_test_files"
MODULE_NAME = "Test Module"
DOCTYPE_PACKAGE = "ristretto_test_app.test_module.doctype"
PERMISSIONS = [{"role": "System Manager", "read": 1, "write": 1, "create": 1, "delete": 1}]


def read_expected(filename: str) -> str:
    # Frappe stamps the current year into a new controller's copyright line.
    content = (FIXTURES / filename).read_text()
    return content.replace("Copyright (c) 2026,", f"Copyright (c) {datetime.now().year},")


def simple_doctype(name: str, fields: list[dict[str, Any]], **properties: Any) -> dict[str, Any]:
    conf = {"doctype": "DocType", "name": name, "module": MODULE_NAME, "custom": 0, "fields": fields}
    if not properties.get("istable"):
        conf["permissions"] = PERMISSIONS
    return conf | properties


def read_files(type_exporter: TypeExporter) -> tuple[str, str]:
    return type_exporter.controller_path.read_text(), type_exporter.types_file_path.read_text()


@contextmanager
def overridden_controllers() -> Iterator[None]:
    """Puts the classes in overriding_controllers.py in place of their DocTypes' controllers."""
    module = "ristretto_test_app.tests.types_exporter_test_files.overriding_controllers"
    overrides = {
        "Types Exporter Test Options": [f"{module}.OverridingOptions"],
        "Types Exporter Test Child": [f"{module}.OverridingChild"],
    }
    get_hooks = frappe.get_hooks

    def patched_get_hooks(hook: str | None = None, *args: Any, **kwargs: Any) -> Any:
        return overrides if hook == "override_doctype_class" else get_hooks(hook, *args, **kwargs)

    clear_controller_cache()
    try:
        with patch.object(frappe, "get_hooks", patched_get_hooks):
            yield
    finally:
        clear_controller_cache()


def insert_doctype(conf: dict[str, Any]) -> Document:
    doctype = frappe.get_doc(conf)
    doctype.insert()
    frappe.db.commit()  # The DocType's table and files must exist before the tests load it.
    return doctype


class TestTypesExporter(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    doctype: Document
    doctype_with_link: Document
    child: Document
    parent: Document
    autoincrement: Document
    options: Document
    field_types: Document
    unusual_names: dict[str, Document]

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        if not frappe.conf.developer_mode:
            raise RuntimeError("The type exporter tests need developer_mode set on the test site")
        module = frappe.new_doc("Module Def")
        module.module_name = MODULE_NAME
        module.app_name = "ristretto_test_app"
        module.custom = 0
        module.insert()
        frappe.db.commit()
        cls.doctype = insert_doctype(get_doctype_metadata("Types Exporter Test DocType", MODULE_NAME))
        cls.doctype_with_link = insert_doctype(
            get_link_doctype_metadata(
                "Types Exporter Test Link DocType", MODULE_NAME, "Types Exporter Test DocType"
            )
        )
        cls.child = insert_doctype(
            simple_doctype(
                "Types Exporter Test Child",
                [{"fieldname": "item", "fieldtype": "Data", "label": "Item", "reqd": 1}],
                istable=1,
            )
        )
        cls.parent = insert_doctype(
            simple_doctype(
                "Types Exporter Test Parent",
                [
                    {
                        "fieldname": "items",
                        "fieldtype": "Table",
                        "label": "Items",
                        "options": "Types Exporter Test Child",
                    }
                ],
            )
        )
        cls.autoincrement = insert_doctype(
            simple_doctype(
                "Types Exporter Test Autoincrement",
                [{"fieldname": "title", "fieldtype": "Data", "label": "Title"}],
                autoname="autoincrement",
            )
        )
        cls.options = insert_doctype(
            simple_doctype(
                "Types Exporter Test Options",
                [
                    {
                        "fieldname": "choice",
                        "fieldtype": "Select",
                        "label": "Choice",
                        "options": "Option 1\nYes (confirmed)",
                        "reqd": 1,
                    }
                ],
            )
        )

        cls.field_types = insert_doctype(
            simple_doctype(
                "Types Exporter Test Field Types",
                [
                    {"fieldname": "location", "fieldtype": "Geolocation", "label": "Location"},
                    {"fieldname": "symbol", "fieldtype": "Icon", "label": "Symbol"},
                    {"fieldname": "signed_by", "fieldtype": "Signature", "label": "Signed By"},
                ],
            )
        )
        status: dict[str, Any] = {
            "fieldname": "status",
            "fieldtype": "Select",
            "label": "Status",
            "options": "Open\nClosed",
            "reqd": 1,
        }
        note: dict[str, Any] = {"fieldname": "note", "fieldtype": "Data", "label": "Note"}
        cls.unusual_names = {
            name: insert_doctype(simple_doctype(name, fields))
            for name, fields in (
                ("Types Exporter Test Pre-Check", [note, status]),
                ("Types_Exporter_Test 2", [note]),
                ("Types Exporter Test API", [note, status]),
            )
        }

    @classmethod
    def tearDownClass(cls) -> None:
        module_path = frappe.get_module_path(MODULE_NAME)
        for name in (
            *cls.unusual_names,
            "Types Exporter Test Field Types",
            "Types Exporter Test Options",
            "Types Exporter Test Autoincrement",
            "Types Exporter Test Parent",
            "Types Exporter Test Child",
            "Types Exporter Test Link DocType",
            "Types Exporter Test DocType",
        ):
            frappe.delete_doc("DocType", name, force=1)
        frappe.delete_doc("Module Def", MODULE_NAME, force=1)
        frappe.db.commit()
        if os.path.exists(module_path):
            shutil.rmtree(module_path)
        super().tearDownClass()

    def test_generate_controller_code_for_basic_doctype(self) -> None:
        type_exporter = TypeExporter(self.doctype)
        type_exporter.export_types()

        self.assertEqual(
            type_exporter.controller_path.read_text(), read_expected("expected_base_doctype_controller.py")
        )

    def test_generate_controller_code_for_doctype_with_link(self) -> None:
        type_exporter = TypeExporter(self.doctype_with_link)
        type_exporter.export_types()

        self.assertEqual(
            type_exporter.controller_path.read_text(),
            read_expected("expected_doctype_with_link_controller.py"),
        )

    def test_generate_types_code_for_basic_doctype(self) -> None:
        type_exporter = TypeExporter(self.doctype)
        type_exporter.export_types()

        self.assertEqual(
            type_exporter.types_file_path.read_text(), read_expected("expected_base_doctype_types.py")
        )

    def test_generate_types_code_for_doctype_with_link(self) -> None:
        type_exporter = TypeExporter(self.doctype_with_link)
        type_exporter.export_types()

        self.assertFalse(os.path.exists(type_exporter.types_file_path))

    def test_doctype_on_update_exports_the_types(self) -> None:
        type_exporter = TypeExporter(self.doctype)
        type_exporter.controller_path.write_text(
            type_exporter.controller_path.read_text().replace("_doctype: str", "_doctype_was: str")
        )

        doctype_on_update(self.doctype)

        self.assertEqual(
            type_exporter.controller_path.read_text(), read_expected("expected_base_doctype_controller.py")
        )

    def test_saving_a_doctype_exports_the_types_when_its_app_opts_in(self) -> None:
        # The test app sets ristretto_export_types = True, so a plain save runs the exporter
        # through the hook frappe_ristretto registers.
        type_exporter = TypeExporter(self.doctype)
        type_exporter.controller_path.write_text(
            type_exporter.controller_path.read_text().replace("_doctype: str", "_doctype_was: str")
        )

        frappe.get_doc("DocType", self.doctype.name).save()

        self.assertEqual(
            type_exporter.controller_path.read_text(), read_expected("expected_base_doctype_controller.py")
        )

    def test_doctypes_of_an_app_that_does_not_opt_in_are_not_exported(self) -> None:
        # Frappe's own hooks.py doesn't set ristretto_export_types.
        with patch("frappe_ristretto.types_exporter.doctype_on_update") as export:
            export_types_if_enabled(frappe.get_doc("DocType", "ToDo"))

        export.assert_not_called()

    def test_custom_doctypes_are_not_exported(self) -> None:
        custom = frappe.get_doc(simple_doctype("Types Exporter Custom", [], custom=1))

        with patch("frappe_ristretto.types_exporter.doctype_on_update") as export:
            export_types_if_enabled(custom)

        export.assert_not_called()

    def test_child_table_field_is_a_list_of_the_child_class(self) -> None:
        type_exporter = TypeExporter(self.parent)
        type_exporter.export_types()

        code = type_exporter.controller_path.read_text()
        self.assertIn("\t\titems: list[TypesExporterTestChild]\n", code)
        self.assertIn(
            f"\t\tfrom {DOCTYPE_PACKAGE}.types_exporter_test_child.types_exporter_test_child"
            " import TypesExporterTestChild\n",
            code,
        )

    def test_types_go_into_the_doctypes_own_controller_when_another_class_overrides_it(self) -> None:
        overriding = FIXTURES / "overriding_controllers.py"
        original = overriding.read_text()
        stray_types_file = FIXTURES / "types_exporter_test_options_types.py"
        try:
            with overridden_controllers():
                self.assertEqual(get_controller(self.options.name).__name__, "OverridingOptions")
                type_exporter = TypeExporter(self.options)
                type_exporter.controller_path.write_text(
                    type_exporter.controller_path.read_text().replace("_doctype: str", "_doctype_was: str")
                )
                type_exporter.export_types()

            self.assertEqual(overriding.read_text(), original)
            self.assertFalse(stray_types_file.exists())
        finally:
            overriding.write_text(original)
            stray_types_file.unlink(missing_ok=True)
        namespace: dict[str, Any] = {}
        exec(type_exporter.controller_path.read_text(), namespace)
        self.assertEqual(namespace["TypesExporterTestOptions"]._doctype, "Types Exporter Test Options")

    def test_child_table_field_is_a_list_of_the_child_doctypes_own_class_when_another_overrides_it(
        self,
    ) -> None:
        with overridden_controllers():
            type_exporter = TypeExporter(self.parent)
            type_exporter.export_types()

        code = type_exporter.controller_path.read_text()
        self.assertIn("\t\titems: list[TypesExporterTestChild]\n", code)
        self.assertNotIn("Overriding", code)

    def test_child_table_rows_get_their_parent_fields(self) -> None:
        type_exporter = TypeExporter(self.child)
        type_exporter.export_types()

        code = type_exporter.controller_path.read_text()
        for field in ("parent", "parentfield", "parenttype"):
            self.assertIn(f"\t\t{field}: str\n", code)
        parent_exporter = TypeExporter(self.parent)
        parent_exporter.export_types()
        self.assertNotIn("\t\tparent: str\n", parent_exporter.controller_path.read_text())

    def test_autoincrement_name_is_an_int(self) -> None:
        type_exporter = TypeExporter(self.autoincrement)
        type_exporter.export_types()

        self.assertIn("\t\tname: int | None\n", type_exporter.controller_path.read_text())

    def test_select_option_names_spell_out_digits_and_drop_punctuation(self) -> None:
        type_exporter = TypeExporter(self.options)
        type_exporter.export_types()

        enums = type_exporter.types_file_path.read_text()
        self.assertIn('\tOptionOne = "Option 1"\n', enums)
        self.assertIn('\tYesconfirmed = "Yes (confirmed)"\n', enums)

    def select_enum(self, options: str, reqd: int = 0) -> type[StrEnum]:
        """Builds the Enum of a Select field with these options, and runs its code."""
        doctype = frappe.get_doc("DocType", self.doctype.name)
        field = doctype.append(
            "fields", {"fieldname": "choice", "fieldtype": "Select", "options": options, "reqd": reqd}
        )
        enum_name, code = TypeExporter(doctype)._build_select_enum(field)
        namespace: dict[str, Any] = {}
        exec(f"from enum import StrEnum\n{code}", namespace)
        enum = namespace[enum_name]
        assert isinstance(enum, type) and issubclass(enum, StrEnum)
        return enum

    def test_select_options_that_are_keywords_get_a_trailing_underscore(self) -> None:
        enum = self.select_enum("None\nclass\nmro", reqd=1)

        self.assertEqual({m.name: m.value for m in enum}, {"None_": "None", "class_": "class", "mro_": "mro"})

    def test_select_options_starting_with_a_digit_get_a_leading_underscore(self) -> None:
        enum = self.select_enum("1st\n2nd", reqd=1)

        self.assertEqual({m.name: m.value for m in enum}, {"_1st": "1st", "_2nd": "2nd"})

    def test_select_options_with_no_identifier_characters_are_named_option(self) -> None:
        enum = self.select_enum("-\n😀", reqd=1)

        self.assertEqual({m.name: m.value for m in enum}, {"Option2": "-", "Option": "😀"})

    def test_select_options_whose_names_collide_are_numbered_and_the_last_keeps_the_name(self) -> None:
        enum = self.select_enum("In Progress\nIn-Progress\nInProgress", reqd=1)

        self.assertEqual(
            {m.name: m.value for m in enum},
            {"InProgress3": "In Progress", "InProgress2": "In-Progress", "InProgress": "InProgress"},
        )

    def test_repeated_select_options_are_one_member(self) -> None:
        enum = self.select_enum("Open\nOpen\nClosed", reqd=1)

        # An alias wouldn't show when iterating, only in __members__.
        self.assertEqual(list(enum.__members__), ["Open", "Closed"])

    def test_select_option_values_with_quotes_and_backslashes_are_kept_as_they_are(self) -> None:
        options = ['Say "hi"', "It's", "A\\tB", "C:\\path\\", "Café"]

        enum = self.select_enum("\n".join(options), reqd=1)

        self.assertEqual([m.value for m in enum], options)

    def test_required_select_with_no_options_is_an_empty_enum(self) -> None:
        enum = self.select_enum("", reqd=1)

        self.assertEqual(list(enum), [])

    def test_select_that_is_not_required_has_an_empty_member(self) -> None:
        enum = self.select_enum("\nOpen")

        self.assertEqual({m.name: m.value for m in enum}, {"_Empty": "", "Open": "Open"})

    def test_select_members_format_as_their_value(self) -> None:
        # A loaded document holds the plain value, so a member assigned before save prints the same.
        member = self.select_enum("In Progress", reqd=1)["InProgress"]

        self.assertEqual([str(member), f"{member}"], ["In Progress"] * 2)

    def test_geolocation_icon_and_signature_fields_are_typed(self) -> None:
        type_exporter = TypeExporter(self.field_types)
        type_exporter.export_types()

        code = type_exporter.controller_path.read_text()
        self.assertIn("\t\tlocation: str | None\n", code)
        self.assertIn("\t\tsymbol: str | None\n", code)
        self.assertIn("\t\tsigned_by: str | None\n", code)

    def test_unusual_doctype_names(self) -> None:
        # A DocType name has letters, digits, spaces, underscores and hyphens, and Frappe's class
        # name drops the spaces and hyphens. A generic Select field name such as `status` gets an
        # Enum prefixed with the DocType name, title-cased.
        cases = {
            "Types Exporter Test Pre-Check": ("TypesExporterTestPreCheck", "TypesExporterTestPreCheckStatus"),
            "Types_Exporter_Test 2": ("Types_Exporter_Test2", None),
            "Types Exporter Test API": ("TypesExporterTestAPI", "TypesExporterTestApiStatus"),
        }
        for name, (class_name, enum_name) in cases.items():
            with self.subTest(doctype=name):
                type_exporter = TypeExporter(self.unusual_names[name])
                type_exporter.export_types()

                code = type_exporter.controller_path.read_text()
                self.assertIn(f"class {class_name}(Document)", code)
                self.assertIn("\t\tnote: str | None\n", code)
                if enum_name:
                    self.assertIn(f"\t\tstatus: {enum_name}\n", code)
                    self.assertIn(f"class {enum_name}(StrEnum):", type_exporter.types_file_path.read_text())

    def test_keyword_fieldnames_are_left_out(self) -> None:
        doctype = frappe.get_doc("DocType", self.doctype_with_link.name)
        doctype.append("fields", {"fieldname": "class", "fieldtype": "Data", "label": "Class"})
        doctype.append("fields", {"fieldname": "klass", "fieldtype": "Data", "label": "Klass"})
        type_exporter = TypeExporter(doctype)
        try:
            type_exporter.export_types()

            code = type_exporter.controller_path.read_text()
            self.assertIn("\t\tklass: str | None\n", code)
            self.assertNotIn("\t\tclass:", code)
        finally:
            TypeExporter(frappe.get_doc("DocType", self.doctype_with_link.name)).export_types()

    def test_space_indented_controller_gets_a_space_indented_block(self) -> None:
        type_exporter = TypeExporter(self.doctype_with_link)
        original = type_exporter.controller_path.read_text()
        type_exporter.controller_path.write_text(original.replace("\t", "    "))
        try:
            TypeExporter(self.doctype_with_link).export_types()

            code = type_exporter.controller_path.read_text()
            self.assertNotIn("\t", code)
            self.assertIn("\n        linked_document: str | None\n", code)
        finally:
            type_exporter.controller_path.write_text(original)

    def test_hand_written_controller_code_is_left_as_it_is(self) -> None:
        # Tab indentation, an unused import, an Optional annotation and single quotes:
        # code that a linter or formatter would change.
        imports = "import os\nfrom typing import Optional\n"
        method = "\tdef describe(self, limit: Optional[int] = None) -> str:\n\t\treturn 'unchanged'\n"
        type_exporter = TypeExporter(self.doctype_with_link)
        original = type_exporter.controller_path.read_text()
        written = original.replace("# import frappe\n", f"# import frappe\n{imports}").replace(
            "\tpass\n", method
        )
        self.assertIn(imports, written)
        self.assertIn(method, written)
        type_exporter.controller_path.write_text(written)
        try:
            TypeExporter(self.doctype_with_link).export_types()

            # The generated blocks are already in the file, so the export changes nothing.
            self.assertEqual(type_exporter.controller_path.read_text(), written)
        finally:
            type_exporter.controller_path.write_text(original)

    def export_code(self, controller: str, exports: int = 1) -> list[str]:
        """Writes this controller code, exports into it, and returns the code after each export."""
        type_exporter = TypeExporter(self.doctype)
        original = type_exporter.controller_path.read_text()
        type_exporter.controller_path.write_text(controller)
        try:
            codes = []
            for _ in range(exports):
                TypeExporter(self.doctype).export_types()
                codes.append(type_exporter.controller_path.read_text())
        finally:
            type_exporter.controller_path.write_text(original)
        return codes

    def export_into_controller(self, controller: str) -> dict[str, Any]:
        """Writes this controller code, runs a first export into it, and runs the result."""
        namespace: dict[str, Any] = {"__name__": "exported_controller"}
        exec(self.export_code(controller)[0], namespace)
        return namespace

    def assert_types_in_class(self, namespace: dict[str, Any]) -> None:
        self.assertEqual(namespace["TypesExporterTestDocType"]._doctype, "Types Exporter Test DocType")

    def test_first_export_after_an_import_on_several_lines(self) -> None:
        namespace = self.export_into_controller(
            "import frappe\n"
            "from frappe.model.document import (\n"
            "\tDocument,\n"
            ")\n\n\n"
            "class TypesExporterTestDocType(Document):\n"
            "\tpass\n"
        )

        self.assert_types_in_class(namespace)

    def test_first_export_into_a_class_line_on_several_lines(self) -> None:
        # The colon inside the brackets doesn't end the class line.
        namespace = self.export_into_controller(
            "from frappe.model.document import Document\n\n\n"
            "class TypesExporterTestDocType(\n"
            '\t{"base": Document}["base"],\n'
            "):\n"
            "\tpass\n"
        )

        self.assert_types_in_class(namespace)

    def test_first_export_puts_the_imports_above_the_class_when_one_is_below_it(self) -> None:
        namespace = self.export_into_controller(
            "from frappe.model.document import Document\n\n\n"
            "class TypesExporterTestDocType(Document):\n"
            "\tpass\n\n\n"
            "from frappe import _\n"
        )

        self.assert_types_in_class(namespace)

    def test_first_export_into_a_controller_with_no_imports(self) -> None:
        namespace = self.export_into_controller(
            'class TypesExporterTestDocType(__import__("frappe.model.document", fromlist=["x"]).Document):\n'
            "\tpass\n"
        )

        self.assert_types_in_class(namespace)

    def test_first_export_keeps_the_docstring_of_a_controller_with_no_imports(self) -> None:
        namespace = self.export_into_controller(
            '"""Types exporter test."""\n\n\n'
            'class TypesExporterTestDocType(__import__("frappe.model.document", fromlist=["x"]).Document):\n'
            "\tpass\n"
        )

        self.assertEqual(namespace["__doc__"], "Types exporter test.")
        self.assert_types_in_class(namespace)

    def test_first_export_into_a_controller_with_windows_line_endings(self) -> None:
        namespace = self.export_into_controller(
            "from frappe.model.document import (\r\n"
            "\tDocument,\r\n"
            ")\r\n\r\n\r\n"
            "class TypesExporterTestDocType(Document):\r\n"
            "\tpass\r\n"
        )

        self.assert_types_in_class(namespace)

    def test_first_export_into_a_decorated_class(self) -> None:
        namespace = self.export_into_controller(
            "from frappe.model.document import Document\n\n\n"
            "@(lambda cls: cls)\n"
            "class TypesExporterTestDocType(Document):\n"
            "\tpass\n"
        )

        self.assert_types_in_class(namespace)

    def controller_with(self, code: str) -> str:
        return (
            f"from frappe.model.document import Document\n{code}\n\n"
            "class TypesExporterTestDocType(Document):\n"
            "\tpass\n"
        )

    def test_select_enum_is_imported_under_an_alias_when_the_controller_uses_its_name(self) -> None:
        alias = "TypesExporterTestDocTypeComplexName"
        for binding in (
            "from enum import Enum as ComplexName",
            "class ComplexName:\n\tpass",
            "def ComplexName() -> None:\n\tpass",
            "ComplexName = 1",
            "ComplexName: int = 1",
            "(ComplexName, other) = (1, 2)",
            "if True:\n\tComplexName = 1",
            "try:\n\tpass\nexcept ValueError:\n\tpass\nelse:\n\tComplexName = 1",
            "try:\n\traise ValueError\nexcept ValueError:\n\tComplexName = 1",
            "try:\n\tpass\nfinally:\n\tComplexName = 1",
        ):
            with self.subTest(binding=binding):
                code = self.export_code(self.controller_with(binding))[0]

                self.assertIn(f"_types import ComplexName as {alias}  # noqa\n", code)
                self.assertIn(f"\t\tcomplex_name: {alias}\n", code)
                namespace: dict[str, Any] = {"__name__": "exported_controller"}
                exec(code, namespace)
                self.assertEqual(namespace[alias].__name__, "ComplexName")
                self.assertIsNot(namespace["ComplexName"], namespace[alias])

    def test_select_enum_keeps_its_name_when_the_controller_only_reads_or_nests_it(self) -> None:
        for code in (
            "holder = {}\nholder[ComplexName] = 1",
            "def build() -> None:\n\tComplexName = 1",
        ):
            with self.subTest(code=code):
                exported = self.export_code(self.controller_with(code))[0]

                self.assertIn("_types import ComplexName  # noqa\n", exported)
                self.assertIn("\t\tcomplex_name: ComplexName\n", exported)

    def test_select_enum_alias_is_numbered_when_the_alias_is_taken_too(self) -> None:
        code = self.export_code(
            self.controller_with("ComplexName = 1\nTypesExporterTestDocTypeComplexName = 2")
        )[0]

        self.assertIn("\t\tcomplex_name: TypesExporterTestDocTypeComplexName2\n", code)

    def test_select_enum_alias_is_kept_by_the_next_export(self) -> None:
        first, second = self.export_code(self.controller_with("ComplexName = 1"), exports=2)

        self.assertIn("\t\tcomplex_name: TypesExporterTestDocTypeComplexName\n", first)
        self.assertEqual(second, first)

    def test_controller_the_types_cannot_go_into_is_left_as_it_is(self) -> None:
        type_exporter = TypeExporter(self.doctype)
        original = type_exporter.controller_path.read_text()
        controllers = {
            "doesn't parse": "class TypesExporterTestDocType(Document)\n\tpass\n",
            # The types block can't go inside a body written on the class line.
            "body on the class line": "class TypesExporterTestDocType(Document): pass\n",
        }
        try:
            for case, controller in controllers.items():
                with self.subTest(case):
                    controller = "from frappe.model.document import Document\n\n\n" + controller
                    type_exporter.controller_path.write_text(controller)

                    with self.assertRaisesRegex(Exception, "Failed to generate valid code"):
                        TypeExporter(self.doctype).export_types()

                    self.assertEqual(type_exporter.controller_path.read_text(), controller)
        finally:
            type_exporter.controller_path.write_text(original)

    def test_doctype_on_update_does_nothing_during_migrate(self) -> None:
        type_exporter = TypeExporter(self.doctype)
        changed = type_exporter.controller_path.read_text().replace("_doctype: str", "_doctype_was: str")
        type_exporter.controller_path.write_text(changed)
        try:
            with click.Context(click.Command("migrate")):
                doctype_on_update(self.doctype)

            self.assertEqual(type_exporter.controller_path.read_text(), changed)
        finally:
            type_exporter.export_types()

    def test_doctype_on_update_does_nothing_outside_developer_mode(self) -> None:
        type_exporter = TypeExporter(self.doctype)
        changed = type_exporter.controller_path.read_text().replace("_doctype: str", "_doctype_was: str")
        type_exporter.controller_path.write_text(changed)
        try:
            with patch.dict(frappe.conf, {"developer_mode": 0}):
                doctype_on_update(self.doctype)

            self.assertEqual(type_exporter.controller_path.read_text(), changed)
        finally:
            type_exporter.export_types()

    def test_doctype_on_update_exports_outside_developer_mode_when_doctype_export_is_allowed(self) -> None:
        type_exporter = TypeExporter(self.doctype)
        type_exporter.controller_path.write_text(
            type_exporter.controller_path.read_text().replace("_doctype: str", "_doctype_was: str")
        )

        with (
            patch.dict(frappe.conf, {"developer_mode": 0}),
            patch.dict(frappe.flags, {"allow_doctype_export": True}),
        ):
            doctype_on_update(self.doctype)

        self.assertEqual(
            type_exporter.controller_path.read_text(), read_expected("expected_base_doctype_controller.py")
        )

    def test_doctype_on_update_does_nothing_while_frappe_imports_doctypes(self) -> None:
        # install-app, migrate and reload_doc sync DocTypes from their JSON with in_import set.
        type_exporter = TypeExporter(self.doctype)
        changed = type_exporter.controller_path.read_text().replace("_doctype: str", "_doctype_was: str")
        type_exporter.controller_path.write_text(changed)
        try:
            with patch.dict(frappe.flags, {"in_import": True}):
                doctype_on_update(self.doctype)

            self.assertEqual(type_exporter.controller_path.read_text(), changed)
        finally:
            type_exporter.export_types()

    def test_controller_code_that_does_not_parse_is_not_written(self) -> None:
        doctype = frappe.get_doc("DocType", self.doctype_with_link.name)
        # Not a valid Python identifier, so the generated annotation can't parse.
        doctype.append("fields", {"fieldname": "bad-name", "fieldtype": "Data", "label": "Bad Name"})
        type_exporter = TypeExporter(doctype)
        before = type_exporter.controller_path.read_text()

        with self.assertRaisesRegex(Exception, "Failed to generate valid code"):
            type_exporter.export_types()

        self.assertEqual(type_exporter.controller_path.read_text(), before)
        self.assertFalse(type_exporter.types_file_path.exists())

    @contextmanager
    def select_field_that_cannot_be_exported(self) -> Iterator[tuple[Document, TypeExporter]]:
        """Adds a Select field whose Enum doesn't parse, and restores the DocType and its files after."""
        TypeExporter(self.doctype).export_types()
        doctype = frappe.get_doc("DocType", self.doctype.name)
        doctype.append(
            "fields",
            {"fieldname": "rank", "fieldtype": "Select", "label": "Rank", "options": "First", "reqd": 1},
        )
        type_exporter = TypeExporter(doctype)
        controller_before, enums_before = read_files(type_exporter)
        try:
            # Every option name is a valid identifier, so force one that isn't.
            with patch.object(TypeExporter, "_build_select_option_name", return_value="not valid"):
                yield doctype, type_exporter
        finally:
            saved = frappe.get_doc("DocType", self.doctype.name)
            if any(field.fieldname == "rank" for field in saved.fields):
                saved.fields = [field for field in saved.fields if field.fieldname != "rank"]
                saved.save()
            type_exporter.controller_path.write_text(controller_before)
            type_exporter.types_file_path.write_text(enums_before)

    def test_enum_code_that_does_not_parse_is_not_written(self) -> None:
        with self.select_field_that_cannot_be_exported() as (_, type_exporter):
            before = read_files(type_exporter)

            with self.assertRaisesRegex(TypeExportError, "Failed to generate valid code"):
                type_exporter.export_types()

            self.assertEqual(read_files(type_exporter), before)

    def test_saving_a_doctype_warns_instead_of_failing_when_its_types_cannot_be_exported(self) -> None:
        with self.select_field_that_cannot_be_exported() as (doctype, type_exporter):
            before = read_files(type_exporter)

            with patch("frappe.msgprint") as msgprint:
                doctype.save()

            self.assertTrue(frappe.db.exists("DocField", {"parent": doctype.name, "fieldname": "rank"}))
            msgprint.assert_any_call("Failed to export python type hints", alert=True)
            self.assertEqual(read_files(type_exporter), before)


class TestFieldTypes(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    def test_no_key_contains_a_space(self) -> None:
        """`_map_fieldtype` strips spaces from the fieldtype before looking it up, so a key
        with a space in it can never match and its fields are silently dropped from the
        generated types. `Table MultiSelect` was such a key for as long as it existed.
        """
        self.assertEqual([key for key in TYPES_DICT if " " in key], [])

    def test_every_field_type_that_holds_a_value_is_mapped(self) -> None:
        """Checked against the field types a DocType can use in the Frappe release under test,
        so a field type added in a later release fails here until it's mapped. Layout types,
        such as Section Break, hold no value and aren't mapped; tables are.
        """
        fieldtypes = frappe.get_meta("DocField").get_field("fieldtype").options.split("\n")
        holding_a_value = [
            t for t in fieldtypes if t not in no_value_fields or t in ("Table", "Table MultiSelect")
        ]

        unmapped = [t for t in holding_a_value if t.replace(" ", "") not in TYPES_DICT]

        self.assertEqual(unmapped, [])

    def test_table_multiselect_is_a_list(self) -> None:
        self.assertEqual(TYPES_DICT["TableMultiSelect"]["type"], "list")

    def test_non_nullable_types_keep_their_spaces(self) -> None:
        """The opposite convention, and easy to 'fix' by mistake. This set is checked against
        the raw `field.fieldtype`, so `Table MultiSelect` here must keep its space.
        """
        self.assertIn("Table MultiSelect", NON_NULLABLE_TYPES)
