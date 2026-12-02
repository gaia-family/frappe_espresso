import frappe
import frappe_espresso as espresso

# ruleid: avoid-frappe-sendmail
espresso.sendmail(recipients="a@example.com", subject="Hello")

# ruleid: avoid-frappe-sendmail
frappe.email.sendmail(recipients="a@example.com", subject="Hello")

# ok: avoid-frappe-sendmail
espresso.sendmail(recipients="a@example.com", sender="b@example.com", subject="Hello")
