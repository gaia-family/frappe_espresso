"""Tests for frappe_espresso.documents.

The `assertIsInstance(result, EspressoTestNote)` checks confirm that the runtime object matches
the type espresso declares. Espresso returns what `frappe.get_doc` returns and only casts it, so
the two can differ, for example under an `override_doctype_class` hook. The declared types
themselves are checked statically by mypy in `check_types.py`.
"""

from collections.abc import Callable
import re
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
from espresso_test_app.espresso_test_app.doctype.espresso_test_order_item.espresso_test_order_item import (
    EspressoTestOrderItem,
)
from espresso_test_app.espresso_test_app.doctype.espresso_test_settings.espresso_test_settings import (
    EspressoTestSettings,
)
from espresso_test_app.espresso_test_app.doctype.espresso_test_virtual_note.espresso_test_virtual_note import (
    EspressoTestVirtualNote,
)
import frappe_espresso as espresso
from frappe_espresso import documents


def make_note(title: str | None = None, status: str = "Open") -> EspressoTestNote:
    note = espresso.new_doc(EspressoTestNote)
    note.title = title or frappe.generate_hash(length=12)
    note.status = status
    note.insert()
    return note


def make_order(*items: str, customer: str = "Acme") -> EspressoTestOrder:
    order = espresso.new_doc(EspressoTestOrder)
    order.customer = customer
    for item in items:
        order.append("items", {"item": item, "qty": 1})
    order.insert()
    return order


