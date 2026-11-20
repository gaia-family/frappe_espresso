from typing import Any


def get_doctype_metadata(name: str, module: str) -> dict[str, Any]:
    return {
        "doctype": "DocType",
        "name": name,       # The actual DocType name
        "module": module,         # The module where this DocType will reside
        "custom": 0,                       # 0 means it's a standard DocType (as opposed to "Custom Field" additions)
        "autoname": "field:my_field_name", # Optional: how the name/ID is generated
        "fields": [
            {
                "label": "My Field Name",
                "fieldname": "my_field_name",
                "fieldtype": "Data",
                "reqd": 1,                 # Whether this field is required
                "in_list_view": 1          # Show in list view if you want
            },
            {
                "label": "Description",
                "fieldname": "description",
                "fieldtype": "Text",
                "reqd": 0
            },
            {
                "label": "Status",
                "fieldname": "status",
                "fieldtype": "Select",
                "options": "\n".join(["Open", "Closed", "Pending"]),
                "reqd": 1
            },
            {
                "label": "Field with a Complex Name",
                "fieldname": "complex_name",
                "fieldtype": "Select",
                "options": "\n".join(["Option1", "Option2", "Option3"]),
                "reqd": 0
            },
            {
                "label": "Field with an empty string as an option (required)",
                "fieldname": "select_with_empty_string_option_required",
                "fieldtype": "Select",
                "options": "\n".join(["", "Option1", "Option2", "Option3"]),
                "reqd": 1
            },
            {
                "label": "Field with an empty string as an option (not required)",
                "fieldname": "select_with_empty_string_option_not_required",
                "fieldtype": "Select",
                "options": "\n".join(["", "Option1", "Option2", "Option3"]),
                "reqd": 0
            },
            {
                "label": "Field without empty string as an option (required)",
                "fieldname": "select_without_empty_string_option_required",
                "fieldtype": "Select",
                "options": "\n".join(["Option1", "Option2", "Option3"]),
                "reqd": 1
            },
            {
                #FIXME: This is not handled correctly by the types exporter currently.
                "label": "Field without empty string as an option (not required)",
                "fieldname": "select_without_empty_string_option_not_required",
                "fieldtype": "Select",
                "options": "\n".join(["Option1", "Option2", "Option3"]),
                "reqd": 0
            },
            {
                "label": "Field with an - and _ as an option",
                "fieldname": "select_with_dash_and_underscore_option",
                "fieldtype": "Select",
                "options": "\n".join(["Option-1", "Option_2", "Option-3_extra"]),
                "reqd": 0
            },
            {
                "label": "Completion",
                "fieldname": "completion",
                "fieldtype": "Percent",
                "reqd": 0
            },
            {
                "label": "Budget",
                "fieldname": "budget",
                "fieldtype": "Currency",
                "reqd": 0
            },
            {
                "label": "Start Date",
                "fieldname": "start_date",
                "fieldtype": "Date",
                "reqd": 0
            },
            {
                "label": "End DateTime",
                "fieldname": "end_datetime",
                "fieldtype": "Datetime",
                "reqd": 0
            },
            {
                "label": "Priority",
                "fieldname": "priority",
                "fieldtype": "Int",
                "reqd": 0
            }
        ],
        "permissions": [
            {
                "role": "System Manager",
                "read": 1,
                "write": 1,
                "create": 1,
                "delete": 1
            }
        ],
        # Additional Doctype properties
        "is_submittable": 0,
        "istable": 0,
        "editable_grid": 0,
    }
