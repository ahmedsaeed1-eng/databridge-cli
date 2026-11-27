<p align="center"><img src="assets/logo.svg" width="110" alt="DataBridge CLI logo"></p>
<h1 align="center">DataBridge CLI</h1>
<p align="center"><strong>Simple, predictable local table operations from a terminal.</strong></p>

<p align="center">
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-22c55e" alt="MIT"></a>
  <img src="https://img.shields.io/badge/Runtime%20dependencies-0-0d9488" alt="Zero runtime dependencies">
  <img src="https://img.shields.io/badge/Version-0.1.0-6366f1" alt="Version 0.1.0">
</p>

DataBridge is a compact CSV/JSON toolkit that provides explicit, typed commands, predictable output and useful validation. It is written in Python using only the standard library at runtime. It works offline and is deliberately not a general-purpose application control framework.

## Quick start

Clone the repository and run from the checkout with Python 3.10 or later:

```sh
python -m databridge --help
python -m databridge validate examples/inventory.csv
python -m databridge summary examples/inventory.csv
python -m databridge convert examples/inventory.csv --to json
python -m databridge select examples/inventory.csv --column location --column item --to csv
python -m databridge markdown examples/inventory.csv
```

Optional installation with available setuptools/build dependencies: `python -m pip install .` then use `databridge` instead of `python -m databridge`. Running from checkout needs no package installation or network.

## Command reference

| Command | Function | Output |
|---|---|---|
| `validate` | Check UTF-8, table shape and supported scalar cells | JSON shape report |
| `summary` | Count rows, columns, missing values and field types | JSON summary |
| `convert --to csv/json` | Convert a complete table | CSV or JSON |
| `select --column NAME ... --to csv/json` | Select/reorder explicit columns | CSV or JSON |
| `markdown` | Escape values into a Markdown table | Markdown |

Conversion, selection and Markdown accept `--output PATH` (new file only) and `--dry-run`. Dry runs compute the output size without writing; validation reports data shape rather than schema or business-rule validity. Input format is inferred by extension or set by `--input-format csv/json`; `--delimiter` changes CSV parsing and CSV output delimiter.

Example dry run:

```sh
python -m databridge convert examples/inventory.csv --to json --output inventory.json --dry-run
```

Example output:

```json
{
  "valid": true,
  "dry_run": true,
  "rows": 3,
  "columns": ["item", "quantity", "location"],
  "output_bytes": 249,
  "writes": 0
}
```

The byte count varies with data; run the command for the exact count.

## Behavior and limitations

- Only UTF-8 regular input files and explicitly named output paths; no network, external commands or plugins.
- Maximum input 16 MiB, 100,000 rows, 256 columns; processing is in memory.
- CSV requires unique nonblank headers and uniform row width; all CSV data is text to preserve leading zeros and avoid accidental type coercion.
- JSON requires a nonempty array of records with matching keys and primitive scalar values; nested data, duplicate keys and nonfinite numbers are rejected.
- Conversion to CSV represents null as empty text and numbers/booleans as strings. A header-only CSV produces an empty JSON array that cannot be reimported with header metadata.
- Missing means null or empty string. Markdown line breaks become spaces; escaped text is not a rendered HTML guarantee. Treat data from untrusted sources as untrusted if opening in other applications, including spreadsheet programs.
- A supplied output path is created exclusively and cannot overwrite existing files. Input and output paths are explicit. There is no automatic discovery of personal files.
- Reports and errors are JSON; invalid data/I/O errors are sent to stderr with exit code 1. CLI argument errors use argparse and exit code 2.

## Development

```sh
python -m unittest discover -s tests -v
```

The tests exercise the parsers, Unicode, malformed records, selection, Markdown escaping, the real CLI, and non-overwriting dry runs. A CI workflow covers configured Python/OS combinations when enabled; only local results are asserted here.

## Acknowledgement

The idea of predictable command-oriented interfaces was inspired by [HKUDS/CLI-Anything](https://github.com/HKUDS/CLI-Anything). This independently written project uses no source code or assets from that repository and has a narrower local data scope. Original code and original logo are under the [MIT License](LICENSE).
