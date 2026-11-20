# This file is auto-generated. Do not modify anything in this file.

from enum import Enum


class ComplexName(str, Enum):
	Option1 = "Option1"
	Option2 = "Option2"
	Option3 = "Option3"


class SelectWithDashAndUnderscoreOption(str, Enum):
	Option1 = "Option-1"
	Option2 = "Option_2"
	Option3extra = "Option-3_extra"


class SelectWithEmptyStringOptionNotRequired(str, Enum):
	_Empty = ""
	Option1 = "Option1"
	Option2 = "Option2"
	Option3 = "Option3"


class SelectWithEmptyStringOptionRequired(str, Enum):
	Option1 = "Option1"
	Option2 = "Option2"
	Option3 = "Option3"


class SelectWithoutEmptyStringOptionNotRequired(str, Enum):
	Option1 = "Option1"
	Option2 = "Option2"
	Option3 = "Option3"


class SelectWithoutEmptyStringOptionRequired(str, Enum):
	Option1 = "Option1"
	Option2 = "Option2"
	Option3 = "Option3"


class TypesExporterTestDoctypeStatus(str, Enum):
	Open = "Open"
	Closed = "Closed"
	Pending = "Pending"
