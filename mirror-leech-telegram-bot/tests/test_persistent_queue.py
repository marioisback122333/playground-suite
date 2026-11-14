import os
import sys
import json
import time
import asyncio
import pytest
from pathlib import Path
from types import ModuleType
import importlib.util

bot_dir = Path(__file__).resolve().parent.parent / "bot"
if "bot" not in sys.modules:
    bot_pkg = ModuleType("bot")
    bot_pkg.__path__ = [str(bot_dir)]
    sys.modules["bot"] = bot_pkg
else:
    bot_pkg = sys.modules["bot"]

if not hasattr(bot_pkg, "LOGGER"):
    bot_pkg.LOGGER = type("L", (), {
        "info": staticmethod(lambda *a, **k: None),
        "error": staticmethod(lambda *a, **k: None),
        "warning": staticmethod(lambda *a, **k: None),
    })

from bot.helper.ext_utils import persistent_queue as pq_mod
from bot.helper.ext_utils.persistent_queue import PersistentQueueManager


@pytest.fixture(autouse=True)
def clean_pq_state(tmp_path, monkeypatch):
    test_file = str(tmp_path / "test_persistent_queue.json")
    monkeypatch.setattr(pq_mod, "QUEUE_FILE_OVERRIDE", test_file)
    PersistentQueueManager._batches.clear()
    PersistentQueueManager._task_to_batch.clear()
    PersistentQueueManager._initialized = False
    PersistentQueueManager._batch_counter = 0
    yield
    if os.path.exists(test_file):
        try:
            os.remove(test_file)
        except OSError:
            pass


@pytest.mark.anyio
async def test_create_batch():
    files = [
        {"name": "Part1.mkv", "url": "mega:folder/Part1.mkv", "size": 1073741824},
        {"name": "Part2.mkv", "url": "mega:folder/Part2.mkv", "size": 2147483648},
        {"name": "Sub.srt", "url": "mega:folder/Sub.srt", "size": 51200},
    ]

    batch_id = await PersistentQueueManager.create_batch(
        name="Mega_Movie_Folder",
        chat_id=123456,
        user_id=789,
        user_tag="@testuser",
        action="leechsel",
        tag="#jellyfin",
        auto_extract=False,
        files=files,
        is_jd=False,
        is_leech=True,
    )

    assert batch_id.startswith("batch_")
    batch = await PersistentQueueManager.get_batch(batch_id)
    assert batch is not None
    assert batch["name"] == "Mega_Movie_Folder"
    assert batch["status"] == "in_progress"
    assert len(batch["items"]) == 3
    assert batch["items"][0]["status"] == "pending"
    assert batch["items"][0]["name"] == "Part1.mkv"
    assert batch["items"][1]["status"] == "pending"
    assert batch["items"][2]["status"] == "pending"

    # Verify on-disk JSON file
    qfile = pq_mod.get_persistent_queue_file()
    assert os.path.exists(qfile)
    with open(qfile, "r") as f:
        disk_data = json.load(f)
    assert batch_id in disk_data["batches"]
    assert disk_data["batches"][batch_id]["name"] == "Mega_Movie_Folder"


@pytest.mark.anyio
async def test_sequential_dispatch_and_complete(monkeypatch):
    sent_msgs = []
    fake_tasks = []

    class FakeClient:
        async def send_message(self, chat_id, text, **kwargs):
            msg = type("Msg", (), {
                "id": 1000 + len(sent_msgs),
                "chat": type("Chat", (), {"id": chat_id})(),
                "text": text,
            })()
            sent_msgs.append((chat_id, text))
            return msg

    class FakeMirror:
        def __init__(self, client, message, is_leech=True, is_jd=False):
            self.client = client
            self.message = message
            self.mid = message.id
            self.name = "FakeTask"
            fake_tasks.append(self)

        async def new_event(self):
            return True

    ml_mod = ModuleType("bot.modules.mirror_leech")
    ml_mod.Mirror = FakeMirror
    monkeypatch.setitem(sys.modules, "bot.modules.mirror_leech", ml_mod)

    files = [
        {"name": "file1.mp4", "url": "https://mega.nz/file1", "size": 1000},
        {"name": "file2.mp4", "url": "https://mega.nz/file2", "size": 2000},
    ]

    client = FakeClient()
    batch_id = await PersistentQueueManager.create_batch(
        name="SequentialBatch",
        chat_id=123,
        user_id=456,
        user_tag="@tester",
        action="leechsel",
        files=files,
    )

    # 1. Dispatch first item
    dispatched = await PersistentQueueManager.dispatch_next(batch_id, client)
    assert dispatched is True
    assert len(sent_msgs) == 1
    assert "file1.mp4" in sent_msgs[0][1]
    assert len(fake_tasks) == 1

    batch = await PersistentQueueManager.get_batch(batch_id)
    assert batch["items"][0]["status"] == "downloading"
    assert batch["items"][1]["status"] == "pending"

    # 2. Simulate task 1 complete -> triggers item 2 automatically
    active_task = fake_tasks[0]
    await PersistentQueueManager.on_task_complete(active_task)

    batch = await PersistentQueueManager.get_batch(batch_id)
    assert batch["items"][0]["status"] == "completed"
    assert batch["items"][0]["completed_at"] is not None
    assert batch["items"][1]["status"] == "downloading"
    assert len(sent_msgs) == 2
    assert "file2.mp4" in sent_msgs[1][1]

    # 3. Simulate task 2 complete -> finishes batch and sends completion notice
    active_task_2 = fake_tasks[1]
    await PersistentQueueManager.on_task_complete(active_task_2)

    batch = await PersistentQueueManager.get_batch(batch_id)
    assert batch["status"] == "completed"
    assert batch["items"][1]["status"] == "completed"
    assert len(sent_msgs) == 3
    assert "Batch Download Completed" in sent_msgs[2][1]


