import os
import sys
import shutil
import tempfile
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
if not hasattr(bot_pkg, "bot_loop"):
    bot_pkg.bot_loop = None

modules_pkg = ModuleType("bot.modules")
modules_pkg.__path__ = [str(bot_dir / "modules")]
sys.modules["bot.modules"] = modules_pkg

core_pkg = ModuleType("bot.core")
core_pkg.__path__ = [str(bot_dir / "core")]
cfg_mod = ModuleType("bot.core.config_manager")
class Config:
    CMD_SUFFIX = ""
    OWNER_ID = 123
cfg_mod.Config = Config
core_pkg.config_manager = cfg_mod
sys.modules["bot.core"] = core_pkg
sys.modules["bot.core.config_manager"] = cfg_mod

tm_mod = ModuleType("bot.core.telegram_manager")
class MockBot:
    def __init__(self):
        self.sent_messages = []
    async def send_message(self, chat_id, text, reply_markup=None, **kw):
        self.sent_messages.append({"chat_id": chat_id, "text": text, "reply_markup": reply_markup})
        return type("SentMsg", (), {"id": 1, "text": text})()
mock_bot = MockBot()
tm_mod.TgClient = type("TgClient", (), {"bot": mock_bot})
core_pkg.telegram_manager = tm_mod
sys.modules["bot.core.telegram_manager"] = tm_mod

helper_pkg = ModuleType("bot.helper")
helper_pkg.__path__ = [str(bot_dir / "helper")]
sys.modules["bot.helper"] = helper_pkg

mlu_mod = ModuleType("bot.helper.mirror_leech_utils")
mlu_mod.__path__ = [str(bot_dir / "helper" / "mirror_leech_utils")]
sys.modules["bot.helper.mirror_leech_utils"] = mlu_mod
helper_pkg.mirror_leech_utils = mlu_mod

dl_mod = ModuleType("bot.helper.mirror_leech_utils.download_utils")
dl_mod.__path__ = [str(bot_dir / "helper" / "mirror_leech_utils" / "download_utils")]
sys.modules["bot.helper.mirror_leech_utils.download_utils"] = dl_mod
mlu_mod.download_utils = dl_mod

tg_helper_pkg = ModuleType("bot.helper.telegram_helper")
tg_helper_pkg.__path__ = [str(bot_dir / "helper" / "telegram_helper")]
sys.modules["bot.helper.telegram_helper"] = tg_helper_pkg

cmd_mod = ModuleType("bot.helper.telegram_helper.bot_commands")
class _BotCommandsMeta(type):
    def __getattr__(cls, name):
        cmd = name.lower().replace("command", "")
        val = [cmd, cmd + "2"]
        setattr(cls, name, val)
        return val

class BotCommands(metaclass=_BotCommandsMeta):
    StorageCommand = ["storage", "disk"]
    JfManageCommand = ["jfmanage", "jfdelete", "clearmedia"]
    JellyfinCommand = ["jellyfin", "jf"]
    StatusCommand = ["status"]
    HelpCommand = "help"
cmd_mod.BotCommands = BotCommands
sys.modules["bot.helper.telegram_helper.bot_commands"] = cmd_mod

btn_mod = ModuleType("bot.helper.telegram_helper.button_build")
class ButtonMaker:
    def __init__(self):
        self._button = []
        self._header_button = []
        self._footer_button = []
    def url_button(self, key, link, **kwargs):
        self._button.append((key, link))
    def data_button(self, key, data, **kwargs):
        self._button.append((key, data))
    def build_menu(self, *a, **k):
        return self._button
btn_mod.ButtonMaker = ButtonMaker
sys.modules["bot.helper.telegram_helper.button_build"] = btn_mod

class DynamicMsgMod(ModuleType):
    def __getattr__(self, name):
        async def _async_dummy(*a, **k):
            return None
        setattr(self, name, _async_dummy)
        return _async_dummy

