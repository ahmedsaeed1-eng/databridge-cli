"""Strict, bounded CSV/JSON table input and deterministic transformations."""

from __future__ import annotations

import csv
import io
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO

MAX_BYTES = 16 * 1024 * 1024
MAX_ROWS = 100_000
MAX_COLS = 256


class DataError(ValueError):
    """Input is not a supported, well-formed table."""


Scalar = str | int | float | bool | None


def validate_delimiter(delimiter: str) -> None:
    if len(delimiter) != 1 or delimiter in '\r\n\0"':
        raise DataError(
            "delimiter must be a single non-newline character other than the quote character"
        )
    _utf8(delimiter)


def _utf8(value: str) -> int:
    try:
        return len(value.encode("utf-8"))
    except UnicodeEncodeError as exc:
        raise DataError("table text must be valid UTF-8") from exc


def _bounded_text(content: str) -> None:
    if len(content) > MAX_BYTES or _utf8(content) > MAX_BYTES:
        raise DataError(f"input exceeds {MAX_BYTES} bytes")


@dataclass(frozen=True)
class Table:
    columns: tuple[str, ...]
    rows: tuple[tuple[Scalar, ...], ...]

    def __post_init__(self) -> None:
        if not self.columns or len(self.columns) > MAX_COLS:
            raise DataError(f"expected 1–{MAX_COLS} columns")
        if any(not isinstance(c, str) or not c.strip() for c in self.columns):
            raise DataError("columns must be non-empty strings")
        for column in self.columns:
            _utf8(column)
        if len(set(self.columns)) != len(self.columns):
            raise DataError("duplicate column names")
        if len(self.rows) > MAX_ROWS:
            raise DataError(f"input exceeds {MAX_ROWS} rows")
        for i, row in enumerate(self.rows, 1):
            if len(row) != len(self.columns):
                raise DataError(f"row {i} does not match the header width")
            for cell in row:
                if cell is not None and not isinstance(cell, (str, int, float, bool)):
                    raise DataError(f"row {i} contains a nested/non-scalar value")
                if isinstance(cell, str):
                    _utf8(cell)
                if isinstance(cell, float) and not math.isfinite(cell):
                    raise DataError(f"row {i} contains a non-finite number")

    def records(self) -> list[dict[str, Scalar]]:
        return [dict(zip(self.columns, row)) for row in self.rows]


def read_text(path: Path) -> str:
    if not path.is_file():
        raise DataError("input must be an existing regular file")
    with path.open("rb") as source:
        return read_stream(source)


def read_stream(source: BinaryIO) -> str:
    data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise DataError(f"input exceeds {MAX_BYTES} bytes")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DataError("input must be UTF-8") from exc


def parse_csv(content: str, delimiter: str = ",") -> Table:
    validate_delimiter(delimiter)
    _bounded_text(content)
    try:
        reader = csv.reader(
            io.StringIO(content, newline=""), delimiter=delimiter, strict=True
        )
        columns = tuple(next(reader, ()))
        if not columns or len(columns) > MAX_COLS:
            raise DataError(f"expected 1–{MAX_COLS} columns")
        rows = []
        for row in reader:
            if len(rows) >= MAX_ROWS:
                raise DataError(f"input exceeds {MAX_ROWS} rows")
            if len(row) != len(columns):
                raise DataError(f"row {len(rows)+1} does not match the header width")
            rows.append(tuple(row))
        return Table(columns, tuple(rows))
    except csv.Error as exc:
        raise DataError(f"invalid CSV: {exc}") from exc


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DataError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _constant(value: str) -> Any:
    raise DataError(f"non-finite JSON constant: {value}")


def parse_json(content: str) -> Table:
    _bounded_text(content)
    try:
        data = json.loads(content, object_pairs_hook=_object, parse_constant=_constant)
    except DataError:
        raise
    except (ValueError, RecursionError) as exc:
        raise DataError(f"invalid JSON: {exc}") from exc
    if not isinstance(data, list) or not data:
        raise DataError("JSON input must be a non-empty array of records")
    if not isinstance(data[0], dict):
        raise DataError("JSON records must be objects")
    columns = tuple(data[0])
    rows = []
    if len(data) > MAX_ROWS:
        raise DataError(f"input exceeds {MAX_ROWS} rows")
    for i, record in enumerate(data, 1):
        if not isinstance(record, dict) or record.keys() != data[0].keys():
            raise DataError(f"record {i} does not match the first record's columns")
        rows.append(tuple(record[key] for key in columns))
    return Table(columns, tuple(rows))


def select(table: Table, columns: list[str]) -> Table:
    try:
        indexes = [table.columns.index(column) for column in columns]
    except ValueError as exc:
        raise DataError("requested column not found") from exc
    return Table(
        tuple(columns), tuple(tuple(row[i] for i in indexes) for row in table.rows)
    )


def cell_text(cell: Scalar) -> str:
    if cell is None:
        return ""
    if isinstance(cell, bool):
        return str(cell).lower()
    return str(cell)


def render_csv(table: Table, delimiter: str = ",") -> str:
    validate_delimiter(delimiter)
    out = io.StringIO(newline="")
    writer = csv.writer(
        out, delimiter=delimiter, lineterminator="\n", quoting=csv.QUOTE_ALL
    )
    writer.writerow(table.columns)
    for row in table.rows:
        writer.writerow([cell_text(cell) for cell in row])
    return out.getvalue()


def render_json(table: Table) -> str:
    return (
        json.dumps(table.records(), ensure_ascii=False, indent=2, allow_nan=False)
        + "\n"
    )


def _markdown_cell(cell: Scalar) -> str:
    # Treat this as text rather than raw HTML, links or Markdown formatting.
    value = (
        cell_text(cell).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    )
    for char in ("\\", "|", "`", "*", "_", "[", "]", "~"):
        value = value.replace(char, "\\" + char)
    return value.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")


def render_markdown(table: Table) -> str:
    def line(cells: tuple[Scalar, ...]) -> str:
        return "| " + " | ".join(_markdown_cell(cell) for cell in cells) + " |\n"

    return (
        line(table.columns)
        + "| "
        + " | ".join("---" for _ in table.columns)
        + " |\n"
        + "".join(line(row) for row in table.rows)
    )


def summarize(table: Table) -> dict[str, Any]:
    columns = []
    for index, column in enumerate(table.columns):
        values = [row[index] for row in table.rows]
        counts = Counter(
            (
                "null"
                if v is None
                else (
                    "boolean"
                    if isinstance(v, bool)
                    else (
                        "integer"
                        if isinstance(v, int)
                        else "number" if isinstance(v, float) else "string"
                    )
                )
            )
            for v in values
        )
        columns.append(
            {
                "name": column,
                "missing": sum(v is None or v == "" for v in values),
                "types": dict(sorted(counts.items())),
            }
        )
    return {"rows": len(table.rows), "columns": len(table.columns), "fields": columns}
