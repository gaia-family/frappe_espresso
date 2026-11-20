import frappe

# ruleid: avoid-frappe-db-commit
frappe.db.commit()

# ok: avoid-frappe-db-commit
frappe.db.rollback()
# ok: avoid-frappe-db-commit
frappe.db.savepoint("before_import")