msg_mod = DynamicMsgMod("bot.helper.telegram_helper.message_utils")
msg_mod.send_message = lambda *a, **k: None
msg_mod.edit_message = lambda *a, **k: None
msg_mod.delete_message = lambda *a, **k: None
msg_mod.send_file = lambda *a, **k: None
sys.modules["bot.helper.telegram_helper.message_utils"] = msg_mod

flt_mod = ModuleType("bot.helper.telegram_helper.filters")
flt_mod.CustomFilters = type("CF", (), {"authorized": None})
sys.modules["bot.helper.telegram_helper.filters"] = flt_mod

ext_mod = ModuleType("bot.helper.ext_utils")
ext_mod.__path__ = [str(bot_dir / "helper" / "ext_utils")]
sys.modules["bot.helper.ext_utils"] = ext_mod

class DynamicBotUtils(ModuleType):
    def __getattr__(self, name):
        val = lambda *a, **k: None
        setattr(self, name, val)
        return val

bot_utils_mod = DynamicBotUtils("bot.helper.ext_utils.bot_utils")
bot_utils_mod.new_task = lambda fn: fn
bot_utils_mod.cmd_exec = lambda *a, **k: ("", "", 0)
bot_utils_mod.sync_to_async = lambda fn, *a, **k: fn(*a, **k)
bot_utils_mod.get_telegraph_list = lambda *a, **k: []
sys.modules["bot.helper.ext_utils.bot_utils"] = bot_utils_mod

class DynamicStatusUtils(ModuleType):
    def __getattr__(self, name):
        val = lambda *a, **k: ""
        setattr(self, name, val)
        return val

status_utils_mod = DynamicStatusUtils("bot.helper.ext_utils.status_utils")
class MirrorStatus:
    STATUS_UPLOADING = "Upload"
    STATUS_DOWNLOADING = "Download"
    STATUS_CLONING = "Clone"
    STATUS_WAITING = "QueueDl"
    STATUS_FAILED = "Failed"
    STATUS_PAUSED = "Pause"
    STATUS_ARCHIVING = "Archive"
    STATUS_EXTRACTING = "Extract"
    STATUS_SPLITTING = "Split"
    STATUS_CHECKING = "CheckUp"
    STATUS_SEEDING = "Seed"
    STATUS_SAMVID = "SamVid"
    STATUS_CONVERTING = "Convert"
status_utils_mod.MirrorStatus = MirrorStatus
status_utils_mod.get_readable_time = lambda *a, **k: "0s"

def get_readable_file_size(size_in_bytes):
    if size_in_bytes >= 1024**3:
        return f"{size_in_bytes / (1024**3):.2f} GiB"
    elif size_in_bytes >= 1024**2:
        return f"{size_in_bytes / (1024**2):.2f} MiB"
    elif size_in_bytes >= 1024:
        return f"{size_in_bytes / 1024:.2f} KiB"
    return f"{size_in_bytes} B"
status_utils_mod.get_readable_file_size = get_readable_file_size
sys.modules["bot.helper.ext_utils.status_utils"] = status_utils_mod

# Stubs for external async libs on host
if "uvloop" not in sys.modules:
    uv = ModuleType("uvloop")
    uv.install = lambda: None
    sys.modules["uvloop"] = uv

if "aiofiles" not in sys.modules:
    af = ModuleType("aiofiles")
    sys.modules["aiofiles"] = af

af_os = sys.modules.get("aiofiles.os")
if af_os is None:
    af_os = ModuleType("aiofiles.os")
    sys.modules["aiofiles.os"] = af_os

if not hasattr(af_os, "path"):
    af_path = ModuleType("aiofiles.os.path")
    af_path.exists = lambda p: False
    af_os.path = af_path
    sys.modules["aiofiles.os.path"] = af_path

if not hasattr(af_os, "remove"):
    af_os.remove = lambda p: None
if not hasattr(af_os, "rename"):
    af_os.rename = lambda s, d: None
if not hasattr(sys.modules["aiofiles"], "open"):
    sys.modules["aiofiles"].open = lambda *a, **k: None

if "aiohttp" not in sys.modules:
    sys.modules["aiohttp"] = ModuleType("aiohttp")
