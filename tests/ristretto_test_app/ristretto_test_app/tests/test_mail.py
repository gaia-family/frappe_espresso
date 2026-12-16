"""Tests for frappe_ristretto.mail."""

from collections.abc import Iterator
from contextlib import contextmanager
import email
import inspect
import json
import re
from typing import Any, Final
from unittest.mock import Mock, patch

import frappe
from frappe.core.doctype.file.exceptions import MaxFileSizeReachedError
from frappe.email.doctype.email_queue.email_queue import EmailQueue, QueueBuilder
from frappe.model.document import Document
from frappe.tests.utils import FrappeTestCase
from frappe.utils import get_url

import frappe_ristretto as ristretto
from frappe_ristretto import mail
from frappe_ristretto.mail import OPTION_FIRST_RELEASES, SendmailOptions
from ristretto_test_app.ristretto_test_app.doctype.ristretto_test_note.ristretto_test_note import (
    RistrettoTestNote,
)

TEST_SENDER: Final = "Example <noreply@example.com>"
TEST_USER: Final = "ristretto-sender@example.com"
PIXEL_PATH: Final = "/api/method/frappe.core.doctype.communication.email.mark_email_as_seen?name="


def one_base_url() -> str:
    return "https://one.example.com"


def two_base_url() -> str:
    return "https://two.example.com"


@contextmanager
def tracking_hook(*providers: str) -> Iterator[None]:
    """Make `frappe.get_hooks` return these providers for the tracking base URL hook."""
    get_hooks = frappe.get_hooks

    def patched(hook: str | None = None, *args: Any, **kwargs: Any) -> Any:
        if hook == mail.TRACKING_BASE_URL_HOOK:
            return [f"{__name__}.{provider}" for provider in providers]
        return get_hooks(hook, *args, **kwargs)

    with patch("frappe.get_hooks", patched):
        yield


def make_note() -> RistrettoTestNote:
    note = ristretto.new_doc(RistrettoTestNote)
    note.title = frappe.generate_hash(length=12)
    note.insert()
    return note


