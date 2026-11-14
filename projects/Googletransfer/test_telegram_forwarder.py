"""
Unit tests for Telegram Message Forwarder and configuration management.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
import pytest
from telethon.errors import FloodWaitError

from forwarder_config import ForwarderConfig, normalize_chat_id
from telegram_forwarder import TelegramMessageForwarder
from bot_controller import TelegramBotController


def test_normalize_chat_id():
    assert normalize_chat_id(-1001234567890) == -1001234567890
    assert normalize_chat_id("-1001234567890") == -1001234567890
    assert normalize_chat_id("123456789") == 123456789
    assert normalize_chat_id("@mychannel") == "@mychannel"
    assert normalize_chat_id("mychannel") == "@mychannel"
    assert normalize_chat_id("https://t.me/mychannel") == "@mychannel"
    assert normalize_chat_id("https://t.me/c/1234567890/45") == -1001234567890


def test_forwarder_config_load_and_save(tmp_path):
    cfg_file = tmp_path / "test_config.json"
    cfg = ForwarderConfig(
        api_id=12345,
        api_hash="test_hash",
        bot_token="test_bot_token",
        target_chats=[-1001111111111, -1002222222222],
        interval_minutes=10.0,
    )
    cfg.save(cfg_file)
    assert cfg_file.exists()

    loaded = ForwarderConfig.load(cfg_file)
    assert loaded.api_id == 12345
    assert loaded.api_hash == "test_hash"
    assert loaded.interval_minutes == 10.0
    assert -1001111111111 in loaded.target_chats
    assert -1002222222222 in loaded.target_chats


def test_forwarder_config_add_remove():
    cfg = ForwarderConfig()
    # Add target
    assert cfg.add_target("-1001234567890") is True
    assert -1001234567890 in cfg.target_chats
    # Duplicate add
    assert cfg.add_target("-1001234567890") is False

    # Remove target
    assert cfg.remove_target("-1001234567890") is True
    assert -1001234567890 not in cfg.target_chats
    assert cfg.remove_target("-1001234567890") is False

    # Source operations
    assert cfg.add_source("@sourcechannel") is True
    assert "@sourcechannel" in cfg.source_chats
    assert cfg.remove_source("@sourcechannel") is True


def test_forwarder_config_invalid_interval():
    cfg = ForwarderConfig()
    with pytest.raises(ValueError, match="must be greater than zero"):
        cfg.set_interval(0)
    with pytest.raises(ValueError, match="must be greater than zero"):
        cfg.set_interval(-5)


def test_forwarder_config_sender_mode():
    cfg = ForwarderConfig()
    assert cfg.set_sender_mode("myself") == "user"
    assert cfg.sender_mode == "user"
    assert cfg.set_sender_mode("user") == "user"
    assert cfg.set_sender_mode("bot") == "bot"
    assert cfg.set_sender_mode("auto") == "auto"

    with pytest.raises(ValueError, match="Invalid sender mode"):
        cfg.set_sender_mode("invalid_mode")


@pytest.mark.asyncio
async def test_get_active_dispatch_client_modes():
    mock_user = AsyncMock()
    mock_bot = AsyncMock()
    mock_user.is_connected = MagicMock(return_value=True)
    mock_user.is_user_authorized.return_value = True

    # 1. Mode = 'user' ('myself')
    cfg_user = ForwarderConfig(sender_mode="user")
    fwd_user = TelegramMessageForwarder(config=cfg_user, user_client=mock_user, bot_client=mock_bot)
    cli = await fwd_user.get_active_dispatch_client()
    assert cli == mock_user

    # 2. Mode = 'user' but unauthorized -> raises RuntimeError
    mock_unauth = AsyncMock()
    mock_unauth.is_connected = MagicMock(return_value=True)
    mock_unauth.is_user_authorized.return_value = False
    fwd_unauth = TelegramMessageForwarder(config=cfg_user, user_client=mock_unauth, bot_client=mock_bot)
    with pytest.raises(RuntimeError, match="Mode is set to 'myself only'"):
        await fwd_unauth.get_active_dispatch_client()

    # 3. Mode = 'bot' -> returns bot_client
    cfg_bot = ForwarderConfig(sender_mode="bot")
    fwd_bot = TelegramMessageForwarder(config=cfg_bot, user_client=mock_user, bot_client=mock_bot)
    cli_bot = await fwd_bot.get_active_dispatch_client()
    assert cli_bot == mock_bot


@pytest.mark.asyncio
async def test_forward_message_to_targets_mock():
    mock_client = AsyncMock()
    mock_client.is_user_authorized.return_value = True
    mock_client.get_input_entity.return_value = "entity_mock"
    mock_client.forward_messages.return_value = None

    cfg = ForwarderConfig(
        target_chats=[-1001234567890, -1009876543210],
        delay_between_chats_sec=0.01,
    )
    forwarder = TelegramMessageForwarder(config=cfg, user_client=mock_client)

    res = await forwarder.forward_message_to_targets(
        message=101,
        source_chat=-1001111111111,
        target_chats=cfg.target_chats,
        client=mock_client,
    )

    assert len(res["success"]) == 2
    assert -1001234567890 in res["success"]
    assert -1009876543210 in res["success"]
    assert len(res["failed"]) == 0
    assert mock_client.forward_messages.call_count == 2


@pytest.mark.asyncio
async def test_forward_photo_message_to_targets_mock():
    mock_client = AsyncMock()
    mock_client.is_user_authorized.return_value = True
    mock_client.get_input_entity.return_value = "entity_mock"
    mock_client.send_file.return_value = None

    # Mock Message with photo media
    mock_message = MagicMock()
    mock_message.media = "mock_photo_bytes_or_id"
    mock_message.text = "Original photo caption"

    cfg = ForwarderConfig(
        target_chats=[-1001234567890],
        delay_between_chats_sec=0.01,
    )
    forwarder = TelegramMessageForwarder(config=cfg, user_client=mock_client)

    # Test as_copy with custom caption
    res = await forwarder.forward_message_to_targets(
        message=mock_message,
        target_chats=cfg.target_chats,
        as_copy=True,
        caption_override="Custom photo caption!",
        client=mock_client,
    )

    assert len(res["success"]) == 1
    assert -1001234567890 in res["success"]
    mock_client.send_file.assert_awaited_once_with(
        "entity_mock",
        "mock_photo_bytes_or_id",
        caption="Custom photo caption!",
    )

    mock_client.send_file.reset_mock()
    await forwarder.forward_message_to_targets(
        message=mock_message,
        target_chats=cfg.target_chats,
        as_copy=True,
        client=mock_client,
    )
    mock_client.send_file.assert_awaited_once_with(
        "entity_mock",
        "mock_photo_bytes_or_id",
        caption="Original photo caption",
    )


@pytest.mark.asyncio
async def test_copy_integer_message_fetches_source_message():
    mock_client = AsyncMock()
    mock_client.get_input_entity.return_value = "entity_mock"
    source_message = MagicMock(media=None, text="Copied text")
    mock_client.get_messages.return_value = source_message

    forwarder = TelegramMessageForwarder(
        config=ForwarderConfig(target_chats=[-1001234567890]),
        user_client=mock_client,
    )

    result = await forwarder.forward_message_to_targets(
        message=101,
        source_chat=-1001111111111,
        as_copy=True,
        client=mock_client,
    )

    assert result == {"success": [-1001234567890], "failed": []}
    mock_client.get_messages.assert_awaited_once_with("entity_mock", ids=101)
    mock_client.send_message.assert_awaited_once_with("entity_mock", "Copied text")


@pytest.mark.asyncio
async def test_flood_wait_exhaustion_marks_target_failed(monkeypatch):
    mock_client = AsyncMock()
    mock_client.get_input_entity.side_effect = FloodWaitError(None, 1)
    forwarder = TelegramMessageForwarder(
        config=ForwarderConfig(target_chats=[-1001234567890]),
        user_client=mock_client,
    )
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())

    result = await forwarder.forward_message_to_targets(
        message=101,
        source_chat=-1001111111111,
        client=mock_client,
    )

    assert result == {"success": [], "failed": [-1001234567890]}
    assert mock_client.get_input_entity.await_count == 3


@pytest.mark.asyncio
async def test_broadcast_text_to_targets_mock():
    mock_client = AsyncMock()
    mock_client.is_user_authorized.return_value = True
    mock_client.get_input_entity.return_value = "entity_mock"
    mock_client.send_message.return_value = None

    cfg = ForwarderConfig(
        target_chats=[-1001234567890],
        delay_between_chats_sec=0.01,
    )
    forwarder = TelegramMessageForwarder(config=cfg, user_client=mock_client)

    res = await forwarder.broadcast_text_to_targets(
        text="Hello world!",
        target_chats=cfg.target_chats,
        client=mock_client,
    )

    assert len(res["success"]) == 1
    assert -1001234567890 in res["success"]
    mock_client.send_message.assert_awaited_once_with("entity_mock", "Hello world!")


@pytest.mark.asyncio
async def test_periodic_forwarder_cancellation():
    mock_client = AsyncMock()
    mock_client.is_user_authorized.return_value = True
    mock_client.get_input_entity.return_value = "entity_mock"

    cfg = ForwarderConfig(
        target_chats=[-1001234567890],
        interval_minutes=0.001,  # very short for test
        delay_between_chats_sec=0.001,
    )
    forwarder = TelegramMessageForwarder(config=cfg, user_client=mock_client)

    # Launch in background and immediately stop
    task = asyncio.create_task(
        forwarder.run_periodic_forwarder(
            interval_minutes=0.01,
            target_chats=cfg.target_chats,
            message_text="Tick",
            client=mock_client,
        )
    )

    await asyncio.sleep(0.05)
    forwarder.stop()
    await task
    assert forwarder.is_running is False


@pytest.mark.asyncio
async def test_periodic_forwarder_with_message_obj():
    mock_client = AsyncMock()
    mock_client.is_user_authorized.return_value = True
    mock_client.get_input_entity.return_value = "entity_mock"
    mock_client.forward_messages.return_value = None

    mock_msg = MagicMock()
    mock_msg.media = None
    mock_msg.text = "Periodic message"

    cfg = ForwarderConfig(
        target_chats=[-1001234567890],
        interval_minutes=0.001,
        delay_between_chats_sec=0.001,
    )
    forwarder = TelegramMessageForwarder(config=cfg, user_client=mock_client)

    task = asyncio.create_task(
        forwarder.run_periodic_forwarder(
            interval_minutes=0.01,
            target_chats=cfg.target_chats,
            message_obj=mock_msg,
            client=mock_client,
        )
    )

    await asyncio.sleep(0.05)
    forwarder.stop()
    await task
    assert mock_client.forward_messages.call_count >= 1


def test_bot_controller_handler_registration():
    mock_forwarder = MagicMock()
    mock_bot = MagicMock()
    mock_forwarder.get_bot_client.return_value = mock_bot
    mock_forwarder.config = ForwarderConfig()

    controller = TelegramBotController(mock_forwarder)
    controller.register_handlers()
    # Ensure client.on was invoked for command handlers
    assert mock_bot.on.call_count >= 5


def test_keep_alive_health_server():
    import urllib.request
    from keep_alive import start_http_server

    # Start on custom free port
    server = start_http_server(port=18088)
    assert server is not None
    try:
        with urllib.request.urlopen("http://127.0.0.1:18088/healthz") as res:
            assert res.status == 200
            data = res.read().decode("utf-8")
            assert "healthy" in data
            assert "@Testwala1Bot" in data
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.asyncio
async def test_slow_mode_wait_error_handling():
    from telethon.errors import SlowModeWaitError
    from bot_controller import format_dispatch_results

    mock_client = AsyncMock()
    mock_client.get_input_entity.return_value = "entity_mock"
    mock_client.forward_messages.side_effect = SlowModeWaitError(None, 240)

    cfg = ForwarderConfig(target_chats=[-1003741012962])
    forwarder = TelegramMessageForwarder(config=cfg, user_client=mock_client)

    msg = MagicMock(media=None, text="Test slow mode")
    result = await forwarder.forward_message_to_targets(
        message=msg,
        client=mock_client,
    )

    assert result["failed"] == [-1003741012962]
    assert len(result.get("failed_details")) == 1
    assert "Slow mode" in result.get("failed_details")[0]["reason"]
    assert "240" in result.get("failed_details")[0]["reason"]

    # Test rich formatting helper
    formatted = format_dispatch_results(result, "👤 Your User Account")
    assert "Message Forwarding Report" in formatted
    assert "❌ **Failed (1):**" in formatted
    assert "Slow mode active" in formatted
    assert "-1003741012962" in formatted
