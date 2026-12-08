# Contributing

Issues and pull requests are welcome. For a change bigger than a small fix, open an issue first so we can agree on the approach.

## Setup

```bash
pip install -e ".[dev]"
```

## Checks

These run in CI on every pull request:

```bash
ruff check . && ruff format --check . && mypy
semgrep --metrics=off --test --config frappe_espresso/semgrep semgrep_tests
python scripts/check_semgrep_exclusions.py
```

A new Semgrep rule needs a test file in `semgrep_tests/` with `ruleid:` and `ok:` cases.

## Tests

The tests need a Frappe site, so they live in a small Frappe app, [`tests/espresso_test_app`](tests/espresso_test_app), with DocTypes made for testing. CI (`.github/workflows/tests.yml`) builds a bench for the first and latest releases of Frappe 15 and 16, installs frappe-espresso and the test app on a fresh site, and runs:

```bash
bench --site test.localhost run-tests --app espresso_test_app
```

To run them on your own bench:

1. `bench get-app --soft-link /path/to/frappe_espresso`
2. Link the test app into `apps/`, install it with `./env/bin/pip install -e apps/espresso_test_app`, and add `espresso_test_app` to `sites/apps.txt`. `bench get-app` only takes a repository root, so the test app is linked by hand.
3. `bench --site test.localhost install-app espresso_test_app`, which installs frappe-espresso first, since the test app lists it in `required_apps`.
4. `bench --site test.localhost set-config allow_tests true` and `bench set-config -g developer_mode 1`. The type exporter tests create DocTypes, which Frappe writes to disk only in developer mode.

The workflow shows each command.

Before opening a pull request, check that each new test fails when the behavior it covers is removed.

## Pull requests

- Title the pull request with its type: `feat:`, `fix:`, `update:` (an improvement to existing behavior), `docs:`, `ci:` or `chore:`, then what it does, for example `fix: handle hyphenated DocType names in the type exporter`.
- Add a line to the "Unreleased" section of [CHANGELOG.md](CHANGELOG.md) for any change users would notice.
- Update the README when behavior it describes changes.