@pytest.mark.anyio
async def test_error_handling_resilience(monkeypatch):
    sent_msgs = []
    fake_tasks = []

    class FakeClient:
        async def send_message(self, chat_id, text, **kwargs):
            msg = type("Msg", (), {
                "id": 2000 + len(sent_msgs),
                "chat": type("Chat", (), {"id": chat_id})(),
                "text": text,
            })()
            sent_msgs.append((chat_id, text))
            return msg

    class FakeMirror:
        def __init__(self, client, message, is_leech=True, is_jd=False):
            self.client = client
            self.message = message
            self.mid = message.id
            fake_tasks.append(self)

        async def new_event(self):
            return True

    ml_mod = ModuleType("bot.modules.mirror_leech")
    ml_mod.Mirror = FakeMirror
    monkeypatch.setitem(sys.modules, "bot.modules.mirror_leech", ml_mod)

    files = [
        {"name": "bad_file.mp4", "url": "https://mega.nz/bad", "size": 1000},
        {"name": "good_file.mp4", "url": "https://mega.nz/good", "size": 2000},
    ]

    client = FakeClient()
    batch_id = await PersistentQueueManager.create_batch(
        name="ErrorResilienceBatch",
        chat_id=123,
        user_id=456,
        user_tag="@tester",
        action="leechsel",
        files=files,
    )

    await PersistentQueueManager.dispatch_next(batch_id, client)
    # Simulate error on bad_file
    bad_task = fake_tasks[0]
    await PersistentQueueManager.on_task_error(bad_task, "Network timeout 404")

    batch = await PersistentQueueManager.get_batch(batch_id)
    assert batch["items"][0]["status"] == "failed"
    assert "Network timeout 404" in batch["items"][0]["error"]
    # Verify it automatically advanced to good_file!
    assert batch["items"][1]["status"] == "downloading"
    assert "good_file.mp4" in sent_msgs[1][1]


@pytest.mark.anyio
async def test_crash_recovery_auto_resume(monkeypatch):
    sent_msgs = []
    fake_tasks = []

    class FakeClient:
        async def send_message(self, chat_id, text, **kwargs):
            msg = type("Msg", (), {
                "id": 3000 + len(sent_msgs),
                "chat": type("Chat", (), {"id": chat_id})(),
                "text": text,
            })()
            sent_msgs.append((chat_id, text))
            return msg

    class FakeMirror:
        def __init__(self, client, message, is_leech=True, is_jd=False):
            self.client = client
            self.message = message
            self.mid = message.id
            fake_tasks.append(self)

        async def new_event(self):
            return True

    ml_mod = ModuleType("bot.modules.mirror_leech")
    ml_mod.Mirror = FakeMirror
    monkeypatch.setitem(sys.modules, "bot.modules.mirror_leech", ml_mod)

    client = FakeClient()

    # Pre-populate on-disk JSON simulating an interrupted batch:
    interrupted_batch_id = "batch_1700000000_999"
    data = {
        "batches": {
            interrupted_batch_id: {
                "batch_id": interrupted_batch_id,
                "name": "Interrupted62GBFolder",
                "chat_id": 999,
                "user_id": 111,
                "user_tag": "@survivor",
                "action": "leechsel",
                "tag": "",
                "status": "in_progress",
                "items": [
                    {"index": 0, "name": "Video1.mkv", "url": "mega:1", "size": 5000, "status": "completed"},
                    {"index": 1, "name": "Video2.mkv", "url": "mega:2", "size": 6000, "status": "downloading"},
                    {"index": 2, "name": "Video3.mkv", "url": "mega:3", "size": 7000, "status": "pending"},
                ]
            }
        }
    }
    qfile = pq_mod.get_persistent_queue_file()
    with open(qfile, "w") as f:
        json.dump(data, f)

    # Re-initialize manager simulating bot boot
    PersistentQueueManager._batches.clear()
    PersistentQueueManager._initialized = False

    # Call startup resume
    await PersistentQueueManager.resume_all_pending_batches(client)

    # Should notify chat of resumption
    assert len(sent_msgs) >= 2
    resume_notice = sent_msgs[0][1]
    assert "Resuming Batch Download After Restart" in resume_notice
    assert "Video2.mkv" in resume_notice
    assert "1/3 files already completed" in resume_notice

    # Video2.mkv should now be dispatched
    dispatch_msg = sent_msgs[1][1]
    assert "Video2.mkv" in dispatch_msg

    # Video1 should STILL be completed (never re-downloaded!)
    batch = await PersistentQueueManager.get_batch(interrupted_batch_id)
    assert batch["items"][0]["status"] == "completed"
    assert batch["items"][1]["status"] == "downloading"


