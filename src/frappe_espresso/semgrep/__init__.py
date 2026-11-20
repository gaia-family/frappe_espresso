"""Semgrep rules for Frappe apps that use frappe_espresso.

Run them with `semgrep --config` pointed at `RULES_DIR`.
"""

from pathlib import Path
from typing import Final

RULES_DIR: Final = Path(__file__).parent
