from typing import TYPE_CHECKING

from frappe.model.document import Document


class RistrettoTestSettings(Document):  # type: ignore[misc] # Class cannot subclass "Document" (has type "Any")
    _doctype: str = "Ristretto Test Settings"

    if TYPE_CHECKING:
        from frappe.types import DF

        greeting: DF.Data
