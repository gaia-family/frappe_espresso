# Ristretto

Typed helpers for [Frappe](https://frappeframework.com) apps. Load, create and query documents as their own controller classes, so type checkers and editors know each field's type:

```python
def days_until(day: datetime.date) -> int: ...


# With Frappe, the document is untyped, so nothing checks its fields.
note = frappe.get_doc("Note", "NOTE-0001")
days_until(note.title)  # fails only when it runs

# With Ristretto, it's a Note, whose fields the type exporter declares.
note = ristretto.get_doc(Note, "NOTE-0001")
days_until(note.title)  # mypy: Argument 1 to "days_until" has incompatible type "str"; expected "date"
```

It also has:

- a type exporter, which writes the field types into each DocType's controller when you save the DocType;
- `sendmail`, which records every email it sends as a Communication;
- Semgrep rules that flag untyped document loaders and a few risky Frappe calls.

Tested with the first and latest releases of Frappe 15 (v15.0.0 and v15.128.0, on Python 3.11) and Frappe 16 (v16.0.0 and v16.61.0, on Python 3.14), on MariaDB. The latest release of each is also tested on Postgres. MIT licensed.

Ristretto was called frappe_espresso until 0.3.0; the [changelog](CHANGELOG.md) says how to switch.

Status: beta. Releases follow semantic versioning. Until 1.0, a minor release can change the API; the [changelog](CHANGELOG.md) lists each such change under "Changed" or "Removed".

## Install

Ristretto is a Frappe app, `frappe_ristretto`. From your bench's folder:

```bash
bench get-app https://github.com/gaia-family/frappe_ristretto --branch v0.3.0
bench --site example.localhost install-app frappe_ristretto
```

Leave out `--branch` for the latest code on main.

An app that uses it lists it in its `hooks.py`, so installing that app installs Ristretto first:

```python
required_apps = ["gaia-family/frappe_ristretto"]
```

Frappe installs the app named after the slash. Write the organization too: before v15.99.0, Frappe looked up a bare app name on GitHub, under the frappe and erpnext organizations only, so `"frappe_ristretto"` alone fails to install on those releases.

Ristretto adds no DocTypes, so installing it changes nothing on the site's data.

## Usage

Each helper takes a DocType's controller class rather than the DocType's name, and returns an instance of that class, typed as such:

```python
import frappe_ristretto as ristretto

from my_app.my_module.doctype.note.note import Note
from my_app.my_module.doctype.settings.settings import Settings

note = ristretto.get_doc(Note, "NOTE-0001")  # typed as Note
note = ristretto.get_doc(Note, {"title": "Hello"})  # by filters
maybe = ristretto.get_doc_or_none(Note, "NOTE-0001")  # None if it doesn't exist
cached = ristretto.get_cached_doc(Note, "NOTE-0001")
settings = ristretto.get_doc(Settings)  # a Single, like frappe.get_single
draft = ristretto.new_doc(Note)  # unsaved
latest = ristretto.get_last_doc(Note, filters={"status": "Open"})  # most recently created
open_notes = ristretto.get_list_of_docs(Note, filters={"status": "Open"})  # full documents
# None or the one match; raises MultipleMatchingRecords if several match.
only = ristretto.get_single_doc(Note, filters={"title": "Hello"})
```

`get_list_of_docs` takes `order_by`, `limit_page_length`, `limit_start` and other `frappe.get_list` options by name, and loads the documents 1,000 per query. It refuses `fields`, `as_list`, `pluck` and `run`, since it loads each document by its name.

The controller class needs a `_doctype` attribute naming its DocType, such as `_doctype: str = "Note"`. The type exporter below writes it for you.

**Permissions** work as in Frappe, where server code is trusted and lists apply the user's permissions:

| Helper | Checks the user's read permission? |
|---|---|
| `get_doc`, `get_doc_or_none`, `get_cached_doc` | No, unless you pass `ignore_permissions=False` |
| `get_last_doc` | No |
| `get_list_of_docs`, `get_single_doc` | Yes, through `frappe.get_list`. Pass `ignore_permissions=True` to skip. |

With `ignore_permissions=False`, the document is loaded first and then checked, so a missing document raises `frappe.DoesNotExistError` and one the user may not read raises `frappe.PermissionError`. `get_doc_or_none` returns `None` only for a missing document. `get_cached_doc` checks on every call, including when the document comes from the cache. Saving still checks create and write permission, as in Frappe.

In code that loads a document for a user, such as a whitelisted method, pass `ignore_permissions=False`.

`sendmail` sends an email through `frappe.sendmail` and records it as a Communication on `reference_document`, with its `cc`, `bcc` and any `fname`/`fcontent` attachments, a tracking pixel and optional timeline links:

```python
ristretto.sendmail(
    recipients="user@example.com",
    sender="Example <noreply@example.com>",
    subject="Welcome",
    template="welcome",
    args={"name": "Ada"},
    reference_document=note,
)
```

**Why `sender` is required.** Frappe doesn't require a sender: it falls back to the logged-in user who triggered the email. For `sendmail`, that user, or Guest, would be recorded as the Communication's sender, while the email itself goes out from the Email Account's default address, so the record wouldn't match what was sent. When Frappe sends through a Communication instead (the "New Email" dialog, or `make(send_email=True)`), the email goes out under that user's own name and address, exposing a staff member's personal details to the recipient. Requiring an explicit sender rules out both, so a blank or missing `sender` raises `ValueError`.

**When sending fails.** If anything fails once the Communication exists, such as an attachment over the size limit or the send itself, `sendmail` deletes the Communication, with its timeline links and attachment Files, and re-raises the error.

**Read tracking.** When `sendmail` creates a Communication, it passes the template a `tracking_pixel` URL. Your template shows it as an image, for example `{% if tracking_pixel %}<img src="{{ tracking_pixel }}" />{% endif %}`. When the recipient's mail client loads the image, Frappe's `mark_email_as_seen` endpoint marks the Communication as read. Some things to know:

- The pixel is only in emails sent with a `template` that shows it. An email sent with a plain `message`, or with `add_communication=False`, has none.
- The URL points at Frappe's site URL. To use another base URL, such as `https://example.com`, name a function that returns it in your app's `hooks.py`: `ristretto_tracking_base_url = "my_app.mail.tracking_base_url"`. It's looked up for the site sending the email and called for each email, so on a bench whose sites have different apps, each site uses its own. If several installed apps set it, the one installed last wins.
- The URL isn't signed: anyone who knows a Communication's name could mark it as read. Frappe's own pixel works the same way.
- Frappe has its own pixel for the same endpoint. It's added when the sending Email Account has "Track Email Status" on, and only where the email has Frappe's standard footer. If both are in one email, both mark the same Communication, which is harmless.
- Frappe's `email_read_tracker_url` option is something else. It points the pixel at your own endpoint, with signed parameters, and doesn't mark the Communication.

Other keyword arguments, such as `reply_to` or `send_after`, are passed to `frappe.sendmail` unchanged. `SendmailOptions` lists them with their types, so type checkers can catch misspelled names and wrong types. It follows the latest tested releases, Frappe v15.128.0 and v16.61.0. Type checkers can't tell which Frappe version you have, so some listed options don't exist in earlier releases. Passing one there raises `TypeError` before anything is written, naming the release that added it, for example `sendmail option 'raw_html' needs Frappe v16.0.0 or later; this site runs Frappe 15.128.0`:

| Option | First Frappe 15 release | First Frappe 16 release |
|---|---|---|
| `x_priority` | v15.64.0 | v16.0.0 |
| `email_headers` | v15.72.0 | v16.0.0 |
| `redact_message_after_send` | v15.116.0 | v16.28.0 |
| `auto_submitted` | v15.128.0 | v16.61.0 |
| `raw_html`, `add_css` | none | v16.0.0 |
| `wrapper` | none | v16.50.0 |

`sendmail` also refuses `content`, `doctype` and `name`. `frappe.sendmail` takes them as older names for `message`, `reference_doctype` and `reference_name` and would use them over the values `sendmail` sets; pass `message` or `reference_document` instead.

## Type exporter

`frappe_ristretto.types_exporter` writes a typed block into a DocType's controller each time the DocType is saved: a type for every field, an Enum for each Select field (in a `<doctype>_types.py` file next to the controller), and the `_doctype` attribute the document helpers need.

To turn it on for your app's DocTypes, install Ristretto as an app and set this in your app's `hooks.py`:

```python
ristretto_export_types = True
```

Ristretto registers the DocType hook itself, so it runs for every DocType saved on the site, and exports the types only for DocTypes whose app sets `ristretto_export_types`. It skips custom DocTypes, which have no controller file. When an app replaces a controller through `override_doctype_class`, the types still go into the DocType's own controller.

If your `hooks.py` sets `export_python_type_annotations = True`, remove it or set it to `False`. That setting turns on Frappe's own type export, which writes the same `# begin: auto-generated types` block in the controller, so the two exporters would overwrite each other. Apps made with `bench new-app` leave it off.

Like Frappe's own exporter, it only runs in developer mode (or with `frappe.flags.allow_doctype_export` set), and not while Frappe syncs DocTypes from their JSON files, as `bench install-app`, `bench migrate` and `reload_doc` do. It writes the generated code in the controller's own indentation and changes nothing outside its two marked blocks; formatting the rest of the file is left to the app's own tools. The blocks are wrapped in `# fmt: off` and `# fmt: on`, so ruff and Black leave them as written.

Each Select option becomes an Enum member whose value is the option as written. The member's name is the option without spaces or punctuation, with numbers spelled out: `Option 1` becomes `OptionOne`. A name that would start with a digit gets a leading underscore (`1st` becomes `_1st`), a Python keyword gets a trailing one (`None_`), and an option with nothing left is named `Option`. Options whose names come out the same are numbered, and the last one keeps the plain name: `In Progress` and `In-Progress` become `InProgress2` and `InProgress`. The empty option of a Select field that isn't required is `_Empty`.

When the controller already uses an Enum's name, such as its own `Priority` class or import, the Enum is imported under the controller's class name followed by its own (`NotePriority` in a `Note` controller), numbered if that's taken too, and the field is typed with that name.

Each Enum is a `StrEnum`: a member equals and prints as its option. The field is typed as the Enum, but a document loaded from the database holds the option as a plain string, so compare the field with `==`, `in` or `match`, not `is`, and don't call `.value` on it.

If the exporter can't write valid code, it shows an alert, logs a warning and leaves the controller and the Enum file as they were. The DocType still saves.

## Lint rules

`frappe_ristretto/semgrep/` holds Semgrep rules for apps that use this package:

| Rule | Flags |
| --- | --- |
| `use-ristretto-get-doc` | `frappe.get_doc` (also as `frappe.model.document.get_doc`), `frappe.get_cached_doc`, `frappe.new_doc`, `frappe.get_last_doc` and `frappe.get_single`; use the typed helpers instead |
| `document-doctype-string-enforcement` | A `Document` subclass without a string `_doctype` |
| `avoid-frappe-sendmail` | `frappe.sendmail` and `frappe.email.sendmail`; use `ristretto.sendmail` |
| `global-imports-must-end-with-noqa` | An import in the type exporter's generated imports block without `# noqa` |
| `avoid-frappe-get-all` | `frappe.get_all`, which skips user permissions |
| `avoid-frappe-db-commit` | `frappe.db.commit`, which ends the transaction early |
| `avoid-frappe-db-set-value` | `frappe.db.set_value`, which skips the document's `on_change` hooks |

Run them against your app:

```bash
semgrep --config "$(python -c "import importlib.util, pathlib; print(pathlib.Path(importlib.util.find_spec('frappe_ristretto').origin).parent / 'semgrep')")" .
```

This finds the rules without importing the package, so it works in a lint job that doesn't have Frappe installed.

Some rules skip `patches/`, `commands/` and test files. Semgrep skips `tests/` folders by default unless your project has its own `.semgrepignore`.

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) explains how to set up and run the tests. To report a security problem, see [SECURITY.md](SECURITY.md).

## License

MIT. See [LICENSE](LICENSE).
