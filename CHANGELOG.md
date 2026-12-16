# Changelog

## Unreleased

### Changed

- Renamed from frappe_espresso to Ristretto, so it isn't confused with Frappe's Espresso design system. To switch from 0.2.0:
  - Uninstall frappe_espresso from each site, remove it from the bench, then `bench get-app https://github.com/gaia-family/frappe_ristretto` and `bench --site <site> install-app frappe_ristretto`. It adds no DocTypes, so no data moves.
  - In `required_apps`, `"gaia-family/frappe_espresso"` becomes `"gaia-family/frappe_ristretto"`.
  - Imports: `import frappe_espresso as espresso` becomes `import frappe_ristretto as ristretto`.
  - Hooks: `espresso_export_types` becomes `ristretto_export_types`, and `espresso_tracking_base_url` becomes `ristretto_tracking_base_url`. The old names are ignored.
  - Semgrep: the `use-espresso-get-doc` rule is now `use-ristretto-get-doc`, and the rules are in `frappe_ristretto/semgrep/`.
  - Logs: the type exporter's warning is now `ristretto.types_export_failed`.

## 0.2.0 (December 15, 2026)

### Added

- The type exporter runs for an app that sets `espresso_export_types = True` in its `hooks.py`, once frappe_espresso is installed as an app. frappe_espresso registers the DocType hook itself, so apps no longer register the exporter in their own `doc_events`. Custom DocTypes are skipped.
- frappe_espresso installs as a Frappe app: `bench get-app https://github.com/gaia-family/frappe_espresso`, then `bench --site <site> install-app frappe_espresso`. Apps that use it list `gaia-family/frappe_espresso` in `required_apps`, so Frappe installs it first. Bench checks the supported Frappe versions, 15 and 16, from `[tool.bench.frappe-dependencies]`. It adds no DocTypes.
- `SendmailOptions` lists four more `frappe.sendmail` options, so type checkers accept them: `raw_html`, `add_css` and `wrapper` from Frappe 16, and `auto_submitted` from v15.128.0 and v16.61.0. The README lists the first release that has each option.
- `sendmail` checks its options against the installed `frappe.sendmail` before writing anything. An option the installed Frappe lacks raises `TypeError` naming the release that added it, instead of an "unexpected keyword argument" error from `frappe.sendmail` after the Communication was created.
- `sendmail` raises `TypeError` for `content`, `doctype` and `name`. `frappe.sendmail` takes them as older names for `message`, `reference_doctype` and `reference_name`, and uses them over those values, so passing one replaced the email body or the linked document that `sendmail` sets. Type checkers already rejected them.
- Tested on Frappe 16 as well as Frappe 15. CI runs the tests on the first and latest release of each: v15.0.0, v15.128.0, v16.0.0 and v16.61.0. The latest releases also run on Postgres.

### Changed

