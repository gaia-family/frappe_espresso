from typing import TYPE_CHECKING

from frappe.model.document import Document


class EspressoTestOrder(Document):  # type: ignore[misc] # Class cannot subclass "Document" (has type "Any")
    _doctype: str = "Espresso Test Order"

    if TYPE_CHECKING:
        from frappe.types import DF

        from espresso_test_app.espresso_test_app.doctype.espresso_test_order_item.espresso_test_order_item import (
            EspressoTestOrderItem,
        )

        customer: DF.Data
        items: DF.Table[EspressoTestOrderItem]