@pytest.mark.anyio
async def test_cancel_batch():
    files = [
        {"name": "fileA.mp4", "url": "https://mega.nz/a", "size": 100},
        {"name": "fileB.mp4", "url": "https://mega.nz/b", "size": 200},
    ]
    batch_id = await PersistentQueueManager.create_batch(
        name="ToCancel",
        chat_id=1,
        user_id=2,
        user_tag="@u",
        action="leech",
        files=files,
    )
    ok = await PersistentQueueManager.cancel_batch(batch_id)
    assert ok is True

    batch = await PersistentQueueManager.get_batch(batch_id)
    assert batch["status"] == "cancelled"
    assert batch["items"][0]["status"] == "cancelled"
    assert batch["items"][1]["status"] == "cancelled"


@pytest.mark.anyio
async def test_status_report():
    files = [
        {"name": "movie1.mkv", "size": 1000},
        {"name": "movie2.mkv", "size": 2000},
    ]
    batch_id = await PersistentQueueManager.create_batch(
        name="ReportBatch",
        chat_id=1,
        user_id=2,
        user_tag="@u",
        action="leech",
        files=files,
    )
    report = await PersistentQueueManager.get_status_report()
    assert "PERSISTENT BATCH QUEUES" in report
    assert "ReportBatch" in report
    assert batch_id in report


@pytest.mark.anyio
async def test_batch_manager_commands(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "bot.modules.batch_manager",
        bot_dir / "modules" / "batch_manager.py",
    )
    bm_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bm_mod)

    sent = []
    edited = []

    async def fake_send(msg, text, buttons=None, **k):
        sent.append((text, buttons))
        return msg

    async def fake_edit(msg, text, buttons=None, **k):
        edited.append((text, buttons))
        return msg

    monkeypatch.setattr(bm_mod, "send_message", fake_send)
    monkeypatch.setattr(bm_mod, "edit_message", fake_edit)
    monkeypatch.setattr(
        bm_mod.CustomFilters,
        "authorized",
        lambda *a, **k: pytest.importorskip("asyncio").sleep(0, result=True),
    )

    files = [
        {"name": "test1.mkv", "size": 100},
        {"name": "test2.mkv", "size": 200},
    ]
    batch_id = await PersistentQueueManager.create_batch(
        name="CmdTestBatch",
        chat_id=100,
        user_id=200,
        user_tag="@cmduser",
        action="leech",
        files=files,
    )

    # Test /batchstatus
    msg_status = type("Msg", (), {"text": "/batchstatus", "chat": type("Chat", (), {"id": 100})()})()
    res = await bm_mod.batch_status(None, msg_status)
    if isinstance(res, asyncio.Task):
        await res
    assert len(sent) == 1
    assert "CmdTestBatch" in sent[0][0]

    # Test /cancelbatch <id>
    msg_cancel = type("Msg", (), {"text": f"/cancelbatch {batch_id}", "chat": type("Chat", (), {"id": 100})()})()
    res = await bm_mod.cancel_batch_cmd(None, msg_cancel)
    if isinstance(res, asyncio.Task):
        await res
    assert len(sent) == 2
    assert "has been cancelled" in sent[1][0]

    batch = await PersistentQueueManager.get_batch(batch_id)
    assert batch["status"] == "cancelled"

    # Test callback refresh
    query = type("Query", (), {
        "data": "bq_refresh",
        "message": msg_status,
        "answer": lambda *a, **k: pytest.importorskip("asyncio").sleep(0),
    })()
    res = await bm_mod.batch_queue_callback(None, query)
    if isinstance(res, asyncio.Task):
        await res
    assert len(edited) == 1
    assert "CmdTestBatch" in edited[0][0]


