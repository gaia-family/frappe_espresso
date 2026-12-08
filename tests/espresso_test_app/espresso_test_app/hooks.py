app_name = "espresso_test_app"
app_title = "Espresso Test App"
app_publisher = "Gaia Family"
app_description = "Frappe app used only to test frappe-espresso"
app_license = "MIT"
# Frappe installs the app named after the slash. Before v15.99.0, it looked up a name without
# a slash on GitHub, under the frappe and erpnext organizations only.
required_apps = ["gaia-family/frappe_espresso"]

doc_events = {
    "DocType": {"on_update": "espresso_test_app.doc_events.doctype_on_update"},
}

export_python_type_annotations = False
