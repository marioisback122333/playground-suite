import asyncio
import os
import sys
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
    ("intervals", {"status": {}}),
    ("user_data", {}),
    ("sudo_users", set()),
    ("bot_loop", asyncio.new_event_loop()),
]:
    if not hasattr(bot_pkg, attr):
        setattr(bot_pkg, attr, val)

modules_pkg = sys.modules.get("bot.modules")
if modules_pkg is None:
    modules_pkg = ModuleType("bot.modules")
    modules_pkg.__path__ = [str(bot_dir / "modules")]
    sys.modules["bot.modules"] = modules_pkg

from bot.core.config_manager import Config
from bot.helper.ext_utils.links_utils import is_coom_link, is_gdl_link
from bot.helper.mirror_leech_utils.download_utils.coom_dl_download import (
    CoomDLExtractor,
    CoomDLHelper,
    sanitize_filename,
)
from bot.helper.mirror_leech_utils.status_utils.coom_dl_status import CoomDLStatus
from bot.helper.mirror_leech_utils.download_utils.coom_task_manager import (
    CoomTaskManager,
    generate_task_id,
)

import importlib.util
spec = importlib.util.spec_from_file_location("bot.modules.coom_dl", bot_dir / "modules" / "coom_dl.py")
coom_mod = importlib.util.module_from_spec(spec)
sys.modules["bot.modules.coom_dl"] = coom_mod
spec.loader.exec_module(coom_mod)
CoomDL = coom_mod.CoomDL
coom_callback = coom_mod.coom_callback
coom_resume_cmd = coom_mod.coom_resume_cmd
coom_check_cmd = coom_mod.coom_check_cmd
COOM_PENDING_SESSIONS = coom_mod.COOM_PENDING_SESSIONS


def test_is_coom_link():
    # Valid Coomer links
    assert is_coom_link("https://coomer.su/onlyfans/user/example_user") is True
    assert is_coom_link("https://coomer.st/fansly/user/123456/post/7890") is True
    assert is_coom_link("https://www.coomer.party/candfans/user/cand1") is True

    # Valid Kemono links
    assert is_coom_link("https://kemono.su/patreon/user/987654") is True
    assert is_coom_link("https://kemono.cr/fanbox/user/illustrator/post/112233") is True
    assert is_coom_link("https://kemono.party/fantia/user/creator") is True

    # Valid Erome and Fapello links
    assert is_coom_link("https://www.erome.com/a/Album123") is True
    assert is_coom_link("https://erome.com/ModelName") is True
    assert is_coom_link("https://fapello.com/creator_name/") is True
    assert is_coom_link("https://fapello.com/creator_name/12345/") is True

    # Valid Cum.st / OnlyHaven links
    assert is_coom_link("https://cum.st/creators/onlyfans/71700638?display=collages&pptype=videos") is True
    assert is_coom_link("https://onlyhaven.com/creators/onlyfans/12345") is True

    # Non-coom links
    assert is_coom_link("https://youtube.com/watch?v=dQw4w9WgXcQ") is False
    assert is_coom_link("https://drive.google.com/file/d/12345") is False
    assert is_coom_link("https://github.com/notFaad/coom-dl") is False
    assert is_coom_link("magnet:?xt=urn:btih:0123456789abcdef") is False
    assert is_coom_link("") is False
    assert is_coom_link(None) is False


def test_is_gdl_link():
    # Valid Bunkr links
    assert is_gdl_link("https://bunkr.cr/a/album123") is True
    assert is_gdl_link("https://bunkr.si/v/video456.mp4") is True
    assert is_gdl_link("https://bunkr.black/d/xyz") is True
    assert is_gdl_link("https://bunkr.site/a/test") is True

    # Valid Cyberdrop links
    assert is_gdl_link("https://cyberdrop.me/a/album456") is True
    assert is_gdl_link("https://cyberdrop.cr/a/test") is True

    # Valid SimpCity / Saint2 / Pixiv
    assert is_gdl_link("https://simpcity.su/threads/sample.12345/") is True
    assert is_gdl_link("https://saint2.su/embed/1234") is True
    assert is_gdl_link("https://www.pixiv.net/en/artworks/12345") is True

    # Non-gdl links
    assert is_gdl_link("https://youtube.com/watch?v=123") is False
    assert is_gdl_link("https://drive.google.com/file/d/123") is False
    assert is_gdl_link("") is False
    assert is_gdl_link(None) is False


def test_sanitize_filename():
    assert sanitize_filename('test/file:name*with?bad<chars>|"quote"') == "test_file_name_with_bad_chars___quote_"
    assert sanitize_filename("") == "file"
    assert sanitize_filename("Normal_file.mp4") == "Normal_file.mp4"


def test_coom_extractor_parse_url():
    ext = CoomDLExtractor()

    # Single post Coomer
    res = ext.parse_url("https://coomer.st/onlyfans/user/model_a/post/1001")
    assert res["type"] == "coomer"
    assert res["service"] == "onlyfans"
    assert res["user"] == "model_a"
    assert res["post_id"] == "1001"
    assert res["is_single_post"] is True

    # Creator profile Coomer
    res = ext.parse_url("https://coomer.su/fansly/user/model_b")
    assert res["type"] == "coomer"
    assert res["service"] == "fansly"
    assert res["user"] == "model_b"
    assert res["is_single_post"] is False

    # Kemono post
    res = ext.parse_url("https://kemono.cr/patreon/user/artist_c/post/2002")
    assert res["type"] == "kemono"
    assert res["service"] == "patreon"
    assert res["user"] == "artist_c"
    assert res["post_id"] == "2002"
    assert res["is_single_post"] is True

    # Erome album
    res = ext.parse_url("https://www.erome.com/a/AbCdEf")
    assert res["type"] == "erome"
    assert res["album_id"] == "AbCdEf"
    assert res["is_single_post"] is True

    # Cum.st creator profile with video filter
    res = ext.parse_url("https://cum.st/creators/onlyfans/71700638?display=collages&pptype=videos")
    assert res["type"] == "cum"
    assert res["service"] == "onlyfans"
    assert res["user"] == "71700638"
    assert res["filter_type"] == "videos"
    assert res["is_single_post"] is False


