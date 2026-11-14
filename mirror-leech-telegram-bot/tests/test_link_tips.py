import importlib.util
from pathlib import Path
from types import ModuleType
import sys
import pytest

# Setup minimal stubs for testing link_tips without external runtime dependencies
bot_pkg = sys.modules.get("bot")
if bot_pkg is None:
    bot_pkg = ModuleType("bot")
    bot_pkg.__path__ = [str(Path(__file__).resolve().parent.parent / "bot")]
    sys.modules["bot"] = bot_pkg
if not hasattr(bot_pkg, "LOGGER"):
    bot_pkg.LOGGER = type("L", (), {
        "info": staticmethod(lambda *a, **k: None),
        "error": staticmethod(lambda *a, **k: None),
        "warning": staticmethod(lambda *a, **k: None),
    })
if not hasattr(bot_pkg, "bot_loop"):
    bot_pkg.bot_loop = None

mirror_mod = ModuleType("bot.modules.mirror_leech")
mirror_mod.Mirror = type("Mirror", (), {"new_event": lambda self: None})
sys.modules["bot.modules.mirror_leech"] = mirror_mod

modules_pkg = ModuleType("bot.modules")
modules_pkg.__path__ = []
sys.modules["bot.modules"] = modules_pkg

core_pkg = ModuleType("bot.core")
cfg_mod = ModuleType("bot.core.config_manager")


class Config:
    CMD_SUFFIX = ""
    OWNER_ID = 123


cfg_mod.Config = Config
core_pkg.config_manager = cfg_mod
sys.modules["bot.core"] = core_pkg
sys.modules["bot.core.config_manager"] = cfg_mod

helper_pkg = ModuleType("bot.helper")
tg_helper_pkg = ModuleType("bot.helper.telegram_helper")
cmd_mod = ModuleType("bot.helper.telegram_helper.bot_commands")


class BotCommands:
    LeechCommand = ["leech"]
    JfLeechCommand = ["jfleech"]
    YtdlLeechCommand = ["ytdlleech"]
    QbLeechCommand = ["qbleech"]
    NzbLeechCommand = ["nzbleech"]
    GallerydlLeechCommand = ["gdlleech"]
    CloneCommand = "clone"
    CountCommand = "count"
    NzbSearchCommand = "nzbsearch"
    MegaPreviewCommand = ["preview"]
    GdPreviewCommand = ["gdpreview"]
    TipCommand = ["tip"]
    MegaMirrorCommand = ["megamirror"]
    GdMirrorCommand = ["gdmirror"]
    MegaSetCommand = ["megaset"]
    MegaStatusCommand = "megastatus"
    DriveSetCommand = ["driveset"]
    DriveStatusCommand = ["drivestatus"]
    JdLeechCommand = ["jdleech"]
    JdMirrorCommand = ["jdmirror"]



cmd_mod.BotCommands = BotCommands

btn_mod = ModuleType("bot.helper.telegram_helper.button_build")


class ButtonMaker:

    def __init__(self):
        self.buttons = []

    def data_button(self, text, data):
        self.buttons.append((text, data))

    def build_menu(self, n):
        return self.buttons


btn_mod.ButtonMaker = ButtonMaker

msg_mod = ModuleType("bot.helper.telegram_helper.message_utils")
msg_mod.send_message = lambda *a, **k: None
msg_mod.edit_message = lambda *a, **k: None
msg_mod.delete_message = lambda *a, **k: None

flt_mod = ModuleType("bot.helper.telegram_helper.filters")
flt_mod.CustomFilters = type("CF", (), {"authorized": None})

ext_mod = ModuleType("bot.helper.ext_utils.bot_utils")
ext_mod.new_task = lambda fn: fn

pyro_flt = ModuleType("pyrogram.filters")
pyro_flt.regex = lambda p: p
sys.modules["pyrogram"] = ModuleType("pyrogram")
sys.modules["pyrogram.filters"] = pyro_flt

