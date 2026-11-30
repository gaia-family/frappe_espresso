"""Static type checks for frappe_espresso's document helpers and sendmail.

Espresso's main job is the static return type: `espresso.get_doc(EspressoTestOrder, name)` is
typed as `EspressoTestOrder`, where `frappe.get_doc(...)` is `Any`. A runtime test cannot see
that, so these checks are run by mypy, not by the test runner. CI's lint job type-checks the
test app, and any `assert_type` that no longer holds fails it. The functions are never called.

The file name doesn't start with `test_`, so Frappe's test runner does not collect it.
"""

from typing import Any, assert_type

from espresso_test_app.espresso_test_app.doctype.espresso_test_order.espresso_test_order import (
    EspressoTestOrder,
)
import frappe_espresso as espresso


def check_single_document_helpers(name: str) -> None:
    assert_type(espresso.get_doc(EspressoTestOrder, name), EspressoTestOrder)
    assert_type(espresso.get_doc(EspressoTestOrder, {"customer": "Acme"}), EspressoTestOrder)
    assert_type(espresso.get_doc_or_none(EspressoTestOrder, name), EspressoTestOrder | None)
    assert_type(espresso.new_doc(EspressoTestOrder), EspressoTestOrder)
    assert_type(espresso.get_cached_doc(EspressoTestOrder, name), EspressoTestOrder)
    assert_type(espresso.get_last_doc(EspressoTestOrder), EspressoTestOrder)
    assert_type(espresso.get_single_doc(EspressoTestOrder, {"customer": "Acme"}), EspressoTestOrder | None)


def check_list_helper() -> None:
    assert_type(espresso.get_list_of_docs(EspressoTestOrder), list[EspressoTestOrder])


def check_result_is_not_any(name: str) -> None:
    # This assert_type is meant to fail, and the ignore silences it. If get_doc ever returned
    # Any again (what plain frappe.get_doc gives), the assertion would pass, the ignore would
    # be unused, and mypy's warn_unused_ignores would fail CI.
    assert_type(espresso.get_doc(EspressoTestOrder, name), Any)  # type: ignore[assert-type]


SENDER = "Example <noreply@example.com>"


def check_sendmail_options() -> None:
    # Accepted: frappe.sendmail parameters that sendmail passes through, with their types.
    espresso.sendmail(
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
    espresso.sendmail(recipients="user@example.com", sender=SENDER, reply_too="x@example.com")  # type: ignore[call-arg]
    espresso.sendmail(recipients="user@example.com", sender=SENDER, x_priority=2)  # type: ignore[arg-type]
    espresso.sendmail(recipients="user@example.com", sender=SENDER, raw_html="yes")  # type: ignore[arg-type]
    # Set by sendmail itself; passing it too would fail in frappe.sendmail at runtime.
    espresso.sendmail(recipients="user@example.com", sender=SENDER, reference_doctype="Note")  # type: ignore[call-arg]
    # An older name for reference_doctype, which sendmail sets.
    espresso.sendmail(recipients="user@example.com", sender=SENDER, doctype="Note")  # type: ignore[call-arg]
