# frappe-espresso

Typed helpers for [Frappe](https://frappeframework.com): load, create and query documents as their own controller classes, and send emails that are logged as Communications.

This package is being extracted from an internal Frappe app. Until the first release it is not ready for use.

## Development

```bash
pip install -e ".[dev]"
```

```bash
ruff check . && ruff format --check . && mypy
```

## Tests

The tests need a Frappe site, so they live in a small Frappe app, [`tests/espresso_test_app`](tests/espresso_test_app), with DocTypes made for testing. CI (`.github/workflows/tests.yml`) builds a Frappe 15 bench, installs this package and the test app on a fresh site, and runs:

```bash
bench --site test.localhost run-tests --app espresso_test_app
```

To run them on an existing bench, link the test app into `apps/`, install both packages into the bench's virtualenv, add `espresso_test_app` to `sites/apps.txt`, then install the app on a test site with `allow_tests` set. The steps in the workflow show each command.

## License

MIT. See [LICENSE](LICENSE).