class TestSendmail(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        if not frappe.db.exists("User", TEST_USER):
            user = frappe.new_doc("User")
            user.email = TEST_USER
            user.first_name = "Ristretto"
            user.send_welcome_email = 0
            user.insert(ignore_permissions=True)

    def setUp(self) -> None:
        super().setUp()
        self.note = make_note()

    def tearDown(self) -> None:
        frappe.set_user("Administrator")
        super().tearDown()

    def communication_name(self) -> str | None:
        name = frappe.db.exists(
            "Communication", {"reference_doctype": self.note.doctype, "reference_name": self.note.name}
        )
        return str(name) if name else None

    def trigger_sendmail_with_communication(
        self, timeline_docs: list[Document] | None = None, attachments: list[dict[str, Any]] | None = None
    ) -> EmailQueue | None:
        return ristretto.sendmail(
            recipients="test@example.com",
            sender=TEST_SENDER,
            subject="Test Subject",
            message="Test Message",
            reference_document=self.note,
            timeline_link_documents=timeline_docs,
            attachments=attachments,
            add_communication=True,
            communication_content="Test Communication Content",
        )

    @patch("frappe.sendmail")
    def test_sendmail_works_for_users_without_permissions(self, mock_sendmail: Mock) -> None:
        timeline_docs: list[Document] = [make_note(), make_note()]

        for user in (TEST_USER, "Guest"):
            with self.subTest(user=user):
                frappe.set_user("Administrator")
                self.note = make_note()
                frappe.set_user(user)

                self.trigger_sendmail_with_communication(
                    timeline_docs, attachments=[{"fname": "receipt.txt", "fcontent": b"Paid"}]
                )

                frappe.set_user("Administrator")
                communication = self.communication_name()
                self.assertIsNotNone(communication)
                communication_doc = frappe.get_doc("Communication", communication)
                links = [link.link_name for link in communication_doc.timeline_links]
                self.assertEqual(sorted(links), sorted(doc.name for doc in timeline_docs))
                self.assertEqual([f.file_name for f in self.communication_files()], ["receipt.txt"])
                self.assertEqual(mock_sendmail.call_args.kwargs["communication"], communication)

    @patch("frappe.sendmail")
    def test_sendmail_creates_communication(self, mock_sendmail: Mock) -> None:
        ristretto.sendmail(
            recipients="test@example.com",
            sender=TEST_SENDER,
            subject="Test Subject",
            message="Test Message",
            reference_document=self.note,
            add_communication=True,
            communication_content="Test Communication Content",
        )

        communication = self.communication_name()
        self.assertIsNotNone(communication)
        communication_doc = frappe.get_doc("Communication", communication)
        self.assertEqual(communication_doc.content, "Test Communication Content")
        self.assertEqual(communication_doc.reference_doctype, self.note.doctype)
        self.assertEqual(communication_doc.reference_name, self.note.name)
        self.assertEqual(communication_doc.sender, "noreply@example.com")
        self.assertEqual(communication_doc.sender_full_name, "Example")
        self.assertEqual(communication_doc.subject, "Test Subject")
        self.assertEqual(communication_doc.recipients, "test@example.com")

        kwargs = mock_sendmail.call_args.kwargs
        self.assertEqual(kwargs["recipients"], "test@example.com")
        self.assertEqual(kwargs["subject"], "Test Subject")
        self.assertEqual(kwargs["message"], "Test Message")
        self.assertEqual(kwargs["communication"], communication)
        self.assertIn(f"{PIXEL_PATH}{communication}", kwargs["args"]["tracking_pixel"])

    @patch("frappe.sendmail")
    def test_communication_records_cc_and_bcc(self, mock_sendmail: Mock) -> None:
        ristretto.sendmail(
            recipients="test@example.com",
            sender=TEST_SENDER,
            reference_document=self.note,
            cc=["cc1@example.com", "cc2@example.com"],
            bcc=["bcc@example.com"],
        )

        communication_doc = frappe.get_doc("Communication", self.communication_name())
        self.assertEqual(communication_doc.cc, "cc1@example.com, cc2@example.com")
        self.assertEqual(communication_doc.bcc, "bcc@example.com")

    def communication_files(self) -> list[Any]:
        files: list[Any] = frappe.get_list(
            "File",
            filters={"attached_to_doctype": "Communication", "attached_to_name": self.communication_name()},
            fields=["file_name", "is_private"],
        )
        return files

    @patch("frappe.sendmail")
    def test_communication_records_file_content_attachments(self, mock_sendmail: Mock) -> None:
        attachments = [{"fname": "receipt.txt", "fcontent": b"Paid"}]
        ristretto.sendmail(
            recipients="test@example.com",
            sender=TEST_SENDER,
            reference_document=self.note,
            attachments=attachments,
        )

        communication_doc = frappe.get_doc("Communication", self.communication_name())
        self.assertEqual(communication_doc.has_attachment, 1)
        self.assertEqual(communication_doc.modified, communication_doc.creation)
        files = self.communication_files()
        self.assertEqual([(f.file_name, f.is_private) for f in files], [("receipt.txt", 1)])

    @patch("frappe.sendmail")
    def test_other_attachment_kinds_are_sent_but_not_saved_on_the_communication(
        self, mock_sendmail: Mock
    ) -> None:
        attachments = [{"fid": "missing-file"}]
        ristretto.sendmail(
            recipients="test@example.com",
            sender=TEST_SENDER,
            reference_document=self.note,
            attachments=attachments,
        )

        self.assertEqual(self.communication_files(), [])
        self.assertEqual(mock_sendmail.call_args.kwargs["attachments"], attachments)

    @patch("frappe.sendmail")
    @patch("frappe_ristretto.mail.make_communication")
    def test_sendmail_without_communication(self, mock_make_communication: Mock, mock_sendmail: Mock) -> None:
        ristretto.sendmail(
            recipients="test@example.com",
            sender=TEST_SENDER,
            subject="Test Subject",
            message="Test Message",
            reference_document=self.note,
            add_communication=False,
            template="ristretto_test_email",
            args={"body": "Test body content"},
        )

        mock_make_communication.assert_not_called()
        # No tracking pixel is added to the template args.
        mock_sendmail.assert_called_once_with(
            recipients="test@example.com",
            subject="Test Subject",
            message="Test Message",
            add_unsubscribe_link=0,
            sender=TEST_SENDER,
            cc=None,
            bcc=None,
            send_priority=1,
            now=None,
            template="ristretto_test_email",
            args={"body": "Test body content"},
            attachments=None,
            reference_doctype=self.note.doctype,
            reference_name=self.note.name,
            delayed=True,
            communication=None,
        )

    @patch("frappe.sendmail")
    def test_sendmail_passes_every_argument_through(self, mock_sendmail: Mock) -> None:
        attachments = [{"fname": "note.txt", "fcontent": "Hello"}]

        ristretto.sendmail(
            recipients=["first@example.com", "second@example.com"],
            sender=TEST_SENDER,
            subject="Test Subject",
            message="Test Message",
            delayed=False,
            reference_document=self.note,
            add_unsubscribe_link=1,
            attachments=attachments,
            cc=["cc@example.com"],
            bcc=["bcc@example.com"],
            send_priority=5,
            now=True,
            template="ristretto_test_email",
            args={"body": "Test body content"},
            add_communication=False,
            reply_to="reply@example.com",
        )

        mock_sendmail.assert_called_once_with(
            recipients=["first@example.com", "second@example.com"],
            subject="Test Subject",
            message="Test Message",
            add_unsubscribe_link=1,
            sender=TEST_SENDER,
            cc=["cc@example.com"],
            bcc=["bcc@example.com"],
            send_priority=5,
            now=True,
            template="ristretto_test_email",
            args={"body": "Test body content"},
            attachments=attachments,
            reference_doctype=self.note.doctype,
            reference_name=self.note.name,
            delayed=False,
            communication=None,
            reply_to="reply@example.com",
        )

    @patch("frappe.sendmail")
    def test_sendmail_no_communication_content_uses_template(self, mock_sendmail: Mock) -> None:
        ristretto.sendmail(
            recipients="test@example.com",
            sender=TEST_SENDER,
            subject="Test Subject",
            message="Test Message Body",
            reference_document=self.note,
            add_communication=True,
            template="ristretto_test_email",
            args={"body": "Test Message Body"},
        )

        rendered_content = frappe.render_template(
            "ristretto_test_app/templates/emails/ristretto_test_email.html",
            {"body": "Test Message Body"},
            is_path=True,
        )
        communication = self.communication_name()
        self.assertIsNotNone(communication)
        communication_doc = frappe.get_doc("Communication", communication)
        self.assertEqual(communication_doc.content, rendered_content)

        kwargs = mock_sendmail.call_args.kwargs
        self.assertEqual(kwargs["message"], "Test Message Body")
        self.assertEqual(kwargs["template"], "ristretto_test_email")
        self.assertEqual(kwargs["args"]["body"], "Test Message Body")
        self.assertIn("tracking_pixel", kwargs["args"])
        self.assertEqual(kwargs["communication"], communication)

    @patch("frappe.sendmail")
    def test_sendmail_no_communication_content_or_template_uses_message(self, mock_sendmail: Mock) -> None:
        ristretto.sendmail(
            recipients="test@example.com",
            sender=TEST_SENDER,
            subject="Test Subject",
            message="Plain message",
            reference_document=self.note,
            add_communication=True,
        )

        communication_doc = frappe.get_doc("Communication", self.communication_name())
        self.assertEqual(communication_doc.content, "Plain message")

    @patch("frappe.sendmail")
    def test_sendmail_with_timeline_link_documents(self, mock_sendmail: Mock) -> None:
        timeline_doc_1 = make_note()
        timeline_doc_2 = make_note()

        ristretto.sendmail(
            recipients="test@example.com",
            sender=TEST_SENDER,
            subject="Test Subject",
            message="Test Message",
            reference_document=self.note,
            communication_content="Test Communication Content",
            add_communication=True,
            timeline_link_documents=[timeline_doc_1, timeline_doc_2],
        )

        communication = self.communication_name()
        self.assertIsNotNone(communication)
        communication_doc = frappe.get_doc("Communication", communication)
        links = [link.link_name for link in communication_doc.timeline_links]
        self.assertEqual(sorted(links), sorted([timeline_doc_1.name, timeline_doc_2.name]))

        kwargs = mock_sendmail.call_args.kwargs
        self.assertEqual(kwargs["communication"], communication)
        self.assertIn(f"{PIXEL_PATH}{communication}", kwargs["args"]["tracking_pixel"])

    @patch("frappe.sendmail")
    def test_tracking_pixel_uses_site_url_by_default(self, mock_sendmail: Mock) -> None:
        self.trigger_sendmail_with_communication()

        communication = self.communication_name()
        self.assertEqual(
            mock_sendmail.call_args.kwargs["args"]["tracking_pixel"],
            f"{get_url()}{PIXEL_PATH}{communication}",
        )

    @patch("frappe.sendmail")
    def test_tracking_pixel_uses_the_hooks_base_url(self, mock_sendmail: Mock) -> None:
        with tracking_hook("one_base_url"):
            self.trigger_sendmail_with_communication()

        communication = self.communication_name()
        self.assertEqual(
            mock_sendmail.call_args.kwargs["args"]["tracking_pixel"],
            f"https://one.example.com{PIXEL_PATH}{communication}",
        )

    @patch("frappe.sendmail")
    def test_last_installed_apps_tracking_hook_wins(self, mock_sendmail: Mock) -> None:
        with tracking_hook("one_base_url", "two_base_url"):
            self.trigger_sendmail_with_communication()

        self.assertTrue(
            mock_sendmail.call_args.kwargs["args"]["tracking_pixel"].startswith("https://two.example.com/")
        )

    @patch("frappe.sendmail")
    def test_broken_tracking_hook_raises_before_creating_the_communication(self, mock_sendmail: Mock) -> None:
        with tracking_hook("missing_base_url"), self.assertRaises(AttributeError):
            self.trigger_sendmail_with_communication()

        self.assertIsNone(self.communication_name())
        mock_sendmail.assert_not_called()

    @patch("frappe.sendmail")
    def test_tracking_hook_is_looked_up_for_each_email(self, mock_sendmail: Mock) -> None:
        # As when one worker serves sites with different apps installed.
        communications = []
        for hooks in (["one_base_url"], ["two_base_url"], []):
            self.note = make_note()
            with tracking_hook(*hooks):
                self.trigger_sendmail_with_communication()
            communications.append(self.communication_name())

        pixels = [call.kwargs["args"]["tracking_pixel"] for call in mock_sendmail.call_args_list]
        self.assertEqual(
            pixels,
            [
                f"https://one.example.com{PIXEL_PATH}{communications[0]}",
                f"https://two.example.com{PIXEL_PATH}{communications[1]}",
                f"{get_url()}{PIXEL_PATH}{communications[2]}",
            ],
        )

    @patch("frappe.sendmail")
    def test_callers_args_are_not_changed(self, mock_sendmail: Mock) -> None:
        args = {"body": "Test body content"}

        ristretto.sendmail(
            recipients="test@example.com",
            sender=TEST_SENDER,
            subject="Test Subject",
            message="Test Message",
            reference_document=self.note,
            template="ristretto_test_email",
            args=args,
        )

        self.assertEqual(args, {"body": "Test body content"})
        sent_args = mock_sendmail.call_args.kwargs["args"]
        self.assertEqual(sent_args["body"], "Test body content")
        self.assertIn(f"{PIXEL_PATH}{self.communication_name()}", sent_args["tracking_pixel"])

    @patch("frappe.sendmail")
    def test_args_reused_for_two_emails_keep_each_emails_tracking_pixel(self, mock_sendmail: Mock) -> None:
        args = {"body": "Test body content"}
        communications = []
        for _ in range(2):
            self.note = make_note()
            ristretto.sendmail(
                recipients="test@example.com",
                sender=TEST_SENDER,
                subject="Test Subject",
                message="Test Message",
                reference_document=self.note,
                template="ristretto_test_email",
                args=args,
            )
            communications.append(self.communication_name())

        pixels = [call.kwargs["args"]["tracking_pixel"] for call in mock_sendmail.call_args_list]
        self.assertEqual(len(pixels), 2)
        for pixel, communication in zip(pixels, communications, strict=True):
            self.assertIn(f"{PIXEL_PATH}{communication}", pixel)

    def test_blank_or_missing_sender_is_refused_before_anything_is_written(self) -> None:
        for sender in (" ", "", None):
            with (
                self.subTest(sender=sender),
                patch.object(mail, "make_communication") as make,
                self.assertRaisesRegex(ValueError, r"^sendmail needs a sender, such as .*logged-in user"),
            ):
                ristretto.sendmail(
                    recipients="test@example.com",
                    sender=sender,  # type: ignore[arg-type]  # None is checked for untyped callers.
                    subject="Test Subject",
                    message="Test Message",
                    reference_document=self.note,
                )
            make.assert_not_called()


class TestSendmailFailure(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    def setUp(self) -> None:
        super().setUp()
        self.note = make_note()
        self.file_name = f"{frappe.generate_hash(length=12)}.txt"

    def send(self, attachments: list[dict[str, Any]] | None = None, **kwargs: Any) -> EmailQueue | None:
        return ristretto.sendmail(
            recipients="test@example.com",
            sender=TEST_SENDER,
            subject="Test Subject",
            message="Test Message",
            reference_document=self.note,
            attachments=attachments or [{"fname": self.file_name, "fcontent": b"Paid"}],
            **kwargs,
        )

    def assert_nothing_left(self) -> None:
        self.assertFalse(
            frappe.db.exists(
                "Communication", {"reference_doctype": self.note.doctype, "reference_name": self.note.name}
            )
        )
        self.assertFalse(frappe.db.exists("File", {"file_name": self.file_name}))
        self.assertFalse(
            frappe.db.exists(
                "Deleted Document",
                {"deleted_doctype": "Communication", "data": ["like", f"%{self.note.name}%"]},
            )
        )

    @patch.object(mail, "logger")
    @patch("frappe.sendmail", side_effect=frappe.ValidationError("Sending failed"))
    def test_send_error_deletes_the_communication(self, mock_sendmail: Mock, logger: Mock) -> None:
        with self.assertRaisesRegex(frappe.ValidationError, "Sending failed"):
            self.send()

        self.assert_nothing_left()
        mock_sendmail.assert_called_once()
        logger.warning.assert_not_called()

    @patch("frappe.sendmail")
    def test_failed_timeline_link_deletes_the_communication(self, mock_sendmail: Mock) -> None:
        missing = frappe._dict(doctype="Ristretto Test Note", name="does-not-exist")

        with self.assertRaises(frappe.LinkValidationError):
            self.send(timeline_link_documents=[missing])

        self.assert_nothing_left()
        mock_sendmail.assert_not_called()

    @patch("frappe.sendmail")
    def test_attachment_over_the_size_limit_deletes_the_communication(self, mock_sendmail: Mock) -> None:
        attachments = [
            {"fname": self.file_name, "fcontent": b"Paid"},
            {"fname": "large.txt", "fcontent": b"x" * 100},
        ]

        with (
            patch("frappe.core.api.file.get_max_file_size", return_value=10),
            self.assertRaises(MaxFileSizeReachedError),
        ):
            self.send(attachments)

        self.assert_nothing_left()
        mock_sendmail.assert_not_called()

    @patch("frappe.sendmail", side_effect=frappe.ValidationError("Sending failed"))
    def test_failure_as_guest_deletes_the_communication(self, mock_sendmail: Mock) -> None:
        missing = frappe._dict(doctype="Ristretto Test Note", name="does-not-exist")

        for timeline_link_documents in (None, [missing]):
            with self.subTest(timeline_link_documents=timeline_link_documents):
                frappe.set_user("Guest")
                try:
                    with self.assertRaises(frappe.ValidationError):
                        self.send(timeline_link_documents=timeline_link_documents)
                finally:
                    frappe.set_user("Administrator")

                self.assert_nothing_left()

    @patch.object(mail, "logger")
    def test_database_error_in_the_send(self, logger: Mock) -> None:
        def failing_query(*args: Any, **kwargs: Any) -> None:
            frappe.db.sql("select no_such_column from tabUser")

        with (
            patch.object(QueueBuilder, "process", failing_query),
            self.assertRaises((frappe.db.ProgrammingError, frappe.db.OperationalError)),
        ):
            self.send()

        if frappe.db.db_type == "postgres":
            # The error aborts the transaction, so the delete fails, but nothing can be committed:
            # the transaction can only roll back.
            logger.warning.assert_called_once()
            frappe.db.rollback()
        else:
            logger.warning.assert_not_called()
        self.assert_nothing_left()

    @patch.object(mail, "logger")
    @patch("frappe.sendmail", side_effect=frappe.ValidationError("Sending failed"))
    def test_failed_delete_is_logged_and_the_send_error_raised(
        self, mock_sendmail: Mock, logger: Mock
    ) -> None:
        with (
            patch("frappe.delete_doc", side_effect=Exception("Delete failed")),
            self.assertRaisesRegex(frappe.ValidationError, "Sending failed"),
        ):
            self.send()

        logger.warning.assert_called_once_with(
            "sendmail could not delete the Communication of a failed email", exc_info=True
        )


class TestSendmailQueue(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    """Sends through the real `frappe.sendmail`. Emails are muted, so Frappe queues them with a
    placeholder Email Account (the test site has none) and never sends them."""

    def setUp(self) -> None:
        super().setUp()
        self.muted = frappe.flags.mute_emails
        frappe.flags.mute_emails = True
        self.note = make_note()

    def tearDown(self) -> None:
        frappe.flags.mute_emails = self.muted
        super().tearDown()

    def send(self, **kwargs: Any) -> Document:
        ristretto.sendmail(
            recipients="to@example.com",
            sender=TEST_SENDER,
            subject="Test Subject",
            reference_document=self.note,
            **kwargs,
        )
        return frappe.get_doc(
            "Email Queue", {"reference_doctype": self.note.doctype, "reference_name": self.note.name}
        )

    def communication_name(self) -> str:
        return str(
            frappe.db.get_value(
                "Communication", {"reference_doctype": self.note.doctype, "reference_name": self.note.name}
            )
        )

    def test_queue_links_the_communication_and_has_every_recipient(self) -> None:
        queue = self.send(cc=["cc@example.com"], bcc=["bcc@example.com"])

        self.assertEqual(queue.communication, self.communication_name())
        self.assertEqual(
            sorted(r.recipient for r in queue.recipients),
            ["bcc@example.com", "cc@example.com", "to@example.com"],
        )
        self.assertEqual(queue.show_as_cc, "cc@example.com")

    def test_template_shows_the_tracking_pixel(self) -> None:
        queue = self.send(template="ristretto_test_email", args={"body": "Hello"})

        pixel = f"{get_url()}{PIXEL_PATH}{self.communication_name()}"
        self.assertIn(f'<img src="{pixel}"', html_part(queue))

    def test_plain_message_has_no_tracking_pixel(self) -> None:
        queue = self.send(message="Hello")

        self.assertNotIn(PIXEL_PATH, html_part(queue))

    def test_attachments_reach_the_queue(self) -> None:
        queue = self.send(attachments=[{"fname": "receipt.txt", "fcontent": b"Paid"}, {"fid": "a-file"}])

        attached = {
            part.get_filename(): part.get_payload(decode=True)
            for part in email.message_from_string(queue.message).walk()
            if part.get_filename()
        }
        self.assertEqual(attached, {"receipt.txt": b"Paid"})
        # Frappe adds File attachments when it sends the email.
        self.assertEqual(json.loads(queue.attachments), [{"fid": "a-file"}])


def html_part(queue: Document) -> str:
    message = email.message_from_string(queue.message)
    html = next(part for part in message.walk() if part.get_content_type() == "text/html")
    payload = html.get_payload(decode=True)
    assert isinstance(payload, bytes)
    return payload.decode()


# frappe.sendmail parameters that SendmailOptions leaves out on purpose: `sendmail` sets these,
# and `content`, `doctype` and `name` are older names for `message`, `reference_doctype` and
# `reference_name`.
SET_BY_SENDMAIL: Final = {
    "reference_doctype",
    "reference_name",
    "communication",
    "content",
    "doctype",
    "name",
}


def frappe_release() -> tuple[int, int, int] | None:
    # A suffix is ignored: the v16.0.0 release reports itself as "16.0.0-dev".
    match = re.match(r"(\d+)\.(\d+)\.(\d+)", frappe.__version__)
    return (int(match[1]), int(match[2]), int(match[3])) if match else None


class TestSendmailOptions(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    """Checks SendmailOptions against the `frappe.sendmail` of the Frappe release under test."""

    release: tuple[int, int, int]
    frappe_parameters: set[str]

    def setUp(self) -> None:
        super().setUp()
        release = frappe_release()
        if release is None or release[0] not in (15, 16):
            self.skipTest(f"Option releases are only recorded for Frappe 15 and 16, not {frappe.__version__}")
            return
        self.release = release
        self.frappe_parameters = set(inspect.signature(frappe.sendmail).parameters)

    def test_each_option_exists_from_its_first_release(self) -> None:
        for option in SendmailOptions.__optional_keys__:
            first = OPTION_FIRST_RELEASES.get(option)
            if first is None:
                expected = True
            else:
                major_first = first.get(self.release[0])
                expected = major_first is not None and self.release >= major_first
            with self.subTest(option=option):
                self.assertEqual(option in self.frappe_parameters, expected)

    def test_every_frappe_sendmail_parameter_is_listed_or_set_by_sendmail(self) -> None:
        own_parameters = set(inspect.signature(ristretto.sendmail).parameters) - {"kwargs"}
        unaccounted = (
            self.frappe_parameters - own_parameters - SendmailOptions.__optional_keys__ - SET_BY_SENDMAIL
        )
        self.assertEqual(unaccounted, set())

    def missing_options(self) -> list[str]:
        return sorted(SendmailOptions.__optional_keys__ - self.frappe_parameters)

    def send(self, **options: Any) -> None:
        ristretto.sendmail(
            recipients="test@example.com",
            sender=TEST_SENDER,
            subject="Test Subject",
            message="Test Message",
            reference_document=make_note(),
            **options,
        )

    def test_an_option_the_installed_frappe_lacks_raises_before_the_communication(self) -> None:
        # Every option exists in the latest tested releases, so there this test has no cases.
        for option in self.missing_options():
            firsts = OPTION_FIRST_RELEASES[option]
            first = firsts.get(self.release[0]) or min(r for m, r in firsts.items() if m > self.release[0])
            with self.subTest(option=option), patch.object(mail, "make_communication") as make:
                with self.assertRaises(TypeError) as raised:
                    self.send(**{option: True})
                make.assert_not_called()
                self.assertEqual(
                    str(raised.exception),
                    f"sendmail option {option!r} needs Frappe v{'.'.join(map(str, first))} or later;"
                    f" this site runs Frappe {frappe.__version__}",
                )

    def test_an_unknown_option_raises_before_the_communication(self) -> None:
        with patch.object(mail, "make_communication") as make:
            with self.assertRaisesRegex(TypeError, r"^'raw_htm' is not a frappe.sendmail option$"):
                self.send(raw_htm=True)
            make.assert_not_called()

    @patch("frappe.sendmail")
    def test_options_the_installed_frappe_has_are_passed_through(self, mock_sendmail: Mock) -> None:
        available = SendmailOptions.__optional_keys__ & self.frappe_parameters
        # A Mock takes any keyword argument, so check against the real signature directly.
        mail._check_options(dict.fromkeys(available))

        self.send(reply_to="reply@example.com")

        self.assertEqual(mock_sendmail.call_args.kwargs["reply_to"], "reply@example.com")

    @patch("frappe.sendmail")
    def test_a_frappe_sendmail_taking_any_keyword_skips_the_check(self, mock_sendmail: Mock) -> None:
        self.send(raw_html=True, raw_htm=True)

        self.assertIs(mock_sendmail.call_args.kwargs["raw_html"], True)

    def test_an_alias_that_would_override_a_set_value_raises_before_the_communication(self) -> None:
        cases = {
            "content": "it would override the message. Use message.",
            "doctype": "it would override the reference document. Use reference_document.",
            "name": "it would override the reference document. Use reference_document.",
        }
        for alias, reason in cases.items():
            # Also with a mocked frappe.sendmail, which takes any keyword argument.
            for mocked in (False, True):
                with (
                    self.subTest(alias=alias, mocked=mocked),
                    patch.object(mail, "make_communication") as make,
                    patch("frappe.sendmail", **({} if mocked else {"new": frappe.sendmail})),
                ):
                    with self.assertRaises(TypeError) as raised:
                        self.send(**{alias: "Note"})
                    self.assertEqual(str(raised.exception), f"sendmail doesn't take {alias!r}: {reason}")
                    make.assert_not_called()
