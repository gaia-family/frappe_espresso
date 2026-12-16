from typing import Final, TypedDict


class FieldTypeConf(TypedDict, total=False):
    type: str
    import_stmt: str | None
    type_check_only: bool | None


TYPES_DICT: Final[dict[str, FieldTypeConf]] = {
    "Data": {"type": "str"},
    "Text": {"type": "str"},
    "Autocomplete": {"type": "str"},
    "Attach": {"type": "str"},
    "AttachImage": {"type": "str"},
    "Barcode": {"type": "str"},
    "Check": {"type": "int"},
    "Code": {"type": "str"},
    "Color": {"type": "str"},
    "Currency": {"type": "float"},
    "Date": {"type": "str | date", "import_stmt": "from datetime import date", "type_check_only": False},
    "Datetime": {
        "type": "str | datetime",
        "import_stmt": "from datetime import datetime",
        "type_check_only": False,
    },
    "Duration": {"type": "int"},
    "DynamicLink": {"type": "str"},
    "Float": {"type": "float"},
    "Geolocation": {"type": "str"},
    "HTMLEditor": {"type": "str"},
    "Icon": {"type": "str"},
    "Int": {"type": "int"},
    "JSON": {"type": "str"},
    "Link": {"type": "str"},
    "LongText": {"type": "str"},
    "MarkdownEditor": {"type": "str"},
    "Password": {"type": "str"},
    "Percent": {"type": "float"},
    "Phone": {"type": "str"},
    "ReadOnly": {"type": "str"},
    "Rating": {"type": "float"},
    "Select": {"type": "Enum", "import_stmt": "from enum import Enum", "type_check_only": False},
    "Signature": {"type": "str"},
    "SmallText": {"type": "str"},
    "TextEditor": {"type": "str"},
    "Time": {"type": "str | time", "import_stmt": "from datetime import time", "type_check_only": False},
    "Table": {"type": "list"},
    "TableMultiSelect": {"type": "list"},
}


NON_NULLABLE_TYPES: Final[frozenset[str]] = frozenset(
    (
        "Check",
        "Currency",
        "Float",
        "Int",
        "Percent",
        "Rating",
        "Select",
        "Table",
        "Table MultiSelect",
    )
)
