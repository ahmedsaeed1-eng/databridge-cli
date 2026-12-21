"""Command-line front end: explicit paths, no external programs or services."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .core import (
    DataError,
    parse_csv,
    parse_json,
    read_stream,
    read_text,
    render_csv,
    render_json,
    render_markdown,
    select,
    summarize,
    validate_delimiter,
)


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        prog="databridge", description="Local CSV and JSON table tools"
    )
    root.add_argument("--version", action="version", version=__version__)
    sub = root.add_subparsers(dest="command", required=True)
    for name, desc in (
        ("validate", "Validate input and report shape"),
        ("summary", "Report column types and missing values"),
        ("convert", "Convert a table to CSV or JSON"),
        ("select", "Select and reorder named columns"),
        ("markdown", "Export a Markdown table"),
    ):
        cmd = sub.add_parser(name, help=desc)
        cmd.add_argument("input", type=Path, help="Input file or - for stdin")
        cmd.add_argument(
            "--input-format",
            choices=("csv", "json"),
            help="Override filename inference",
        )
        cmd.add_argument(
            "--delimiter",
            default=",",
            help="Single-character CSV delimiter (default comma)",
        )
        if name in ("convert", "select", "markdown"):
            cmd.add_argument(
                "-o", "--output", type=Path, help="Write a new file instead of stdout"
            )
            cmd.add_argument(
                "--dry-run",
                action="store_true",
                help="Validate and show output size without writing",
            )
        if name in ("convert", "select"):
            cmd.add_argument("--to", choices=("csv", "json"), required=True)
        if name == "select":
            cmd.add_argument(
                "--column",
                action="append",
                required=True,
                help="Exact column name; repeat to reorder",
            )
    return root


def _json(value: Any, stream: Any = sys.stdout) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), file=stream)


def write_new(path: Path, content: str) -> None:
    """Exclusive creation; never overwrite or silently follow an existing symlink."""
    if path.exists() or path.is_symlink():
        raise DataError("output already exists; choose a new path")
    if not path.parent.is_dir():
        raise DataError("output directory does not exist")
    # 'x' also protects from a concurrent creation between check and open.
    with path.open("x", encoding="utf-8", newline="") as stream:
        stream.write(content)


def main(argv: list[str] | None = None) -> int:
    # Machine-readable files and pipe output are UTF-8 across operating systems.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser().parse_args(argv)
    try:
        validate_delimiter(args.delimiter)
        fmt = args.input_format or args.input.suffix.lower().lstrip(".")
        if fmt not in ("csv", "json"):
            raise DataError("unknown input format; use --input-format")
        raw = (
            read_stream(sys.stdin.buffer)
            if args.input == Path("-")
            else read_text(args.input)
        )
        table = parse_csv(raw, args.delimiter) if fmt == "csv" else parse_json(raw)
        if args.command == "validate":
            _json(
                {"valid": True, "rows": len(table.rows), "columns": list(table.columns)}
            )
            return 0
        if args.command == "summary":
            _json(summarize(table))
            return 0
        if args.command == "select":
            table = select(table, args.column)
        if args.command == "markdown":
            content = render_markdown(table)
        elif args.to == "csv":
            content = render_csv(table, args.delimiter)
        else:
            content = render_json(table)
        if args.dry_run:
            if args.output and (args.output.exists() or args.output.is_symlink()):
                raise DataError("output already exists; choose a new path")
            if args.output and not args.output.parent.is_dir():
                raise DataError("output directory does not exist")
            _json(
                {
                    "valid": True,
                    "dry_run": True,
                    "rows": len(table.rows),
                    "columns": list(table.columns),
                    "output_bytes": len(content.encode("utf-8")),
                    "writes": 0,
                }
            )
        elif args.output:
            write_new(args.output, content)
            _json(
                {
                    "written": True,
                    "rows": len(table.rows),
                    "output_bytes": len(content.encode("utf-8")),
                }
            )
        else:
            sys.stdout.write(content)
        return 0
    except (DataError, OSError, UnicodeError, ValueError) as exc:
        _json({"error": str(exc)}, sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