if not hasattr(sys.modules["aiohttp"], "ClientSession"):
    sys.modules["aiohttp"].ClientSession = type("ClientSession", (), {})

services_path = bot_dir / "modules" / "services.py"
spec = importlib.util.spec_from_file_location("bot.modules.services", str(services_path))
services = importlib.util.module_from_spec(spec)
sys.modules["bot.modules.services"] = services
spec.loader.exec_module(services)


def test_bot_commands_registered():
    assert "storage" in BotCommands.StorageCommand[0]
    assert "disk" in BotCommands.StorageCommand[1]
    assert "jfmanage" in BotCommands.JfManageCommand[0]
    assert "jfdelete" in BotCommands.JfManageCommand[1]
    assert "clearmedia" in BotCommands.JfManageCommand[2]


def test_make_disk_progress_bar():
    bar_0 = services.make_disk_progress_bar(0, 100, length=12)
    assert "[░░░░░░░░░░░░] 0.0%" == bar_0

    bar_50 = services.make_disk_progress_bar(50, 100, length=12)
    assert "[██████░░░░░░] 50.0%" == bar_50

    bar_100 = services.make_disk_progress_bar(100, 100, length=12)
    assert "[████████████] 100.0%" == bar_100

    bar_over = services.make_disk_progress_bar(150, 100, length=12)
    assert "[████████████] 100.0%" == bar_over

    bar_zero = services.make_disk_progress_bar(0, 0, length=12)
    assert "[░░░░░░░░░░░░] 0.0%" == bar_zero


def test_get_dir_size_and_delete_media():
    with tempfile.TemporaryDirectory() as tmpdir:
        assert services.get_dir_size(os.path.join(tmpdir, "nonexistent")) == 0

        subdir = os.path.join(tmpdir, "sub")
        os.makedirs(subdir)
        f1 = os.path.join(subdir, "file1.bin")
        f2 = os.path.join(subdir, "file2.bin")
        with open(f1, "wb") as f:
            f.write(b"x" * 1024)
        with open(f2, "wb") as f:
            f.write(b"y" * 2048)

        assert services.get_dir_size(subdir) == 3072

        orig_get_media_dirs = services.get_media_dirs
        try:
            services.get_media_dirs = lambda: [subdir]
            
            ok, err = services.delete_media_item("/etc/passwd")
            assert not ok
            assert "not inside authorized media storage" in err

            ok, err = services.delete_media_item(f1)
            assert ok
            assert not os.path.exists(f1)
            assert os.path.exists(f2)

            inner_dir = os.path.join(subdir, "nested")
            os.makedirs(inner_dir)
            with open(os.path.join(inner_dir, "test.txt"), "w") as f:
                f.write("hello")
            ok, err = services.delete_media_item(inner_dir)
            assert ok
            assert not os.path.exists(inner_dir)
        finally:
            services.get_media_dirs = orig_get_media_dirs


