# The rule has no autofix, so avoid-frappe-sendmail.fixed.py matches this file: the test fails
# if a fix is added.
import frappe
import frappe_ristretto as ristretto

# ruleid: avoid-frappe-sendmail
frappe.sendmail(recipients="a@example.com", subject="Hello")

# ruleid: avoid-frappe-sendmail
frappe.email.sendmail(recipients="a@example.com", subject="Hello")

# ruleid: avoid-frappe-sendmail
frappe.sendmail(
    recipients="a@example.com",
    subject="Hello",
    reference_doctype="Ristretto Test Note",
    reference_name="note-1",
)

# ok: avoid-frappe-sendmail
ristretto.sendmail(recipients="a@example.com", sender="b@example.com", subject="Hello")