sys.modules["bot.helper"] = helper_pkg
sys.modules["bot.helper.telegram_helper"] = tg_helper_pkg
sys.modules["bot.helper.telegram_helper.bot_commands"] = cmd_mod
sys.modules["bot.helper.telegram_helper.button_build"] = btn_mod
sys.modules["bot.helper.telegram_helper.message_utils"] = msg_mod
sys.modules["bot.helper.telegram_helper.filters"] = flt_mod
sys.modules["bot.helper.ext_utils"] = ModuleType("bot.helper.ext_utils")
sys.modules["bot.helper.ext_utils.bot_utils"] = ext_mod

# Dynamically import link_tips
link_tips_path = Path(__file__).resolve().parent.parent / "bot" / "modules" / "link_tips.py"
spec = importlib.util.spec_from_file_location("bot.modules.link_tips", str(link_tips_path))
mod = importlib.util.module_from_spec(spec)
sys.modules["bot.modules.link_tips"] = mod
spec.loader.exec_module(mod)

detect_domain_key = mod.detect_domain_key
build_tip_message = mod.build_tip_message
DOMAIN_INFO = mod.DOMAIN_INFO


def test_detect_domain_key():
    # MEGA
    assert detect_domain_key("https://mega.nz/file/abc123#key") == "mega"
    assert detect_domain_key("https://mega.co.nz/#F!folder!key") == "mega"

    # YouTube
    assert detect_domain_key("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "youtube"
    assert detect_domain_key("https://youtu.be/dQw4w9WgXcQ") == "youtube"

    # Torrent / Magnet
    assert detect_domain_key("magnet:?xt=urn:btih:d3b07384d113edec49eaa6238ad5ff00") == "torrent"
    assert detect_domain_key("https://releases.ubuntu.com/22.04/ubuntu-22.04.iso.torrent") == "torrent"

    # Google Drive
    assert detect_domain_key("https://drive.google.com/file/d/1a2b3c/view") == "gdrive"

    # Telegram
    assert detect_domain_key("https://t.me/c/123456/789") == "telegram"
    assert detect_domain_key("https://telegram.me/channel/100") == "telegram"

    # Social media
    assert detect_domain_key("https://www.instagram.com/p/ABC123xyz/") == "social"
    assert detect_domain_key("https://twitter.com/user/status/123456789") == "social"
    assert detect_domain_key("https://x.com/user/status/123456789") == "social"
    assert detect_domain_key("https://www.reddit.com/r/videos/comments/xyz/") == "social"
    assert detect_domain_key("https://www.tiktok.com/@user/video/123456789") == "social"

    # Cloud lockers
    assert detect_domain_key("https://www.mediafire.com/file/abc123/sample.zip/file") == "cloud_host"
    assert detect_domain_key("https://gofile.io/d/abc123") == "cloud_host"
    assert detect_domain_key("https://buzzheavier.com/f/xyz789") == "cloud_host"
    assert detect_domain_key("https://pixeldrain.com/u/abc123") == "cloud_host"
    assert detect_domain_key("https://1fichier.com/?abc123") == "cloud_host"

    # Direct video
    assert detect_domain_key("https://example.com/videos/movie.mkv") == "video_direct"
    assert detect_domain_key("https://cdn.site.org/stream/episode1.mp4?token=abc") == "video_direct"
    assert detect_domain_key("https://mirror.com/clip.webm") == "video_direct"

    # Usenet
    assert detect_domain_key("https://nzbgeek.info/download.nzb?id=123") == "usenet"

    # Generic
    assert detect_domain_key("https://github.com/torvalds/linux/archive/master.tar.gz") == "generic"


def test_build_tip_message_content():
    url = "https://mega.nz/file/abc#xyz"
    msg, markup = build_tip_message(url, "mega", "testsession123")

    assert "MEGA" in msg
    assert "RECOMMENDED COMMANDS" in msg
    assert "#jellyfin" in msg
    assert "mega.nz" in msg
    assert markup is not None
    # Check buttons
    button_labels = [label for label, data in markup]
    assert any("Preview" in l for l in button_labels)
    assert any("Leech" in l for l in button_labels)


def test_build_tip_message_youtube():
    url = "https://www.youtube.com/watch?v=123"
    msg, markup = build_tip_message(url, "youtube", "testyt123")
    assert "YouTube" in msg
    assert "ytdlleech" in msg
    assert markup is not None
    button_labels = [label for label, data in markup]
    assert any("Audio" in l for l in button_labels)


def test_build_tip_message_torrent():
    url = "magnet:?xt=urn:btih:d3b07384d113edec49eaa6238ad5ff00"
    msg, markup = build_tip_message(url, "torrent", "testtor123")
    assert "Torrent" in msg
    assert "qbleech" in msg
    assert markup is not None


def test_build_tip_message_video_direct():
    url = "https://example.com/stream/movie.mp4"
    msg, markup = build_tip_message(url, "video_direct", "testvid123")
    assert "Direct Video" in msg
    assert "jfleech" in msg
    assert markup is not None


def test_build_tip_message_auto_extract():
    url = "https://mega.nz/file/archive123"
    msg_off, markup_off = build_tip_message(url, "mega", "t1", auto_extract=False)
    assert "Auto-Extract (-e):</b> <code>OFF ⬜</code>" in msg_off
    labels_off = [lbl for lbl, data in markup_off]
    assert any("Extract: OFF ⬜" in l for l in labels_off)

    msg_on, markup_on = build_tip_message(url, "mega", "t2", auto_extract=True)
    assert "Auto-Extract (-e):</b> <code>ON ✅</code>" in msg_on
    labels_on = [lbl for lbl, data in markup_on]
    assert any("Extract: ON ✅" in l for l in labels_on)


@pytest.mark.anyio
async def test_link_tip_callback_ext_toggle(monkeypatch):
    edit_calls = []

    async def fake_edit(msg, text, buttons=None, *args, **kwargs):
        edit_calls.append((text, buttons))
        return True

    monkeypatch.setattr(mod, "edit_message", fake_edit)

    sid = "tipsess1"
    mod.TIP_SESSIONS[sid] = {
        "url": "https://mega.nz/file/abc",
        "user_id": 111,
        "domain_key": "mega",
        "auto_extract": False,
    }

    query = type("Query", (), {
        "data": f"ltip_ext_{sid}",
        "from_user": type("User", (), {"id": 111})(),
        "message": type("Message", (), {"chat": type("Chat", (), {"id": 111})(), "id": 5})(),
        "answer": lambda *a, **k: pytest.importorskip("asyncio").sleep(0),
    })()

    # Toggle to True
    await mod.link_tip_callback(None, query)
    assert mod.TIP_SESSIONS[sid]["auto_extract"] is True
    assert "Auto-Extract (-e):</b> <code>ON ✅</code>" in edit_calls[-1][0]

    # Toggle back to False
    await mod.link_tip_callback(None, query)
    assert mod.TIP_SESSIONS[sid]["auto_extract"] is False
    assert "Auto-Extract (-e):</b> <code>OFF ⬜</code>" in edit_calls[-1][0]


if __name__ == "__main__":
    test_detect_domain_key()
    print("✓ test_detect_domain_key passed")
    test_build_tip_message_content()
    print("✓ test_build_tip_message_content passed")
    test_build_tip_message_youtube()
    print("✓ test_build_tip_message_youtube passed")
    test_build_tip_message_torrent()
    print("✓ test_build_tip_message_torrent passed")
    test_build_tip_message_video_direct()
    print("✓ test_build_tip_message_video_direct passed")
    print("\nAll link tip tests passed successfully!")
