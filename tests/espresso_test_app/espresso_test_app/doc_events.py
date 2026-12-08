"""DocType event handlers, registered in hooks.py the way the README tells apps to."""

from typing import Any

from frappe_espresso.types_exporter import doctype_on_update as export_doctype_types


def doctype_on_update(doc: Any, method: str | None = None) -> None:
    export_doctype_types(doc, method)
