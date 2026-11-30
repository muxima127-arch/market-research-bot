"""Signal detection on the last bar of a series.

Every function returns a Signal or None. None means the check ran on valid data
and found nothing. Invalid data never gets here (see data.DataError).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .data import Bar


@dataclass(frozen=True)
class Signal:
    kind: str  # e.g. "sma_cross"
    direction: str  # "up" or "down"
    day: date
    detail: str


@dataclass(frozen=True)
class Config:
    fast: int = 5
    slow: int = 20
    rsi_period: int = 14
    rsi_high: float = 70.0
    rsi_low: float = 30.0
    breakout_window: int = 20
    move_pct: float = 5.0

    def min_bars(self) -> int:
        return max(self.slow + 1, self.rsi_period + 1, self.breakout_window + 1)


def sma(values: list[float], period: int, end: int) -> float:
    """Simple moving average of `period` values ending at index `end` (inclusive)."""
    window = values[end - period + 1 : end + 1]
    return sum(window) / period


def rsi(closes: list[float], period: int) -> float:
    """Wilder RSI at the last close. Needs at least period + 1 closes."""
    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [max(d, 0.0) for d in deltas]
    losses = [max(-d, 0.0) for d in deltas]
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for g, ls in zip(gains[period:], losses[period:], strict=True):
        avg_gain = (avg_gain * (period - 1) + g) / period
        avg_loss = (avg_loss * (period - 1) + ls) / period
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    return 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)


def check_sma_cross(bars: list[Bar], cfg: Config) -> Signal | None:
    closes = [b.close for b in bars]
    last = len(closes) - 1
    f_now, s_now = sma(closes, cfg.fast, last), sma(closes, cfg.slow, last)
    f_prev, s_prev = sma(closes, cfg.fast, last - 1), sma(closes, cfg.slow, last - 1)
    detail = f"SMA{cfg.fast} {f_now:.2f} vs SMA{cfg.slow} {s_now:.2f}"
    if f_prev <= s_prev and f_now > s_now:
        return Signal("sma_cross", "up", bars[-1].day, detail)
    if f_prev >= s_prev and f_now < s_now:
        return Signal("sma_cross", "down", bars[-1].day, detail)
    return None


def check_rsi(bars: list[Bar], cfg: Config) -> Signal | None:
    value = rsi([b.close for b in bars], cfg.rsi_period)
    if value >= cfg.rsi_high:
        return Signal("rsi_extreme", "up", bars[-1].day, f"RSI{cfg.rsi_period} {value:.1f}")
    if value <= cfg.rsi_low:
        return Signal("rsi_extreme", "down", bars[-1].day, f"RSI{cfg.rsi_period} {value:.1f}")
    return None


def check_breakout(bars: list[Bar], cfg: Config) -> Signal | None:
    prior = bars[-cfg.breakout_window - 1 : -1]
    high, low = max(b.high for b in prior), min(b.low for b in prior)
    close = bars[-1].close
    if close > high:
        detail = f"close {close:.2f} above {cfg.breakout_window}-bar high {high:.2f}"
        return Signal("breakout", "up", bars[-1].day, detail)
    if close < low:
        detail = f"close {close:.2f} below {cfg.breakout_window}-bar low {low:.2f}"
        return Signal("breakout", "down", bars[-1].day, detail)
    return None


def check_big_move(bars: list[Bar], cfg: Config) -> Signal | None:
    prev, last = bars[-2].close, bars[-1].close
    change = (last / prev - 1.0) * 100.0
    if change >= cfg.move_pct:
        return Signal("big_move", "up", bars[-1].day, f"{change:+.1f}% close to close")
    if change <= -cfg.move_pct:
        return Signal("big_move", "down", bars[-1].day, f"{change:+.1f}% close to close")
    return None


def detect(bars: list[Bar], cfg: Config) -> list[Signal]:
    """Run all checks on the last bar. Caller guarantees len(bars) >= cfg.min_bars()."""
    checks = (check_sma_cross, check_rsi, check_breakout, check_big_move)
    found = (check(bars, cfg) for check in checks)
    return [s for s in found if s is not None]
