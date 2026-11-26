"""Typed helpers that load, create and query Frappe documents by controller class."""

from collections.abc import Mapping, Sequence
from typing import Any, TypeVar, cast, overload

import frappe
from frappe.model.document import Document

T = TypeVar("T", bound=Document)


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
    """
    previous_mute_messages = frappe.flags.mute_messages
    try:
        # Mute messages to prevent "X not found" from reaching frontend
        frappe.flags.mute_messages = True
        return get_doc(doctype_class, name, *args, **kwargs)
    except frappe.DoesNotExistError:
        return None
    finally:
        frappe.flags.mute_messages = previous_mute_messages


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
    fields: list[str] | str | None = None,
    order_by: str | None = None,
    limit_page_length: int | None = None,
    limit_start: int | None = None,
    **kwargs: Any,
) -> list[T]:
    """Get a list of documents from the database.

    This fetches full document objects, not just name dicts like frappe.get_list.

    Args:
        doctype_class: The doctype class of the document
        filters: Filters to apply when searching for documents
        fields: Fields to fetch (note: full documents are still loaded)
        order_by: Order by clause
        limit_page_length: Number of records to fetch
        limit_start: Starting index
        **kwargs: Additional arguments passed to frappe.get_list

    Returns:
        List of document objects

    Example:
        # Instead of:
        for row in frappe.get_list("Note"):
            note = frappe.get_doc("Note", row.name)

        # Do:
        for note in espresso.get_list_of_docs(Note):
            ...
    """

    if not hasattr(doctype_class, "_doctype"):
        raise AttributeError(f"Class {doctype_class.__name__} must have a _doctype attribute")

    # Get list of names from frappe.get_list
    names = frappe.get_list(
        doctype_class._doctype,
        filters=filters,
        fields=fields,
        order_by=order_by,
        limit_page_length=limit_page_length,
        limit_start=limit_start,
        **kwargs,
    )

    # Fetch full documents
    return [get_doc(doctype_class, name_dict.name) for name_dict in names]


def get_single_doc(
    doctype_class: type[T],
    filters: dict[str, Any] | list[Sequence[Any]] | None = None,
    fields: list[str] | str | None = None,
    order_by: str | None = None,
    **kwargs: Any,
) -> T | None:
    """Get a single document, asserting there is at most one match.

    Args:
        doctype_class: The doctype class of the document
        filters: Filters to apply when searching for documents
        fields: Fields to fetch (note: full documents are still loaded)
        order_by: Order by clause
        **kwargs: Additional arguments passed to frappe.get_list

    Returns:
        The single document if exactly one match, None if no matches

    Raises:
        MultipleMatchingRecords: If more than one document matches the filters

    Example:
        note = espresso.get_single_doc(Note, filters={"title": "Hello"})
        if note:
            note.db_set("status", "Closed")
    """
    documents = get_list_of_docs(
        doctype_class,
        filters=filters,
        fields=fields,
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
