# Copyright (c) 2026, Gaia Family and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document

# isort: off
# begin: global imports
# This code is auto-generated. Do not modify anything in this block.
# fmt: off

from datetime import date  # noqa
from datetime import datetime  # noqa
from enum import Enum  # noqa
from ristretto_test_app.test_module.doctype.types_exporter_test_doctype.types_exporter_test_doctype_types import ComplexName  # noqa
from ristretto_test_app.test_module.doctype.types_exporter_test_doctype.types_exporter_test_doctype_types import SelectWithDashAndUnderscoreOption  # noqa
from ristretto_test_app.test_module.doctype.types_exporter_test_doctype.types_exporter_test_doctype_types import SelectWithEmptyStringOptionNotRequired  # noqa
from ristretto_test_app.test_module.doctype.types_exporter_test_doctype.types_exporter_test_doctype_types import SelectWithEmptyStringOptionRequired  # noqa
from ristretto_test_app.test_module.doctype.types_exporter_test_doctype.types_exporter_test_doctype_types import SelectWithoutEmptyStringOptionNotRequired  # noqa
from ristretto_test_app.test_module.doctype.types_exporter_test_doctype.types_exporter_test_doctype_types import SelectWithoutEmptyStringOptionRequired  # noqa
from ristretto_test_app.test_module.doctype.types_exporter_test_doctype.types_exporter_test_doctype_types import TypesExporterTestDoctypeStatus  # noqa
from typing import TYPE_CHECKING  # noqa

# fmt: on
# end: global imports
# isort: on


class TypesExporterTestDocType(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.
	# fmt: off

	if TYPE_CHECKING:
		budget: float
		completion: float
		complex_name: ComplexName
		description: str | None
		end_datetime: str | datetime | None
		my_field_name: str
		name: str
		priority: int
		select_with_dash_and_underscore_option: SelectWithDashAndUnderscoreOption
		select_with_empty_string_option_not_required: SelectWithEmptyStringOptionNotRequired | None
		select_with_empty_string_option_required: SelectWithEmptyStringOptionRequired
		select_without_empty_string_option_not_required: SelectWithoutEmptyStringOptionNotRequired
		select_without_empty_string_option_required: SelectWithoutEmptyStringOptionRequired
		start_date: str | date | None
		status: TypesExporterTestDoctypeStatus

	_doctype: str = "Types Exporter Test DocType"
	# fmt: on
	# end: auto-generated types
	pass