def test_coom_extractor_parse_post_media():
    ext = CoomDLExtractor()
    post = {
        "id": "12345",
        "published": "2025-01-15T12:00:00",
        "file": {
            "name": "video.mp4",
            "path": "/01/ab/video.mp4",
        },
        "attachments": [
            {
                "name": "photo1.jpg",
                "path": "/02/cd/photo1.jpg",
            },
            {
                "name": "photo2.png",
                "path": "/03/ef/photo2.png",
            },
        ],
    }
    items = ext._parse_post_media(post, "https://coomer.st")
    assert len(items) == 3
    assert items[0]["url"] == "https://coomer.st/data/01/ab/video.mp4"
    assert items[0]["filename"] == "video.mp4"
    assert items[1]["url"] == "https://coomer.st/data/02/cd/photo1.jpg"
    assert items[2]["url"] == "https://coomer.st/data/03/ef/photo2.png"


@pytest.mark.anyio
async def test_coom_extractor_extract_single_post():
    ext = CoomDLExtractor()
    fake_post_response = {
        "post": {
            "id": "999",
            "user": "awesome_creator",
            "title": "Exclusive Clip",
            "published": "2025-06-01T10:00:00",
            "file": {"name": "clip.mp4", "path": "/media/clip.mp4"},
            "attachments": [],
        }
    }

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = fake_post_response

    mock_client = AsyncMock()
    mock_client.get.return_value = mock_resp
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = None

    with patch("httpx.AsyncClient", return_value=mock_client):
        data = await ext.extract("https://coomer.st/onlyfans/user/awesome_creator/post/999")
        assert data["creator"] == "awesome_creator"
        assert data["count"] == 1
        assert "awesome_creator" in data["folder"]
        assert data["items"][0]["url"] == "https://coomer.st/data/media/clip.mp4"


def test_coom_dl_status():
    class FakeObj:
        def __init__(self):
            self.downloaded_bytes = 10485760  # 10 MB
            self.size = 20971520              # 20 MB
            self.download_speed = 2097152     # 2 MB/s
            self.progress = 50.0

    class FakeListener:
        def __init__(self):
            self.name = "Awesome_Creator_Pack"

    obj = FakeObj()
    listener = FakeListener()
    status = CoomDLStatus(listener, obj, "gid_12345")

    assert status.gid() == "gid_12345"
    assert status.name() == "Awesome_Creator_Pack"
    assert status.progress() == "50.0%"
    assert "10" in status.processed_bytes()
    assert "20" in status.size()
    assert "2" in status.speed()
    assert status.eta() == "5s"
    assert status.status() == "📥 Downloading"
    assert status.task() is obj


@pytest.mark.anyio
async def test_coom_dl_dump_chat_argument_parsing():
    sent = []

    async def fake_send_message(message, text, *a, **k):
        sent.append(text)

    msg = type("Msg", (), {
        "id": 100,
        "text": "/coomleech https://coomer.su/onlyfans/user/test -dump -1001234567890 -n CustomName -all",
        "from_user": type("User", (), {"id": 12345})(),
        "sender_chat": None,
        "chat": type("Chat", (), {"id": 12345, "type": type("T", (), {"name": "PRIVATE"})()})(),
        "reply_to_message": None,
    })()

    coom_task = CoomDL(None, msg, is_leech=True)
    # Mock before_start and helper add_download to avoid real networking
    coom_task.before_start = AsyncMock()
    coom_task.get_tag = AsyncMock()

    mock_helper = MagicMock()
    mock_helper.add_download = AsyncMock()

    with patch("bot.modules.coom_dl.CoomDLHelper", return_value=mock_helper):
        await coom_task.new_event()

    assert coom_task.up_dest == -1001234567890
    assert coom_task.name == "CustomName"
    assert coom_task.link == "https://coomer.su/onlyfans/user/test"
    assert mock_helper.add_download.called


@pytest.mark.anyio
async def test_coom_dl_filter_argument_parsing():
    msg = type("Msg", (), {
        "id": 103,
        "text": "/coom https://coomer.su/onlyfans/user/test -vid -dump -1005555555555",
        "from_user": type("User", (), {"id": 12345})(),
        "sender_chat": None,
        "chat": type("Chat", (), {"id": 12345, "type": type("T", (), {"name": "PRIVATE"})()})(),
        "reply_to_message": None,
    })()

    coom_task = CoomDL(None, msg, is_leech=False)
    coom_task.before_start = AsyncMock()
    coom_task.get_tag = AsyncMock()

    mock_helper = MagicMock()
    mock_helper.add_download = AsyncMock()

    with patch("bot.modules.coom_dl.CoomDLHelper", return_value=mock_helper):
        await coom_task.new_event()

    # -dump automatically sets is_leech = True even if invoked as /coom
    assert coom_task.is_leech is True
    assert coom_task.up_dest == -1005555555555
    assert coom_task.media_filter == "videos"


def test_coom_extractor_parse_post_media_with_filter():
    ext = CoomDLExtractor()
    post = {
        "id": "12345",
        "published": "2025-01-15T12:00:00",
        "file": {
            "name": "video.mp4",
            "path": "/01/ab/video.mp4",
        },
        "attachments": [
            {
                "name": "photo1.jpg",
                "path": "/02/cd/photo1.jpg",
            },
            {
                "name": "video2.mkv",
                "path": "/03/ef/video2.mkv",
            },
        ],
    }

    # Videos filter
    vids = ext._parse_post_media(post, "https://coomer.st", media_filter="videos")
    assert len(vids) == 2
    assert vids[0]["filename"] == "video.mp4"
    assert vids[1]["filename"] == "video2.mkv"

    # Images filter
    imgs = ext._parse_post_media(post, "https://coomer.st", media_filter="images")
    assert len(imgs) == 1
    assert imgs[0]["filename"] == "photo1.jpg"

    # All filter
    all_items = ext._parse_post_media(post, "https://coomer.st", media_filter="all")
    assert len(all_items) == 3


