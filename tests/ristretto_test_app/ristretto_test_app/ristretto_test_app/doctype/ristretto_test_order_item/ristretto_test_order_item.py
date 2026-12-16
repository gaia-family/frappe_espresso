from typing import TYPE_CHECKING

from frappe.model.document import Document


class RistrettoTestOrderItem(Document):  # type: ignore[misc] # Class cannot subclass "Document" (has type "Any")
    _doctype: str = "Ristretto Test Order Item"

    if TYPE_CHECKING:
        from frappe.types import DF

        item: DF.Data
        qty: DF.Int