- The type exporter writes each Select Enum as a `StrEnum`, not `(str, Enum)`, so `str()` and f-strings give a member's value, `Open`, as they do for the string a loaded document holds, instead of `Status.Open`. An existing Enum file changes the next time its DocType is saved.
- The `avoid-frappe-get-all` and `avoid-frappe-sendmail` Semgrep rules no longer autofix. Rewriting `frappe.get_all` to `frappe.get_list` adds permission checks, so a background job or Guest request could get fewer rows. Rewriting `frappe.sendmail` to `espresso.sendmail` left the import and the required `sender` out, and kept `reference_doctype` and `reference_name`, which make `espresso.sendmail` raise. The rule messages now say what to change by hand.
- The `avoid-frappe-db-set-value` message gives the real differences: neither `frappe.db.set_value` nor `doc.db_set` validates or commits, but `db_set` updates the loaded document, runs its `on_change` hooks and raises `DoesNotExistError` for a missing document. It no longer recommends `update_modified=False`.
- The type exporter no longer runs ruff on the files it writes. When ruff was installed in the bench's environment, `ruff format` and `ruff check --fix` ran over the whole controller with the app's ruff settings, or ruff's defaults if it had none: they could delete imports, rewrite annotations and turn a tab-indented controller into a space-indented one. It now changes only its two generated blocks and writes the same files on every bench. Where ruff wasn't installed, its output is unchanged. The two blocks are wrapped in `# fmt: off` and `# fmt: on`, so formatting the file with ruff or Black leaves them as written, and the next export doesn't change them back.
- The type exporter only runs in developer mode, or with `frappe.flags.allow_doctype_export` set, and not while Frappe syncs DocTypes from their JSON files, as Frappe's own exporter does. Before, it skipped only `bench migrate`, so `bench install-app` rewrote the controller of every DocType it installed, even outside developer mode.
- The distribution is named `frappe_espresso`, the name bench gives the app's folder. pip treats `frappe-espresso` and `frappe_espresso` as the same name, so existing requirements still work.
- The package moved from `src/frappe_espresso` to `frappe_espresso` at the root of the repository, where bench looks for an app's `hooks.py`. The Semgrep rules are now at `frappe_espresso/semgrep`.
- `get_doc_or_none` no longer mutes all of Frappe's messages while it loads. For a missing document, it removes only the messages the failed load added, which include "not found", since a missing document isn't an error there. Other messages now reach the user as they do with `get_doc`: a user without read permission sees the permission error's message, which was hidden before.
- `sendmail`'s error for a blank sender says what Frappe would do without one, and `sender=None` now raises the same `ValueError` instead of `AttributeError`. The README explains why a sender is required.
- The Semgrep rules flag more untyped loaders and email calls. `use-espresso-get-doc` now also flags `frappe.get_last_doc`, `frappe.get_single` and `frappe.model.document.get_doc`, and `avoid-frappe-sendmail` flags `frappe.email.sendmail`. Projects using the rules may see new findings.
- `get_list_of_docs` and `get_single_doc` no longer take `fields`, and raise `TypeError` for `fields`, `as_list`, `pluck` and `run`. Both load whole documents by name, so `fields` never changed the result, and a query without `name` in its rows failed with a misleading "None not found" or an `AttributeError`. The options after `filters` are now keyword-only. Remove `fields=` from existing calls.
- `get_list_of_docs` loads the listed documents together, instead of with one `frappe.get_doc` call each. For every 1,000 documents (`BATCH_SIZE`) it runs one query for the documents and one per child table, so the number of queries no longer grows with each document. The documents are built as `frappe.get_doc` builds them, in the listed order. Virtual DocTypes are still loaded one at a time by their controller.

### Removed

- `set_tracking_base_url`. It set the tracking pixel's base URL for the whole process, so on a bench whose sites have different apps, one site's app could set it for every site the same worker served. Name a function in your app's `hooks.py` instead: `espresso_tracking_base_url = "my_app.mail.tracking_base_url"`. It's looked up for each site.

### Fixed

- `get_doc`, `get_doc_or_none` and `get_cached_doc` without a name load a Single by its own name, as `frappe.get_single` does. A Single whose values were only written with `frappe.db.set_single_value` loaded with `name` set to `None`, so `db_set` on it silently wrote nothing, and `get_cached_doc` cached that copy for `frappe.get_cached_doc` too.
- The type exporter writes into the DocType's own controller when another class overrides it through `override_doctype_class`. It wrote into the overriding class's file instead, possibly in another app. For a DocType with a Select field, its Enum import didn't resolve, so that file no longer imported. Child table types now name the child DocType's own class too.
- The type exporter handles DocType names with hyphens, such as "Pre-Check". It looked for the controller class with only the spaces removed, so it silently wrote no field types. A Select field with a generic name, such as `status`, got an Enum name with a hyphen in it, so the export failed.
- The type exporter writes types for `Geolocation`, `Icon` and `Signature` fields, as `str`. It left these fields out of the generated types before.
- The type exporter writes a valid Enum for any Select options. Some made the export fail or changed their value: keywords, leading digits, options with no letters or digits, quotes, backslashes, and an empty required Select. Options whose names came out the same, such as `In Progress` and `In-Progress`, kept only the last one; the others are now numbered (`InProgress2`), and the last keeps its name and value.
- The type exporter no longer imports a Select Enum under a name the controller already uses, such as its own `Priority` class or import. ruff reported the name as redefined (F811), type checkers rejected it, and an import of that name above the generated block was replaced by the Enum at runtime. The Enum is now imported under the controller's class name followed by its own (`NotePriority` in a `Note` controller).
- A failed type export no longer fails the DocType save. The exporter shows an alert, logs a warning and leaves the files as they were. Calling `TypeExporter.export_types()` directly raises `TypeExportError`.
- The first export into a controller works with an import or class line over several lines, an import below the class, or no imports. The exporter finds where to insert with Python's parser instead of matching lines. The imports block now goes above a `logger = ...` line, not below it.
- The Communication `sendmail` creates records the email's `cc`, `bcc` and attachments, as Frappe's own email composer does. It left them out before. Only `fname`/`fcontent` attachments are saved on it, as private Files.
- `sendmail` no longer adds `tracking_pixel` to the `args` dict the caller passed in. It sends a copy with the tracking pixel added, so a dict reused for several emails no longer carries the last email's pixel.
- When anything fails once the Communication exists, `sendmail` deletes it. A failure while saving its attachments or timeline links, such as an attachment over the size limit, left it behind before. The delete no longer leaves a copy in Deleted Document, and a failed delete is logged as a warning, not info. On Postgres the delete fails after a database error, but the transaction can then only roll back, so nothing is kept.