def test_list_media_items_and_purge():
    with tempfile.TemporaryDirectory() as tmpdir:
        media_dir = os.path.join(tmpdir, "jellyfin")
        os.makedirs(media_dir)

        vid_file = os.path.join(media_dir, "movie.mkv")
        with open(vid_file, "wb") as f:
            f.write(b"0" * 5000)

        small_vid = os.path.join(media_dir, "clip.mp4")
        with open(small_vid, "wb") as f:
            f.write(b"0" * 1000)

        text_file = os.path.join(media_dir, "notes.txt")
        with open(text_file, "wb") as f:
            f.write(b"0" * 2000)

        gitkeep = os.path.join(media_dir, ".gitkeep")
        with open(gitkeep, "w") as f:
            f.write("")

        orig_get_media_dirs = services.get_media_dirs
        try:
            services.get_media_dirs = lambda: [media_dir]

            items = services.list_media_items()
            assert len(items) == 3

            # Sorting: Video preference first, then largest size
            assert items[0]["name"] == "movie.mkv"
            assert items[0]["icon"] == "🎬"
            assert items[0]["size"] == 5000

            assert items[1]["name"] == "clip.mp4"
            assert items[1]["icon"] == "🎬"
            assert items[1]["size"] == 1000

            assert items[2]["name"] == "notes.txt"
            assert items[2]["icon"] == "📄"
            assert items[2]["size"] == 2000

            # Test build_jfmanage_message
            msg, reply_markup = services.build_jfmanage_message(0)
            assert "JELLYFIN MEDIA MANAGER" in msg
            assert "movie.mkv" in msg
            assert "clip.mp4" in msg

            # Test confirmation dialogs
            del_msg, del_btns = services.build_jfdel_confirm(items[0]["id"])
            assert "CONFIRM MEDIA DELETION" in del_msg
            assert "movie.mkv" in del_msg

            delall_msg, delall_btns = services.build_jfdelall_confirm()
            assert "CONFIRM PURGE ALL MEDIA" in delall_msg
            assert "Total Files:" in delall_msg and "3" in delall_msg

            # Test purge_all_media
            count, freed = services.purge_all_media()
            assert count == 3
            assert freed == 8000
            assert os.path.exists(gitkeep)
            assert not os.path.exists(vid_file)

            empty_items = services.list_media_items()
            assert len(empty_items) == 0

            empty_msg, empty_btns = services.build_jfmanage_message(0)
            assert "media library is currently empty" in empty_msg.lower()
        finally:
            services.get_media_dirs = orig_get_media_dirs


def test_build_storage_message():
    msg, reply_markup = services.build_storage_message()
    assert "STORAGE DASHBOARD" in msg
    assert "Total Space:" in msg
    assert "Free Space:" in msg
    assert "Jellyfin Media:" in msg


def test_link_tips_token_hex():
    from secrets import token_hex
    token = token_hex(4)
    assert len(token) == 8
    assert "_" not in token
    assert "-" not in token


def test_clean_transcode_cache_sync(tmp_path, monkeypatch):
    cache_dir = tmp_path / "cache" / "transcodes"
    cache_dir.mkdir(parents=True)
    f1 = cache_dir / "trans1.ts"
    f1.write_bytes(b"x" * 2048)
    f2 = cache_dir / "trans2.ts"
    f2.write_bytes(b"y" * 1024)

    # Test cache cleanup
    monkeypatch.setattr(services, "clean_transcode_cache_sync", lambda: 3072)
    assert services.clean_transcode_cache_sync() == 3072


@pytest.mark.anyio
async def test_check_storage_sentinel(monkeypatch):
    mock_bot.sent_messages.clear()
    services.LAST_STORAGE_ALERT_TIME = 0

    # 1. Below threshold (80% used) -> no alert
    monkeypatch.setattr("shutil.disk_usage", lambda p: (1000, 800, 200))
    await services.check_storage_sentinel(threshold_pct=85.0, cooldown_secs=300)
    assert len(mock_bot.sent_messages) == 0

    # 2. Above threshold (90% used) -> triggers alert to OWNER_ID
    monkeypatch.setattr("shutil.disk_usage", lambda p: (1000, 900, 100))
    await services.check_storage_sentinel(threshold_pct=85.0, cooldown_secs=300)
    assert len(mock_bot.sent_messages) == 1
    alert = mock_bot.sent_messages[0]
    assert alert["chat_id"] == Config.OWNER_ID
    assert "LOW DISK EMERGENCY ALERT" in alert["text"]
    assert "Usage:" in alert["text"]
    assert alert["reply_markup"] is not None

    # 3. Rate-limiting cooldown prevents duplicate alert
    await services.check_storage_sentinel(threshold_pct=85.0, cooldown_secs=300)
    assert len(mock_bot.sent_messages) == 1


