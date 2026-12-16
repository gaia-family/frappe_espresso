# This file is auto-generated. Do not modify anything in this file.

from enum import StrEnum


class ComplexName(StrEnum):
	Option1 = "Option1"
	Option2 = "Option2"
	Option3 = "Option3"


class SelectWithDashAndUnderscoreOption(StrEnum):
	Option1 = "Option-1"
	Option2 = "Option_2"
	Option3extra = "Option-3_extra"


class SelectWithEmptyStringOptionNotRequired(StrEnum):
	_Empty = ""
	Option1 = "Option1"
	Option2 = "Option2"
	Option3 = "Option3"


class SelectWithEmptyStringOptionRequired(StrEnum):
	Option1 = "Option1"
	Option2 = "Option2"
	Option3 = "Option3"


class SelectWithoutEmptyStringOptionNotRequired(StrEnum):
	Option1 = "Option1"
	Option2 = "Option2"
	Option3 = "Option3"


class SelectWithoutEmptyStringOptionRequired(StrEnum):
	Option1 = "Option1"
	Option2 = "Option2"
	Option3 = "Option3"


class TypesExporterTestDoctypeStatus(StrEnum):
	Open = "Open"
	Closed = "Closed"
	Pending = "Pending"
