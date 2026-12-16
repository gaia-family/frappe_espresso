from typing import TYPE_CHECKING

from frappe.model.document import Document


class RistrettoTestNote(Document):  # type: ignore[misc] # Class cannot subclass "Document" (has type "Any")
    _doctype: str = "Ristretto Test Note"

    if TYPE_CHECKING:
        from frappe.types import DF

        status: DF.Literal["Open", "Closed"]
        title: DF.Data
