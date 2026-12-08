app_name = "espresso_test_app"
app_title = "Espresso Test App"
app_publisher = "Gaia Family"
app_description = "Frappe app used only to test frappe-espresso"
app_license = "MIT"

doc_events = {
    "DocType": {"on_update": "espresso_test_app.doc_events.doctype_on_update"},
}

export_python_type_annotations = False
