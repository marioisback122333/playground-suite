import sys
from pathlib import Path
from types import ModuleType
import importlib.util
from configparser import ConfigParser
import os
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
    UPLOAD_PATHS = {}


cfg_mod.Config = Config
core_pkg.config_manager = cfg_mod
sys.modules["bot.core"] = core_pkg
sys.modules["bot.core.config_manager"] = cfg_mod

helper_pkg = ModuleType("bot.helper")
helper_pkg.__path__ = [str(bot_dir / "helper")]
sys.modules["bot.helper"] = helper_pkg
bot_pkg.helper = helper_pkg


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
    MegaPreviewCommand = ["preview"]
    GdPreviewCommand = ["gdpreview"]
    MegaSetCommand = ["megaset"]
    MegaStatusCommand = "megastatus"
    DriveSetCommand = ["driveset"]
    DriveStatusCommand = ["drivestatus"]
    GdMirrorCommand = ["gdmirror"]
    MegaMirrorCommand = ["megamirror"]
    FileSearchCommand = ["filesearch", "find"]
    MegaSearchCommand = ["megasearch", "megafind"]




cmd_mod.BotCommands = BotCommands
sys.modules["bot.helper.telegram_helper.bot_commands"] = cmd_mod

btn_mod = ModuleType("bot.helper.telegram_helper.button_build")


class ButtonMaker:

    def __init__(self):
        self._button = []
        self.inline_keyboard = []

    def data_button(self, text, data):
        self._button.append((text, data))

    def build_menu(self, n=1):
        menu = []
        for i in range(0, len(self._button), n):
            menu.append(self._button[i : i + n])
        self.inline_keyboard = menu
        return self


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
sys.modules["bot.helper.telegram_helper.message_utils"] = msg_mod

flt_mod = ModuleType("bot.helper.telegram_helper.filters")
flt_mod.CustomFilters = type("CF", (), {"authorized": None})
sys.modules["bot.helper.telegram_helper.filters"] = flt_mod

ext_mod = ModuleType("bot.helper.ext_utils")
ext_mod.__path__ = [str(bot_dir / "helper" / "ext_utils")]
sys.modules["bot.helper.ext_utils"] = ext_mod
helper_pkg.ext_utils = ext_mod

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
ext_mod.bot_utils = bot_utils_mod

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
status_utils_mod.get_readable_file_size = lambda s: f"{s} B"
status_utils_mod.get_readable_time = lambda *a, **k: "0s"
sys.modules["bot.helper.ext_utils.status_utils"] = status_utils_mod
ext_mod.status_utils = status_utils_mod


spec_lu = importlib.util.spec_from_file_location("bot.helper.ext_utils.links_utils", bot_dir / "helper" / "ext_utils" / "links_utils.py")
links_utils_mod = importlib.util.module_from_spec(spec_lu)
sys.modules["bot.helper.ext_utils.links_utils"] = links_utils_mod
spec_lu.loader.exec_module(links_utils_mod)


mlu_mod = ModuleType("bot.helper.mirror_leech_utils")
mlu_mod.__path__ = [str(bot_dir / "helper" / "mirror_leech_utils")]
sys.modules["bot.helper.mirror_leech_utils"] = mlu_mod

gd_utils_mod = ModuleType("bot.helper.mirror_leech_utils.gdrive_utils")
gd_utils_mod.__path__ = [str(bot_dir / "helper" / "mirror_leech_utils" / "gdrive_utils")]
sys.modules["bot.helper.mirror_leech_utils.gdrive_utils"] = gd_utils_mod

gdh_mod = ModuleType("bot.helper.mirror_leech_utils.gdrive_utils.helper")
gdh_mod.GoogleDriveHelper = type("GoogleDriveHelper", (), {
    "authorize": lambda self: None,
    "get_id_from_url": lambda self, u: "testid",
})
sys.modules["bot.helper.mirror_leech_utils.gdrive_utils.helper"] = gdh_mod

