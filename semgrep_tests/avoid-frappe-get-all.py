# The rule has no autofix, so avoid-frappe-get-all.fixed.py matches this file: the test fails
# if a fix is added.
import frappe

# ruleid: avoid-frappe-get-all
frappe.get_all("Ristretto Test Note")
# ruleid: avoid-frappe-get-all
frappe.db.get_all("Ristretto Test Note", filters={"status": "Open"})

# ok: avoid-frappe-get-all
frappe.get_list("Ristretto Test Note")
