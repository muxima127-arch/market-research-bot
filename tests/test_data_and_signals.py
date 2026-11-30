from datetime import date, timedelta
from pathlib import Path

import pytest

from market_research_bot.data import Bar, DataError, load_bars
from market_research_bot.signals import Config, check_big_move, check_sma_cross, detect, rsi

HEADER = "date,open,high,low,close,volume\n"


def write_csv(path: Path, rows: list[str], header: str = HEADER) -> Path:
    path.write_text(header + "\n".join(rows) + "\n", encoding="utf-8")
    return path


def make_bars(closes: list[float]) -> list[Bar]:
    start = date(2026, 1, 5)
    return [
        Bar(start + timedelta(days=i), c, c * 1.001, c * 0.999, c, 1000.0)
        for i, c in enumerate(closes)
    ]


# --- data loading ---------------------------------------------------------


def test_load_valid(tmp_path: Path) -> None:
    f = write_csv(
        tmp_path / "A.csv", ["2026-01-05,10,11,9,10.5,100", "2026-01-06,10.5,12,10,11,120"]
    )
    bars = load_bars(f)
    assert len(bars) == 2 and bars[-1].close == 11.0


def test_missing_file_is_data_error(tmp_path: Path) -> None:
    with pytest.raises(DataError, match="cannot open"):
        load_bars(tmp_path / "nope.csv")


def test_missing_column(tmp_path: Path) -> None:
    f = write_csv(tmp_path / "A.csv", ["2026-01-05,10"], header="date,open\n")
    with pytest.raises(DataError, match="missing columns"):
        load_bars(f)


def test_non_numeric_value(tmp_path: Path) -> None:
    f = write_csv(tmp_path / "A.csv", ["2026-01-05,10,11,9,abc,100"])
    with pytest.raises(DataError, match="not a number"):
        load_bars(f)


def test_nan_rejected(tmp_path: Path) -> None:
    f = write_csv(tmp_path / "A.csv", ["2026-01-05,10,11,9,nan,100"])
    with pytest.raises(DataError, match="not finite"):
        load_bars(f)


def test_unordered_dates(tmp_path: Path) -> None:
    f = write_csv(tmp_path / "A.csv", ["2026-01-06,10,11,9,10,1", "2026-01-05,10,11,9,10,1"])
    with pytest.raises(DataError, match="strictly increasing"):
        load_bars(f)


def test_inconsistent_high_low(tmp_path: Path) -> None:
    f = write_csv(tmp_path / "A.csv", ["2026-01-05,10,9,9,10,1"])
    with pytest.raises(DataError, match="inconsistent"):
        load_bars(f)


def test_too_short(tmp_path: Path) -> None:
    f = write_csv(tmp_path / "A.csv", ["2026-01-05,10,11,9,10,1"])
    with pytest.raises(DataError, match="not enough history"):
        load_bars(f, min_bars=5)


# --- signals --------------------------------------------------------------


def test_big_move_up_fires() -> None:
    sig = check_big_move(make_bars([100.0, 107.0]), Config())
    assert sig is not None and sig.direction == "up"


def test_big_move_below_threshold_is_none() -> None:
    assert check_big_move(make_bars([100.0, 103.0]), Config()) is None


def test_sma_cross_up_only_on_last_bar() -> None:
    # Falling then a sharp rise: fast SMA crosses above slow exactly at the end.
    closes = [100.0 - i for i in range(25)] + [140.0]
    cfg = Config(fast=3, slow=10)
    sig = check_sma_cross(make_bars(closes), cfg)
    assert sig is not None and sig.direction == "up"
    # One bar later the cross is already in the past: no repeat signal.
    assert check_sma_cross(make_bars(closes + [141.0]), cfg) is None


def test_rsi_all_gains_is_100_and_flat_is_50() -> None:
    assert rsi([float(i) for i in range(1, 30)], 14) == 100.0
    assert rsi([10.0] * 30, 14) == 50.0


def test_flat_series_has_no_signal() -> None:
    assert detect(make_bars([50.0] * 40), Config()) == []
