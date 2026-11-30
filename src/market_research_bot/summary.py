"""Message formatting."""

from __future__ import annotations

from .analysis import DATA_FAILURE, OK_NO_SIGNAL, OK_SIGNAL, SymbolResult
from .signals import Signal

DISCLAIMER = "Research output only. Not investment advice. No orders are placed."


def format_alert(symbol: str, signal: Signal) -> str:
    return f"ALERT {symbol} {signal.kind} {signal.direction} ({signal.day}): {signal.detail}"


def format_summary(results: list[SymbolResult], new_alerts: int, suppressed: int) -> str:
    total = len(results)
    n_sig = sum(r.status == OK_SIGNAL for r in results)
    n_none = sum(r.status == OK_NO_SIGNAL for r in results)
    n_fail = sum(r.status == DATA_FAILURE for r in results)
    days = [r.last_day for r in results if r.last_day]
    header = "Daily research summary"
    if days:
        header += f" (latest bar {max(days)})"
    lines = [
        header,
        f"Symbols: {total} | with signals: {n_sig} | no signal: {n_none} | DATA FAILURES: {n_fail}",
        f"Alerts: {new_alerts} new, {suppressed} suppressed as duplicates",
        "",
    ]
    for r in results:
        if r.status == DATA_FAILURE:
            lines.append(f"  {r.symbol}: DATA FAILURE - {r.error}")
        elif r.status == OK_NO_SIGNAL:
            lines.append(f"  {r.symbol}: no signal (close {r.last_close:.2f}, {r.last_day})")
        else:
            kinds = ", ".join(f"{s.kind} {s.direction}" for s in r.signals)
            lines.append(f"  {r.symbol}: {kinds} (close {r.last_close:.2f}, {r.last_day})")
    if n_fail:
        lines += ["", "A data failure is not an all-clear: those symbols were NOT evaluated."]
    lines += ["", DISCLAIMER]
    return "\n".join(lines)
