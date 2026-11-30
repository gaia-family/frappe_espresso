"""Send email through Frappe and log it as a Communication on the related documents."""

from collections.abc import Callable
from datetime import date, datetime
from typing import Any, Literal, TypedDict, Unpack

import frappe
from frappe.core.doctype.communication.email import _make as make_communication
from frappe.email.doctype.email_queue.email_queue import EmailQueue
from frappe.model.document import Document
from frappe.utils import get_url
from frappe.utils.jinja import get_email_from_template
import structlog

logger = structlog.get_logger(__name__)

_tracking_base_url_provider: Callable[[], str] | None = None


class SendmailOptions(TypedDict, total=False):
    """Optional arguments `sendmail` passes through to `frappe.sendmail` unchanged.

    These are `frappe.sendmail`'s parameters that `sendmail` doesn't set itself, typed as
    Frappe 15 and 16 use them. Some exist only from a later release, and passing one to an
    earlier release fails at runtime; the README lists them. Leaving out `content`, `doctype`
    and `name` is deliberate: they're older names for `message`, `reference_doctype` and
    `reference_name`, which `sendmail` sets.
    """

    as_markdown: bool
    unsubscribe_method: str | None
    unsubscribe_params: dict[str, Any] | None
    unsubscribe_message: str | None
    reply_to: str | None
    queue_separately: bool
    message_id: str | None
    in_reply_to: str | None
    # A datetime, a date-time string, or a whole number of days from today.
    send_after: datetime | date | str | int | None
    expose_recipients: Literal["header", "footer"] | None
    retry: int
    read_receipt: bool | None
    is_notification: bool
    inline_images: list[dict[str, Any]] | None
    # A title, or a [title, indicator color] pair.
    header: str | list[str] | None
    print_letterhead: bool
    with_container: bool
    email_read_tracker_url: str | None
    x_priority: Literal[1, 3, 5]
    email_headers: dict[str, str] | None
    redact_message_after_send: bool
    # The value of the Auto-Submitted header (RFC 3834), such as "auto-replied".
    auto_submitted: str | None
    # Frappe 16 only. Whether the template is a complete HTML document, and whether to add the
    # CSS from the `email_css` hook.
    raw_html: bool
    add_css: bool
    # Frappe 16 only. The Jinja template the email is wrapped in.
    wrapper: str | None


def set_tracking_base_url(provider: Callable[[], str] | None) -> None:
    """Set where the tracking pixel in `sendmail` points.

    `provider` is called for each email and returns the site's base URL, for example
    "https://example.com". Pass None to go back to Frappe's own site URL.
    """
    global _tracking_base_url_provider
    _tracking_base_url_provider = provider


def _tracking_base_url() -> str:
    if _tracking_base_url_provider is None:
        return str(get_url())
    return _tracking_base_url_provider()


def _build_tracking_pixel_url(communication_name: str) -> str:
    return f"{_tracking_base_url()}/api/method/frappe.core.doctype.communication.email.mark_email_as_seen?name={communication_name}"


def sendmail(
    recipients: str | list[str],
    sender: str,
    subject: str = "No Subject",
    message: str = "No Message",
    delayed: bool = True,
    reference_document: Document | None = None,
    add_unsubscribe_link: int = 0,
    attachments: list[dict[str, Any]] | None = None,
    cc: list[str] | None = None,
    bcc: list[str] | None = None,
    send_priority: int = 1,
    now: bool | None = None,
    template: str | None = None,
    args: dict[str, Any] | None = None,
    add_communication: bool = True,
    communication_content: str | None = None,
    timeline_link_documents: list[Document] | None = None,
    **kwargs: Unpack[SendmailOptions],
) -> EmailQueue | None:
    """
    Abstraction of frappe.sendmail that allows for optional communication creation.

    if `add_communication` is True, a Communication document will be created
    with the provided `communication_content`, `reference_doctype`, and `reference_name`.

    If no `communication_content` is provided, the `template` and `args` will be used to generate the content.
    If no `template` is provided, the `message` will be used as the content.

    `timeline_link_documents` takes a list of documents to which the communication will be linked to, in addition to the reference document.

    `sender` is required and must not be blank. Left empty, Frappe records the Communication as sent by
    the logged-in user, while the delivered message falls back to the outgoing account's default
    address, so the two disagree.
    """

    if not sender.strip():
        raise ValueError("sendmail requires an explicit sender, e.g. 'Example <noreply@example.com>'")

    reference_doctype = None
    reference_name = None

    if reference_document is not None:
        reference_doctype = reference_document.doctype
        reference_name = reference_document.name

    communication = None
    if add_communication:
        if communication_content is None:
            if template:
                communication_content, _ = get_email_from_template(template, args)
            else:
                communication_content = message

        communication = make_communication(
            doctype=reference_doctype,
            name=reference_name,
            content=communication_content,
            subject=subject,
            sender=sender,
            recipients=recipients,
            send_email=False,
        ).get("name")

        # A new dict, so the caller's args are left as they were.
        args = {**(args or {}), "tracking_pixel": _build_tracking_pixel_url(communication)}

        if timeline_link_documents:
            communication_doc = frappe.get_doc("Communication", communication)  # nosemgrep
            for doc in timeline_link_documents:
                communication_doc.append(
                    "timeline_links",
                    {
                        "link_doctype": doc.doctype,
                        "link_name": doc.name,
                    },
                )

            communication_doc.save(ignore_permissions=True)

    try:
        queue = frappe.sendmail(  # nosemgrep
            recipients=recipients,
            subject=subject,
            message=message,
            add_unsubscribe_link=add_unsubscribe_link,
            sender=sender,
            cc=cc,
            bcc=bcc,
            send_priority=send_priority,
            now=now,
            template=template,
            args=args,
            attachments=attachments,
            reference_doctype=reference_doctype,
            reference_name=reference_name,
            delayed=delayed,
            communication=communication,
            **kwargs,
        )
        return queue

    except Exception as e:
        # TODO: We need to revisit this and figure out a better way to handle this.
        # Ideally the transactions should rollback when frappe.sendmail fails and the communication should be deleted automatically.
        # But for now, we're just deleting the communication manually.
        if communication:
            try:
                frappe.delete_doc("Communication", communication, ignore_permissions=True, force=True)
            except Exception:
                logger.info("Failed to delete communication in espresso.sendmail", exc_info=True)

        raise e