dl_utils_mod = ModuleType("bot.helper.mirror_leech_utils.download_utils")
dl_utils_mod.__path__ = [str(bot_dir / "helper" / "mirror_leech_utils" / "download_utils")]
sys.modules["bot.helper.mirror_leech_utils.download_utils"] = dl_utils_mod

spec_mp_dl = importlib.util.spec_from_file_location(
    "bot.helper.mirror_leech_utils.download_utils.mega_preview",
    str(bot_dir / "helper" / "mirror_leech_utils" / "download_utils" / "mega_preview.py"),
)
mp_dl_mod = importlib.util.module_from_spec(spec_mp_dl)
sys.modules["bot.helper.mirror_leech_utils.download_utils.mega_preview"] = mp_dl_mod
spec_mp_dl.loader.exec_module(mp_dl_mod)


spec_gp_dl = importlib.util.spec_from_file_location(
    "bot.helper.mirror_leech_utils.download_utils.gdrive_preview",
    str(bot_dir / "helper" / "mirror_leech_utils" / "download_utils" / "gdrive_preview.py"),
)
gp_dl_mod = importlib.util.module_from_spec(spec_gp_dl)
sys.modules["bot.helper.mirror_leech_utils.download_utils.gdrive_preview"] = gp_dl_mod
spec_gp_dl.loader.exec_module(gp_dl_mod)



mirror_mod = ModuleType("bot.modules.mirror_leech")
mirror_mod.Mirror = type("Mirror", (), {"new_event": lambda self: None})
sys.modules["bot.modules.mirror_leech"] = mirror_mod

# Pyrogram stubs
pyro = ModuleType("pyrogram")
pyro_handlers = ModuleType("pyrogram.handlers")
pyro_handlers.MessageHandler = type("MH", (), {})
pyro_handlers.CallbackQueryHandler = type("CQH", (), {})
pyro_filters = ModuleType("pyrogram.filters")
pyro_filters.command = lambda *a, **k: None
pyro_filters.regex = lambda *a, **k: None
pyro_types = ModuleType("pyrogram.types")
pyro_types.InlineKeyboardMarkup = lambda keyboard: type("KM", (), {"inline_keyboard": keyboard})()
sys.modules["pyrogram"] = pyro
sys.modules["pyrogram.handlers"] = pyro_handlers
sys.modules["pyrogram.filters"] = pyro_filters
sys.modules["pyrogram.types"] = pyro_types

# Telegram manager stub
tm_mod = ModuleType("bot.core.telegram_manager")
tm_mod.TgClient = type("TgClient", (), {"bot": None})
sys.modules["bot.core.telegram_manager"] = tm_mod

# Import target modules
spec_mp = importlib.util.spec_from_file_location("bot.modules.mega_preview", str(bot_dir / "modules" / "mega_preview.py"))
mega_preview_mod = importlib.util.module_from_spec(spec_mp)
sys.modules["bot.modules.mega_preview"] = mega_preview_mod
spec_mp.loader.exec_module(mega_preview_mod)

spec_md = importlib.util.spec_from_file_location("bot.modules.mega_drive_setup", str(bot_dir / "modules" / "mega_drive_setup.py"))
mega_drive_mod = importlib.util.module_from_spec(spec_md)
sys.modules["bot.modules.mega_drive_setup"] = mega_drive_mod
spec_md.loader.exec_module(mega_drive_mod)

_build_folder_overview = mega_preview_mod._build_folder_overview
_build_file_selector_view = mega_preview_mod._build_file_selector_view
_update_rclone_conf_section = mega_drive_mod._update_rclone_conf_section


def test_build_folder_overview():
    session = {
        "provider": "mega",
        "name": "TestFolder",
        "files": [
            {"name": "file1.mkv", "size": 1000, "readable_size": "1 KB"},
            {"name": "file2.mp4", "size": 2000, "readable_size": "2 KB"},
        ]
    }
    caption, markup = _build_folder_overview(session, "sess123")
    assert "TestFolder" in caption
    assert "file1.mkv" in caption
    assert "file2.mp4" in caption
    assert markup is not None


