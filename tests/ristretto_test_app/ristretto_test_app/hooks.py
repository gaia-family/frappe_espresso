app_name = "ristretto_test_app"
app_title = "Ristretto Test App"
app_publisher = "Gaia Family"
app_description = "Frappe app used only to test frappe_ristretto"
app_license = "MIT"
# Frappe installs the app named after the slash. Before v15.99.0, it looked up a name without
# a slash on GitHub, under the frappe and erpnext organizations only.
required_apps = ["gaia-family/frappe_ristretto"]

ristretto_export_types = True

export_python_type_annotations = False
