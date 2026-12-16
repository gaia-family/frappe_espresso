"""Static type checks for frappe_ristretto's document helpers and sendmail.

Ristretto's main job is the static return type: `ristretto.get_doc(RistrettoTestOrder, name)` is
typed as `RistrettoTestOrder`, where `frappe.get_doc(...)` is `Any`. A runtime test cannot see
that, so these checks are run by mypy, not by the test runner. CI's lint job type-checks the
test app, and any `assert_type` that no longer holds fails it. The functions are never called.

The file name doesn't start with `test_`, so Frappe's test runner does not collect it.
"""

from typing import Any, assert_type

import frappe_ristretto as ristretto
from ristretto_test_app.ristretto_test_app.doctype.ristretto_test_order.ristretto_test_order import (
    RistrettoTestOrder,
)


def check_single_document_helpers(name: str) -> None:
    assert_type(ristretto.get_doc(RistrettoTestOrder, name), RistrettoTestOrder)
    assert_type(ristretto.get_doc(RistrettoTestOrder, {"customer": "Acme"}), RistrettoTestOrder)
    assert_type(ristretto.get_doc_or_none(RistrettoTestOrder, name), RistrettoTestOrder | None)
    assert_type(ristretto.new_doc(RistrettoTestOrder), RistrettoTestOrder)
    assert_type(ristretto.get_cached_doc(RistrettoTestOrder, name), RistrettoTestOrder)
    assert_type(ristretto.get_last_doc(RistrettoTestOrder), RistrettoTestOrder)
    assert_type(ristretto.get_single_doc(RistrettoTestOrder, {"customer": "Acme"}), RistrettoTestOrder | None)


def check_list_helper() -> None:
    assert_type(ristretto.get_list_of_docs(RistrettoTestOrder), list[RistrettoTestOrder])


def check_result_is_not_any(name: str) -> None:
    # This assert_type is meant to fail, and the ignore silences it. If get_doc ever returned
    # Any again (what plain frappe.get_doc gives), the assertion would pass, the ignore would
    # be unused, and mypy's warn_unused_ignores would fail CI.
    assert_type(ristretto.get_doc(RistrettoTestOrder, name), Any)  # type: ignore[assert-type]


SENDER = "Example <noreply@example.com>"


def check_sendmail_options() -> None:
    # Accepted: frappe.sendmail parameters that sendmail passes through, with their types.
    ristretto.sendmail(
        recipients="user@example.com",
        sender=SENDER,
        reply_to="reply@example.com",
        send_after=3,
        header=["Welcome", "green"],
        expose_recipients="footer",
        x_priority=5,
        auto_submitted="auto-replied",
        raw_html=True,
        add_css=False,
        wrapper="templates/emails/standard.html",
    )

    # Rejected. Each ignore must be needed: if mypy ever accepted one of these calls, the
    # ignore would go unused and warn_unused_ignores would fail CI.
    ristretto.sendmail(recipients="user@example.com", sender=SENDER, reply_too="x@example.com")  # type: ignore[call-arg]
    ristretto.sendmail(recipients="user@example.com", sender=SENDER, x_priority=2)  # type: ignore[arg-type]
    ristretto.sendmail(recipients="user@example.com", sender=SENDER, raw_html="yes")  # type: ignore[arg-type]
    # Set by sendmail itself; passing it too would fail in frappe.sendmail at runtime.
    ristretto.sendmail(recipients="user@example.com", sender=SENDER, reference_doctype="Note")  # type: ignore[call-arg]
    # An older name for reference_doctype, which sendmail sets.
    ristretto.sendmail(recipients="user@example.com", sender=SENDER, doctype="Note")  # type: ignore[call-arg]