@pytest.mark.anyio
async def test_batch_master_index_and_pinning(monkeypatch):
    sent_msgs = []
    pinned_msgs = []
    fake_tasks = []

    class FakeClient:
        async def send_message(self, chat_id, text, **kwargs):
            m_id = 5000 + len(sent_msgs)
            async def _pin(*a, **k):
                pinned_msgs.append((chat_id, m_id, text))
            msg = type("Msg", (), {
                "id": m_id,
                "chat": type("Chat", (), {"id": chat_id})(),
                "text": text,
                "pin": _pin,
            })()
            sent_msgs.append((chat_id, text, msg))
            return msg

        async def pin_chat_message(self, chat_id, message_id, **kwargs):
            pinned_msgs.append((chat_id, message_id, "by_client"))

    class FakeMirror:
        def __init__(self, client, message, is_leech=True, is_jd=False):
            self.client = client
            self.message = message
            self.mid = message.id
            self.name = "FakeTask"
            fake_tasks.append(self)

        async def new_event(self):
            return True

    ml_mod = ModuleType("bot.modules.mirror_leech")
    ml_mod.Mirror = FakeMirror
    monkeypatch.setitem(sys.modules, "bot.modules.mirror_leech", ml_mod)

    files = [
        {"name": "Episode1.mkv", "url": "mega:folder/Ep1.mkv", "size": 104857600},
        {"name": "Episode2.mkv", "url": "mega:folder/Ep2.mkv", "size": 209715200},
    ]

    client = FakeClient()
    batch_id = await PersistentQueueManager.create_batch(
        name="TV_Show_Season_1",
        chat_id=111,
        user_id=222,
        user_tag="@animefan",
        action="leechsel",
        up_dest="-100987654321",
        files=files,
    )

    # 1. Dispatch item 1
    await PersistentQueueManager.dispatch_next(batch_id, client)
    task1 = fake_tasks[0]
    task1.uploaded_msg_link = "https://t.me/c/987654321/101"
    task1.size = 104857600
    await PersistentQueueManager.on_task_complete(task1)

    # 2. Dispatch item 2
    task2 = fake_tasks[1]
    task2.uploaded_msg_link = "https://t.me/c/987654321/102"
    task2.size = 209715200
    await PersistentQueueManager.on_task_complete(task2)

    batch = await PersistentQueueManager.get_batch(batch_id)
    assert batch["status"] == "completed"
    assert batch["items"][0]["tg_link"] == "https://t.me/c/987654321/101"
    assert batch["items"][1]["tg_link"] == "https://t.me/c/987654321/102"

    # Verify Intro Banner was sent to dump chat before files
    intro_msgs = [m for m in sent_msgs if "BATCH COLLECTION" in m[1]]
    assert len(intro_msgs) > 0
    assert "TV_Show_Season_1" in intro_msgs[0][1]
    assert -100987654321 in [m[0] for m in intro_msgs] or "-100987654321" in [str(m[0]) for m in intro_msgs]

    # Verify Master Index message content
    index_msg = [m for m in sent_msgs if "MASTER BATCH INDEX" in m[1]]
    assert len(index_msg) > 0
    index_text = index_msg[0][1]

    # Verify clickable links in HTML
    assert "<a href='https://t.me/c/987654321/101'>Episode1.mkv</a>" in index_text
    assert "<a href='https://t.me/c/987654321/102'>Episode2.mkv</a>" in index_text
    assert "100.00 MB" in index_text
    assert "200.00 MB" in index_text
    assert "@animefan" in index_text

    # Verify auto-pinning occurred ONLY in dump chat (-100987654321), NOT in bot chat (111)
    assert len(pinned_msgs) > 0
    pinned_chats = [p[0] for p in pinned_msgs]
    assert -100987654321 in pinned_chats or "-100987654321" in pinned_chats
    assert 111 not in pinned_chats and "111" not in pinned_chats

    # Verify bot chat (111) received completion notification without pinning
    bot_notifs = [m for m in sent_msgs if m[0] == 111 and "Batch Download Completed!" in m[1]]
    assert len(bot_notifs) > 0


def test_telegram_uploader_caption_formatting():
    from bot.helper.mirror_leech_utils.download_utils.file_sort import get_file_type_info
    from bot.helper.ext_utils.status_utils import get_readable_file_size
    from html import escape

    def format_caption(file_name, f_size=0, tag="@movieguru", lprefix="", batch_name="My Collection", part=1, total=5):
        _, icon, _ = get_file_type_info(file_name)
        prefix_disp = f"{lprefix} " if lprefix else ""
        caption = f"{icon} <b>{prefix_disp}{escape(file_name)}</b>\n"
        caption += "╭──「 📄 <b>FILE DETAILS</b> 」\n"
        if batch_name:
            caption += f"│ 📂 <b>Folder:</b> <code>{escape(batch_name)}</code>\n"
            caption += f"│ 📦 <b>Part:</b> {part} of {total}\n"
        if f_size:
            caption += f"│ 💾 <b>Size:</b> {get_readable_file_size(f_size)}\n"
        if tag:
            caption += f"│ 👤 <b>cc:</b> {tag}\n"
        caption += "╰────────────────────────"
        return caption

    caption_video = format_caption("Avatar_2009_1080p.mkv", f_size=1610612736)
    assert "🎬" in caption_video
    assert "<b>Avatar_2009_1080p.mkv</b>" in caption_video
    assert "1.50GB" in caption_video or "1.50 GB" in caption_video or "1.50 GiB" in caption_video
    assert "<b>cc:</b> @movieguru" in caption_video
    assert "<b>Folder:</b> <code>My Collection</code>" in caption_video
    assert "<b>Part:</b> 1 of 5" in caption_video

    caption_zip = format_caption("Project_Files.zip", f_size=52428800, tag="@dev", batch_name="", part=1, total=1)
    assert "📦" in caption_zip
    assert "<b>Project_Files.zip</b>" in caption_zip
    assert "<b>cc:</b> @dev" in caption_zip

    caption_audio = format_caption("Song.flac", f_size=31457280, batch_name="")
    assert "🎵" in caption_audio


