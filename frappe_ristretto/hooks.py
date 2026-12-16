app_name = "frappe_ristretto"
app_title = "Frappe Ristretto"
app_publisher = "Gaia Family"
app_description = "Typed document helpers and Communication-logged email for Frappe."
app_license = "MIT"

# Exports the types of each saved DocType whose app sets ristretto_export_types = True.
doc_events = {
    "DocType": {"on_update": "frappe_ristretto.types_exporter.export_types_if_enabled"},
}
