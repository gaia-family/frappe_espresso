"""Typed helpers for Frappe documents and email."""

from frappe_ristretto.documents import (
    MultipleMatchingRecords,
    get_cached_doc,
    get_doc,
    get_doc_or_none,
    get_last_doc,
    get_list_of_docs,
    get_single_doc,
    new_doc,
)
from frappe_ristretto.mail import SendmailOptions, sendmail

__version__ = "0.2.0"

__all__ = [
    "MultipleMatchingRecords",
    "SendmailOptions",
    "get_cached_doc",
    "get_doc",
    "get_doc_or_none",
    "get_last_doc",
    "get_list_of_docs",
    "get_single_doc",
    "new_doc",
    "sendmail",
]
