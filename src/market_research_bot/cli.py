"""Command line entry point.

Exit codes: 0 ok, 3 at least one data failure (or delivery failure), 2 usage/config error.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

from .notifiers import ConsoleNotifier, Notifier, NotifyError, TelegramNotifier
from .runner import run
from .signals import Config
from .state import SeenStore, StateError


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="market-research-bot",
        description="Turn historical CSV market data into alerts and a daily summary. "
        "Research tool only: it never places orders.",
    )
    p.add_argument("data_dir", type=Path, help="directory with one <SYMBOL>.csv per instrument")
    p.add_argument(
        "--dry-run", action="store_true", help="print the messages, send nothing, save nothing"
    )
    p.add_argument(
        "--state", type=Path, default=None, help="dedup state file (JSON); omit for none"
    )
    p.add_argument("--telegram", action="store_true", help="also deliver via Telegram (env vars)")
    p.add_argument(
        "--as-of", type=date.fromisoformat, default=None, help="reference date YYYY-MM-DD"
    )
    p.add_argument("--max-stale-days", type=int, default=None, help="flag data older than N days")
    p.add_argument("--move-pct", type=float, default=5.0, help="big-move threshold in percent")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.data_dir.is_dir():
        print(f"error: not a directory: {args.data_dir.name}", file=sys.stderr)
        return 2
    notifier: Notifier = ConsoleNotifier()
    if args.telegram and not args.dry_run:
        try:
            notifier = TelegramNotifier(
                os.environ.get("TELEGRAM_BOT_TOKEN", ""), os.environ.get("TELEGRAM_CHAT_ID", "")
            )
        except NotifyError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    try:
        store = SeenStore(args.state)
    except StateError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    cfg = Config(move_pct=args.move_pct)
    report = run(
        args.data_dir,
        cfg,
        store,
        ConsoleNotifier() if args.dry_run else notifier,
        args.dry_run,
        args.as_of,
        args.max_stale_days,
    )
    if args.dry_run:
        for line in report.new_alerts:
            print(line)
        print()
    if args.dry_run or args.telegram:
        print(report.summary)  # the console notifier already prints it otherwise
    for err in report.delivery_errors:
        print(f"delivery error: {err}", file=sys.stderr)
    return 3 if (report.has_data_failure or report.delivery_errors) else 0


if __name__ == "__main__":
    raise SystemExit(main())
