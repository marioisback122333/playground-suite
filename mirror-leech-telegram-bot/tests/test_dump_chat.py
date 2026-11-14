import os
import sys
import asyncio
import importlib.util
from pathlib import Path
from types import ModuleType
import pytest

bot_dir = Path(__file__).resolve().parent.parent / "bot"
bot_pkg = sys.modules.get("bot")
if bot_pkg is None:
    bot_pkg = ModuleType("bot")
    bot_pkg.__path__ = [str(bot_dir)]
    sys.modules["bot"] = bot_pkg
if not hasattr(bot_pkg, "LOGGER"):
    bot_pkg.LOGGER = type("L", (), {
        "info": staticmethod(lambda *a, **k: None),
        "error": staticmethod(lambda *a, **k: None),
        "warning": staticmethod(lambda *a, **k: None),
    })

modules_pkg = sys.modules.get("bot.modules")
if modules_pkg is None:
    modules_pkg = ModuleType("bot.modules")
    modules_pkg.__path__ = [str(bot_dir / "modules")]
    sys.modules["bot.modules"] = modules_pkg

from bot.core.config_manager import Config
from bot import user_data, sudo_users

spec = importlib.util.spec_from_file_location("bot.modules.dump_chat", bot_dir / "modules" / "dump_chat.py")
dc_mod = importlib.util.module_from_spec(spec)
sys.modules["bot.modules.dump_chat"] = dc_mod
spec.loader.exec_module(dc_mod)


@pytest.mark.anyio
async def test_set_dump_chat_with_arg(monkeypatch):
    sent = []

    async def fake_send_message(message, text, *a, **k):
        sent.append(text)
        return type("Msg", (), {"id": 1, "text": text})()

    monkeypatch.setattr(dc_mod, "send_message", fake_send_message)
    monkeypatch.setattr(dc_mod.database, "update_user_data", lambda *a, **k: asyncio.sleep(0))
    monkeypatch.setattr(dc_mod.database, "update_config", lambda *a, **k: asyncio.sleep(0))

    Config.OWNER_ID = 12345
    msg = type("Msg", (), {
        "text": "/setdump -100987654321",
        "from_user": type("User", (), {"id": 12345})(),
        "sender_chat": None,
        "chat": type("Chat", (), {"id": 12345, "type": type("Type", (), {"name": "PRIVATE"})()})(),
    })()

    res = await dc_mod.set_dump_chat(None, msg)
    if isinstance(res, asyncio.Task):
        await res

    assert len(sent) == 1
    assert "Default Leech Dump Chat Set Successfully" in sent[0]
    assert "-100987654321" in sent[0]
    assert user_data[12345]["LEECH_DUMP_CHAT"] == "-100987654321"
    assert Config.LEECH_DUMP_CHAT == "-100987654321"


@pytest.mark.anyio
async def test_set_dump_chat_in_channel(monkeypatch):
    sent = []

    async def fake_send_message(message, text, *a, **k):
        sent.append(text)
        return type("Msg", (), {"id": 1, "text": text})()

    monkeypatch.setattr(dc_mod, "send_message", fake_send_message)
    monkeypatch.setattr(dc_mod.database, "update_user_data", lambda *a, **k: asyncio.sleep(0))
    monkeypatch.setattr(dc_mod.database, "update_config", lambda *a, **k: asyncio.sleep(0))

    msg = type("Msg", (), {
        "text": "/setdump",
        "from_user": type("User", (), {"id": 12345})(),
        "sender_chat": None,
        "message_thread_id": None,
        "chat": type("Chat", (), {
            "id": -100555666777,
            "title": "My Private Dump Channel",
            "type": type("Type", (), {"name": "CHANNEL"})(),
        })(),
    })()

    res = await dc_mod.set_dump_chat(None, msg)
    if isinstance(res, asyncio.Task):
        await res

    assert len(sent) == 1
    assert "This chat has been set as your Default Leech Dump Chat" in sent[0]
    assert "-100555666777" in sent[0]
    assert user_data[12345]["LEECH_DUMP_CHAT"] == "-100555666777"


@pytest.mark.anyio
async def test_set_dump_chat_clear(monkeypatch):
    sent = []

    async def fake_send_message(message, text, *a, **k):
        sent.append(text)
        return type("Msg", (), {"id": 1, "text": text})()

    monkeypatch.setattr(dc_mod, "send_message", fake_send_message)
    monkeypatch.setattr(dc_mod.database, "update_user_data", lambda *a, **k: asyncio.sleep(0))
    monkeypatch.setattr(dc_mod.database, "update_config", lambda *a, **k: asyncio.sleep(0))

    user_data[12345] = {"LEECH_DUMP_CHAT": "-100999"}
    Config.LEECH_DUMP_CHAT = "-100999"

    msg = type("Msg", (), {
        "text": "/setdump clear",
        "from_user": type("User", (), {"id": 12345})(),
        "sender_chat": None,
        "chat": type("Chat", (), {"id": 12345, "type": type("Type", (), {"name": "PRIVATE"})()})(),
    })()

    res = await dc_mod.set_dump_chat(None, msg)
    if isinstance(res, asyncio.Task):
        await res

    assert len(sent) == 1
    assert "Default Leech Dump Chat has been cleared" in sent[0]
    assert user_data[12345]["LEECH_DUMP_CHAT"] == ""
    assert Config.LEECH_DUMP_CHAT == ""


