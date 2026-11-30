"""Per-symbol analysis with an explicit status.

OK_SIGNAL      data valid, at least one signal fired
OK_NO_SIGNAL   data valid, nothing fired (a real result, not a failure)
DATA_FAILURE   data missing, malformed, too short or stale: no conclusion possible
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .data import DataError, load_bars
from .signals import Config, Signal, detect

OK_SIGNAL = "ok_signal"
OK_NO_SIGNAL = "ok_no_signal"
DATA_FAILURE = "data_failure"


@dataclass
class SymbolResult:
    symbol: str
    status: str
    last_day: date | None = None
    last_close: float | None = None
    signals: list[Signal] = field(default_factory=list)
    error: str | None = None


def analyze_file(
    path: Path,
    cfg: Config,
    as_of: date | None = None,
    max_stale_days: int | None = None,
) -> SymbolResult:
    symbol = path.stem.upper()
    try:
        bars = load_bars(path, min_bars=cfg.min_bars())
        last = bars[-1]
        if max_stale_days is not None:
            ref = as_of or date.today()
            age = (ref - last.day).days
            if age > max_stale_days:
                raise DataError(
                    f"stale data: last bar {last.day}, {age} days before {ref} "
                    f"(limit {max_stale_days})"
                )
    except DataError as exc:
        return SymbolResult(symbol, DATA_FAILURE, error=str(exc))
    signals = detect(bars, cfg)
    status = OK_SIGNAL if signals else OK_NO_SIGNAL
    return SymbolResult(symbol, status, last.day, last.close, signals)


def analyze_dir(
    directory: Path,
    cfg: Config,
    as_of: date | None = None,
    max_stale_days: int | None = None,
) -> list[SymbolResult]:
    files = sorted(directory.glob("*.csv"))
    return [analyze_file(f, cfg, as_of, max_stale_days) for f in files]