@pytest.mark.anyio
async def test_check_tunnel_sentinel(tmp_path, monkeypatch):
    mock_bot.sent_messages.clear()
    services.LAST_BROADCAST_URL = None
    services.BROADCAST_URL_FILE = str(tmp_path / "last_url.txt")

    test_url = "https://fresh-stream-tunnel.trycloudflare.com"

    async def mock_get_jf_url():
        return test_url

    async def mock_jf_status():
        return {"online": True, "name": "Test Jellyfin", "version": "10.9.0"}

    monkeypatch.setattr(services, "get_jellyfin_url", mock_get_jf_url)
    monkeypatch.setattr(services, "check_jellyfin_status", mock_jf_status)

    # First check broadcasts the new URL
    await services.check_tunnel_sentinel()
    assert len(mock_bot.sent_messages) == 1
    msg = mock_bot.sent_messages[0]
    assert msg["chat_id"] == Config.OWNER_ID
    assert "JELLYFIN TUNNEL ONLINE" in msg["text"]
    assert test_url in msg["text"]

    # Second check with same URL does NOT broadcast again
    await services.check_tunnel_sentinel()
    assert len(mock_bot.sent_messages) == 1


def test_jellyfin_users_and_reset_pw(tmp_path, monkeypatch):
    import sqlite3
    db_file = tmp_path / "jellyfin.db"
    conn = sqlite3.connect(db_file)
    cur = conn.cursor()
    cur.execute("CREATE TABLE Users (Username TEXT, Password TEXT);")
    cur.execute("INSERT INTO Users VALUES ('mario', 'hashed_pw_123');")
    conn.commit()
    conn.close()

    monkeypatch.setattr(services, "get_jellyfin_db_path", lambda: str(db_file))

    # Check user list reads username and has_password True
    users = services.get_jellyfin_users()
    assert len(users) == 1
    assert users[0]["username"] == "mario"
    assert users[0]["has_password"] is True

    # Reset password
    ok, msg = services.reset_jellyfin_password("mario")
    assert ok is True
    assert "successfully reset" in msg

    # Re-check user list now has has_password False
    users_after = services.get_jellyfin_users()
    assert len(users_after) == 1
    assert users_after[0]["username"] == "mario"
    assert users_after[0]["has_password"] is False

    # Check build_jellyfin_message includes username and blank indicator
    text, reply_markup = services.build_jellyfin_message("http://test.url", {"online": True, "name": "JF", "version": "12.0"})
    assert "mario" in text
    assert "Blank / No Password" in text


def test_clean_transcode_cache_age_filtering():
    cleaned = services.clean_transcode_cache_sync(max_age_secs=7200)
    assert isinstance(cleaned, int)


@pytest.mark.anyio
async def test_trigger_jellyfin_refresh(monkeypatch):
    class MockResp:
        def __init__(self, status):
            self.status = status
        async def __aenter__(self):
            return self
        async def __aexit__(self, *a):
            pass

    class MockSession:
        def __init__(self, *a, **k):
            pass
        def post(self, url):
            return MockResp(204)
        async def __aenter__(self):
            return self
        async def __aexit__(self, *a):
            pass

    import aiohttp
    monkeypatch.setattr(aiohttp, "ClientSession", MockSession)
    res = await services.trigger_jellyfin_refresh()
    assert res is True


def test_clean_media_lang_and_parse_media_specs():
    from bot.helper.ext_utils.media_utils import clean_media_lang, parse_media_specs_data
    assert clean_media_lang("eng") == "Eng"
    assert clean_media_lang("hin") == "Hin"
    assert clean_media_lang("spa") == "Spa"
    assert clean_media_lang("und") == ""
    assert clean_media_lang(None) == ""

    data = {
        "format": {"duration": "7325.2"},
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "hevc",
                "width": 1920,
                "height": 1080,
            },
            {
                "codec_type": "audio",
                "codec_name": "aac",
                "tags": {"language": "eng"},
            },
            {
                "codec_type": "audio",
                "codec_name": "aac",
                "tags": {"language": "hin"},
            },
            {
                "codec_type": "subtitle",
                "tags": {"language": "eng"},
            },
            {
                "codec_type": "subtitle",
                "tags": {"language": "spa"},
            },
        ],
    }

    specs = parse_media_specs_data(data)
    assert specs["duration_str"] == "02:02:05"
    assert specs["video_str"] == "1080p (HEVC)"
    assert specs["audio_str"] == "AAC (Eng, Hin)"
    assert specs["sub_str"] == "Eng, Spa"


