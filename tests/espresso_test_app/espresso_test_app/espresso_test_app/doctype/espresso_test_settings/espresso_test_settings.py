from typing import TYPE_CHECKING

from frappe.model.document import Document


class EspressoTestSettings(Document):  # type: ignore[misc] # Class cannot subclass "Document" (has type "Any")
    _doctype: str = "Espresso Test Settings"

    if TYPE_CHECKING:
        from frappe.types import DF

        greeting: DF.Data
