from typing import TYPE_CHECKING

from frappe.model.document import Document


class RistrettoTestOrder(Document):  # type: ignore[misc] # Class cannot subclass "Document" (has type "Any")
    _doctype: str = "Ristretto Test Order"

    if TYPE_CHECKING:
        from frappe.types import DF

        from ristretto_test_app.ristretto_test_app.doctype.ristretto_test_order_item.ristretto_test_order_item import (
            RistrettoTestOrderItem,
        )
        from ristretto_test_app.ristretto_test_app.doctype.ristretto_test_virtual_item.ristretto_test_virtual_item import (
            RistrettoTestVirtualItem,
        )

        customer: DF.Data
        extra_items: DF.Table[RistrettoTestOrderItem]
        items: DF.Table[RistrettoTestOrderItem]
        name: DF.Int | None
        virtual_items: DF.Table[RistrettoTestVirtualItem]