@pytest.mark.anyio
async def test_coom_dl_default_dump_chat_fallback():
    msg = type("Msg", (), {
        "id": 101,
        "text": "/coomleech https://coomer.su/onlyfans/user/test_fallback",
        "from_user": type("User", (), {"id": 9999, "username": "fallback_user", "mention": "@fallback_user"})(),
        "sender_chat": None,
        "chat": type("Chat", (), {"id": 9999, "type": type("T", (), {"name": "PRIVATE"})()})(),
        "reply_to_message": None,
    })()

    import bot
    bot.task_dict_lock = asyncio.Lock()

    mock_chat = type("Chat", (), {
        "id": -10099998888,
        "type": type("T", (), {"name": "CHANNEL"})(),
        "is_admin": True,
        "get_member": AsyncMock(return_value=type("Member", (), {
            "privileges": type("Priv", (), {"can_manage_chat": True, "can_delete_messages": True})()
        })()),
    })()
    mock_client = AsyncMock()
    mock_client.me = type("Me", (), {"id": 123})()
    mock_client.get_chat.return_value = mock_chat

    coom_task = CoomDL(mock_client, msg, is_leech=True)
    coom_task.user_dict = {"LEECH_DUMP_CHAT": "-10099998888"}

    assert coom_task.up_dest == ""
    # Test before_start logic populates up_dest with default dump chat
    await coom_task.before_start()
    assert str(coom_task.up_dest) == "-10099998888"


@pytest.mark.anyio
async def test_coom_dl_rejects_unsupported_url():
    import bot
    bot.task_dict_lock = asyncio.Lock()

    sent = []

    async def fake_send_message(message, text, *a, **k):
        sent.append(text)

    msg = type("Msg", (), {
        "id": 102,
        "text": "/coomleech https://www.google.com",
        "from_user": type("User", (), {"id": 12345, "username": "testuser", "mention": "@testuser"})(),
        "sender_chat": None,
        "chat": type("Chat", (), {"id": 12345, "type": type("T", (), {"name": "PRIVATE"})()})(),
        "reply_to_message": None,
    })()

    coom_task = CoomDL(None, msg, is_leech=True)
    with patch("bot.modules.coom_dl.send_message", fake_send_message):
        await coom_task.new_event()

    assert len(sent) == 1
    assert "not recognized as a supported Coomer / Kemono / Erome URL" in sent[0]


@pytest.mark.anyio
async def test_coom_task_manager_lifecycle(tmp_path):
    # Test task manager save, get, find, update, mark file, clear
    test_json = tmp_path / "test_tasks.json"
    with patch("bot.helper.mirror_leech_utils.download_utils.coom_task_manager.get_coom_task_file", return_value=str(test_json)):
        CoomTaskManager._tasks = {}
        CoomTaskManager._initialized = False

        tid = generate_task_id("https://cum.st/creators/onlyfans/123", "videos", 777)
        task_data = {
            "task_id": tid,
            "url": "https://cum.st/creators/onlyfans/123",
            "media_filter": "videos",
            "user_id": 777,
            "creator": "Model777",
            "status": "downloading",
            "total_items": 10,
            "completed_filenames": [],
        }
        saved_id = await CoomTaskManager.save_task(task_data)
        assert saved_id == tid

        # Fetch
        t = await CoomTaskManager.get_task(tid)
        assert t is not None
        assert t["creator"] == "Model777"
        assert t["status"] == "downloading"

        # Find by URL
        found = await CoomTaskManager.find_task_by_url("https://cum.st/creators/onlyfans/123", "videos", 777)
        assert found is not None
        assert found["task_id"] == tid

        # Mark files completed
        await CoomTaskManager.mark_file_completed(tid, "video_1.mp4")
        await CoomTaskManager.mark_file_completed(tid, "video_2.mp4")
        t_updated = await CoomTaskManager.get_task(tid)
        assert t_updated["completed_count"] == 2
        assert "video_1.mp4" in t_updated["completed_filenames"]

        # Update status
        await CoomTaskManager.update_task_status(tid, "interrupted")
        t_interrupted = await CoomTaskManager.get_task(tid)
        assert t_interrupted["status"] == "interrupted"

        # Get interrupted tasks
        interrupted_list = await CoomTaskManager.get_interrupted_tasks(777)
        assert len(interrupted_list) == 1
        assert interrupted_list[0]["task_id"] == tid

        # Clear interrupted
        cleared = await CoomTaskManager.clear_interrupted(777)
        assert cleared == 1
        assert len(await CoomTaskManager.get_interrupted_tasks(777)) == 0


@pytest.mark.anyio
async def test_coom_extractor_analyze_cum():
    ext = CoomDLExtractor()

    mock_prof = MagicMock()
    mock_prof.status_code = 200
    mock_prof.json.return_value = {"displayName": "Star Creator", "name": "star"}

    mock_all = MagicMock()
    mock_all.status_code = 200
    mock_all.json.return_value = {"total": 150}

    mock_vid = MagicMock()
    mock_vid.status_code = 200
    mock_vid.json.return_value = {"total": 45}

    mock_img = MagicMock()
    mock_img.status_code = 200
    mock_img.json.return_value = {"total": 105}

    async def fake_get(url, *args, **kwargs):
        if "profile" in str(url):
            return mock_prof
        elif "type=videos" in str(url):
            return mock_vid
        elif "type=photos" in str(url):
            return mock_img
        else:
            return mock_all

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=fake_get)
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = None

    with patch("httpx.AsyncClient", return_value=mock_client):
        data = await ext.analyze("https://cum.st/creators/onlyfans/71700638")
        assert data["creator"] == "Star Creator"
        assert data["total_posts"] == 150
        assert data["total_videos"] == 45
        assert data["total_images"] == 105
        assert data["total_files"] == 150
        assert data["total_pages"] == 3


