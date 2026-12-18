# SCR_screenshots

The official screenshot renaming tool for Scrinium.

## Status

Version 1.0.0 is the first release candidate. The package lives in
`screenshots/` and can be packed as `screenshots.tool`; there is no published
release yet, so the catalogue row comes with the release.

## What it does

Screenshots arrive with names like `Screenshot 2026-12-12 at 14.31.05.png`.
This tool renames every image in the configured folder to

```
YYYY-MM-DD_HH-MM-SS_label.ext
```

* date and time come from the file's modification time (local time)
* `label` is the first readable text line of the screenshot, read locally with
  `tesseract` when it is installed and OCR is enabled; without OCR the label
  is `screenshot`
* names that already follow the scheme are skipped, so a second run changes
  nothing
* every run is planned before anything is renamed, written to a journal and
  can be undone with one click or `action=<run_id>`

The tool reads the image, moves nothing outside the folder and never uses the
network. The OCR label is a heuristic for the window title or app name; it is
not a real window title lookup.

## Settings and console

Settings live in `<config dir>/tools/screenshots.json`:

| setting | default | meaning |
| --- | --- | --- |
| `folder` | empty | screenshots folder; empty means `~/Pictures/Screenshots` |
| `ocr` | `true` | use `tesseract` for the label when it is on `PATH` |

```
scrinium tool screenshots
scrinium tool screenshots folder=/home/me/Pictures/Screenshots ocr=true
scrinium run screenshots dry
scrinium run screenshots
scrinium run screenshots action=20261218-163814
scrinium tool screenshots history
```

## Install

1. Download `screenshots.tool` from the latest release of this repo.
2. Open Scrinium, go to Settings, Tools, add tool, and pick the file.

## Layout

```
screenshots/               the tool itself, packable as a .tool file
  tool.json                manifest: id, name, version, author, source
  __init__.py              tool contract: NAME, SETTINGS, check(), start(), preview(), run_action()
  logic/rules.py           scanning, OCR label, planning, apply, undo, journal
  language/en.py           English display texts
  language/de.py           German display texts
tests/                     pytest suite for naming, idempotence and undo
```

## Requirements

* Scrinium, any version that knows the `.tool` package format and per-tool texts
* Python 3.11 or newer
* optional: `tesseract` on `PATH` for labels (without it the label stays `screenshot`)

## Development

Run the tool's own tests from this folder (they need pytest and no Scrinium
checkout):

```
python -m pytest tests -q
```

Pack the tool:

```python
from scrinium import package
package.pack("screenshots", "screenshots.tool", version="1.0.0")
```

## License

GNU Affero General Public License v3.0 (AGPL-3.0), see [LICENSE](LICENSE).
Copyright (c) 2026 Justin Case.
