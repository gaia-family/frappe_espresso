from typing import Any


def get_doctype_metadata(name: str, module: str, linked_doctype: str) -> dict[str, Any]:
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
                "label": "Linked Document",
                "fieldname": "linked_document",
                "fieldtype": "Link",
                "options": linked_doctype,       # The DocType to which this field links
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
