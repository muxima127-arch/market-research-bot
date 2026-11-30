"""Alert deduplication store (a small JSON file)."""

from __future__ import annotations

import json
from pathlib import Path

from .signals import Signal


def alert_key(symbol: str, signal: Signal) -> str:
    """Same symbol, kind, direction and bar date means the same alert."""
    return f"{symbol}|{signal.kind}|{signal.direction}|{signal.day.isoformat()}"


class StateError(Exception):
    pass


class SeenStore:
    def __init__(self, path: Path | None):
        self.path = path
        self._keys: set[str] = set()
        if path is not None and path.exists():
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                self._keys = set(raw["sent"])
            except (OSError, ValueError, KeyError, TypeError) as exc:
                raise StateError(f"state file unreadable ({path.name}): {exc}") from None

    def seen(self, key: str) -> bool:
        return key in self._keys

    def mark(self, key: str) -> None:
        self._keys.add(key)

    def save(self) -> None:
        if self.path is None:
            return
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"sent": sorted(self._keys)}, indent=2), encoding="utf-8")
        tmp.replace(self.path)
