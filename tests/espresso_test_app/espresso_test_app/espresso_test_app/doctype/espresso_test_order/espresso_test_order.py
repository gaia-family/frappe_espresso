from typing import TYPE_CHECKING

from frappe.model.document import Document


class EspressoTestOrder(Document):  # type: ignore[misc] # Class cannot subclass "Document" (has type "Any")
    _doctype: str = "Espresso Test Order"

    if TYPE_CHECKING:
        from frappe.types import DF

        from espresso_test_app.espresso_test_app.doctype.espresso_test_order_item.espresso_test_order_item import (
            EspressoTestOrderItem,
        )
        from espresso_test_app.espresso_test_app.doctype.espresso_test_virtual_item.espresso_test_virtual_item import (
            EspressoTestVirtualItem,
        )

        customer: DF.Data
        extra_items: DF.Table[EspressoTestOrderItem]
        items: DF.Table[EspressoTestOrderItem]
        name: DF.Int | None
        virtual_items: DF.Table[EspressoTestVirtualItem]
