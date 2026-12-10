"""Send email through Frappe and log it as a Communication on the related documents."""

from collections.abc import Mapping
from datetime import date, datetime
import inspect
import re
from typing import Any, Final, Literal, TypedDict, Unpack

import frappe
from frappe.core.doctype.communication.email import _make as make_communication
from frappe.email.doctype.email_queue.email_queue import EmailQueue
from frappe.model.document import Document
from frappe.utils import CallbackManager, get_url
from frappe.utils.jinja import get_email_from_template
import structlog

logger = structlog.get_logger(__name__)

TRACKING_BASE_URL_HOOK: Final = "espresso_tracking_base_url"


class SendmailOptions(TypedDict, total=False):
    """Optional arguments `sendmail` passes through to `frappe.sendmail` unchanged.

    These are `frappe.sendmail`'s parameters that `sendmail` doesn't set itself, typed as
    Frappe 15 and 16 use them. Options without a release note exist in every Frappe 15 and 16
    release; the rest are noted with the first release that has them, as in
    `OPTION_FIRST_RELEASES`. `sendmail` raises TypeError, before writing anything, if the
    installed Frappe lacks one.

    Leaving out `content`, `doctype` and `name` is deliberate: they're older names for
    `message`, `reference_doctype` and `reference_name`, which `sendmail` sets, and Frappe
    would use them over those values. `sendmail` raises TypeError if one is passed.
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
    # From v15.64.0 and v16.0.0.
    x_priority: Literal[1, 3, 5]
    # From v15.72.0 and v16.0.0.
    email_headers: dict[str, str] | None
    # From v15.116.0 and v16.28.0; not in v16.0.0 to v16.27.x.
    redact_message_after_send: bool
    # From v15.128.0 and v16.61.0. The value of the Auto-Submitted header (RFC 3834), such as
    # "auto-replied".
    auto_submitted: str | None
    # From v16.0.0; not in Frappe 15. Whether the template is a complete HTML document.
    raw_html: bool
    # From v16.0.0; not in Frappe 15. Whether to add the CSS from the `email_css` hook.
    add_css: bool
    # From v16.50.0; not in Frappe 15. The Jinja template the email is wrapped in.
    wrapper: str | None


# The first release of each Frappe major version whose `frappe.sendmail` takes the option.
# Options not listed here exist in every Frappe 15 and 16 release; a major version missing
# from an entry never has the option.
OPTION_FIRST_RELEASES: Final[dict[str, dict[int, tuple[int, int, int]]]] = {
    "x_priority": {15: (15, 64, 0), 16: (16, 0, 0)},
    "email_headers": {15: (15, 72, 0), 16: (16, 0, 0)},
    "redact_message_after_send": {15: (15, 116, 0), 16: (16, 28, 0)},
    "auto_submitted": {15: (15, 128, 0), 16: (16, 61, 0)},
    "raw_html": {16: (16, 0, 0)},
    "add_css": {16: (16, 0, 0)},
    "wrapper": {16: (16, 50, 0)},
}


# frappe.sendmail parameters that would replace a value `sendmail` sets, and the `sendmail`
# argument to use instead. Frappe uses `content` over `message`, and `doctype` and `name` over
# `reference_doctype` and `reference_name`.
OVERRIDING_ALIASES: Final = {
    "content": ("the message", "message"),
    "doctype": ("the reference document", "reference_document"),
    "name": ("the reference document", "reference_document"),
}


def _check_options(options: Mapping[str, Any]) -> None:
    """Raise TypeError, before `sendmail` writes anything, for an option it can't pass on.

    That is an alias that would override a value `sendmail` sets, or an option the installed
    `frappe.sendmail` doesn't take: type checkers accept every option in `SendmailOptions`,
    whatever Frappe is installed.
    """
    for option in options:
        if option in OVERRIDING_ALIASES:
            overridden, instead = OVERRIDING_ALIASES[option]
            raise TypeError(
                f"sendmail doesn't take {option!r}: it would override {overridden}. Use {instead}."
            )
    parameters = inspect.signature(frappe.sendmail).parameters.values()
    # A frappe.sendmail that takes **kwargs, such as a test mock, accepts any name.
    if any(parameter.kind is inspect.Parameter.VAR_KEYWORD for parameter in parameters):
        return
    names = {parameter.name for parameter in parameters}
    for option in options:
        if option not in names:
            raise TypeError(_unsupported_option_message(option))


def _unsupported_option_message(option: str) -> str:
    installed = frappe.__version__
    if option not in SendmailOptions.__optional_keys__:
        return f"{option!r} is not a frappe.sendmail option"
    major = re.match(r"\d+", installed)
    first_releases = OPTION_FIRST_RELEASES.get(option, {})
    later = [
        release
        for release_major, release in sorted(first_releases.items())
        if major is not None and release_major >= int(major[0])
    ]
    if later:
        version = ".".join(str(part) for part in later[0])
        return (
            f"sendmail option {option!r} needs Frappe v{version} or later; this site runs Frappe {installed}"
        )
    return f"sendmail option {option!r} isn't available in Frappe {installed}"


def _tracking_base_url() -> str:
    providers = frappe.get_hooks(TRACKING_BASE_URL_HOOK)
    if not providers:
        return str(get_url())
    # As with Frappe's override hooks, the last installed app wins.
    return str(frappe.get_attr(providers[-1])())


def _build_tracking_pixel_url(base_url: str, communication_name: str) -> str:
    return f"{base_url}/api/method/frappe.core.doctype.communication.email.mark_email_as_seen?name={communication_name}"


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

    The Communication records the email's `cc`, `bcc` and attachments. Only `{"fname": ...,
    "fcontent": ...}` attachments are saved on it, as private Files; other kinds, such as `fid`
    dicts, are sent but not saved there.

    `timeline_link_documents` takes a list of documents to which the communication will be linked to, in addition to the reference document.

    If creating the Communication or sending fails, `sendmail` rolls back to a savepoint taken
    before the Communication, removing it, its timeline links and its attachment Files, and
    re-raises. The rest of the caller's transaction is kept, and on Postgres stays usable after a
    database error.

    `sender` is required and must not be blank, although Frappe's own sendmail doesn't require one.
    Frappe falls back to the logged-in user who triggered the email: here that user, or Guest, would
    be recorded as the Communication's sender while the email goes out from the Email Account's
    default address. When Frappe sends through a Communication instead, the email goes out under
    that user's own name and address, exposing a staff member's details to the recipient.
    """

    if not sender or not sender.strip():
        raise ValueError(
            "sendmail needs a sender, such as 'Example <noreply@example.com>'. Without one, Frappe "
            "falls back to the logged-in user who triggered the email, which would record that user "
            "as the Communication's sender."
        )

    _check_options(kwargs)

    reference_doctype = None
    reference_name = None

    if reference_document is not None:
        reference_doctype = reference_document.doctype
        reference_name = reference_document.name

    # Rolling back to a savepoint doesn't run Frappe's rollback watchers, which delete the
    # attachment files saved since, so collect them to run here.
    outer_watchers = frappe.db.after_rollback
    watchers = CallbackManager()
    frappe.db.after_rollback = watchers
    # The transaction can end during the send: Frappe commits when it sends each recipient's
    # email separately, and a hook could roll back. Either ends the savepoint too.
    ended: list[str] = []
    frappe.db.before_commit.add(lambda: ended.append("commit"))
    frappe.db.before_rollback.add(lambda: ended.append("rollback"))
    save_point = f"espresso_sendmail_{frappe.generate_hash(length=10)}"
    frappe.db.savepoint(save_point)
    try:
        communication = None
        if add_communication:
            # Before the Communication is created, so a broken hook leaves nothing behind.
            tracking_base_url = _tracking_base_url()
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
                cc=cc,
                bcc=bcc,
                attachments=attachments,
                send_email=False,
            ).get("name")

            # A new dict, so the caller's args are left as they were.
            args = {
                **(args or {}),
                "tracking_pixel": _build_tracking_pixel_url(tracking_base_url, communication),
            }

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
    except Exception:
        if "commit" in ended:
            logger.warning("sendmail failed after Frappe committed its Communication")
        elif not ended:
            try:
                frappe.db.rollback(save_point=save_point)
            except Exception:
                # MariaDB rolls back the whole transaction in a deadlock.
                logger.warning("sendmail could not roll back to its savepoint", exc_info=True)
            else:
                watchers.run()
        raise
    finally:
        frappe.db.after_rollback = outer_watchers
        # Finish what the commit or rollback would have done to the caller's watchers.
        if "commit" in ended:
            outer_watchers.reset()
        elif ended:
            outer_watchers.run()
        else:
            outer_watchers.add(watchers.run)

    if not ended:
        frappe.db.release_savepoint(save_point)
    return queue
