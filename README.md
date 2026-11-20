# frappe-espresso

Typed helpers for [Frappe](https://frappeframework.com): load, create and query documents as their own controller classes, and send emails that are logged as Communications.

It is not ready for use until the first release.

## Development

```bash
pip install -e ".[dev]"
```

```bash
ruff check . && ruff format --check . && mypy
semgrep --metrics=off --test --config src/frappe_espresso/semgrep semgrep_tests
python scripts/check_semgrep_exclusions.py
```

## Type exporter

`frappe_espresso.types_exporter` writes a typed block into a DocType's controller each time the DocType is saved: a type for every field, an Enum for each Select field (in a `<doctype>_types.py` file next to the controller), and the `_doctype` attribute the document helpers need. To use it, register the hook and turn off Frappe's own type export in your app's `hooks.py`:

```python
doc_events = {
    "DocType": {"on_update": "frappe_espresso.types_exporter.doctype_on_update"},
}

export_python_type_annotations = False
```

The exporter skips `bench migrate`. It formats the files it writes with ruff when ruff is installed in the bench's environment, and logs a warning otherwise.

## Lint rules

`frappe_espresso/semgrep/` holds Semgrep rules for apps that use this package:

| Rule | Flags |
| --- | --- |
| `use-espresso-get-doc` | `frappe.get_doc`, `frappe.get_cached_doc` and `frappe.new_doc`; use the typed helpers instead |
| `document-doctype-string-enforcement` | A `Document` subclass without a string `_doctype` |
| `avoid-frappe-sendmail` | `frappe.sendmail`; use `espresso.sendmail` (autofix available) |
| `global-imports-must-end-with-noqa` | An import in the type exporter's generated imports block without `# noqa` |
| `avoid-frappe-get-all` | `frappe.get_all`, which skips user permissions (autofix to `frappe.get_list`) |
| `avoid-frappe-db-commit` | `frappe.db.commit`, which ends the transaction early |
| `avoid-frappe-db-set-value` | `frappe.db.set_value`, which writes the column directly |

Run them against your app:

```bash
semgrep --config "$(python -c "import importlib.util, pathlib; print(pathlib.Path(importlib.util.find_spec('frappe_espresso').origin).parent / 'semgrep')")" .
```

This finds the rules without importing the package, so it works in a lint job that doesn't have Frappe installed.

Some rules skip `patches/`, `commands/` and test files. Semgrep skips `tests/` folders by default unless your project has its own `.semgrepignore`.

## Tests

The tests need a Frappe site, so they live in a small Frappe app, [`tests/espresso_test_app`](tests/espresso_test_app), with DocTypes made for testing. CI (`.github/workflows/tests.yml`) builds a Frappe 15 bench, installs this package and the test app on a fresh site, and runs:

```bash
bench --site test.localhost run-tests --app espresso_test_app
```

To run them on an existing bench, link the test app into `apps/`, install both packages into the bench's virtualenv, add `espresso_test_app` to `sites/apps.txt`, then install the app on a test site with `allow_tests` set and turn on `developer_mode` (the type exporter tests create DocTypes). The steps in the workflow show each command.

## License

MIT. See [LICENSE](LICENSE).