def test_build_file_selector_view():
    session = {
        "provider": "gdrive",
        "name": "DriveFolder",
        "files": [
            {"name": f"episode_{i}.mkv", "size": 1024 * 1024, "readable_size": "1 MB"}
            for i in range(12)
        ],
        "selected": {0, 2},
        "page": 0,
    }
    caption, markup = _build_file_selector_view(session, "sess456")
    assert "FILE SELECTOR" in caption
    assert "2 / 12" in caption
    assert "episode_0.mkv" in caption
    assert markup is not None


def test_rclone_conf_section_update(tmp_path):
    target = str(tmp_path / "rclone.conf")
    from unittest.mock import patch
    with patch("bot.modules.mega_drive_setup.RCLONE_CONF_PATHS", [target]):
        _update_rclone_conf_section("mega", {
            "type": "mega",
            "user": "test@example.com",
            "pass": "obscured123",
        })
        cfg = ConfigParser()
        cfg.read(target)
        assert cfg.has_section("mega")
        assert cfg.get("mega", "user") == "test@example.com"
        assert cfg.get("mega", "pass") == "obscured123"


def test_build_folder_overview_jd_and_filter():
    session = {
        "provider": "mega",
        "name": "SeriesFolder",
        "search_query": "1080p",
        "files": [
            {"name": "ep1_1080p.mkv", "size": 5000, "readable_size": "5 KB"},
        ]
    }
    caption, markup = _build_folder_overview(session, "sess789")
    assert "Filter:" in caption
    assert "1080p" in caption
    all_buttons = [btn[0] for row in markup.inline_keyboard for btn in row]
    assert any("JD Leech" in b for b in all_buttons)
    assert any("JD Mirror" in b for b in all_buttons)


def test_build_file_selector_jd_and_filter():
    session = {
        "provider": "gdrive",
        "name": "MovieCollection",
        "search_query": "4k",
        "files": [
            {"name": "movie_4k.mkv", "size": 1000000, "readable_size": "1 MB"}
        ],
        "selected": {0},
        "page": 0,
    }
    caption, markup = _build_file_selector_view(session, "sess999")
    assert "Filter:" in caption
    assert "4k" in caption
    all_buttons = [btn[0] for row in markup.inline_keyboard for btn in row]
    assert any("JD Leech" in b for b in all_buttons)
    assert any("JD Mirror" in b for b in all_buttons)


@pytest.mark.anyio
async def test_megasearch_handler_unconfigured(monkeypatch):
    sent_messages = []

    async def fake_send_message(message, text, *args, **kwargs):
        sent_messages.append(text)
        return True

    monkeypatch.setattr(mega_preview_mod, "send_message", fake_send_message)
    monkeypatch.setattr(mega_drive_mod, "_get_primary_conf_path", lambda: "/tmp/nonexistent_rclone.conf")


    fake_msg = type("Msg", (), {
        "text": "/megasearch avatar",
        "caption": None,
        "reply_to_message": None,
        "chat": type("Chat", (), {"id": 12345})(),
        "from_user": type("User", (), {"id": 12345})(),
        "id": 1,
    })()

    await mega_preview_mod.megasearch_handler(None, fake_msg)
    assert len(sent_messages) == 1
    assert "not connected yet" in sent_messages[0]


