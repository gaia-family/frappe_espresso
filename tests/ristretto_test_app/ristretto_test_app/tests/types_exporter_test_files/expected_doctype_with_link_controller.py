# Copyright (c) 2026, Gaia Family and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document

# isort: off
# begin: global imports
# This code is auto-generated. Do not modify anything in this block.
# fmt: off

from typing import TYPE_CHECKING  # noqa

# fmt: on
# end: global imports
# isort: on


class TypesExporterTestLinkDocType(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.
	# fmt: off

	if TYPE_CHECKING:
		linked_document: str | None
		my_field_name: str
		name: str

	_doctype: str = "Types Exporter Test Link DocType"
	# fmt: on
	# end: auto-generated types
	pass