@pytest.mark.anyio
async def test_coom_deep_pagination_cum():
    ext = CoomDLExtractor()

    def make_post(pid, ptype="video"):
        return {
            "id": str(pid),
            "published": "2025-01-01T00:00:00",
            "attachments": [
                {
                    "sha256": f"sha_{pid}",
                    "originalFilename": f"file_{pid}.mp4" if ptype == "video" else f"file_{pid}.jpg",
                    "kind": ptype,
                }
            ],
        }

    # Page 0 (50 posts), Page 1 (50 posts), Page 2 (20 posts) -> total 120 posts
    batch_0 = [make_post(i) for i in range(1, 51)]
    batch_50 = [make_post(i) for i in range(51, 101)]
    batch_100 = [make_post(i) for i in range(101, 121)]

    async def fake_get(url, *args, **kwargs):
        url_str = str(url)
        resp = MagicMock()
        resp.status_code = 200
        if "profile" in url_str:
            resp.json.return_value = {"displayName": "DeepPaginationModel"}
        elif "o=0" in url_str:
            resp.json.return_value = {"total": 120, "posts": batch_0}
        elif "o=50" in url_str:
            resp.json.return_value = {"total": 120, "posts": batch_50}
        elif "o=100" in url_str:
            resp.json.return_value = {"total": 120, "posts": batch_100}
        else:
            resp.json.return_value = {"total": 120, "posts": []}
        return resp

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=fake_get)
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = None

    with patch("httpx.AsyncClient", return_value=mock_client):
        data = await ext.extract("https://cum.st/creators/onlyfans/71700638", media_filter="videos")
        assert data["creator"] == "DeepPaginationModel"
        assert data["count"] == 120
        assert len(data["items"]) == 120
        assert data["items"][0]["filename"] == "file_1.mp4"
        assert data["items"][-1]["filename"] == "file_120.mp4"


@pytest.mark.anyio
async def test_coom_dl_direct_items_disk_skipping(tmp_path):
    target_dir = tmp_path / "downloads"
    target_dir.mkdir()

    # Pre-create file 1 on disk (simulate previously completed download)
    existing_file = target_dir / "001_existing_clip.mp4"
    existing_file.write_bytes(b"X" * 1024)  # 1 KB

    items = [
        {"url": "https://cum.st/media/1/clip.mp4", "filename": "existing_clip.mp4"},
        {"url": "https://cum.st/media/2/photo.jpg", "filename": "new_photo.jpg"},
    ]

    listener = MagicMock()
    listener.is_cancelled = False
    listener.size = 2048
    helper = CoomDLHelper(listener)

    # Mock CoomTaskManager
    with patch("bot.helper.mirror_leech_utils.download_utils.coom_dl_download.CoomTaskManager.mark_file_completed", new=AsyncMock()) as mock_mark:
        # Mock streaming download for the 2nd file only
        async def fake_aiter_bytes(*a, **k):
            yield b"Y" * 1024

        mock_stream_resp = MagicMock()
        mock_stream_resp.status_code = 200
        mock_stream_resp.aiter_bytes = fake_aiter_bytes

        mock_stream_cm = MagicMock()
        mock_stream_cm.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_cm.__aexit__ = AsyncMock(return_value=None)

        mock_client = MagicMock()
        mock_client.stream = MagicMock(return_value=mock_stream_cm)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)

        with patch("httpx.AsyncClient", return_value=mock_client):
            await helper._download_direct_items(items, str(target_dir), "test_task_123")

        # Item 1 was skipped (already exists on disk)
        # Item 2 was streamed and written to disk
        assert (target_dir / "001_existing_clip.mp4").is_file()
        assert (target_dir / "002_new_photo.jpg").is_file()
        assert helper._completed_count == 2
        assert helper.downloaded_bytes == 2048
        # Mark file was called for both
        assert mock_mark.call_count == 2


@pytest.mark.anyio
async def test_coom_interactive_filter_callback():
    from bot.modules.coom_dl import coom_callback, COOM_PENDING_SESSIONS, CoomDL

    fake_task = MagicMock()
    fake_task.user_id = 12345
    fake_task.is_cancelled = False
    fake_task.filter_event = asyncio.Event()
    fake_task.media_filter = "all"

    status_msg = MagicMock()

    COOM_PENDING_SESSIONS[999] = (fake_task, status_msg)

    # 1. User selects videos
    cb_query = MagicMock()
    cb_query.data = "cdl_flt 999 videos"
    cb_query.from_user = type("User", (), {"id": 12345})()
    cb_query.answer = AsyncMock()

    with patch("bot.modules.coom_dl.edit_message", new=AsyncMock()):
        await coom_callback(None, cb_query)

    assert fake_task.media_filter == "videos"
    assert fake_task.filter_event.is_set()
    cb_query.answer.assert_called_with("Selected Videos")

    # 2. User selects cancel
    fake_task.filter_event.clear()
    cb_query.data = "cdl_flt 999 cancel"

    with patch("bot.modules.coom_dl.edit_message", new=AsyncMock()):
        await coom_callback(None, cb_query)

    assert fake_task.is_cancelled is True
    assert fake_task.filter_event.is_set()


