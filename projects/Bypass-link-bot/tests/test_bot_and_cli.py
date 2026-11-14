"""Tests for bot configuration and CLI."""

import pytest
from fastapi.testclient import TestClient
from bypass_link_bot.bot import build_application
from bypass_link_bot.cli import bypass_cli, shorten_cli
from bypass_link_bot.web import app

test_client = TestClient(app)


def test_telegram_bot_builder():
    app_instance = build_application("")
    assert app_instance is not None
    # Verify handlers registered
    handlers = app_instance.handlers.get(0, [])
    assert len(handlers) >= 5


def test_api_shorten_endpoint(monkeypatch):
    import httpx
    async def mock_get(self, url, *args, **kwargs):
        return httpx.Response(200, text="https://tinyurl.com/fast-test")

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    res = test_client.post("/api/shorten", json={
        "url": "https://example.com/some/long/link"
    })
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["short_url"] == "https://tinyurl.com/fast-test"


@pytest.mark.asyncio
async def test_cli_runner():
    # Test bypass_cli with as_json=True
    await bypass_cli(["https://example.com/goto?url=https%3A%2F%2Ftarget.com"], as_json=True)
    # Test shorten_cli with mock
    await shorten_cli("https://example.com", as_json=True)


@pytest.mark.asyncio
async def test_error_handler_conflict():
    from types import SimpleNamespace
    from telegram.error import Conflict
    from bypass_link_bot.bot import error_handler

    stopped = False

    def mock_stop_running():
        nonlocal stopped
        stopped = True

    app = SimpleNamespace(running=True, stop_running=mock_stop_running)
    context = SimpleNamespace(
        error=Conflict("Conflict: terminated by other getUpdates request"),
        application=app,
    )

    await error_handler(None, context)
    assert stopped is True


def test_settings_bot_token_fallback(monkeypatch):
    from bypass_link_bot.config import Settings
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.setenv("BOT_TOKEN", "test_bot_token_123")
    s = Settings()
    assert s.telegram_bot_token == "test_bot_token_123"

