import json

import pytest

from market_research_bot.notifiers import NotifyError, TelegramNotifier


def test_success_posts_expected_payload() -> None:
    calls: list[tuple[str, dict[str, str]]] = []

    def transport(url: str, payload: dict[str, str]) -> tuple[int, str]:
        calls.append((url, payload))
        return 200, json.dumps({"ok": True})

    TelegramNotifier("T0KEN", "42", transport).send("hello")
    url, payload = calls[0]
    assert url == "https://api.telegram.org/botT0KEN/sendMessage"
    assert payload == {"chat_id": "42", "text": "hello"}


def test_http_error_raises_without_leaking_token() -> None:
    def transport(url: str, payload: dict[str, str]) -> tuple[int, str]:
        return 401, json.dumps({"ok": False, "description": "Unauthorized"})

    with pytest.raises(NotifyError) as info:
        TelegramNotifier("SECRET-TOKEN", "42", transport).send("x")
    assert "SECRET-TOKEN" not in str(info.value)
    assert "401" in str(info.value)


def test_ok_false_with_200_is_failure() -> None:
    def transport(url: str, payload: dict[str, str]) -> tuple[int, str]:
        return 200, json.dumps({"ok": False})

    with pytest.raises(NotifyError):
        TelegramNotifier("t", "1", transport).send("x")


def test_non_json_body_is_failure() -> None:
    def transport(url: str, payload: dict[str, str]) -> tuple[int, str]:
        return 200, "<html>bad gateway</html>"

    with pytest.raises(NotifyError):
        TelegramNotifier("t", "1", transport).send("x")


def test_long_message_truncated_to_telegram_limit() -> None:
    seen: list[int] = []

    def transport(url: str, payload: dict[str, str]) -> tuple[int, str]:
        seen.append(len(payload["text"]))
        return 200, json.dumps({"ok": True})

    TelegramNotifier("t", "1", transport).send("a" * 5000)
    assert seen == [4096]


def test_missing_credentials_rejected() -> None:
    with pytest.raises(NotifyError):
        TelegramNotifier("", "1")
