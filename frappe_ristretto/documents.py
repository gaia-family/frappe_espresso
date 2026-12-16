"""Typed helpers that load, create and query Frappe documents by controller class."""

from collections.abc import Mapping, Sequence
from typing import Any, Final, TypeVar, cast, overload

import frappe
from frappe.model.document import Document

T = TypeVar("T", bound=Document)

# The most documents get_list_of_docs loads in one query.
BATCH_SIZE: Final = 1000
# frappe.get_list options that change what each row holds.
ROW_SHAPE_OPTIONS: Final = frozenset({"fields", "as_list", "pluck", "run"})


class MultipleMatchingRecords(Exception):
    """Raised when multiple records are found when only one was expected."""

    pass


@overload
def get_doc(doctype_class: type[T], name: str, *args: Any, **kwargs: Any) -> T: ...


@overload
def get_doc(doctype_class: type[T], name: Mapping[str, Any], *args: Any, **kwargs: Any) -> T: ...


@overload
def get_doc(doctype_class: type[T], name: None = None, *args: Any, **kwargs: Any) -> T: ...


def get_doc(
    doctype_class: type[T],
    name: str | Mapping[str, Any] | None = None,
    *args: Any,
    **kwargs: Any,
) -> T:
    if not hasattr(doctype_class, "_doctype"):
        raise AttributeError(f"Class {doctype_class.__name__} must have a _doctype attribute")

    ignore_permissions = kwargs.pop("ignore_permissions", True)

    if not isinstance(ignore_permissions, bool):
        raise TypeError("ignore_permissions must be a boolean")

    if name is None:
        # A Single, loaded by name as frappe.get_single does. With None, its name can stay unset.
        name = doctype_class._doctype
    # Load first, then check, as Frappe's own APIs do: a missing document raises
    # DoesNotExistError whether or not the user may read it.
    doc = frappe.get_doc(doctype_class._doctype, name, *args, **kwargs)
    if not ignore_permissions:
        doc.check_permission("read")

    return cast(T, doc)


def get_doc_or_none(
    doctype_class: type[T],
    name: str | Mapping[str, Any] | None = None,
    *args: Any,
    **kwargs: Any,
) -> T | None:
    """Get a document from the database, returning None if it doesn't exist.

    Args:
        doctype_class: The doctype class of the document
        name: The name of the document or frappe compatible filters eg. {"email": "a@b.c"}

    Returns:
        The document if found, None otherwise

    A missing document isn't an error here, so Frappe's "not found" message is removed and
    doesn't reach the user. Any other message, such as a permission error's, is left as it is.
    """
    messages_before = len(frappe.local.message_log)
    try:
        return get_doc(doctype_class, name, *args, **kwargs)
    except frappe.DoesNotExistError:
        # Remove the messages the failed load added, which include "not found".
        del frappe.local.message_log[messages_before:]
        return None


def new_doc(doctype_class: type[T], *args: Any, **kwargs: Any) -> T:
    """Get a document from the database.

    Args:
        doctype_class: The doctype class of the document
    """

    if not hasattr(doctype_class, "_doctype"):
        raise AttributeError(f"Class {doctype_class.__name__} must have a _doctype attribute")

    return cast(T, frappe.new_doc(doctype_class._doctype, *args, **kwargs))


def get_cached_doc(doctype_class: type[T], name: str | None = None, *args: Any, **kwargs: Any) -> T:
    """Get a cached document from the database.

    Args:
        doctype_class: The doctype class of the document
        name: The name of the document
    """

    if not hasattr(doctype_class, "_doctype"):
        raise AttributeError(f"Class {doctype_class.__name__} must have a _doctype attribute")

    ignore_permissions = kwargs.pop("ignore_permissions", True)

    if not isinstance(ignore_permissions, bool):
        raise TypeError("ignore_permissions must be a boolean")

    if name is None:
        name = doctype_class._doctype
    doc = frappe.get_cached_doc(doctype_class._doctype, name, *args, **kwargs)
    if not ignore_permissions:
        doc.check_permission("read")

    return cast(T, doc)


def get_last_doc(
    doctype_class: type[T],
    filters: dict[str, Any] | list[Sequence[Any]] | None = None,
    order_by: str = "creation desc",
    *,
    for_update: bool = False,
) -> T:
    """Get last created document of this type.

    Args:
        doctype_class: The doctype class of the document
        filters: Filters to apply when searching for documents
        order_by: Order by clause (default: "creation desc")
        for_update: Select for update (pessimistic locking)

    Returns:
        The last document matching the filters

    Raises:
        frappe.DoesNotExistError: If no document matching the filters is found
    """

    if not hasattr(doctype_class, "_doctype"):
        raise AttributeError(f"Class {doctype_class.__name__} must have a _doctype attribute")

    return cast(
        T,
        frappe.get_last_doc(
            doctype_class._doctype, filters=filters, order_by=order_by, for_update=for_update
        ),
    )


