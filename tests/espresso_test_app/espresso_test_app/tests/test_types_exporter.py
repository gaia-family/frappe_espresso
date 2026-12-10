"""Tests for frappe_espresso.types_exporter and frappe_espresso.field_types.

The exporter tests create DocTypes in a throwaway "Test Module" of the test app and compare the
exporter's output with the expected files in `types_exporter_test_files`. Creating a standard
DocType writes its files only in developer mode, so the test site needs `developer_mode` set.
"""

from datetime import datetime
import os
from pathlib import Path
import shutil
from typing import Any
from unittest.mock import patch

import click
import frappe
from frappe.model import no_value_fields
from frappe.model.document import Document
from frappe.tests.utils import FrappeTestCase

from espresso_test_app.tests.types_exporter_test_files.base_doctype import get_doctype_metadata
from espresso_test_app.tests.types_exporter_test_files.doctype_with_link_type import (
    get_doctype_metadata as get_link_doctype_metadata,
)
from frappe_espresso.field_types import NON_NULLABLE_TYPES, TYPES_DICT
from frappe_espresso.types_exporter import TypeExporter, doctype_on_update, export_types_if_enabled

FIXTURES = Path(__file__).parent / "types_exporter_test_files"
MODULE_NAME = "Test Module"
DOCTYPE_PACKAGE = "espresso_test_app.test_module.doctype"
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
        module.app_name = "espresso_test_app"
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
                ("Types Exporter Test IVF", [note, status]),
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
        # The test app sets espresso_export_types = True, so a plain save runs the exporter
        # through the hook frappe_espresso registers.
        type_exporter = TypeExporter(self.doctype)
        type_exporter.controller_path.write_text(
            type_exporter.controller_path.read_text().replace("_doctype: str", "_doctype_was: str")
        )

        frappe.get_doc("DocType", self.doctype.name).save()

        self.assertEqual(
            type_exporter.controller_path.read_text(), read_expected("expected_base_doctype_controller.py")
        )

    def test_doctypes_of_an_app_that_does_not_opt_in_are_not_exported(self) -> None:
        # Frappe's own hooks.py doesn't set espresso_export_types.
        with patch("frappe_espresso.types_exporter.doctype_on_update") as export:
            export_types_if_enabled(frappe.get_doc("DocType", "ToDo"))

        export.assert_not_called()

    def test_custom_doctypes_are_not_exported(self) -> None:
        custom = frappe.get_doc(simple_doctype("Types Exporter Custom", [], custom=1))

        with patch("frappe_espresso.types_exporter.doctype_on_update") as export:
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
            "Types Exporter Test IVF": ("TypesExporterTestIVF", "TypesExporterTestIvfStatus"),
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
                    self.assertIn(f"class {enum_name}(str, Enum):", type_exporter.types_file_path.read_text())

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

    def export_into_controller(self, controller: str) -> dict[str, Any]:
        """Writes this controller code, exports the types into it as a first export, and runs
        the result. Returns the names it defines."""
        type_exporter = TypeExporter(self.doctype)
        original = type_exporter.controller_path.read_text()
        type_exporter.controller_path.write_text(controller)
        try:
            TypeExporter(self.doctype).export_types()
            code = type_exporter.controller_path.read_text()
        finally:
            type_exporter.controller_path.write_text(original)
        namespace: dict[str, Any] = {"__name__": "exported_controller"}
        exec(code, namespace)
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

    def test_class_with_its_body_on_the_class_line_is_left_as_it_is(self) -> None:
        # The types block can't go inside a body written on the class line.
        type_exporter = TypeExporter(self.doctype)
        original = type_exporter.controller_path.read_text()
        one_line = (
            "from frappe.model.document import Document\n\n\nclass TypesExporterTestDocType(Document): pass\n"
        )
        type_exporter.controller_path.write_text(one_line)
        try:
            with self.assertRaisesRegex(Exception, "Failed to generate valid code"):
                TypeExporter(self.doctype).export_types()

            self.assertEqual(type_exporter.controller_path.read_text(), one_line)
        finally:
            type_exporter.controller_path.write_text(original)

    def test_controller_that_does_not_parse_is_left_as_it_is(self) -> None:
        type_exporter = TypeExporter(self.doctype)
        original = type_exporter.controller_path.read_text()
        broken = "from frappe.model.document import Document\n\n\nclass TypesExporterTestDocType(Document)\n\tpass\n"
        type_exporter.controller_path.write_text(broken)
        try:
            with self.assertRaisesRegex(Exception, "Failed to generate valid code"):
                TypeExporter(self.doctype).export_types()

            self.assertEqual(type_exporter.controller_path.read_text(), broken)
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

    def test_enum_code_that_does_not_parse_is_not_written(self) -> None:
        name = "Types Exporter Test DocType"
        TypeExporter(frappe.get_doc("DocType", name)).export_types()
        doctype = frappe.get_doc("DocType", name)
        # "1st" becomes an Enum member name, which isn't a valid Python identifier.
        doctype.append(
            "fields",
            {"fieldname": "rank", "fieldtype": "Select", "label": "Rank", "options": "1st\n2nd", "reqd": 1},
        )
        type_exporter = TypeExporter(doctype)
        controller_before = type_exporter.controller_path.read_text()
        enums_before = type_exporter.types_file_path.read_text()
        try:
            with self.assertRaisesRegex(Exception, "Failed to generate valid code"):
                type_exporter.export_types()

            self.assertEqual(type_exporter.controller_path.read_text(), controller_before)
            self.assertEqual(type_exporter.types_file_path.read_text(), enums_before)
        finally:
            type_exporter.controller_path.write_text(controller_before)
            type_exporter.types_file_path.write_text(enums_before)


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