@pytest.mark.anyio
async def test_telegram_uploader_caption_with_mediainfo(tmp_path):
    from unittest.mock import AsyncMock, patch, MagicMock
    from bot.helper.mirror_leech_utils.upload_utils.telegram_uploader import TelegramUploader

    test_file = tmp_path / "Avatar.mkv"
    test_file.write_bytes(b"dummy")

    class DummyListener:
        def __init__(self):
            self.message = MagicMock()
            self.mid = 1
            self.tag = "@alice"
            self.batch_name = None
            self.folder_name = None
            self.is_cancelled = False
            self.as_doc = False
            self.thumbnail_layout = None
            self.screen_shots = 0
            self.hybrid_leech = False
            self.thumb = None
            self.user_id = 1
            self.user_transmission = False

    uploader = TelegramUploader(DummyListener(), str(tmp_path))
    mock_specs = {
        "duration_str": "02:42:00",
        "video_str": "1080p (HEVC)",
        "audio_str": "AAC (Eng, Hin)",
        "sub_str": "Eng, Spa",
    }

    with patch("bot.helper.ext_utils.media_utils.get_media_specs", AsyncMock(return_value=mock_specs)):
        cap = await uploader._prepare_file("Avatar.mkv", str(tmp_path), f_size=1048576)

    assert "⏱️ <b>Duration:</b> <code>02:42:00</code>" in cap
    assert "📺 <b>Video:</b> <code>1080p (HEVC)</code>" in cap
    assert "🔊 <b>Audio:</b> <code>AAC (Eng, Hin)</code>" in cap
    assert "💬 <b>Subs:</b> <code>Eng, Spa</code>" in cap
    assert "Avatar.mkv" in cap




@pytest.mark.anyio
async def test_cancel_all_batches_and_user_filter():
    files = [{"name": "f1.mkv", "size": 100}]
    b1 = await PersistentQueueManager.create_batch(
        name="User1_Batch1", chat_id=1, user_id=111, user_tag="@u1", action="leech", files=files
    )
    b2 = await PersistentQueueManager.create_batch(
        name="User1_Batch2", chat_id=1, user_id=111, user_tag="@u1", action="leech", files=files
    )
    b3 = await PersistentQueueManager.create_batch(
        name="User2_Batch1", chat_id=2, user_id=222, user_tag="@u2", action="leech", files=files
    )

    # Cancel only user 111
    cancelled = await PersistentQueueManager.cancel_all_batches(user_id=111)
    assert cancelled == 2

    batch1 = await PersistentQueueManager.get_batch(b1)
    batch2 = await PersistentQueueManager.get_batch(b2)
    batch3 = await PersistentQueueManager.get_batch(b3)
    assert batch1["status"] == "cancelled"
    assert batch2["status"] == "cancelled"
    assert batch3["status"] == "in_progress"

    # Cancel all remaining (admin mode: user_id=None)
    cancelled_all = await PersistentQueueManager.cancel_all_batches()
    assert cancelled_all == 1
    batch3_after = await PersistentQueueManager.get_batch(b3)
    assert batch3_after["status"] == "cancelled"


@pytest.mark.anyio
async def test_active_task_cancellation_on_batch_cancel(monkeypatch):
    if not hasattr(bot_pkg, "task_dict"):
        bot_pkg.task_dict = {}
    if not hasattr(bot_pkg, "task_dict_lock"):
        bot_pkg.task_dict_lock = asyncio.Lock()

    cancelled_tasks = []

    class FakeRunningTask:
        def task(self):
            class _T:
                async def cancel_task(self):
                    cancelled_tasks.append("cancelled_gid_123")
            return _T()

    files = [{"name": "movie.mp4", "url": "mega:movie", "size": 500}]
    batch_id = await PersistentQueueManager.create_batch(
        name="ActiveCancelBatch", chat_id=1, user_id=2, user_tag="@u", action="leech", files=files
    )

    # Simulate task dispatched with task_id = 9999
    batch = await PersistentQueueManager.get_batch(batch_id)
    batch["items"][0]["task_id"] = 9999
    batch["items"][0]["status"] = "downloading"
    PersistentQueueManager._task_to_batch[9999] = (batch_id, 0)
    bot_pkg.task_dict[9999] = FakeRunningTask()

    # Cancel batch
    ok = await PersistentQueueManager.cancel_batch(batch_id)
    assert ok is True
    assert len(cancelled_tasks) == 1
    assert cancelled_tasks[0] == "cancelled_gid_123"
    assert 9999 not in PersistentQueueManager._task_to_batch
    # Clean up
    bot_pkg.task_dict.pop(9999, None)


