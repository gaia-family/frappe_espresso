"""Tests that frappe_ristretto installs as a Frappe app."""

import frappe
from frappe.tests.utils import FrappeTestCase


class TestApp(FrappeTestCase):  # type: ignore[misc] # Class cannot subclass "FrappeTestCase" (has type "Any")
    def test_frappe_ristretto_is_installed_on_the_site(self) -> None:
        # The test app lists gaia-family/frappe_ristretto in required_apps, as apps that use it should, so
        # installing the test app on a new site installs frappe_ristretto first.
        self.assertIn("frappe_ristretto", frappe.get_installed_apps())

    def test_hooks_are_read_from_the_package(self) -> None:
        self.assertEqual(frappe.get_hooks("app_title", app_name="frappe_ristretto"), ["Frappe Ristretto"])
