app_name = "frappe_espresso"
app_title = "Frappe Espresso"
app_publisher = "Gaia Family"
app_description = "Typed document helpers and Communication-logged email for Frappe."
app_license = "MIT"

# Exports the types of each saved DocType whose app sets espresso_export_types = True.
doc_events = {
    "DocType": {"on_update": "frappe_espresso.types_exporter.export_types_if_enabled"},
}
