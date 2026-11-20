from typing import TYPE_CHECKING

from frappe.model.document import Document


class EspressoTestNote(Document):  # type: ignore[misc] # Class cannot subclass "Document" (has type "Any")
    _doctype: str = "Espresso Test Note"

    if TYPE_CHECKING:
        from frappe.types import DF

        status: DF.Literal["Open", "Closed"]
        title: DF.Data