### Documentation

- The README opens with an example and says how to install it as a Frappe app. CONTRIBUTING.md covers setup, checks and running the tests; SECURITY.md says how to report a vulnerability. The package metadata adds the Beta status and links to the changelog and issues.
- The README explains `sendmail`'s read tracking: which emails carry the pixel, that its URL isn't signed, and how it relates to Frappe's own tracking pixel and `email_read_tracker_url`.
- The README explains which helpers check permissions. Skipping the check by default in `get_doc`, `get_doc_or_none`, `get_cached_doc` and `get_last_doc` is intended: it matches `frappe.get_doc`, `frappe.get_cached_doc` and `frappe.get_last_doc`. Earlier releases listed it as a known issue.

## 0.1.1

### Fixed

- `get_doc_or_none` restores `frappe.flags.mute_messages` to the caller's setting afterwards, instead of always turning it off.
- `sendmail`'s extra keyword arguments are typed by name, with the `SendmailOptions` TypedDict listing the `frappe.sendmail` parameters it passes through. They were typed `dict[str, Any]`, which rejected any value that wasn't a dict. Type checkers now accept those arguments, and reject unknown names, wrong types, and arguments `sendmail` sets itself, such as `reference_doctype`. The list follows Frappe v15.118.0: on earlier 15.x releases `x_priority`, `email_headers` and `redact_message_after_send` don't exist yet (they were added in v15.64.0, v15.72.0 and v15.116.0), and options added in Frappe 16, such as `raw_html`, aren't listed yet.
- The type exporter checks that the Enum file parses before writing anything. A Select option such as `1st` used to produce a `_types.py` that wasn't valid Python; the export now fails and leaves the controller and Enum file as they were, as it already did for a controller that wouldn't parse.
- With `ignore_permissions=False`, `get_doc` and `get_cached_doc` load the document first and then check that the user may read it, as Frappe's own APIs do. Loading by filters now raises `frappe.PermissionError` for a user without permission, instead of `AttributeError`. A missing document still raises `frappe.DoesNotExistError`.

### Known issues

These remain from 0.1.0, and the tests still pin each of them.

- `get_doc` and `get_cached_doc` skip permission checks unless the caller passes `ignore_permissions=False`.
- `get_list_of_docs` loads each document with its own query.
- When it creates a Communication, `sendmail` adds `tracking_pixel` to the `args` dict the caller passed in.

## 0.1.0

First release.

- **Document helpers:** `get_doc`, `get_doc_or_none`, `new_doc`, `get_cached_doc`, `get_last_doc`, `get_list_of_docs` and `get_single_doc` take a controller class and return typed instances. `get_single_doc` raises `MultipleMatchingRecords` when more than one document matches.
- **`sendmail`:** sends through `frappe.sendmail` and records the email as a Communication with timeline links and a tracking pixel. `set_tracking_base_url` sets the pixel's base URL.
- **Type exporter:** writes field types, Select Enums and `_doctype` into each DocType's controller when the DocType is saved.
- **Semgrep rules:** seven rules for apps that use the package.

Tested with Frappe v15.118.0 on Python 3.11.

### Known issues

The tests pin each of these, so a fix has to change its test on purpose.

- `get_doc` and `get_cached_doc` skip permission checks unless the caller passes `ignore_permissions=False`.
- With `ignore_permissions=False` and filters instead of a name, a user without permission gets `AttributeError` from `get_doc` instead of `frappe.PermissionError`.
- `get_doc_or_none` turns `frappe.flags.mute_messages` off afterwards, even if it was on before.
- `get_list_of_docs` loads each document with its own query.
- When it creates a Communication, `sendmail` adds `tracking_pixel` to the `args` dict the caller passed in.
- `sendmail` types its extra keyword arguments as `dict[str, Any]`, so type checkers reject extra arguments that aren't dicts, although they work at runtime.
- The type exporter checks that the generated controller parses but writes the Enum file without checking it. A Select option such as `1st` produces a `_types.py` that isn't valid Python.
