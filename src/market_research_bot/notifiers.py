"""Delivery adapters. Console is the default; Telegram is optional.

Telegram uses only the standard library. The HTTP call is injectable so tests
never touch the network.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Protocol

# transport(url, payload) -> (http_status, response_body)
Transport = Callable[[str, dict[str, str]], tuple[int, str]]


class NotifyError(Exception):
    pass


class Notifier(Protocol):
    def send(self, text: str) -> None: ...


class ConsoleNotifier:
    def send(self, text: str) -> None:
        print(text)


def _urllib_transport(url: str, payload: dict[str, str]) -> tuple[int, str]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310 (fixed https URL)
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise NotifyError(f"network error: {type(exc).__name__}") from None


class TelegramNotifier:
    def __init__(self, token: str, chat_id: str, transport: Transport | None = None):
        if not token or not chat_id:
            raise NotifyError("Telegram token and chat id are required")
        self._token = token
        self._chat_id = chat_id
        self._transport = transport or _urllib_transport

    def send(self, text: str) -> None:
        url = f"https://api.telegram.org/bot{self._token}/sendMessage"
        status, body = self._transport(url, {"chat_id": self._chat_id, "text": text[:4096]})
        try:
            ok = bool(json.loads(body).get("ok"))
        except ValueError:
            ok = False
        if status != 200 or not ok:
            # Never include the URL: it contains the token.
            raise NotifyError(f"Telegram rejected the message (HTTP {status})")
