"""A virtual DocType: its documents have no table and are built here, in the controller."""

from typing import TYPE_CHECKING, Any

import frappe
from frappe.model.document import Document

NAMES = ("virtual-1", "virtual-2")


class RistrettoTestVirtualNote(Document):  # type: ignore[misc] # Class cannot subclass "Document" (has type "Any")
    _doctype: str = "Ristretto Test Virtual Note"

    if TYPE_CHECKING:
        from frappe.types import DF

        title: DF.Data | None

    def load_from_db(self) -> None:
        if self.name not in NAMES:
            raise frappe.DoesNotExistError
        super(Document, self).__init__(
            {"doctype": self._doctype, "name": self.name, "title": f"Title of {self.name}"}
        )

    @staticmethod
    def get_list(args: dict[str, Any]) -> list[frappe._dict]:
        return [frappe._dict(name=name) for name in NAMES]

    @staticmethod
    def get_count(args: dict[str, Any]) -> int:
        return len(NAMES)

    @staticmethod
    def get_stats(args: dict[str, Any]) -> dict[str, Any]:
        return {}

    def db_insert(self, *args: Any, **kwargs: Any) -> None:
        raise NotImplementedError

    def db_update(self, *args: Any, **kwargs: Any) -> None:
        raise NotImplementedError

    def delete(self, *args: Any, **kwargs: Any) -> None:
        raise NotImplementedError