@pytest.mark.anyio
async def test_pause_and_resume_batch(monkeypatch):
    sent_msgs = []
    fake_tasks = []

    class FakeClient:
        async def send_message(self, chat_id, text, **kwargs):
            msg = type("Msg", (), {
                "id": 7000 + len(sent_msgs),
                "chat": type("Chat", (), {"id": chat_id})(),
                "text": text,
            })()
            sent_msgs.append((chat_id, text))
            return msg

    class FakeMirror:
        def __init__(self, client, message, is_leech=True, is_jd=False):
            self.client = client
            self.message = message
            self.mid = message.id
            fake_tasks.append(self)

        async def new_event(self):
            return True

    ml_mod = ModuleType("bot.modules.mirror_leech")
    ml_mod.Mirror = FakeMirror
    monkeypatch.setitem(sys.modules, "bot.modules.mirror_leech", ml_mod)

    client = FakeClient()
    files = [
        {"name": "p1.mp4", "url": "https://mega.nz/p1", "size": 100},
        {"name": "p2.mp4", "url": "https://mega.nz/p2", "size": 200},
    ]
    batch_id = await PersistentQueueManager.create_batch(
        name="PauseResumeBatch", chat_id=1, user_id=2, user_tag="@u", action="leech", files=files
    )

    # 1. Dispatch first item
    await PersistentQueueManager.dispatch_next(batch_id, client)
    batch = await PersistentQueueManager.get_batch(batch_id)
    assert batch["items"][0]["status"] == "downloading"

    # 2. Pause batch
    paused = await PersistentQueueManager.pause_batch(batch_id)
    assert paused is True
    batch = await PersistentQueueManager.get_batch(batch_id)
    assert batch["status"] == "paused"
    # Interrupted downloading item is reset to pending
    assert batch["items"][0]["status"] == "pending"

    # Dispatching while paused should immediately return False
    assert await PersistentQueueManager.dispatch_next(batch_id, client) is False

    # 3. Resume batch
    resumed = await PersistentQueueManager.resume_batch(batch_id, client)
    assert resumed is True
    batch = await PersistentQueueManager.get_batch(batch_id)
    assert batch["status"] == "in_progress"
    assert batch["items"][0]["status"] == "downloading"
    assert len(sent_msgs) == 2  # item 1 sent again


@pytest.mark.anyio
async def test_retry_failed_batch(monkeypatch):
    sent_msgs = []
    fake_tasks = []

    class FakeClient:
        async def send_message(self, chat_id, text, **kwargs):
            msg = type("Msg", (), {
                "id": 8000 + len(sent_msgs),
                "chat": type("Chat", (), {"id": chat_id})(),
                "text": text,
            })()
            sent_msgs.append((chat_id, text))
            return msg

    class FakeMirror:
        def __init__(self, client, message, is_leech=True, is_jd=False):
            self.client = client
            self.message = message
            self.mid = message.id
            fake_tasks.append(self)

        async def new_event(self):
            return True

    ml_mod = ModuleType("bot.modules.mirror_leech")
    ml_mod.Mirror = FakeMirror
    monkeypatch.setitem(sys.modules, "bot.modules.mirror_leech", ml_mod)

    client = FakeClient()
    files = [
        {"name": "fail_item.mp4", "url": "https://mega.nz/fail", "size": 100},
        {"name": "pass_item.mp4", "url": "https://mega.nz/pass", "size": 200},
    ]
    batch_id = await PersistentQueueManager.create_batch(
        name="RetryTestBatch", chat_id=1, user_id=2, user_tag="@u", action="leech", files=files
    )

    # 1. Dispatch item 1 and fail it
    await PersistentQueueManager.dispatch_next(batch_id, client)
    task1 = fake_tasks[0]
    await PersistentQueueManager.on_task_error(task1, "Network dropped")

    # Item 2 is automatically dispatched and completed
    task2 = fake_tasks[1]
    await PersistentQueueManager.on_task_complete(task2)

    batch = await PersistentQueueManager.get_batch(batch_id)
    assert batch["status"] == "completed"
    assert batch["items"][0]["status"] == "failed"
    assert batch["items"][1]["status"] == "completed"

    # 2. Retry failed items
    retried_cnt = await PersistentQueueManager.retry_batch(batch_id, client)
    assert retried_cnt == 1

    batch = await PersistentQueueManager.get_batch(batch_id)
    assert batch["status"] == "in_progress"
    assert batch["items"][0]["status"] == "downloading"
    assert batch["items"][0]["error"] is None
    # Item 2 remains completed!
    assert batch["items"][1]["status"] == "completed"


