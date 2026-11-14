import asyncio
import os
import sys
import sqlite3
import tempfile
from pathlib import Path
from types import ModuleType
from unittest.mock import AsyncMock, MagicMock, patch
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
        "debug": staticmethod(lambda *a, **k: None),
    })

for attr, val in [
    ("DOWNLOAD_DIR", "/tmp/downloads/"),
    ("task_dict", {}),
    ("task_dict_lock", asyncio.Lock()),
    ("queue_dict_lock", asyncio.Lock()),
    ("same_directory_lock", asyncio.Lock()),
    ("cpu_eater_lock", asyncio.Lock()),
    ("multi_tags", set()),
    ("excluded_extensions", []),
    ("included_extensions", []),
    ("cores", "0"),
    ("threads", 2),
    ("non_queued_up", set()),
    ("non_queued_dl", set()),
    ("queued_up", {}),
    ("queued_dl", {}),
    ("intervals", {"status": {}}),
    ("user_data", {}),
    ("sudo_users", set()),
    ("bot_loop", asyncio.new_event_loop()),
]:
    if not hasattr(bot_pkg, attr):
        setattr(bot_pkg, attr, val)

from bot.core.config_manager import Config
from bot.helper.ext_utils.links_utils import is_coom_link, is_gdl_link
from bot.helper.mirror_leech_utils.download_utils.coom_dl_download import (
    CoomDLExtractor,
    CoomDLHelper,
)
import importlib.util
services_path = bot_dir / "modules" / "services.py"
spec = importlib.util.spec_from_file_location("bot.modules.services", str(services_path))
services = importlib.util.module_from_spec(spec)
sys.modules["bot.modules.services"] = services
spec.loader.exec_module(services)


# ---------------------------------------------------------------------------
# 1. Test CoomDL Attachment Ratio Estimation
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_coom_attachment_ratio_estimation():
    ext = CoomDLExtractor()

    # Mock response where 2 posts contain 5 total video attachments
    # Post 1 has main file (video) + 1 video attachment = 2 videos
    # Post 2 has 3 video attachments = 3 videos
    # Total sampled: 2 posts -> 5 videos (ratio = 2.5)
    mock_batch = [
        {
            "id": "post1",
            "file": None,
            "attachments": [
                {"kind": "video", "originalFilename": "clip1.mp4"},
                {"kind": "video", "originalFilename": "clip2.mkv"},
            ],
        },
        {
            "id": "post2",
            "file": None,
            "attachments": [
                {"kind": "video", "originalFilename": "clip3.mp4"},
                {"kind": "video", "originalFilename": "clip4.mp4"},
                {"kind": "video", "originalFilename": "clip5.webm"},
            ],
        },
    ]

    async def mock_get(self, url, **kwargs):
        class MockResp:
            status_code = 200
            def json(self):
                if "type=videos" in url:
                    return {"total": 300, "posts": mock_batch}
                elif "type=photos" in url:
                    return {"total": 500, "posts": []}
                elif "profile" in url:
                    return {"displayName": "TestModel"}
                return {"total": 800, "posts": mock_batch}
        return MockResp()

    with patch("httpx.AsyncClient.get", new=mock_get):
        analysis = await ext.analyze("https://cum.st/creators/onlyfans/12345")

    # Ratio is 5 files / 2 posts = 2.5
    # Total video posts = 300 -> Estimated files = 300 * 2.5 = 750
    assert analysis["total_video_posts"] == 300
    assert analysis["total_videos"] == 750
    assert analysis["creator"] == "TestModel"


# ---------------------------------------------------------------------------
# 2. Test Queue Slot Release Across All Scenarios
# ---------------------------------------------------------------------------
@pytest.mark.anyio
async def test_coom_queue_slot_release_comprehensive():
    bot_pkg.non_queued_dl.clear()
    bot_pkg.non_queued_up.clear()

    mock_listener = MagicMock()
    mock_listener.mid = 998877
    mock_listener.user_id = 12345
    mock_listener.link = "https://cum.st/creators/onlyfans/99999"
    mock_listener.is_leech = True
    mock_listener.is_cancelled = False
    mock_listener.name = "TestQueue"
    mock_listener.up_dest = ""

    helper = CoomDLHelper(mock_listener)

    # 1. Simulate adding task to non_queued_dl
    bot_pkg.non_queued_dl.add(mock_listener.mid)
    assert mock_listener.mid in bot_pkg.non_queued_dl

    # 2. Call helper._release_queue_slots()
    await helper._release_queue_slots()
    assert mock_listener.mid not in bot_pkg.non_queued_dl

    # 3. Repeat call to ensure idempotence (does not crash or raise error)
    await helper._release_queue_slots()
    assert mock_listener.mid not in bot_pkg.non_queued_dl


