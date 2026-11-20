"""Tests for frappe_espresso.types_exporter and frappe_espresso.field_types.

Carried over from memberships-app's test_types_exporter.py and test_field_types.py. The
DocTypes are created in a throwaway "Test Module" of the test app instead of memberships-app,
so the expected files differ from memberships-app's only in that module path and in the
copyright line Frappe writes from the app's publisher. memberships-app's FrappeModuleFactory
and FrappeDocTypeFactory are replaced by plain inserts with the same cleanup.

Creating a standard DocType writes its files only in developer mode, so the test site needs
developer_mode set, as memberships-app's CI does.
"""

from datetime import datetime
import os
from pathlib import Path
import shutil
from typing import Any

import frappe
from frappe.model.document import Document
from frappe.tests.utils import FrappeTestCase

from espresso_test_app.tests.types_exporter_test_files.base_doctype import get_doctype_metadata
from espresso_test_app.tests.types_exporter_test_files.doctype_with_link_type import (
    get_doctype_metadata as get_link_doctype_metadata,
)
from frappe_espresso.field_types import NON_NULLABLE_TYPES, TYPES_DICT
from frappe_espresso.types_exporter import TypeExporter, doctype_on_update

FIXTURES = Path(__file__).parent / "types_exporter_test_files"
MODULE_NAME = "Test Module"


def read_expected(filename: str) -> str:
    # Frappe stamps the current year into a new controller's copyright line.
    content = (FIXTURES / filename).read_text()
    return content.replace("Copyright (c) 2026,", f"Copyright (c) {datetime.now().year},")


def insert_doctype(conf: dict[str, Any]) -> Document:
    doctype = frappe.get_doc(conf)
    doctype.insert()
    frappe.db.commit()  # The DocType's table and files must exist before the tests load it.
    return doctype


class TestTypesExporter(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    doctype: Document
    doctype_with_link: Document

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

    @classmethod
    def tearDownClass(cls) -> None:
        module_path = frappe.get_module_path(MODULE_NAME)
        for name in ("Types Exporter Test Link DocType", "Types Exporter Test DocType"):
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


class TestFieldTypes(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    def test_no_key_contains_a_space(self) -> None:
        """`_map_fieldtype` strips spaces from the fieldtype before looking it up, so a key
        with a space in it can never match and its fields are silently dropped from the
        generated types. `Table MultiSelect` was such a key for as long as it existed.
        """
        self.assertEqual([key for key in TYPES_DICT if " " in key], [])

    def test_table_multiselect_is_a_list(self) -> None:
        self.assertEqual(TYPES_DICT["TableMultiSelect"]["type"], "list")

    def test_non_nullable_types_keep_their_spaces(self) -> None:
        """The opposite convention, and easy to 'fix' by mistake. This set is checked against
        the raw `field.fieldtype`, so `Table MultiSelect` here must keep its space.
        """
        self.assertIn("Table MultiSelect", NON_NULLABLE_TYPES)