@pytest.mark.anyio
async def test_coom_check_command():
    sent = []
    edited = []

    async def fake_send_message(msg, text, *a, **k):
        m = MagicMock()
        m.text = text
        sent.append(text)
        return m

    async def fake_edit_message(msg, text, *a, **k):
        edited.append(text)

    msg = type("Msg", (), {
        "id": 555,
        "text": "/coomcheck https://cum.st/creators/onlyfans/71700638",
        "caption": None,
        "from_user": type("User", (), {"id": 12345})(),
        "sender_chat": None,
        "reply_to_message": None,
    })()

    mock_analysis = {
        "creator": "TopModel",
        "total_posts": 200,
        "total_pages": 4,
        "total_videos": 50,
        "total_images": 150,
        "total_files": 200,
        "title": "",
    }

    with patch("bot.modules.coom_dl.send_message", fake_send_message), \
         patch("bot.modules.coom_dl.edit_message", fake_edit_message), \
         patch.object(CoomDLExtractor, "analyze", new=AsyncMock(return_value=mock_analysis)):
        await coom_check_cmd(None, msg)

    assert len(sent) == 1
    assert "Inspecting link metadata" in sent[0]
    assert len(edited) == 1
    assert "TopModel" in edited[0]
    assert "150" in edited[0]


def test_hotleak_link_recognition_and_parsing():
    assert is_coom_link("https://hotleak.vip/anaimiya/video") is True
    assert is_coom_link("https://hotleak.vip/anaimiya/video/9654596") is True
    assert is_coom_link("https://hotleak.vip/anaimiya/photo") is True
    assert is_coom_link("https://hotleak.vip/anaimiya") is True

    parsed_creator = CoomDLExtractor.parse_url("https://hotleak.vip/anaimiya/video")
    assert parsed_creator["type"] == "hotleak"
    assert parsed_creator["user"] == "anaimiya"
    assert parsed_creator["filter_type"] == "videos"
    assert parsed_creator["is_single_post"] is False

    parsed_single = CoomDLExtractor.parse_url("https://hotleak.vip/anaimiya/video/9654596")
    assert parsed_single["type"] == "hotleak"
    assert parsed_single["user"] == "anaimiya"
    assert parsed_single["post_id"] == "9654596"
    assert parsed_single["is_single_post"] is True


def test_sanitize_filename_security():
    # Path traversal attempts
    assert ".." not in sanitize_filename("../../../etc/passwd")
    assert "/" not in sanitize_filename("../../../etc/passwd")
    assert "\\" not in sanitize_filename("..\\..\\windows\\cmd.exe")
    assert not sanitize_filename(".hidden.mp4").startswith(".")
    assert sanitize_filename("safe_video-123.mp4") == "safe_video-123.mp4"


@pytest.fixture
def media_clock(monkeypatch):
    from collections import defaultdict
    from types import SimpleNamespace
    import bot.helper.mirror_leech_utils.download_utils.coom_dl_download as cdl

    now = [1_800_000_000]
    monkeypatch.setattr(cdl, "time", SimpleNamespace(time=lambda: now[0], monotonic=lambda: now[0]))
    monkeypatch.setattr(cdl, "MEDIA_HOSTS", defaultdict(cdl.MediaHost))
    monkeypatch.setattr(cdl, "MEDIA_START_INTERVAL", 0)
    monkeypatch.setattr(cdl, "MEDIA_SLOW_INTERVAL", 0)

    async def advance(seconds):
        now[0] += seconds

    return AsyncMock(side_effect=advance)


@pytest.mark.asyncio
@pytest.mark.parametrize("is_leech", [False, True])
async def test_rate_limited_files_retry_independently(tmp_path, monkeypatch, media_clock, is_leech):
    from collections import Counter
    import httpx
    import bot.helper.mirror_leech_utils.download_utils.coom_dl_download as cdl
    import bot.helper.mirror_leech_utils.upload_utils.telegram_uploader as upload

    requests = Counter()
    def respond(request):
        path = request.url.path
        requests[path] += 1
        if requests[path] <= 2:
            return httpx.Response(429)
        return httpx.Response(200, content=b"media")

    client = httpx.AsyncClient
    monkeypatch.setattr(cdl.httpx, "AsyncClient", lambda **kwargs: client(
        **kwargs, transport=httpx.MockTransport(respond),
    ))
    uploader = MagicMock(_total_files=1, upload_single_file=AsyncMock(return_value=True), finish_upload=AsyncMock())
    monkeypatch.setattr(upload, "TelegramUploader", lambda *args: uploader)
    helper = CoomDLHelper(MagicMock(is_cancelled=False, is_leech=is_leech, reset_checkpoint=False))
    monkeypatch.setattr(helper, "_wait_for_rate_limit", media_clock)

    await helper._download_direct_items([
        {"url": f"https://media.example/{i}.mp4", "filename": f"{i}.mp4"} for i in range(2)
    ], str(tmp_path))

    assert requests == {"/0.mp4": 3, "/1.mp4": 3}
    assert [call.args[0] for call in media_clock.await_args_list] == [120, 240, 120, 240]
    assert helper._completed_count == 2
    if is_leech:
        uploader.finish_upload.assert_awaited_once()


@pytest.mark.asyncio
async def test_long_cooldown_survives_restart_and_preserves_existing_mirror_files(tmp_path, monkeypatch, media_clock):
    from collections import defaultdict
    import httpx
    import bot.helper.mirror_leech_utils.download_utils.coom_dl_download as cdl

    first = tmp_path / "001_first.mp4"
    first.write_bytes(b"existing")
    items = [{"url": f"https://media.example/{name}.mp4", "filename": f"{name}.mp4"}
             for name in ("first", "second")]
    requests = []

    def respond(request):
        requests.append(request.url.path)
        return httpx.Response(429, headers={"Retry-After": "3600"})

    client = httpx.AsyncClient
    monkeypatch.setattr(cdl.httpx, "AsyncClient", lambda **kwargs: client(
        **kwargs, transport=httpx.MockTransport(respond),
    ))
    checkpoint = {"completed_filenames": ["first.mp4"]}
    async def save(_, updates):
        checkpoint.update(updates)

    monkeypatch.setattr(cdl.CoomTaskManager, "get_task", AsyncMock(return_value=checkpoint))
    monkeypatch.setattr(cdl.CoomTaskManager, "update_task", save)
    monkeypatch.setattr(cdl.CoomTaskManager, "mark_file_completed", AsyncMock())

    for _ in range(2):
        monkeypatch.setattr(cdl, "MEDIA_HOSTS", defaultdict(cdl.MediaHost))
        helper = CoomDLHelper(MagicMock(is_cancelled=False, is_leech=False, reset_checkpoint=False))
        monkeypatch.setattr(helper, "_wait_for_rate_limit", media_clock)
        with pytest.raises(cdl.MediaRateLimitError, match="3600 seconds"):
            await helper._download_direct_items(items, str(tmp_path), "test")
        assert helper._completed_count == 1

    assert requests == ["/second.mp4"]
    assert first.read_bytes() == b"existing"
    assert list(tmp_path.iterdir()) == [first]
    media_clock.assert_not_awaited()