def get_list_of_docs(
    doctype_class: type[T],
    filters: dict[str, Any] | list[Sequence[Any]] | None = None,
    *,
    order_by: str | None = None,
    limit_page_length: int | None = None,
    limit_start: int | None = None,
    **kwargs: Any,
) -> list[T]:
    """Get a list of documents from the database.

    This fetches full document objects, not just name dicts like frappe.get_list. The names
    come from frappe.get_list, with its filters and permission checks. The documents are then
    loaded together: one query for every `BATCH_SIZE` documents, plus one per child table.

    To read page by page with `limit_start`, sort on something unique, such as
    `order_by="creation asc, name asc"`. Pages are separate frappe.get_list queries, so a sort
    with ties, or documents saved, added or deleted between pages, can repeat or skip
    documents. The default sort, usually `modified desc`, moves a document whenever it's saved.

    Args:
        doctype_class: The doctype class of the document
        filters: Filters to apply when searching for documents
        order_by: Order by clause
        limit_page_length: Number of records to fetch
        limit_start: Starting index
        **kwargs: Additional arguments passed to frappe.get_list, except `fields`, `as_list`,
            `pluck` and `run`, which raise TypeError.

    Returns:
        List of document objects

    Example:
        # Instead of:
        for row in frappe.get_list("Note"):
            note = frappe.get_doc("Note", row.name)

        # Do:
        for note in ristretto.get_list_of_docs(Note):
            ...
    """

    if not hasattr(doctype_class, "_doctype"):
        raise AttributeError(f"Class {doctype_class.__name__} must have a _doctype attribute")

    if refused := sorted(ROW_SHAPE_OPTIONS & kwargs.keys()):
        raise TypeError(
            f"get_list_of_docs doesn't take {', '.join(refused)}: it loads documents by each row's name."
        )

    rows = frappe.get_list(
        doctype_class._doctype,
        filters=filters,
        order_by=order_by,
        limit_page_length=limit_page_length,
        limit_start=limit_start,
        **kwargs,
    )
    return cast(list[T], _load_docs(doctype_class._doctype, [row.name for row in rows]))


def _load_docs(doctype: str, names: list[Any]) -> list[Document]:
    """Load the named documents with their child tables, `BATCH_SIZE` documents per query.

    Each document is built from all its columns and its child rows in `idx` order, as
    `frappe.get_doc` builds it. The result has one document per name, in the order given.
    """
    meta = frappe.get_meta(doctype)
    if meta.is_virtual:
        # A virtual DocType has no table to query, so its controller loads each document.
        return [frappe.get_doc(doctype, name) for name in names]

    # A virtual child table has no rows to load. Building the document leaves it empty, as
    # frappe.get_doc does.
    table_fields = [df for df in meta.get_table_fields() if not frappe.get_meta(df.options).is_virtual]
    # Autoincrement names are integers, but a child row's `parent` column is text, so the names
    # are compared and matched as text. Each name is loaded once, however often it's listed.
    names_as_text = list(dict.fromkeys(str(name) for name in names))
    rows: dict[str, dict[str, Any]] = {}
    for start in range(0, len(names_as_text), BATCH_SIZE):
        batch = names_as_text[start : start + BATCH_SIZE]
        for row in frappe.db.get_values(doctype, {"name": ("in", batch)}, "*", as_dict=True, order_by=None):
            row["doctype"] = doctype
            rows[str(row["name"])] = row
        for df in table_fields:
            children = frappe.db.get_values(
                df.options,
                {"parent": ("in", batch), "parenttype": doctype, "parentfield": df.fieldname},
                "*",
                as_dict=True,
                order_by="idx asc",
            )
            for child in children:
                if parent := rows.get(child["parent"]):
                    parent.setdefault(df.fieldname, []).append(child)

    docs = []
    for name in names:
        row = rows.get(str(name))
        # A listed document with no row was deleted after listing. Loading it on its own
        # raises Frappe's own "not found" error, which differs between Frappe releases.
        docs.append(frappe.get_doc(row) if row is not None else frappe.get_doc(doctype, name))
    return docs


def get_single_doc(
    doctype_class: type[T],
    filters: dict[str, Any] | list[Sequence[Any]] | None = None,
    *,
    order_by: str | None = None,
    **kwargs: Any,
) -> T | None:
    """Get a single document, asserting there is at most one match.

    Args:
        doctype_class: The doctype class of the document
        filters: Filters to apply when searching for documents
        order_by: Order by clause
        **kwargs: Additional arguments passed to frappe.get_list, as for `get_list_of_docs`

    Returns:
        The single document if exactly one match, None if no matches

    Raises:
        MultipleMatchingRecords: If more than one document matches the filters

    Example:
        note = ristretto.get_single_doc(Note, filters={"title": "Hello"})
        if note:
            note.db_set("status", "Closed")
    """
    documents = get_list_of_docs(
        doctype_class,
        filters=filters,
        order_by=order_by,
        limit_page_length=2,  # Only fetch 2 to check if there are multiple
        **kwargs,
    )

    if len(documents) > 1:
        raise MultipleMatchingRecords(
            frappe._("Expected at most one {0} matching filters, but found multiple").format(
                doctype_class._doctype
            )
        )

    return documents[0] if documents else None