# ---------------------------------------------------------------------------
# 3. Test Bunkr and Cyberdrop Link Recognition and Routing
# ---------------------------------------------------------------------------
def test_bunkr_and_cyberdrop_links_comprehensive():
    bunkr_domains = [
        "https://bunkr.cr/a/album1",
        "https://bunkr.si/v/video1.mp4",
        "https://bunkr.is/d/download1",
        "https://bunkr.site/a/album2",
        "https://bunkr.black/v/video2",
        "https://bunkr.cat/a/album3",
        "https://bunkr.pk/v/video3",
        "https://bunkr.to/a/album4",
        "https://bunkr.ac/v/video4",
        "https://bunkr.ru/a/album5",
        "https://bunkrr.su/a/album6",
        "https://bunkr.media/v/video5",
        "https://bunkr.ws/a/album7",
        "https://bunkr.se/v/video6",
    ]
    for url in bunkr_domains:
        assert is_gdl_link(url) is True, f"Failed to recognize Bunkr URL: {url}"

    cyberdrop_domains = [
        "https://cyberdrop.me/a/album10",
        "https://cyberdrop.cr/a/album11",
        "https://cyberdrop.to/a/album12",
        "https://cyberdrop.ch/a/album13",
        "https://simpcity.su/threads/sample-post.1234/",
        "https://saint2.su/embed/9876",
        "https://saint2.cr/embed/5432",
        "https://saint2.pk/embed/1111",
        "https://www.pixiv.net/en/artworks/109876543",
        "https://danbooru.donmai.us/posts/12345",
        "https://gelbooru.com/index.php?page=post&s=view&id=123",
    ]
    for url in cyberdrop_domains:
        assert is_gdl_link(url) is True, f"Failed to recognize URL: {url}"

    invalid_urls = [
        "https://youtube.com/watch?v=12345",
        "https://google.com",
        "https://wikipedia.org",
        "https://github.com/notFaad/coom-dl",
        "magnet:?xt=urn:btih:abcdef",
        "",
        None,
    ]
    for url in invalid_urls:
        assert is_gdl_link(url) is False, f"Erroneously matched invalid URL: {url}"


# ---------------------------------------------------------------------------
# 4. Test Jellyfin Database Interaction, Recovery, & Commands
# ---------------------------------------------------------------------------
def test_jellyfin_db_multiuser_and_blank_reset(tmp_path, monkeypatch):
    db_file = tmp_path / "jellyfin.db"
    conn = sqlite3.connect(db_file)
    cur = conn.cursor()
    cur.execute("CREATE TABLE Users (Username TEXT, Password TEXT);")
    cur.execute("INSERT INTO Users VALUES ('mario', '$pbkdf2-sha512$1234$abcdef');")
    cur.execute("INSERT INTO Users VALUES ('admin_second', '');")
    cur.execute("INSERT INTO Users VALUES ('guest', NULL);")
    conn.commit()
    conn.close()

    monkeypatch.setattr(services, "get_jellyfin_db_path", lambda: str(db_file))

    # Read all users
    users = services.get_jellyfin_users()
    assert len(users) == 3
    user_map = {u["username"]: u["has_password"] for u in users}
    assert user_map["mario"] is True
    assert user_map["admin_second"] is False
    assert user_map["guest"] is False

    # Reset mario's password
    ok, msg = services.reset_jellyfin_password("mario")
    assert ok is True
    assert "successfully reset" in msg

    # Re-verify mario is now False
    users_after = services.get_jellyfin_users()
    user_map_after = {u["username"]: u["has_password"] for u in users_after}
    assert user_map_after["mario"] is False

    # Try resetting non-existent user (UPDATE succeeds with 0 rows, no crash)
    ok_nonexistent, msg_nonexistent = services.reset_jellyfin_password("ghost_user")
    assert ok_nonexistent is True


@pytest.mark.anyio
async def test_jellyfin_telegram_handlers_and_callbacks(tmp_path, monkeypatch):
    bot_pkg.bot_loop = asyncio.get_running_loop()
    db_file = tmp_path / "jellyfin.db"
    conn = sqlite3.connect(db_file)
    cur = conn.cursor()
    cur.execute("CREATE TABLE Users (Username TEXT, Password TEXT);")
    cur.execute("INSERT INTO Users VALUES ('mario', 'secret_hash');")
    conn.commit()
    conn.close()

    monkeypatch.setattr(services, "get_jellyfin_db_path", lambda: str(db_file))

    sent_messages = []
    async def mock_send_message(message, text, buttons=None, **kwargs):
        sent_messages.append({"text": text, "buttons": buttons})
        return type("SentMsg", (), {"id": 1, "text": text})()

    monkeypatch.setattr(services, "send_message", mock_send_message)
    monkeypatch.setattr(services, "get_jellyfin_url", AsyncMock(return_value="https://test-jf.example.com"))
    monkeypatch.setattr(services, "check_jellyfin_status", AsyncMock(return_value={"online": True, "name": "Test Server", "version": "12.0"}))

    # 1. Test /jf (status view)
    msg_status = MagicMock()
    msg_status.text = "/jf"
    msg_status.reply_to_message = None
    with patch("bot.helper.telegram_helper.filters.CustomFilters.authorized", new=AsyncMock(return_value=True)):
        t1 = await services.jellyfin_link(None, msg_status)
        if asyncio.iscoroutine(t1) or isinstance(t1, asyncio.Task):
            await t1

    assert len(sent_messages) == 1
    assert "JELLYFIN MEDIA SERVER" in sent_messages[0]["text"]
    assert "mario" in sent_messages[0]["text"]

    # 2. Test /jf reset command
    msg_reset = MagicMock()
    msg_reset.text = "/jf reset"
    msg_reset.reply_to_message = None
    with patch("bot.helper.telegram_helper.filters.CustomFilters.authorized", new=AsyncMock(return_value=True)):
        t2 = await services.jellyfin_link(None, msg_reset)
        if asyncio.iscoroutine(t2) or isinstance(t2, asyncio.Task):
            await t2

    assert len(sent_messages) == 2
    assert "Jellyfin Password Reset" in sent_messages[1]["text"]
    assert "BLANK" in sent_messages[1]["text"]

    # 3. Test jf_reset_pw callback query
    query = MagicMock()
    query.answer = AsyncMock()
    query.message = MagicMock()
    with patch("bot.helper.telegram_helper.filters.CustomFilters.authorized", new=AsyncMock(return_value=True)):
        t3 = await services.jellyfin_reset_pw(None, query)
        if asyncio.iscoroutine(t3) or isinstance(t3, asyncio.Task):
            await t3

    query.answer.assert_any_call("✅ Password reset to blank! Username: mario (leave password empty)", show_alert=True)