@pytest.mark.asyncio
async def test_concurrent_batches_share_media_host_cooldown(tmp_path, monkeypatch):
    from collections import defaultdict
    import httpx
    import bot.helper.mirror_leech_utils.download_utils.coom_dl_download as cdl

    waiting = asyncio.Event()
    both_waiting = asyncio.Event()
    release = asyncio.Event()
    requests = []
    waiters = set()
    monkeypatch.setattr(cdl, "MEDIA_HOSTS", defaultdict(cdl.MediaHost))
    monkeypatch.setattr(cdl, "MEDIA_START_INTERVAL", 0)
    monkeypatch.setattr(cdl, "MEDIA_SLOW_INTERVAL", 0)

    def respond(request):
        requests.append(request.url.path)
        if len(requests) == 1:
            return httpx.Response(429, headers={"Retry-After": "5"})
        return httpx.Response(200, content=b"media")

    client = httpx.AsyncClient
    monkeypatch.setattr(cdl.httpx, "AsyncClient", lambda **kwargs: client(
        **kwargs, transport=httpx.MockTransport(respond),
    ))

    async def hold(_):
        waiters.add(asyncio.current_task())
        waiting.set()
        if len(waiters) == 2:
            both_waiting.set()
        await release.wait()

    async def download(name):
        folder = tmp_path / name
        folder.mkdir()
        helper = CoomDLHelper(MagicMock(is_cancelled=False, is_leech=False, reset_checkpoint=False))
        monkeypatch.setattr(helper, "_wait_for_rate_limit", hold)
        await helper._download_direct_items([
            {"url": f"https://media.example/{name}.mp4", "filename": f"{name}.mp4"}
        ], str(folder))

    async with asyncio.TaskGroup() as tasks:
        tasks.create_task(download("first"))
        await asyncio.wait_for(waiting.wait(), 2)
        tasks.create_task(download("second"))
        await asyncio.wait_for(both_waiting.wait(), 2)
        assert requests == ["/first.mp4"]
        cdl.MEDIA_HOSTS["media.example"].retry_at = 0
        release.set()

    assert sorted(requests) == ["/first.mp4", "/first.mp4", "/second.mp4"]


@pytest.mark.asyncio
async def test_cancel_releases_cooldown():
    listener = MagicMock(is_cancelled=False, on_download_error=AsyncMock())
    helper = CoomDLHelper(listener)
    waiting = asyncio.create_task(helper._wait_for_rate_limit(120))
    await asyncio.sleep(0)
    assert helper.retry_in > 0
    await helper.cancel_task()
    await asyncio.wait_for(waiting, timeout=1)
    assert not helper.retry_in
    assert listener.is_cancelled


@pytest.mark.asyncio
@pytest.mark.parametrize("rate_limit_at", [None, "playlist", "segment", "first request", "segment forbidden"])
async def test_hls_download_writes_playable_mp4_through_part_file(tmp_path, rate_limit_at, monkeypatch, media_clock):
    import functools
    import json
    import shutil
    import subprocess
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from bot.helper.mirror_leech_utils.download_utils.coom_dl_download import MediaRateLimitError

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("Requires the bot image's FFmpeg tools")
    fixtures = tmp_path / "fixtures"
    fixtures.mkdir()
    output = tmp_path / "output"
    output.mkdir()
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=160x90:rate=5",
        "-f", "lavfi", "-i", "sine=frequency=440", "-t", "2",
        "-c:v", "libx264", "-threads", "1", "-g", "5", "-c:a", "aac", "-hls_time", "1",
        "-hls_playlist_type", "vod", str(fixtures / "stream.m3u8"),
    ], check=True, capture_output=True)

    requests = []
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            requests.append(self.path)
            if (
                rate_limit_at == "playlist"
                or (rate_limit_at == "first request" and len(requests) == 1)
                or (rate_limit_at == "segment" and self.path.endswith("stream1.ts"))
            ):
                self.send_response(429)
                self.send_header("Retry-After", "7")
                self.end_headers()
                return
            if rate_limit_at == "segment forbidden" and self.path.endswith("stream1.ts"):
                self.send_error(403)
                return
            super().do_GET()

    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(fixtures)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        listener = MagicMock(is_cancelled=False, is_leech=False, reset_checkpoint=False)
        helper = CoomDLHelper(listener)
        download = helper._download_direct_items([{
            "url": f"http://127.0.0.1:{server.server_port}/stream.m3u8",
            "filename": "test.mp4", "is_hls": True,
        }], str(output))
        monkeypatch.setattr(helper, "_wait_for_rate_limit", media_clock)
        monkeypatch.setattr(helper, "_wait_or_cancel", AsyncMock())
        if rate_limit_at in ("playlist", "segment"):
            with pytest.raises(MediaRateLimitError, match="429"):
                await asyncio.wait_for(download, timeout=5)
            assert [call.args[0] for call in media_clock.await_args_list] == [7, 7, 7]
            assert requests.count("/stream.m3u8") == 4
            assert helper.downloaded_bytes == 0
            assert not list(output.iterdir())
            return
        await download
        if rate_limit_at == "segment forbidden":
            assert helper._completed_count == 0
            assert not list(output.iterdir())
            return
        if rate_limit_at == "first request":
            media_clock.assert_awaited_once_with(7)
            assert requests.count("/stream.m3u8") == 2
        else:
            media_clock.assert_not_awaited()
        assert helper._completed_count == 1, helper._last_download_error
        assert not list(output.glob("*.part"))
        result = subprocess.run([
            "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json",
            str(output / "001_test.mp4"),
        ], check=True, capture_output=True, text=True)
        info = json.loads(result.stdout)
        assert float(info["format"]["duration"]) >= 1.5
        assert {s["codec_type"] for s in info["streams"]} == {"audio", "video"}
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.asyncio
async def test_leech_keeps_upload_in_progress_on_rate_limit(tmp_path, monkeypatch):
    import httpx
    import bot.helper.mirror_leech_utils.download_utils.coom_dl_download as cdl
    import bot.helper.mirror_leech_utils.upload_utils.telegram_uploader as upload

    request_limited = asyncio.Event()

    def respond(request):
        if request.url.path == "/first.mp4":
            return httpx.Response(200, content=b"complete")
        request_limited.set()
        return httpx.Response(429, headers={"Retry-After": "3600"})

    class Uploader:
        _total_files = 0

        async def upload_single_file(self, file):
            await request_limited.wait()
            assert Path(file).read_bytes() == b"complete"
            self._total_files += 1
            return True

    client = httpx.AsyncClient
    monkeypatch.setattr(cdl.httpx, "AsyncClient", lambda **kw: client(
        **kw, transport=httpx.MockTransport(respond),
    ))
    monkeypatch.setattr(upload, "TelegramUploader", lambda *args: Uploader())
    checkpoint = AsyncMock()
    monkeypatch.setattr(cdl.CoomTaskManager, "get_task", AsyncMock(return_value=None))
    monkeypatch.setattr(cdl.CoomTaskManager, "mark_file_completed", checkpoint)
    listener = MagicMock(is_cancelled=False, is_leech=True, reset_checkpoint=False)
    helper = CoomDLHelper(listener)
    items = [{"url": f"https://media.example/{name}.mp4", "filename": f"{name}.mp4"}
             for name in ("first", "second")]
    with pytest.raises(cdl.MediaRateLimitError, match="429"):
        await asyncio.wait_for(helper._download_direct_items(items, str(tmp_path), "test"), timeout=3)
    checkpoint.assert_awaited_once_with("test", "first.mp4")


