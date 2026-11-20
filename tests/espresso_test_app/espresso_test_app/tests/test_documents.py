"""Tests for frappe_espresso.documents.

The first group is carried over from memberships-app's test_espresso.py, with Clinic swapped
for the test app's DocTypes. The "Current behavior" group pins what the helpers do today,
including known problems. Those tests say which planned fix will change them; that fix
updates the test in the same PR.

About the `assertIsInstance(result, EspressoTestNote)` checks: espresso does not build the
object. It returns what `frappe.get_doc` returns and only casts it to the class it was given.
These checks confirm that the runtime object matches the type espresso declares, which an
`override_doctype_class` hook, for example, would break. The declared types themselves are
checked statically by mypy in `check_types.py`.
"""

from typing import Any
from unittest.mock import patch

import frappe
from frappe.model.document import Document
from frappe.tests.utils import FrappeTestCase

from espresso_test_app.espresso_test_app.doctype.espresso_test_note.espresso_test_note import (
    EspressoTestNote,
)
from espresso_test_app.espresso_test_app.doctype.espresso_test_order.espresso_test_order import (
    EspressoTestOrder,
)
import frappe_espresso as espresso
from frappe_espresso import documents


def make_note(title: str | None = None, status: str = "Open") -> EspressoTestNote:
    note = espresso.new_doc(EspressoTestNote)
    note.title = title or frappe.generate_hash(length=12)
    note.status = status
    note.insert()
    return note


class NoDoctypeAttribute(Document):  # type: ignore[misc] # Class cannot subclass "Document" (has type "Any")
    pass


class TestDocumentRetrieval(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    def test_get_doc_or_none_returns_document_when_exists(self) -> None:
        note = make_note()

        result = espresso.get_doc_or_none(EspressoTestNote, note.name)

        assert result is not None
        self.assertEqual(result.name, note.name)
        self.assertIsInstance(result, EspressoTestNote)

    def test_get_doc_or_none_returns_none_when_not_exists(self) -> None:
        result = espresso.get_doc_or_none(EspressoTestNote, "NONEXISTENT-NOTE-ID")

        self.assertIsNone(result)

    def test_get_list_of_docs_returns_full_documents(self) -> None:
        note1 = make_note()
        note2 = make_note()
        note3 = make_note()

        results = espresso.get_list_of_docs(EspressoTestNote)

        self.assertGreaterEqual(len(results), 3)
        for note in results:
            self.assertIsInstance(note, EspressoTestNote)
            self.assertIsNotNone(note.name)
        names = [n.name for n in results]
        self.assertIn(note1.name, names)
        self.assertIn(note2.name, names)
        self.assertIn(note3.name, names)

    def test_get_list_of_docs_with_filters(self) -> None:
        title = frappe.generate_hash(length=12)
        note1 = make_note(title)
        make_note()

        results = espresso.get_list_of_docs(EspressoTestNote, filters={"title": title})

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].name, note1.name)

    def test_get_list_of_docs_with_order_by(self) -> None:
        note1 = make_note("Zebra note")
        note2 = make_note("Alpha note")

        results = espresso.get_list_of_docs(
            EspressoTestNote,
            filters={"name": ["in", [note1.name, note2.name]]},
            order_by="title asc",
        )

        self.assertEqual([n.title for n in results], ["Alpha note", "Zebra note"])

    def test_get_list_of_docs_with_limit(self) -> None:
        make_note()
        make_note()
        make_note()

        results = espresso.get_list_of_docs(EspressoTestNote, limit_page_length=2)

        self.assertEqual(len(results), 2)

    def test_get_list_of_docs_empty_result(self) -> None:
        results = espresso.get_list_of_docs(EspressoTestNote, filters={"title": "NONEXISTENT-NOTE-TITLE"})

        self.assertEqual(results, [])
        self.assertIsInstance(results, list)

    def test_get_single_doc_returns_document_when_one_match(self) -> None:
        title = frappe.generate_hash(length=12)
        note = make_note(title)

        result = espresso.get_single_doc(EspressoTestNote, filters={"title": title})

        assert result is not None
        self.assertIsInstance(result, EspressoTestNote)
        self.assertEqual(result.name, note.name)

    def test_get_single_doc_returns_none_when_no_match(self) -> None:
        result = espresso.get_single_doc(EspressoTestNote, filters={"title": "NONEXISTENT-NOTE-TITLE"})

        self.assertIsNone(result)

    def test_get_single_doc_raises_when_multiple_matches(self) -> None:
        title = frappe.generate_hash(length=12)
        make_note(title)
        make_note(title)

        with self.assertRaises(espresso.MultipleMatchingRecords) as context:
            espresso.get_single_doc(EspressoTestNote, filters={"title": title})

        self.assertIn("Expected at most one", str(context.exception))
        self.assertIn("Espresso Test Note", str(context.exception))