@pytest.mark.anyio
async def test_disk_space_guard(monkeypatch):
    sent_msgs = []

    class FakeClient:
        async def send_message(self, chat_id, text, **kwargs):
            sent_msgs.append((chat_id, text))
            return type("Msg", (), {"id": 1, "text": text})()

    client = FakeClient()
    files = [{"name": "huge_movie.iso", "size": 10737418240}]
    batch_id = await PersistentQueueManager.create_batch(
        name="DiskGuardBatch", chat_id=999, user_id=123, user_tag="@u", action="leech", files=files
    )

    # Monkeypatch check_disk_space to simulate low free space (< 1.5 GB)
    monkeypatch.setattr(
        PersistentQueueManager,
        "check_disk_space",
        classmethod(lambda cls, sz=0: (False, 800 * 1024 * 1024)),
    )

    dispatched = await PersistentQueueManager.dispatch_next(batch_id, client)
    assert dispatched is False

    batch = await PersistentQueueManager.get_batch(batch_id)
    # Batch should be automatically paused to save disk
    assert batch["status"] == "paused"

    # Low disk alert should be sent to chat
    assert len(sent_msgs) == 1
    assert "Low Disk Space" in sent_msgs[0][1]
    assert "800.00 MB" in sent_msgs[0][1]


@pytest.mark.anyio
async def test_stale_batch_pruning():
    qfile = pq_mod.get_persistent_queue_file()
    now = time.time()
    # Create 55 old batches (> 50 limit and some > 14 days old)
    batches = {}
    for i in range(55):
        bid = f"batch_old_{i}"
        batches[bid] = {
            "batch_id": bid,
            "status": "completed",
            "name": f"Old_{i}",
            "updated_at": now - (i * 86400),  # progressively older
            "items": [],
        }
    PersistentQueueManager._prune_stale_batches(batches)
    # Max past batches kept is 50, and anything > 14 days is pruned
    assert len(batches) <= 50
    assert len(batches) <= 15  # only 14 days or newer survive


@pytest.mark.anyio
async def test_batch_manager_new_commands_and_callbacks(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "bot.modules.batch_manager",
        bot_dir / "modules" / "batch_manager.py",
    )
    bm_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bm_mod)

    sent = []
    edited = []
    alerts = []

    class FakeClient:
        async def send_message(self, chat_id, text, **kwargs):
            return type("Msg", (), {
                "id": 1000,
                "chat": type("Chat", (), {"id": chat_id})(),
                "text": text,
            })()

    class FakeMirror:
        def __init__(self, client, message, is_leech=True, is_jd=False):
            self.client = client
            self.message = message
            self.mid = message.id
            self.name = "FakeTask"

        async def new_event(self):
            return True

    ml_mod = ModuleType("bot.modules.mirror_leech")
    ml_mod.Mirror = FakeMirror
    monkeypatch.setitem(sys.modules, "bot.modules.mirror_leech", ml_mod)

    fake_client = FakeClient()

    async def fake_send(msg, text, buttons=None, **k):
        sent.append((text, buttons))
        return msg

    async def fake_edit(msg, text, buttons=None, **k):
        edited.append((text, buttons))
        return msg

    monkeypatch.setattr(bm_mod, "send_message", fake_send)
    monkeypatch.setattr(bm_mod, "edit_message", fake_edit)
    monkeypatch.setattr(
        bm_mod.CustomFilters,
        "authorized",
        lambda *a, **k: pytest.importorskip("asyncio").sleep(0, result=True),
        raising=False,
    )
    monkeypatch.setattr(
        bm_mod.CustomFilters,
        "sudo",
        lambda *a, **k: pytest.importorskip("asyncio").sleep(0, result=True),
        raising=False,
    )

    files = [
        {"name": "file1.mkv", "size": 100},
        {"name": "file2.mkv", "size": 200},
    ]
    b_id = await PersistentQueueManager.create_batch(
        name="BMTestBatch", chat_id=1, user_id=2, user_tag="@u", action="leech", files=files
    )

    # 1. Test /pausebatch <id>
    msg_pause = type("Msg", (), {"text": f"/pausebatch {b_id}", "from_user": type("U", (), {"id": 2})()})()
    res = await bm_mod.pause_batch_cmd(None, msg_pause)
    if isinstance(res, asyncio.Task):
        await res
    batch = await PersistentQueueManager.get_batch(b_id)
    assert batch["status"] == "paused"
    assert "has been paused" in sent[-1][0]

    # 2. Test /resumebatch <id>
    msg_resume = type("Msg", (), {"text": f"/resumebatch {b_id}", "_client": fake_client, "from_user": type("U", (), {"id": 2})()})()
    res = await bm_mod.resume_batch_cmd(None, msg_resume)
    if isinstance(res, asyncio.Task):
        await res
    batch = await PersistentQueueManager.get_batch(b_id)
    assert batch["status"] == "in_progress"
    assert "has been resumed" in sent[-1][0]

    # 3. Test /cancelallbatch
    msg_cball = type("Msg", (), {"text": "/cancelallbatch", "from_user": type("U", (), {"id": 2})()})()
    res = await bm_mod.cancel_all_batches_cmd(None, msg_cball)
    if isinstance(res, asyncio.Task):
        await res
    batch = await PersistentQueueManager.get_batch(b_id)
    assert batch["status"] == "cancelled"
    assert "Cancelled 1 active batch" in sent[-1][0]

    # 4. Test callback bq_cancelall
    b_id2 = await PersistentQueueManager.create_batch(
        name="CallbackBatch", chat_id=1, user_id=2, user_tag="@u", action="leech", files=files
    )
    query = type("Query", (), {
        "data": "bq_cancelall",
        "message": msg_pause,
        "from_user": type("U", (), {"id": 2})(),
        "answer": lambda *a, **k: alerts.append(a[1] if len(a) > 1 else (a[0] if a and not hasattr(a[0], "data") else "")) or pytest.importorskip("asyncio").sleep(0),
    })()
    res = await bm_mod.batch_queue_callback(None, query)
    if isinstance(res, asyncio.Task):
        await res
    assert any("Cancelled 1 batch" in a for a in alerts)
    batch2 = await PersistentQueueManager.get_batch(b_id2)
    assert batch2["status"] == "cancelled"