@pytest.mark.asyncio
async def test_all_failed_downloads_report_error_not_success(tmp_path, monkeypatch):
    import bot.helper.mirror_leech_utils.download_utils.coom_dl_download as cdl
    listener = MagicMock(is_cancelled=False, multi=0, media_filter="all", user_id=1)
    listener.link = "https://hotleak.vip/example"
    listener.on_download_complete = AsyncMock()
    listener.on_download_error = AsyncMock()
    helper = CoomDLHelper(listener)
    helper._last_download_error = "Media server returned HTTP 403."
    monkeypatch.setattr(cdl.CoomDLExtractor, "extract", AsyncMock(return_value={
        "creator": "example", "folder": "example", "items": [{"url": "https://media.example/a.mp4"}],
    }))
    for name in ("get_task", "find_task_by_url"):
        monkeypatch.setattr(cdl.CoomTaskManager, name, AsyncMock(return_value=None))
    for name in ("save_task", "update_task_status"):
        monkeypatch.setattr(cdl.CoomTaskManager, name, AsyncMock())
    monkeypatch.setattr(helper, "_download_direct_items", AsyncMock())
    monkeypatch.setattr(helper, "_release_queue_slots", AsyncMock())
    await helper._download(str(tmp_path))
    listener.on_download_complete.assert_not_awaited()
    listener.on_download_error.assert_awaited_once()
    assert "HTTP 403" in listener.on_download_error.call_args.args[0]


@pytest.mark.anyio
async def test_coom_preserve_directory_on_error(monkeypatch, tmp_path):
    from bot.helper.listeners.task_listener import TaskListener
    from bot.helper.common import TaskConfig

    fake_msg = type("Msg", (), {
        "id": 888,
        "from_user": type("User", (), {"id": 12345})(),
        "chat": type("Chat", (), {"id": 12345, "type": type("Type", (), {"name": "PRIVATE"})()})(),
    })()

    listener = TaskListener.__new__(TaskListener)
    listener.message = fake_msg
    TaskConfig.__init__(listener)
    listener.is_coom = True
    test_dir = str(tmp_path / "coom_downloads_test")
    os.makedirs(test_dir, exist_ok=True)
    with open(os.path.join(test_dir, "001_video.mp4"), "w") as f:
        f.write("content")

    listener.dir = test_dir

    import bot.helper.listeners.task_listener as tl_mod
    monkeypatch.setattr(tl_mod, "send_message", AsyncMock())
    monkeypatch.setattr(tl_mod, "record_history", AsyncMock())

    await listener.on_download_error("Test interruption")

    # Directory and completed files must still exist for resume
    assert os.path.exists(test_dir)
    assert os.path.isfile(os.path.join(test_dir, "001_video.mp4"))


@pytest.mark.anyio
async def test_coom_task_manager_reset_task(tmp_path, monkeypatch):
    import bot.helper.mirror_leech_utils.download_utils.coom_task_manager as ctm_mod
    from bot.helper.mirror_leech_utils.download_utils.coom_task_manager import CoomTaskManager
    monkeypatch.setattr(ctm_mod, "get_coom_task_file", lambda: str(tmp_path / "coom_tasks.json"))
    CoomTaskManager._initialized = False
    CoomTaskManager._tasks = {}

    tid = await CoomTaskManager.save_task({
        "url": "https://coomer.su/onlyfans/user/testcreator",
        "media_filter": "all",
        "user_id": 9999,
        "completed_filenames": ["001_video.mp4", "002_photo.jpg"],
        "completed_count": 2,
        "total_items": 10,
        "status": "interrupted",
    })

    task = await CoomTaskManager.get_task(tid)
    assert task["completed_count"] == 2

    # Reset task to start fresh
    await CoomTaskManager.reset_task(tid)
    task_after = await CoomTaskManager.get_task(tid)
    assert task_after["completed_count"] == 0
    assert task_after["completed_filenames"] == []