@pytest.mark.anyio
async def test_mega_preview_callback_batch_search(monkeypatch):
    sent_msgs = []
    edit_msgs = []

    async def fake_send(msg, text, *a, **k):
        sent_msgs.append(text)
        return type("M", (), {"from_user": None, "text": ""})()

    async def fake_edit(msg, text, *a, **k):
        edit_msgs.append(text)
        return True

    monkeypatch.setattr(mega_preview_mod, "send_message", fake_send)
    monkeypatch.setattr(mega_preview_mod, "edit_message", fake_edit)

    # Mock Mirror class to not do network calls
    class FakeMirror:
        def __init__(self, *a, **k):
            pass
        async def new_event(self):
            pass

    monkeypatch.setattr(mega_preview_mod, "Mirror", FakeMirror)

    session_id = "testbatch123"
    mega_preview_mod.PREVIEW_SESSIONS[session_id] = {
        "url": "",  # search session has empty url
        "name": "Search: 1080p",
        "provider": "mega",
        "user_id": 12345,
        "files": [
            {"name": "file1.mkv", "url": "mega:folder/file1.mkv", "size": 100},
            {"name": "file2.mkv", "url": "mega:folder/file2.mkv", "size": 200},
        ],
        "selected": set(),
        "page": 0,
    }

    query = type("Query", (), {
        "data": f"mp_leech_{session_id}",
        "from_user": type("User", (), {"id": 12345})(),
        "message": type("Message", (), {"chat": type("Chat", (), {"id": 12345})(), "id": 10})(),
        "answer": lambda *a, **k: pytest.importorskip("asyncio").sleep(0),
    })()

    await mega_preview_mod.mega_preview_callback(None, query)
    assert len(edit_msgs) == 1
    assert "Starting Leech for all 2 files" in edit_msgs[0]
    assert len(sent_msgs) == 2
    assert "file1.mkv" in sent_msgs[0]
    assert "file2.mkv" in sent_msgs[1]


@pytest.mark.anyio
async def test_mega_preview_callback_sort_toggle(monkeypatch):
    edit_msgs = []

    async def fake_edit(msg, text, *a, **k):
        edit_msgs.append((text, k.get("buttons")))
        return True

    monkeypatch.setattr(mega_preview_mod, "edit_message", fake_edit)

    session_id = "sorttoggle123"
    mega_preview_mod.PREVIEW_SESSIONS[session_id] = {
        "url": "https://mega.nz/folder/xyz",
        "name": "MediaFolder",
        "provider": "mega",
        "user_id": 12345,
        "files": [
            {"name": "Sub.srt", "size": 30000, "readable_size": "30 KB", "url": "https://mega.nz/file/1"},
            {"name": "Movie.mkv", "size": 2500000000, "readable_size": "2.5 GB", "url": "https://mega.nz/file/2"},
            {"name": "OST.flac", "size": 40000000, "readable_size": "40 MB", "url": "https://mega.nz/file/3"},
        ],
        "selected": {0},  # selecting Sub.srt
        "page": 0,
        "sort_by": "video",
    }

    # Initial sort: video first
    # Movie.mkv (index 0), OST.flac (index 1), Sub.srt (index 2)
    mega_preview_mod.PREVIEW_SESSIONS[session_id]["files"] = mega_preview_mod.sort_files_by_video_and_size(
        mega_preview_mod.PREVIEW_SESSIONS[session_id]["files"], "video"
    )
    # Re-map selected to Movie.mkv
    mega_preview_mod.PREVIEW_SESSIONS[session_id]["selected"] = {0}

    query = type("Query", (), {
        "data": f"mp_sort_{session_id}",
        "from_user": type("User", (), {"id": 12345})(),
        "message": type("Message", (), {"chat": type("Chat", (), {"id": 12345})(), "id": 10})(),
        "answer": lambda *a, **k: pytest.importorskip("asyncio").sleep(0),
    })()

    # Trigger sort: 1st toggle should transition from "video" to "type_size"
    await mega_preview_mod.mega_preview_callback(None, query)
    sess = mega_preview_mod.PREVIEW_SESSIONS[session_id]
    assert sess["sort_by"] == "type_size"
    assert len(edit_msgs) == 1
    assert "Type (Video/Zip/Img) + Size ⬇" in edit_msgs[0][0]
    # Selected file (Movie.mkv) should still be selected
    selected_file = sess["files"][list(sess["selected"])[0]]
    assert selected_file["name"] == "Movie.mkv"

    # 2nd toggle: should transition to "size"
    await mega_preview_mod.mega_preview_callback(None, query)
    assert sess["sort_by"] == "size"
    assert "Size (Largest ⬇)" in edit_msgs[-1][0]
    assert sess["files"][list(sess["selected"])[0]]["name"] == "Movie.mkv"

    # 3rd toggle: should transition to "name"
    await mega_preview_mod.mega_preview_callback(None, query)
    assert sess["sort_by"] == "name"
    assert "Name (A-Z)" in edit_msgs[-1][0]

    # 4th toggle: should transition back to "video"
    await mega_preview_mod.mega_preview_callback(None, query)
    assert sess["sort_by"] == "video"
    assert "Videos First (Size ⬇)" in edit_msgs[-1][0]


