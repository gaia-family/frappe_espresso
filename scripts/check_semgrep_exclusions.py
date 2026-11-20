"""Check that the Semgrep rules skip the paths they exclude.

`semgrep --test` can't check `paths.exclude`, so this builds a small tree in a temporary
directory, scans it with the rules, and compares the findings with what is expected. Each
excluded file also holds a `frappe.db.commit()`, which no rule excludes: if Semgrep skipped
a whole file for some other reason, that expected finding would be missing and the check
fails instead of passing by accident.
"""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

RULES_DIR = Path(__file__).resolve().parent.parent / "src" / "frappe_espresso" / "semgrep"

EXCLUDED_VIOLATIONS = {
    # path: (source, rules that must not fire there)
    "app/patches/v1/fix_notes.py": (
        "use-espresso-get-doc",
        "document-doctype-string-enforcement",
        "avoid-frappe-get-all",
    ),
    "app/commands/notes.py": (
        "use-espresso-get-doc",
        "document-doctype-string-enforcement",
        "avoid-frappe-get-all",
    ),
    "app/tests/helpers.py": ("document-doctype-string-enforcement",),
    "app/doctype/note/test_note.py": ("document-doctype-string-enforcement", "avoid-frappe-get-all"),
}

SOURCE = """\
import frappe
from frappe.model.document import Document


class MissingDoctype(Document):
    pass


frappe.get_doc("Note", "note-1")
frappe.get_all("Note")
frappe.db.commit()
"""


def main() -> int:
    with tempfile.TemporaryDirectory() as root:
        # An empty .semgrepignore turns off Semgrep's default ignore list, which skips
        # tests/ folders and would hide whether the rules' own exclusions work.
        (Path(root) / ".semgrepignore").write_text("")
        for relative_path in EXCLUDED_VIOLATIONS:
            path = Path(root) / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(SOURCE)

        result = subprocess.run(
            ["semgrep", "scan", "--metrics=off", "--quiet", "--json", "--config", str(RULES_DIR), "."],
            capture_output=True,
            text=True,
            cwd=root,
        )
        output = json.loads(result.stdout)
        found = {(r["path"], r["check_id"].rsplit(".", 1)[-1]) for r in output["results"]}

    failures = []
    for relative_path, excluded_rules in EXCLUDED_VIOLATIONS.items():
        if (relative_path, "avoid-frappe-db-commit") not in found:
            failures.append(f"{relative_path}: not scanned (expected avoid-frappe-db-commit)")
        for rule in excluded_rules:
            if (relative_path, rule) in found:
                failures.append(f"{relative_path}: {rule} fired but should be excluded")

    for failure in failures:
        print(failure)
    print("OK" if not failures else f"{len(failures)} problem(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
