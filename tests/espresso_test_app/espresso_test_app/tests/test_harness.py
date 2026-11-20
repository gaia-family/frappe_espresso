"""Checks that the test site is set up the way frappe-espresso's tests expect."""

import frappe
from frappe.tests.utils import FrappeTestCase

from espresso_test_app.espresso_test_app.doctype.espresso_test_note.espresso_test_note import (
    EspressoTestNote,
)
from espresso_test_app.espresso_test_app.doctype.espresso_test_order.espresso_test_order import (
    EspressoTestOrder,
)
import frappe_espresso


class TestHarness(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    def test_frappe_espresso_is_installed(self) -> None:
        self.assertIsInstance(frappe_espresso.__version__, str)

    def test_note_loads_as_its_controller_class(self) -> None:
        note = frappe.new_doc("Espresso Test Note")
        note.title = "First note"
        note.insert()

        loaded = frappe.get_doc("Espresso Test Note", note.name)

        self.assertIsInstance(loaded, EspressoTestNote)
        self.assertEqual(loaded.title, "First note")
        self.assertEqual(loaded.status, "Open")

    def test_order_keeps_its_child_rows(self) -> None:
        order = frappe.new_doc("Espresso Test Order")
        order.customer = "Acme"
        order.append("items", {"item": "Beans", "qty": 2})
        order.append("items", {"item": "Filters"})
        order.insert()

        loaded = frappe.get_doc("Espresso Test Order", order.name)

        self.assertIsInstance(loaded, EspressoTestOrder)
        self.assertEqual([(row.item, row.qty) for row in loaded.items], [("Beans", 2), ("Filters", 1)])