def test_build_folder_overview_auto_extract():
    session_off = {
        "provider": "mega",
        "name": "ArchiveFolder",
        "auto_extract": False,
        "files": [{"name": "archive.rar", "size": 1000, "readable_size": "1 KB"}]
    }
    cap_off, markup_off = _build_folder_overview(session_off, "s_off")
    assert "Auto-Extract:</b> <code>OFF ⬜</code>" in cap_off
    all_btns_off = [btn[0] for row in markup_off.inline_keyboard for btn in row]
    assert any("Extract: OFF ⬜" in b for b in all_btns_off)

    session_on = {
        "provider": "mega",
        "name": "ArchiveFolder",
        "auto_extract": True,
        "files": [{"name": "archive.rar", "size": 1000, "readable_size": "1 KB"}]
    }
    cap_on, markup_on = _build_folder_overview(session_on, "s_on")
    assert "Auto-Extract:</b> <code>ON ✅</code>" in cap_on
    all_btns_on = [btn[0] for row in markup_on.inline_keyboard for btn in row]
    assert any("Extract: ON ✅" in b for b in all_btns_on)


def test_build_file_selector_view_auto_extract():
    session = {
        "provider": "gdrive",
        "name": "ZipFiles",
        "auto_extract": True,
        "files": [{"name": "part1.zip", "size": 5000, "readable_size": "5 KB"}],
        "selected": set(),
        "page": 0,
    }
    cap, markup = _build_file_selector_view(session, "s_sel")
    assert "Auto-Extract:</b> <code>ON ✅</code>" in cap
    all_btns = [btn[0] for row in markup.inline_keyboard for btn in row]
    assert any("Extract: ON ✅" in b for b in all_btns)


@pytest.mark.anyio
async def test_mega_preview_callback_auto_extract_toggle(monkeypatch):
    edit_msgs = []

    async def fake_edit(msg, text, buttons=None, *args, **kwargs):
        edit_msgs.append((text, buttons))
        return True

    monkeypatch.setattr(mega_preview_mod, "edit_message", fake_edit)

    session_id = "exttogglesess"
    mega_preview_mod.PREVIEW_SESSIONS[session_id] = {
        "url": "https://mega.nz/folder/abc",
        "name": "TestExtract",
        "provider": "mega",
        "user_id": 999,
        "auto_extract": False,
        "files": [{"name": "video.rar", "size": 2000, "readable_size": "2 KB", "url": "https://mega.nz/file/r"}],
        "selected": set(),
        "page": 0,
    }

    query_ext = type("Query", (), {
        "data": f"mp_ext_{session_id}",
        "from_user": type("User", (), {"id": 999})(),
        "message": type("Message", (), {"chat": type("Chat", (), {"id": 999})(), "id": 20})(),
        "answer": lambda *a, **k: pytest.importorskip("asyncio").sleep(0),
    })()

    # 1. Toggle from overview -> becomes True
    await mega_preview_mod.mega_preview_callback(None, query_ext)
    assert mega_preview_mod.PREVIEW_SESSIONS[session_id]["auto_extract"] is True
    assert "Auto-Extract:</b> <code>ON ✅</code>" in edit_msgs[-1][0]

    # 2. Toggle from selector -> becomes False
    query_extsel = type("Query", (), {
        "data": f"mp_extsel_{session_id}",
        "from_user": type("User", (), {"id": 999})(),
        "message": type("Message", (), {"chat": type("Chat", (), {"id": 999})(), "id": 21})(),
        "answer": lambda *a, **k: pytest.importorskip("asyncio").sleep(0),
    })()
    await mega_preview_mod.mega_preview_callback(None, query_extsel)
    assert mega_preview_mod.PREVIEW_SESSIONS[session_id]["auto_extract"] is False
    assert "Auto-Extract:</b> <code>OFF ⬜</code>" in edit_msgs[-1][0]





