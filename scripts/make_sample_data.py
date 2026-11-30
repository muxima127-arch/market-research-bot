"""Generate the SYNTHETIC sample CSVs in sample_data/ (deterministic, seeded).

The numbers are made up. They are not real prices and say nothing about any market.
Run: python scripts/make_sample_data.py
"""

from __future__ import annotations

import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "sample_data"
START = date(2026, 9, 1)


def business_days(n: int) -> list[date]:
    days, d = [], START
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d += timedelta(days=1)
    return days


def bars_from_closes(closes: list[float], rng: random.Random) -> list[list[str]]:
    rows = []
    prev = closes[0]
    for day, c in zip(business_days(len(closes)), closes, strict=True):
        o = prev
        hi = max(o, c) * (1 + rng.uniform(0.001, 0.006))
        lo = min(o, c) * (1 - rng.uniform(0.001, 0.006))
        vol = int(rng.uniform(900_000, 1_400_000))
        rows.append([day.isoformat(), f"{o:.2f}", f"{hi:.2f}", f"{lo:.2f}", f"{c:.2f}", str(vol)])
        prev = c
    return rows


def write(name: str, rows: list[list[str]]) -> None:
    with (OUT / f"{name}.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "open", "high", "low", "close", "volume"])
        w.writerows(rows)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    rng = random.Random(42)
    # Flat range with a sudden jump on the last bar: big move, breakout, maybe more.
    up = [100 + 0.8 * math.sin(i / 2.5) for i in range(40)] + [107.5]
    # Steady slide: oversold RSI, downside breakout.
    down = [120 - 0.9 * i + 0.3 * math.sin(i) for i in range(41)]
    # Small oscillation: valid data, no signal expected.
    flat = [50 + 0.4 * math.sin(i / 3) for i in range(43)]
    write("DEMO_UP", bars_from_closes(up, rng))
    write("DEMO_DOWN", bars_from_closes(down, rng))
    write("DEMO_FLAT", bars_from_closes(flat, rng))
    # Broken file: one non-numeric close in the middle.
    broken = bars_from_closes([30 + 0.2 * i for i in range(41)], rng)
    broken[20][4] = "n/a"
    write("DEMO_BROKEN", broken)
    # Too short to evaluate.
    write("DEMO_SHORT", bars_from_closes([10 + 0.1 * i for i in range(10)], rng))


if __name__ == "__main__":
    main()