@pytest.mark.anyio
async def test_set_dump_chat_status_in_dm(monkeypatch):
    sent = []

    async def fake_send_message(message, text, *a, **k):
        sent.append(text)
        return type("Msg", (), {"id": 1, "text": text})()

    monkeypatch.setattr(dc_mod, "send_message", fake_send_message)

    user_data[9999] = {"LEECH_DUMP_CHAT": "-1008888"}
    Config.LEECH_DUMP_CHAT = "-1007777"

    msg = type("Msg", (), {
        "text": "/setdump",
        "from_user": type("User", (), {"id": 9999})(),
        "sender_chat": None,
        "chat": type("Chat", (), {"id": 9999, "type": type("Type", (), {"name": "PRIVATE"})()})(),
    })()

    res = await dc_mod.set_dump_chat(None, msg)
    if isinstance(res, asyncio.Task):
        await res

    assert len(sent) == 1
    assert "DEFAULT DUMP CHAT SETTINGS" in sent[0]
    assert "-1008888" in sent[0]
    assert "-1007777" in sent[0]


@pytest.mark.anyio
async def test_int_up_dest_no_startswith_error(monkeypatch):
    """Ensure integer up_dest (e.g. dump chat id -1001234567890) never causes 'int' object has no attribute 'startswith'"""
    from bot.helper.ext_utils import links_utils
    from bot.helper.listeners.task_listener import TaskListener

    # 1. Test links_utils with integer
    assert links_utils.is_gdrive_id(-1001234567890) is False
    assert links_utils.is_rclone_path(-1001234567890) is False
    assert links_utils.is_magnet(-1001234567890) is False
    assert links_utils.is_url(-1001234567890) is False
    assert links_utils.is_share_link(-1001234567890) is False
    assert links_utils.is_tldv_link(-1001234567890) is False

    # 2. Test TaskListener.before_start with int up_dest
    fake_msg = type("Msg", (), {
        "id": 100,
        "from_user": type("User", (), {"id": 12345})(),
        "chat": type("Chat", (), {"id": 12345, "type": type("Type", (), {"name": "PRIVATE"})()})(),
    })()
    listener = TaskListener.__new__(TaskListener)
    listener.message = fake_msg
    from bot.helper.common import TaskConfig
    TaskConfig.__init__(listener)
    listener.is_leech = True
    listener.up_dest = -1001234567890

    fake_member = type("Member", (), {
        "privileges": type("Privileges", (), {
            "can_manage_chat": True,
            "can_delete_messages": True,
        })(),
    })()
    fake_chat = type("Chat", (), {
        "id": -1001234567890,
        "is_admin": True,
        "type": type("ChatType", (), {"name": "SUPERGROUP"})(),
        "get_member": lambda *a, **k: asyncio.sleep(0, result=fake_member),
    })()
    fake_client = type("Client", (), {
        "get_chat": lambda self, chat_id: asyncio.sleep(0, result=fake_chat),
        "get_chat_member": lambda self, chat_id, user_id: asyncio.sleep(0, result=fake_member),
        "me": type("Me", (), {"id": 11111})(),
    })()
    listener.client = fake_client

    monkeypatch.setattr(listener, "get_token_path", lambda dest: "token")
    monkeypatch.setattr(listener, "get_config_path", lambda dest: "config")

    # before_start should run without raising AttributeError: 'int' object has no attribute 'startswith'
    await listener.before_start()
    assert listener.up_dest == -1001234567890

    # 3. Test gdrive clone and upload user_setting with int up_dest
    from bot.helper.mirror_leech_utils.gdrive_utils.clone import GoogleDriveClone
    from bot.helper.mirror_leech_utils.gdrive_utils.upload import GoogleDriveUpload

    class DummyListener:
        up_dest = -1001234567890
        link = "https://example.com"
        user_id = 12345

    dummy = DummyListener()
    clone_obj = GoogleDriveClone.__new__(GoogleDriveClone)
    clone_obj.listener = dummy
    clone_obj.user_setting()

    upload_obj = GoogleDriveUpload.__new__(GoogleDriveUpload)
    upload_obj.listener = dummy
    upload_obj.user_setting()