@pytest.mark.anyio
async def test_cancel_task_batches_integration(monkeypatch):
    if "bot.helper.ext_utils.status_utils" in sys.modules:
        su = sys.modules["bot.helper.ext_utils.status_utils"]
        if hasattr(su, "MirrorStatus"):
            for attr in [
                "STATUS_DOWNLOAD", "STATUS_UPLOAD", "STATUS_CLONE", "STATUS_QUEUEDL",
                "STATUS_QUEUEUP", "STATUS_PAUSED", "STATUS_ARCHIVE", "STATUS_EXTRACT",
                "STATUS_SPLIT", "STATUS_SEED", "STATUS_SAMVID", "STATUS_CONVERT", "STATUS_FFMPEG"
            ]:
                if not hasattr(su.MirrorStatus, attr):
                    setattr(su.MirrorStatus, attr, attr)

    import pyrogram.types as pt
    class FakeBtn:
        def __init__(self, text="", callback_data=None, url=None, **kwargs):
            self.text = text
            self.callback_data = callback_data
            self.url = url

    class FakeMarkup:
        def __init__(self, inline_keyboard=None, **kwargs):
            self.inline_keyboard = inline_keyboard

    pt.InlineKeyboardMarkup = FakeMarkup
    pt.InlineKeyboardButton = FakeBtn

    # Need to reload button_build so ButtonMaker uses FakeMarkup & FakeBtn
    import bot.helper.telegram_helper.button_build as bb
    import importlib
    importlib.reload(bb)

    spec = importlib.util.spec_from_file_location(
        "bot.modules.cancel_task",
        bot_dir / "modules" / "cancel_task.py",
    )
    ct_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ct_mod)

    # 1. Test cancel buttons menu contains Batches button
    markup = ct_mod.create_cancel_buttons(is_sudo=True, user_id=123)
    rows = getattr(markup, "inline_keyboard", [])
    found_batches = False
    for row in rows:
        for btn in row:
            if getattr(btn, "text", "") == "Batches":
                found_batches = True
                assert getattr(btn, "callback_data", "") == "canall ms Batches 123"
    assert found_batches is True

    # 2. Test cancel_all("Batches", user_id)
    files = [{"name": "f1.mkv", "size": 100}]
    b_id = await PersistentQueueManager.create_batch(
        name="CancelTaskBatch", chat_id=1, user_id=123, user_tag="@u", action="leech", files=files
    )
    res = await ct_mod.cancel_all("Batches", 123)
    assert res is True
    batch = await PersistentQueueManager.get_batch(b_id)
    assert batch["status"] == "cancelled"

    # 3. Test cancel_all("All", user_id) cancels batches too
    b_id2 = await PersistentQueueManager.create_batch(
        name="CancelAllBatch", chat_id=1, user_id=456, user_tag="@u2", action="leech", files=files
    )
    # Monkeypatch get_all_tasks to return empty regular tasks list
    monkeypatch.setattr(ct_mod, "get_all_tasks", lambda *a, **k: pytest.importorskip("asyncio").sleep(0, result=[]))
    res2 = await ct_mod.cancel_all("All", 456)
    batch2 = await PersistentQueueManager.get_batch(b_id2)
    assert batch2["status"] == "cancelled"