class TestDocumentHelpers(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    def test_get_doc_by_name_returns_controller_class(self) -> None:
        note = make_note("Loaded by name")

        result = espresso.get_doc(EspressoTestNote, note.name)

        self.assertIsInstance(result, EspressoTestNote)
        self.assertEqual(result.title, "Loaded by name")

    def test_get_doc_by_filters_returns_matching_document(self) -> None:
        title = frappe.generate_hash(length=12)
        note = make_note(title)

        result = espresso.get_doc(EspressoTestNote, {"title": title})

        self.assertEqual(result.name, note.name)

    def test_get_doc_missing_raises_does_not_exist(self) -> None:
        with self.assertRaises(frappe.DoesNotExistError):
            espresso.get_doc(EspressoTestNote, "NONEXISTENT-NOTE-ID")

    def test_get_doc_loads_child_rows(self) -> None:
        order = espresso.new_doc(EspressoTestOrder)
        order.customer = "Acme"
        order.append("items", {"item": "Beans", "qty": 3})
        order.insert()

        result = espresso.get_doc(EspressoTestOrder, order.name)

        self.assertIsInstance(result, EspressoTestOrder)
        self.assertEqual([(row.item, row.qty) for row in result.items], [("Beans", 3)])

    def test_new_doc_returns_unsaved_controller_instance(self) -> None:
        note = espresso.new_doc(EspressoTestNote)

        self.assertIsInstance(note, EspressoTestNote)
        self.assertTrue(note.is_new())
        self.assertEqual(note.status, "Open")

    def test_get_cached_doc_returns_controller_class(self) -> None:
        note = make_note("Cached")

        result = espresso.get_cached_doc(EspressoTestNote, note.name)

        self.assertIsInstance(result, EspressoTestNote)
        self.assertEqual(result.title, "Cached")

    def test_get_last_doc_returns_most_recent_match(self) -> None:
        title = frappe.generate_hash(length=12)
        make_note(title)
        newest = make_note(title)

        result = espresso.get_last_doc(EspressoTestNote, filters={"title": title}, order_by="creation desc")

        self.assertEqual(result.name, newest.name)

    def test_get_last_doc_raises_when_no_match(self) -> None:
        with self.assertRaises(frappe.DoesNotExistError):
            espresso.get_last_doc(EspressoTestNote, filters={"title": "NONEXISTENT-NOTE-TITLE"})

    def test_class_without_doctype_attribute_is_rejected(self) -> None:
        for call in (
            lambda: espresso.get_doc(NoDoctypeAttribute, "x"),
            lambda: espresso.new_doc(NoDoctypeAttribute),
            lambda: espresso.get_cached_doc(NoDoctypeAttribute, "x"),
            lambda: espresso.get_last_doc(NoDoctypeAttribute),
            lambda: espresso.get_list_of_docs(NoDoctypeAttribute),
        ):
            with self.assertRaises(AttributeError):
                call()

    def test_ignore_permissions_must_be_a_bool(self) -> None:
        note = make_note()

        with self.assertRaises(TypeError):
            espresso.get_doc(EspressoTestNote, note.name, ignore_permissions=1)
        with self.assertRaises(TypeError):
            espresso.get_cached_doc(EspressoTestNote, note.name, ignore_permissions=1)

    def test_ignore_permissions_false_checks_the_users_permission(self) -> None:
        note = make_note()
        frappe.set_user("Guest")
        try:
            with self.assertRaises(frappe.PermissionError):
                espresso.get_doc(EspressoTestNote, note.name, ignore_permissions=False)
            with self.assertRaises(frappe.PermissionError):
                espresso.get_cached_doc(EspressoTestNote, note.name, ignore_permissions=False)
        finally:
            frappe.set_user("Administrator")


class TestCurrentBehavior(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    """Behavior kept as-is in 0.1.0 so memberships-app sees no change. Planned fixes flip these."""

    def test_permissions_are_skipped_by_default(self) -> None:
        # Planned for 1.0.0 (decision 5 in the plan): check permissions by default.
        note = make_note()
        frappe.set_user("Guest")
        try:
            self.assertEqual(espresso.get_doc(EspressoTestNote, note.name).name, note.name)
            self.assertEqual(espresso.get_cached_doc(EspressoTestNote, note.name).name, note.name)
        finally:
            frappe.set_user("Administrator")

    def test_permission_check_with_filters_fails_with_attribute_error(self) -> None:
        # Planned for 0.1.1: check permission on the loaded document, so a user without
        # permission gets frappe.PermissionError instead.
        title = frappe.generate_hash(length=12)
        note = make_note(title)

        self.assertEqual(
            espresso.get_doc(EspressoTestNote, {"title": title}, ignore_permissions=False).name, note.name
        )
        frappe.set_user("Guest")
        try:
            with self.assertRaises(AttributeError):
                espresso.get_doc(EspressoTestNote, {"title": title}, ignore_permissions=False)
        finally:
            frappe.set_user("Administrator")

    def test_get_doc_or_none_turns_message_muting_off_afterwards(self) -> None:
        # Planned for 0.1.1: restore the caller's setting instead of forcing it off.
        frappe.flags.mute_messages = True
        try:
            espresso.get_doc_or_none(EspressoTestNote, "NONEXISTENT-NOTE-ID")

            self.assertFalse(frappe.flags.mute_messages)
        finally:
            frappe.flags.mute_messages = False

    def test_get_list_of_docs_loads_each_document_separately(self) -> None:
        # Planned for 0.2.0: load the documents in batches.
        make_note()
        make_note()
        loads: list[Any] = []
        real_get_doc = documents.get_doc

        def counting_get_doc(*args: Any, **kwargs: Any) -> Any:
            loads.append(args)
            return real_get_doc(*args, **kwargs)

        with patch.object(documents, "get_doc", side_effect=counting_get_doc):
            results = espresso.get_list_of_docs(EspressoTestNote, limit_page_length=2)

        self.assertEqual(len(results), 2)
        self.assertEqual(len(loads), 2)
