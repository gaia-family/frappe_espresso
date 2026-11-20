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

## License

MIT. See [LICENSE](LICENSE).
