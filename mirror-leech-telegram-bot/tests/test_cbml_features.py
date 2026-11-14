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
    ("queued_up", {}),
    ("queued_dl", {}),
    ("intervals", {"status": {}}),
    ("user_data", {}),
    ("sudo_users", set()),
    ("bot_loop", asyncio.new_event_loop()),
]:
    if not hasattr(bot_pkg, attr):
        setattr(bot_pkg, attr, val)

from bot.helper.ext_utils.track_manager import (
    get_short_lang,
    format_tm_ui,
    tm_callback,
    track_manager_sessions,
)
import importlib.util
sp_path = bot_dir / "modules" / "speedtest.py"
spec = importlib.util.spec_from_file_location("bot.modules.speedtest", str(sp_path))
sp_mod = importlib.util.module_from_spec(spec)
sys.modules["bot.modules.speedtest"] = sp_mod
spec.loader.exec_module(sp_mod)
format_speedtest_result = sp_mod.format_speedtest_result
speedtest_command = sp_mod.speedtest_command


def test_get_short_lang():
    assert get_short_lang({"tags": {"language": "tel"}}) == "Tel"
    assert get_short_lang({"tags": {"language": "hin"}}) == "Hin"
    assert get_short_lang({"tags": {"language": "eng"}}) == "Eng"
    assert get_short_lang({"tags": {"language": "tam"}}) == "Tam"
    assert get_short_lang({"tags": {"language": "jpn"}}) == "Jpn"
    assert get_short_lang({"tags": {"title": "Hindi Audio"}}) == "Hin"
    assert get_short_lang({"tags": {"language": "unknown"}}) == "Und"


def test_format_tm_ui_single_file():
    session = {
        "mid": 1234,
        "user_id": 5678,
        "dl_path": "/tmp/downloads/video.mkv",
        "gid": "test_gid",
        "is_multi": False,
        "files": [
            {
                "path": "/tmp/downloads/video.mkv",
                "name": "video.mkv",
                "audio_tracks": [
                    {"index": 1, "codec": "aac", "short_lang": "Eng"},
                    {"index": 2, "codec": "ac3", "short_lang": "Hin"},
                    {"index": 3, "codec": "eac3", "short_lang": "Tel"},
                ],
                "sub_tracks": [
                    {"index": 4, "codec": "subrip", "short_lang": "Eng"},
                ],
                "audio_order": [0, 1, 2],
                "sub_order": [0],
                "selected_audio": {0, 1, 2},
                "selected_sub": {0},
            }
        ],
        "current_file_idx": 0,
        "view_mode": "audio",
        "page": 1,
        "page_size": 5,
    }

    caption, markup = format_tm_ui(session)
    assert "Audio Track Selection" in caption
    assert "video.mkv" in caption
    assert "Eng [✓]" in caption
    assert "Hin [✓]" in caption
    assert markup is not None


@pytest.mark.anyio
async def test_tm_callback_toggle_and_move():
    bot_pkg.bot_loop = asyncio.get_running_loop()
    mid = 9911
    user_id = 4455

    session = {
        "mid": mid,
        "user_id": user_id,
        "dl_path": "/tmp/downloads/movie.mkv",
        "gid": "test_gid_2",
        "is_multi": False,
        "files": [
            {
                "path": "/tmp/downloads/movie.mkv",
                "name": "movie.mkv",
                "audio_tracks": [
                    {"index": 1, "codec": "aac", "short_lang": "Eng"},
                    {"index": 2, "codec": "ac3", "short_lang": "Hin"},
                ],
                "sub_tracks": [],
                "audio_order": [0, 1],
                "sub_order": [],
                "selected_audio": {0, 1},
                "selected_sub": set(),
            }
        ],
        "current_file_idx": 0,
        "view_mode": "audio",
        "page": 1,
        "page_size": 5,
        "msg": MagicMock(),
        "future": asyncio.get_running_loop().create_future(),
    }
    track_manager_sessions[mid] = session

    query = MagicMock()
    query.from_user.id = user_id
    query.answer = AsyncMock()

    # 1. Toggle Audio #1 off
    query.data = f"tmcb toggle_aud {mid} 0"
    with patch("bot.helper.ext_utils.track_manager.edit_message", new=AsyncMock()):
        t = await tm_callback(None, query)
        if asyncio.iscoroutine(t) or isinstance(t, asyncio.Task):
            await t

    assert 0 not in session["files"][0]["selected_audio"]
    assert 1 in session["files"][0]["selected_audio"]

    # 2. Move Audio: swap order [0, 1] -> [1, 0]
    query.data = f"tmcb move_aud {mid} 0 1"
    with patch("bot.helper.ext_utils.track_manager.edit_message", new=AsyncMock()):
        t = await tm_callback(None, query)
        if asyncio.iscoroutine(t) or isinstance(t, asyncio.Task):
            await t

    assert session["files"][0]["audio_order"] == [1, 0]

    # 3. Done
    query.data = f"tmcb done {mid}"
    t = await tm_callback(None, query)
    if asyncio.iscoroutine(t) or isinstance(t, asyncio.Task):
        await t

    assert session["future"].done()
    assert session["future"].result() is True


def test_speedtest_formatting():
    mock_res = {
        "download": 800000000,  # 100 MB/s
        "upload": 400000000,    # 50 MB/s
        "ping": 12.5,
        "server": {
            "name": "Mumbai Test Server",
            "country": "India",
            "sponsor": "Airtel",
        },
    }
    text = format_speedtest_result(mock_res)
    assert "SPEEDTEST RESULTS" in text
    assert "Download:" in text
    assert "Upload:" in text
    assert "Mumbai Test Server" in text
    assert "12.5 ms" in text


@pytest.mark.anyio
async def test_speedtest_command_execution():
    bot_pkg.bot_loop = asyncio.get_running_loop()
    sent_messages = []
    async def mock_send_message(msg, text, **kwargs):
        m = MagicMock()
        m.text = text
        sent_messages.append({"text": text, **kwargs})
        return m

    msg = MagicMock()
    msg.text = "/speedtest"

    mock_st_instance = MagicMock()
    mock_st_instance.get_best_server = MagicMock()
    mock_st_instance.download = MagicMock()
    mock_st_instance.upload = MagicMock()
    mock_st_instance.results.dict = MagicMock(return_value={
        "download": 160000000,
        "upload": 80000000,
        "ping": 15.0,
        "server": {"name": "TestServer", "country": "US", "sponsor": "AWS"},
        "share": None,
    })

    with patch.object(sp_mod, "send_message", side_effect=mock_send_message), \
         patch.object(sp_mod, "edit_message", new=AsyncMock()) as mock_edit, \
         patch.object(sp_mod, "Speedtest", return_value=mock_st_instance):
        t = await speedtest_command(None, msg)
        if asyncio.iscoroutine(t) or isinstance(t, asyncio.Task):
            await t

    assert len(sent_messages) == 1
    assert "Running Speedtest" in sent_messages[0]["text"]
    assert mock_edit.called
    assert "SPEEDTEST RESULTS" in mock_edit.call_args[0][1]
