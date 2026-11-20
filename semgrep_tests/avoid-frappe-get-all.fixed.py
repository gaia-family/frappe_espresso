import frappe

# ruleid: avoid-frappe-get-all
frappe.get_list("Espresso Test Note")
# ruleid: avoid-frappe-get-all
frappe.get_list("Espresso Test Note", filters={"status": "Open"})

# ok: avoid-frappe-get-all
frappe.get_list("Espresso Test Note")