def record_queries(load: Callable[[], Any]) -> list[str]:
    """Run `load` and return the SQL queries it sent to the database."""
    queries: list[str] = []
    real_sql = frappe.db.__class__.sql

    def recording_sql(db: Any, query: Any, *args: Any, **kwargs: Any) -> Any:
        queries.append(str(query))
        return real_sql(db, query, *args, **kwargs)

    with patch.object(frappe.db.__class__, "sql", recording_sql):
        load()
    return queries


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

    def test_get_doc_or_none_does_not_show_the_not_found_message(self) -> None:
        for name in ("NONEXISTENT-NOTE-ID", {"title": "NONEXISTENT-NOTE-TITLE"}):
            with self.subTest(name=name):
                frappe.local.message_log = []

                espresso.get_doc_or_none(EspressoTestNote, name)

                self.assertEqual(frappe.local.message_log, [])

    def test_get_doc_or_none_keeps_messages_logged_before_it(self) -> None:
        frappe.local.message_log = []
        frappe.msgprint("Logged before the load")

        espresso.get_doc_or_none(EspressoTestNote, "NONEXISTENT-NOTE-ID")

        self.assertEqual([m["message"] for m in frappe.local.message_log], ["Logged before the load"])

    def test_get_doc_or_none_leaves_the_callers_muting_unchanged(self) -> None:
        note = make_note()
        for name in (note.name, "NONEXISTENT-NOTE-ID"):
            for setting in (True, False):
                with self.subTest(name=name, setting=setting):
                    frappe.flags.mute_messages = setting
                    try:
                        espresso.get_doc_or_none(EspressoTestNote, name)

                        self.assertIs(frappe.flags.mute_messages, setting)
                    finally:
                        frappe.flags.mute_messages = False

    def test_get_list_of_docs_returns_full_documents(self) -> None:
        notes = [make_note(), make_note(status="Closed"), make_note()]

        results = espresso.get_list_of_docs(EspressoTestNote)

        for note in results:
            self.assertIsInstance(note, EspressoTestNote)
        loaded = {note.name: (note.title, note.status) for note in results}
        for note in notes:
            # Fields beyond `name` are loaded, which a plain frappe.get_list row would not have.
            self.assertEqual(loaded[note.name], (note.title, note.status))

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

    def test_options_that_change_the_rows_are_refused_before_the_query(self) -> None:
        options: dict[str, Any] = {"fields": ["title"], "as_list": True, "pluck": "title", "run": False}
        helpers: list[Callable[..., Any]] = [espresso.get_list_of_docs, espresso.get_single_doc]
        for option, value in options.items():
            for helper in helpers:
                with (
                    self.subTest(option=option, helper=helper.__name__),
                    patch("frappe.get_list") as get_list,
                ):
                    with self.assertRaisesRegex(TypeError, option):
                        helper(EspressoTestNote, **{option: value})
                    get_list.assert_not_called()

    def test_options_after_filters_are_keyword_only(self) -> None:
        with self.assertRaises(TypeError):
            espresso.get_list_of_docs(EspressoTestNote, {}, ["name"])  # type: ignore[call-arg, arg-type]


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

    def test_get_cached_doc_returns_the_cached_copy(self) -> None:
        note = make_note("Before")
        espresso.get_cached_doc(EspressoTestNote, note.name)
        # A raw update bypasses the document cache, so only an uncached load sees it.
        frappe.db.sql("update `tabEspresso Test Note` set title = 'After' where name = %s", note.name)

        self.assertEqual(espresso.get_cached_doc(EspressoTestNote, note.name).title, "Before")
        self.assertEqual(espresso.get_doc(EspressoTestNote, note.name).title, "After")

    def test_get_last_doc_returns_most_recent_match(self) -> None:
        title = frappe.generate_hash(length=12)
        make_note(title)
        newest = make_note(title)

        result = espresso.get_last_doc(EspressoTestNote, filters={"title": title})

        self.assertEqual(result.name, newest.name)

    def test_get_last_doc_uses_order_by(self) -> None:
        title = frappe.generate_hash(length=12)
        oldest = make_note(title)
        make_note(title)

        result = espresso.get_last_doc(EspressoTestNote, filters={"title": title}, order_by="creation asc")

        self.assertEqual(result.name, oldest.name)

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

    def test_single_document_helpers_skip_permissions_by_default(self) -> None:
        # As frappe.get_doc, frappe.get_cached_doc and frappe.get_last_doc do.
        note = make_note()
        frappe.set_user("Guest")
        try:
            self.assertEqual(espresso.get_doc(EspressoTestNote, note.name).name, note.name)
            self.assertEqual(espresso.get_cached_doc(EspressoTestNote, note.name).name, note.name)
            result = espresso.get_doc_or_none(EspressoTestNote, note.name)
            assert result is not None
            self.assertEqual(result.name, note.name)
            self.assertEqual(espresso.get_last_doc(EspressoTestNote, {"name": note.name}).name, note.name)
        finally:
            frappe.set_user("Administrator")

    def test_list_helpers_check_permissions_by_default(self) -> None:
        # They list through frappe.get_list, which applies the user's permissions.
        note = make_note()
        frappe.set_user("Guest")
        try:
            with self.assertRaises(frappe.PermissionError):
                espresso.get_list_of_docs(EspressoTestNote, filters={"name": note.name})
            with self.assertRaises(frappe.PermissionError):
                espresso.get_single_doc(EspressoTestNote, filters={"name": note.name})
            self.assertEqual(
                [
                    doc.name
                    for doc in espresso.get_list_of_docs(
                        EspressoTestNote, filters={"name": note.name}, ignore_permissions=True
                    )
                ],
                [note.name],
            )
            single = espresso.get_single_doc(
                EspressoTestNote, filters={"name": note.name}, ignore_permissions=True
            )
            assert single is not None
            self.assertEqual(single.name, note.name)
        finally:
            frappe.set_user("Administrator")

    def test_get_cached_doc_checks_permission_on_a_cache_hit(self) -> None:
        note = make_note("Before")
        espresso.get_cached_doc(EspressoTestNote, note.name)
        # A raw update bypasses the document cache, so "Before" below shows the cached copy was used.
        frappe.db.sql("update `tabEspresso Test Note` set title = 'After' where name = %s", note.name)
        frappe.set_user("Guest")
        try:
            self.assertEqual(espresso.get_cached_doc(EspressoTestNote, note.name).title, "Before")
            with self.assertRaises(frappe.PermissionError):
                espresso.get_cached_doc(EspressoTestNote, note.name, ignore_permissions=False)
        finally:
            frappe.set_user("Administrator")

    def test_get_doc_or_none_raises_a_permission_error(self) -> None:
        # Only a missing document becomes None; a document the user may not read still raises.
        # Its message reaches the user, as with get_doc.
        note = make_note()
        frappe.local.message_log = []
        frappe.set_user("Guest")
        try:
            with self.assertRaises(frappe.PermissionError):
                espresso.get_doc_or_none(EspressoTestNote, note.name, ignore_permissions=False)
        finally:
            frappe.set_user("Administrator")
        self.assertNotEqual(frappe.local.message_log, [])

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

    def test_ignore_permissions_false_checks_permission_when_loading_by_filters(self) -> None:
        title = frappe.generate_hash(length=12)
        note = make_note(title)

        self.assertEqual(
            espresso.get_doc(EspressoTestNote, {"title": title}, ignore_permissions=False).name, note.name
        )
        frappe.set_user("Guest")
        try:
            with self.assertRaises(frappe.PermissionError):
                espresso.get_doc(EspressoTestNote, {"title": title}, ignore_permissions=False)
        finally:
            frappe.set_user("Administrator")

    def test_ignore_permissions_false_reports_a_missing_document_as_missing(self) -> None:
        # As in Frappe's own APIs, the document is loaded before the permission check, so a
        # missing one is reported as missing even to a user who may not read it.
        frappe.set_user("Guest")
        try:
            for name in ("NONEXISTENT-NOTE-ID", {"title": "NONEXISTENT-NOTE-TITLE"}):
                with self.subTest(name=name), self.assertRaises(frappe.DoesNotExistError):
                    espresso.get_doc(EspressoTestNote, name, ignore_permissions=False)
            with self.assertRaises(frappe.DoesNotExistError):
                espresso.get_cached_doc(EspressoTestNote, "NONEXISTENT-NOTE-ID", ignore_permissions=False)
        finally:
            frappe.set_user("Administrator")

    def test_ignore_permissions_false_checks_read_permission(self) -> None:
        # Espresso Test Note gives Website Manager read access only, so this user can read
        # notes but not write them.
        reader = "espresso-reader@example.com"
        if not frappe.db.exists("User", reader):
            user = frappe.new_doc("User")
            user.email = reader
            user.first_name = "Reader"
            user.send_welcome_email = 0
            user.append("roles", {"role": "Website Manager"})
            user.insert(ignore_permissions=True)
        note = make_note()
        frappe.set_user(reader)
        try:
            self.assertFalse(frappe.has_permission("Espresso Test Note", "write"))
            self.assertEqual(
                espresso.get_doc(EspressoTestNote, note.name, ignore_permissions=False).name, note.name
            )
            self.assertEqual(
                espresso.get_cached_doc(EspressoTestNote, note.name, ignore_permissions=False).name, note.name
            )
        finally:
            frappe.set_user("Administrator")

    def test_ignore_permissions_false_allows_a_user_with_permission(self) -> None:
        note = make_note()

        self.assertEqual(
            espresso.get_doc(EspressoTestNote, note.name, ignore_permissions=False).name, note.name
        )
        self.assertEqual(
            espresso.get_cached_doc(EspressoTestNote, note.name, ignore_permissions=False).name, note.name
        )


