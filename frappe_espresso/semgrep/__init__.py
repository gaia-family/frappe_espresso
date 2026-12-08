"""Semgrep rules for Frappe apps that use frappe_espresso.

Run them with `semgrep --config` pointed at this folder. Importing this module imports
frappe_espresso and so needs Frappe installed; the README shows how to find the folder
without importing anything, for lint jobs that don't have Frappe.
"""

from pathlib import Path
from typing import Final

RULES_DIR: Final = Path(__file__).parent
