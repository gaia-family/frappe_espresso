from frappe import get_doc
import frappe
import frappe_espresso as espresso

# ruleid: use-espresso-get-doc
frappe.get_doc("Espresso Test Note", "note-1")
# ruleid: use-espresso-get-doc
frappe.get_cached_doc("Espresso Test Note", "note-1")
# ruleid: use-espresso-get-doc
frappe.new_doc("Espresso Test Note")
# ruleid: use-espresso-get-doc
get_doc("Espresso Test Note", "note-1")
# ruleid: use-espresso-get-doc
frappe.model.document.get_doc("Espresso Test Note", "note-1")
# ruleid: use-espresso-get-doc
frappe.get_last_doc("Espresso Test Note")
# ruleid: use-espresso-get-doc
frappe.get_single("Espresso Test Settings")

# ok: use-espresso-get-doc
espresso.get_doc(EspressoTestNote, "note-1")
# ok: use-espresso-get-doc
espresso.new_doc(EspressoTestNote)
# ok: use-espresso-get-doc
frappe.get_list("Espresso Test Note")
# ok: use-espresso-get-doc
espresso.get_last_doc(EspressoTestNote)
# ok: use-espresso-get-doc
frappe.get_lazy_doc("Espresso Test Note", "note-1")