class TestSingles(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    def setUp(self) -> None:
        # Values written only with set_single_value, so tabSingles has no "name" row.
        frappe.db.delete("Singles", {"doctype": EspressoTestSettings._doctype})
        frappe.db.set_single_value(EspressoTestSettings._doctype, "greeting", "Hello")
        frappe.clear_document_cache(EspressoTestSettings._doctype, EspressoTestSettings._doctype)
        self.addCleanup(
            frappe.clear_document_cache, EspressoTestSettings._doctype, EspressoTestSettings._doctype
        )

    def test_single_is_loaded_with_its_name(self) -> None:
        for load in (espresso.get_doc, espresso.get_doc_or_none, espresso.get_cached_doc):
            with self.subTest(load=load.__name__):
                settings = load(EspressoTestSettings)

                self.assertIsInstance(settings, EspressoTestSettings)
                assert settings is not None
                self.assertEqual(settings.name, EspressoTestSettings._doctype)
                self.assertEqual(settings.greeting, "Hello")

    def test_db_set_on_a_loaded_single_writes_to_the_database(self) -> None:
        espresso.get_doc(EspressoTestSettings).db_set("greeting", "Changed")

        self.assertEqual(frappe.db.get_single_value(EspressoTestSettings._doctype, "greeting"), "Changed")

    def test_ignore_permissions_false_checks_a_single(self) -> None:
        self.assertEqual(espresso.get_doc(EspressoTestSettings, ignore_permissions=False).greeting, "Hello")
        frappe.set_user("Guest")
        try:
            for load in (espresso.get_doc, espresso.get_doc_or_none, espresso.get_cached_doc):
                with self.subTest(load=load.__name__), self.assertRaises(frappe.PermissionError):
                    load(EspressoTestSettings, ignore_permissions=False)
        finally:
            frappe.set_user("Administrator")

    def test_other_doctypes_still_need_a_name(self) -> None:
        with self.assertRaises(frappe.DoesNotExistError):
            espresso.get_doc(EspressoTestNote)


class TestGetListOfDocsLoading(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    """get_list_of_docs loads documents in batches, and must build each one as frappe.get_doc does."""

    def test_documents_match_frappe_get_doc(self) -> None:
        # Asked for by customer, but created in the opposite order, and each order's items are named
        # opposite to their positions. Rows that came back in database order would be in the wrong order.
        prefix = frappe.generate_hash(length=8)
        orders = []
        for customer, items in (("C", ["Mug"]), ("B", ["Beans", "Filters", "Mugs"]), ("A", [])):
            order = espresso.new_doc(EspressoTestOrder)
            order.customer = customer
            for position, item in enumerate(items):
                order.append("items", {"name": f"{prefix}-{customer}-{9 - position}", "item": item, "qty": 1})
            order.insert(set_child_names=False)
            orders.append(order)

        results = espresso.get_list_of_docs(
            EspressoTestOrder, filters={"name": ["in", [o.name for o in orders]]}, order_by="customer asc"
        )

        self.assertEqual([row.item for row in results[1].items], ["Beans", "Filters", "Mugs"])
        self.assertEqual([doc.customer for doc in results], ["A", "B", "C"])
        for doc in results:
            self.assertIsInstance(doc, EspressoTestOrder)
            self.assertFalse(doc.is_new())
            for row in doc.items:
                self.assertIsInstance(row, EspressoTestOrderItem)
            self.assertEqual(doc.as_dict(), frappe.get_doc(EspressoTestOrder._doctype, doc.name).as_dict())

    def test_query_count_does_not_grow_with_the_number_of_documents(self) -> None:
        for _ in range(5):
            make_order("Beans")

        def load(count: int) -> Callable[[], Any]:
            return lambda: espresso.get_list_of_docs(EspressoTestOrder, limit_page_length=count)

        load(5)()  # Fill Frappe's caches, so neither count below includes their queries.
        self.assertEqual(len(record_queries(load(2))), len(record_queries(load(5))))

    def test_loads_batch_size_documents_per_query(self) -> None:
        orders = [make_order(f"Item {i}", customer=f"Customer {i}") for i in range(5)]
        results: list[EspressoTestOrder] = []

        with patch.object(documents, "BATCH_SIZE", 2):
            queries = record_queries(
                lambda: results.extend(
                    espresso.get_list_of_docs(
                        EspressoTestOrder,
                        filters={"name": ["in", [o.name for o in orders]]},
                        order_by="customer asc",
                    )
                )
            )

        # MariaDB quotes names with backticks, Postgres with double quotes.
        parent_queries = [
            q for q in queries if re.match(r'SELECT \* FROM [`"]tabEspresso Test Order[`"] WHERE', q)
        ]
        self.assertEqual([q.count("%(param") for q in parent_queries], [2, 2, 1])
        self.assertEqual(
            [(doc.name, [row.item for row in doc.items]) for doc in results],
            [(o.name, [f"Item {i}"]) for i, o in enumerate(orders)],
        )

    def test_autoincrement_names_get_their_child_rows(self) -> None:
        order = make_order("Beans")

        results = espresso.get_list_of_docs(EspressoTestOrder, filters={"name": order.name})

        self.assertIsInstance(results[0].name, int)
        self.assertEqual([row.item for row in results[0].items], ["Beans"])
        self.assertEqual(
            results[0].as_dict(), frappe.get_doc(EspressoTestOrder._doctype, order.name).as_dict()
        )

    def test_virtual_child_tables_are_left_empty_and_not_queried(self) -> None:
        order = make_order()
        results: list[EspressoTestOrder] = []

        queries = record_queries(
            lambda: results.extend(espresso.get_list_of_docs(EspressoTestOrder, filters={"name": order.name}))
        )

        self.assertEqual(results[0].virtual_items, [])
        self.assertEqual([q for q in queries if "tabEspresso Test Virtual Item" in q], [])

    def test_child_rows_go_to_their_own_parent_doctype_and_table_field(self) -> None:
        order = espresso.new_doc(EspressoTestOrder)
        order.customer = "Acme"
        order.append("items", {"item": "Beans", "qty": 1})
        order.append("extra_items", {"item": "Mug", "qty": 1})
        order.insert()
        # A row of the same child table for a parent of another DocType with the same name.
        stray = frappe.get_doc(
            {
                "doctype": "Espresso Test Order Item",
                "name": frappe.generate_hash(length=10),
                "parent": str(order.name),
                "parenttype": "Espresso Test Note",
                "parentfield": "items",
                "idx": 2,
                "item": "Stray",
                "qty": 1,
            }
        )
        stray.db_insert()

        results = espresso.get_list_of_docs(EspressoTestOrder, filters={"name": order.name})

        self.assertEqual([row.item for row in results[0].items], ["Beans"])
        self.assertEqual([row.item for row in results[0].extra_items], ["Mug"])

    def test_a_name_listed_twice_gives_two_documents(self) -> None:
        # Listing a child table column gives one row per child row, so the name repeats. The
        # listing is simulated: on Postgres, Frappe 16's own get_list can't join a child table to
        # an autoincrement parent, whose name is an integer while the child's `parent` is text.
        order = make_order("Beans", "Filters")
        listed = [frappe._dict(name=order.name, item="Beans"), frappe._dict(name=order.name, item="Filters")]

        with patch.object(frappe, "get_list", return_value=listed):
            results = espresso.get_list_of_docs(EspressoTestOrder)

        self.assertEqual([doc.name for doc in results], [order.name, order.name])
        self.assertIsNot(results[0], results[1])

    def test_a_listed_document_that_no_longer_exists_raises_does_not_exist(self) -> None:
        # A document deleted between listing the names and loading the rows. Its name is a real
        # autoincrement name, an integer: Postgres refuses to compare that column with text.
        order = make_order()
        frappe.delete_doc(EspressoTestOrder._doctype, order.name)
        with self.assertRaises(frappe.DoesNotExistError) as expected:
            frappe.get_doc(EspressoTestOrder._doctype, order.name)

        with patch.object(frappe, "get_list", return_value=[frappe._dict(name=order.name)]):
            with self.assertRaises(frappe.DoesNotExistError) as raised:
                espresso.get_list_of_docs(EspressoTestOrder)

        # The same error frappe.get_doc raises, as the installed Frappe release builds it.
        self.assertEqual(str(raised.exception), str(expected.exception))
        self.assertEqual(
            getattr(raised.exception, "doctype", None), getattr(expected.exception, "doctype", None)
        )

    def test_virtual_doctype_documents_are_loaded_by_their_controller(self) -> None:
        results = espresso.get_list_of_docs(EspressoTestVirtualNote)

        for doc in results:
            self.assertIsInstance(doc, EspressoTestVirtualNote)
        self.assertEqual(
            [(doc.name, doc.title) for doc in results],
            [("virtual-1", "Title of virtual-1"), ("virtual-2", "Title of virtual-2")],
        )
