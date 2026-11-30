"""Main flow: analyze, dedupe, notify, summarize."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .analysis import DATA_FAILURE, SymbolResult, analyze_dir
from .notifiers import Notifier, NotifyError
from .signals import Config
from .state import SeenStore, alert_key
from .summary import format_alert, format_summary


@dataclass
class RunReport:
    summary: str
    results: list[SymbolResult]
    new_alerts: list[str]
    suppressed: int
    delivery_errors: list[str]

    @property
    def has_data_failure(self) -> bool:
        return any(r.status == DATA_FAILURE for r in self.results)


def run(
    directory: Path,
    cfg: Config,
    store: SeenStore,
    notifier: Notifier,
    dry_run: bool,
    as_of: date | None = None,
    max_stale_days: int | None = None,
) -> RunReport:
    results = analyze_dir(directory, cfg, as_of, max_stale_days)
    new_alerts: list[str] = []
    suppressed = 0
    errors: list[str] = []
    for res in results:
        for sig in res.signals:
            key = alert_key(res.symbol, sig)
            if store.seen(key):
                suppressed += 1
                continue
            text = format_alert(res.symbol, sig)
            new_alerts.append(text)
            if dry_run:
                continue
            try:
                notifier.send(text)
            except NotifyError as exc:
                errors.append(f"{res.symbol} {sig.kind}: {exc}")
                continue  # not marked as seen, so the next run retries
            store.mark(key)
    summary = format_summary(results, len(new_alerts), suppressed)
    if not dry_run:
        try:
            notifier.send(summary)
        except NotifyError as exc:
            errors.append(f"summary: {exc}")
        store.save()
    return RunReport(summary, results, new_alerts, suppressed, errors)
