import frappe

# ruleid: avoid-frappe-db-set-value
frappe.db.set_value("Ristretto Test Note", "note-1", "title", "New title")

# ok: avoid-frappe-db-set-value
note.db_set("title", "New title", update_modified=False)
# ok: avoid-frappe-db-set-value
frappe.db.get_value("Ristretto Test Note", "note-1", "title")
