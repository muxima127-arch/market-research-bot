"""CSV loading and validation.

Anything wrong with the input raises DataError. The caller reports that as a
data failure, which is different from "the data is fine and nothing fired".
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path

REQUIRED_COLUMNS = ("date", "open", "high", "low", "close", "volume")


class DataError(Exception):
    """The input data cannot be trusted or used."""


@dataclass(frozen=True)
class Bar:
    day: date
    open: float
    high: float
    low: float
    close: float
    volume: float


def _num(value: str, column: str, line: int) -> float:
    try:
        number = float(value)
    except ValueError:
        raise DataError(f"line {line}: column '{column}' is not a number: {value!r}") from None
    if not math.isfinite(number):
        raise DataError(f"line {line}: column '{column}' is not finite: {value!r}")
    return number


def load_bars(path: Path, min_bars: int = 1) -> list[Bar]:
    """Load and validate daily bars from a CSV file."""
    try:
        handle = path.open(newline="", encoding="utf-8")
    except OSError as exc:
        raise DataError(f"cannot open file: {exc.strerror or exc}") from None
    with handle:
        reader = csv.DictReader(handle)
        header = [h.strip().lower() for h in (reader.fieldnames or [])]
        missing = [c for c in REQUIRED_COLUMNS if c not in header]
        if missing:
            raise DataError(f"missing columns: {', '.join(missing)}")
        reader.fieldnames = header
        bars: list[Bar] = []
        for row in reader:
            line = reader.line_num
            raw_day = (row.get("date") or "").strip()
            try:
                day = date.fromisoformat(raw_day)
            except ValueError:
                raise DataError(f"line {line}: invalid date {raw_day!r}") from None
            o, h, lo, c, v = (
                _num((row.get(col) or "").strip(), col, line) for col in REQUIRED_COLUMNS[1:]
            )
            if min(o, h, lo, c) <= 0 or v < 0:
                raise DataError(f"line {line}: non-positive price or negative volume")
            if h < max(o, c, lo) or lo > min(o, c, h):
                raise DataError(f"line {line}: high/low inconsistent with open/close")
            if bars and day <= bars[-1].day:
                raise DataError(f"line {line}: dates must be strictly increasing ({day})")
            bars.append(Bar(day, o, h, lo, c, v))
    if len(bars) < min_bars:
        raise DataError(f"not enough history: {len(bars)} bars, need at least {min_bars}")
    return bars