@pytest.mark.anyio
async def test_coom_interactive_choice_with_checkpoint(monkeypatch, tmp_path):
    from bot.modules.coom_dl import CoomDL, coom_callback, COOM_PENDING_SESSIONS
    from bot.helper.mirror_leech_utils.download_utils.coom_task_manager import CoomTaskManager
    from bot.helper.common import TaskConfig

    import bot.helper.mirror_leech_utils.download_utils.coom_task_manager as ctm_mod
    monkeypatch.setattr(ctm_mod, "get_coom_task_file", lambda: str(tmp_path / "coom_tasks.json"))
    CoomTaskManager._initialized = False
    CoomTaskManager._tasks = {}

    tid = await CoomTaskManager.save_task({
        "url": "https://cum.st/creators/onlyfans/123",
        "media_filter": "videos",
        "user_id": 111,
        "completed_filenames": ["001.mp4"],
        "completed_count": 1,
        "total_items": 5,
        "status": "interrupted",
    })
    prev = await CoomTaskManager.get_task(tid)

    fake_msg = type("Msg", (), {"id": 1234, "chat": type("Chat", (), {"id": 111})()})()
    listener = CoomDL.__new__(CoomDL)
    listener.message = fake_msg
    listener.mid = 1234
    listener.user_id = 111
    listener.filter_event = asyncio.Event()
    listener.is_cancelled = False
    listener.is_resume = False
    listener.reset_checkpoint = False
    listener.media_filter = "videos"

    status_msg = type("StatusMsg", (), {"id": 5555})()
    COOM_PENDING_SESSIONS[1234] = (listener, status_msg, prev)

    # 1. Test clicking resume
    cb_resume = type("CB", (), {
        "data": "cdl_flt 1234 resume",
        "from_user": type("User", (), {"id": 111})(),
        "answer": AsyncMock(),
    })()
    import bot.modules.coom_dl as cdl_mod
    monkeypatch.setattr(cdl_mod, "edit_message", AsyncMock())

    await coom_callback(None, cb_resume)
    assert listener.is_resume is True
    assert listener.reset_checkpoint is False
    assert listener.media_filter == "videos"

    # 2. Test clicking fresh_all (start from start)
    listener.filter_event = asyncio.Event()
    COOM_PENDING_SESSIONS[1234] = (listener, status_msg, prev)
    cb_fresh = type("CB", (), {
        "data": "cdl_flt 1234 fresh_all",
        "from_user": type("User", (), {"id": 111})(),
        "answer": AsyncMock(),
    })()
    await coom_callback(None, cb_fresh)
    assert listener.is_resume is False
    assert listener.reset_checkpoint is True
    assert listener.media_filter == "all"
    updated_prev = await CoomTaskManager.get_task(tid)
    assert updated_prev["completed_count"] == 0


@pytest.mark.anyio
async def test_coom_one_by_one_pipeline_and_disk_cleanup(monkeypatch, tmp_path):
    from bot.helper.mirror_leech_utils.download_utils.coom_dl_download import CoomDLHelper
    from bot.helper.mirror_leech_utils.download_utils.coom_task_manager import CoomTaskManager
    import bot.helper.mirror_leech_utils.download_utils.coom_dl_download as cdl_mod

    target_dir = str(tmp_path / "single_file_pipeline")
    os.makedirs(target_dir, exist_ok=True)

    listener = AsyncMock()
    listener.is_cancelled = False
    listener.is_leech = True
    listener.link = "https://cum.st/creators/onlyfans/test"
    listener.reset_checkpoint = False

    helper = CoomDLHelper(listener)
    helper._downloaded_bytes = 0
    helper._completed_count = 0

    items = [
        {"url": "https://example.com/v1.mp4", "filename": "v1.mp4", "is_hls": False},
        {"url": "https://example.com/v2.mp4", "filename": "v2.mp4", "is_hls": False},
    ]

    uploaded_files = []
    disk_files_during_upload = []

    class MockUploader:
        def __init__(self, l, p):
            self._total_files = 0
            self._corrupted = 0
            self._msgs_dict = {}

        async def upload_single_file(self, file_path):
            uploaded_files.append(os.path.basename(file_path))
            # Record what files exist in target_dir right during upload
            disk_files_during_upload.append(list(os.listdir(target_dir)))
            self._total_files += 1
            # Mock immediate deletion done by upload_single_file:
            if os.path.isfile(file_path):
                os.remove(file_path)
            return True

        async def finish_upload(self):
            return True

    import bot.helper.mirror_leech_utils.upload_utils.telegram_uploader as tu_mod
    monkeypatch.setattr(tu_mod, "TelegramUploader", MockUploader)

    # Mock httpx streaming download
    class FakeStream:
        def __init__(self, status_code=200):
            self.status_code = status_code
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def aiter_bytes(self, chunk_size=524288):
            yield b"dummy video chunk data"

    class FakeClient:
        def __init__(self, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        def stream(self, method, url):
            return FakeStream()

    monkeypatch.setattr(cdl_mod.httpx, "AsyncClient", FakeClient)

    await helper._download_direct_items(items, target_dir, task_id="test_task_123")

    # Verifications:
    # 1. Both files were uploaded one by one
    assert uploaded_files == ["001_v1.mp4", "002_v2.mp4"]

    # 2. During upload of files, disk buffer is strictly bounded (at most 2 files for pipelining)
    for files_on_disk in disk_files_during_upload:
        assert 1 <= len(files_on_disk) <= 2

    # 3. After completion, target_dir has NO leftover files (all cleaned up immediately)
    assert len(os.listdir(target_dir)) == 0
    assert helper._completed_count == 2



