from frappe import get_doc
import frappe
import frappe_ristretto as ristretto

# ruleid: use-ristretto-get-doc
frappe.get_doc("Ristretto Test Note", "note-1")
# ruleid: use-ristretto-get-doc
frappe.get_cached_doc("Ristretto Test Note", "note-1")
# ruleid: use-ristretto-get-doc
frappe.new_doc("Ristretto Test Note")
# ruleid: use-ristretto-get-doc
get_doc("Ristretto Test Note", "note-1")
# ruleid: use-ristretto-get-doc
frappe.model.document.get_doc("Ristretto Test Note", "note-1")
# ruleid: use-ristretto-get-doc
frappe.get_last_doc("Ristretto Test Note")
# ruleid: use-ristretto-get-doc
frappe.get_single("Ristretto Test Settings")

# ok: use-ristretto-get-doc
ristretto.get_doc(RistrettoTestNote, "note-1")
# ok: use-ristretto-get-doc
ristretto.new_doc(RistrettoTestNote)
# ok: use-ristretto-get-doc
frappe.get_list("Ristretto Test Note")
# ok: use-ristretto-get-doc
ristretto.get_last_doc(RistrettoTestNote)
# ok: use-ristretto-get-doc
frappe.get_lazy_doc("Ristretto Test Note", "note-1")
