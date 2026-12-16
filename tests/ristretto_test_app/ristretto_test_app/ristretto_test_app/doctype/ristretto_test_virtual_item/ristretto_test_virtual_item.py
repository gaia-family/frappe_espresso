from typing import TYPE_CHECKING, Any

from frappe.model.document import Document


class RistrettoTestVirtualItem(Document):  # type: ignore[misc] # Class cannot subclass "Document" (has type "Any")
    """A virtual child table: its rows have no table, so a parent document loads none."""

    _doctype: str = "Ristretto Test Virtual Item"

    if TYPE_CHECKING:
        from frappe.types import DF

        item: DF.Data | None
        parent: DF.Data
        parentfield: DF.Data
        parenttype: DF.Data

    def db_insert(self, *args: Any, **kwargs: Any) -> None:
        pass

    def db_update(self, *args: Any, **kwargs: Any) -> None:
        pass
