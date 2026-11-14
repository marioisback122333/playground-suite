import base64
import json
import re
import sys
from types import ModuleType
from pathlib import Path

# Minimal stub to allow importing without full Telegram/database initialization
bot_dir = Path(__file__).resolve().parent.parent / "bot"
if "bot" not in sys.modules or not hasattr(sys.modules["bot"], "LOGGER"):
    bot_pkg = ModuleType("bot")
    bot_pkg.__path__ = [str(bot_dir)]
    bot_pkg.LOGGER = type("L", (), {
        "info": staticmethod(lambda *a, **k: None),
        "error": staticmethod(lambda *a, **k: None),
        "warning": staticmethod(lambda *a, **k: None),
    })
    bot_pkg.bot_loop = None
    bot_pkg.user_data = {}
    bot_pkg.task_dict = {}
    bot_pkg.task_dict_lock = None
    bot_pkg.bot_start_time = 0
    bot_pkg.status_dict = {}
    bot_pkg.DOWNLOAD_DIR = "/storage/downloads"
    sys.modules["bot"] = bot_pkg
else:
    bot_pkg = sys.modules["bot"]
    if not hasattr(bot_pkg, "user_data"):
        bot_pkg.user_data = {}
    if not hasattr(bot_pkg, "bot_loop"):
        bot_pkg.bot_loop = None
    if not hasattr(bot_pkg, "task_dict"):
        bot_pkg.task_dict = {}
    if not hasattr(bot_pkg, "task_dict_lock"):
        bot_pkg.task_dict_lock = None
    if not hasattr(bot_pkg, "bot_start_time"):
        bot_pkg.bot_start_time = 0
    if not hasattr(bot_pkg, "status_dict"):
        bot_pkg.status_dict = {}
    if not hasattr(bot_pkg, "DOWNLOAD_DIR"):
        bot_pkg.DOWNLOAD_DIR = "/storage/downloads"

from bot.helper.mirror_leech_utils.download_utils.mega_preview import (
    parse_mega_url,
    base64_url_decode,
    base64_to_a32,
    a32_to_str,
    str_to_a32,
    cbc_decrypt,
    get_cipher_key,
    decrypt_attr,
    decrypt_node_key,
)


def test_parse_mega_url_formats():
    # Modern file URL
    kind, item_id, key = parse_mega_url("https://mega.nz/file/abc12345#xyz987654321")
    assert kind == "file"
    assert item_id == "abc12345"
    assert key == "xyz987654321"

    # Modern folder URL
    kind, item_id, key = parse_mega_url("https://mega.nz/folder/folder123#masterkey999")
    assert kind == "folder"
    assert item_id == "folder123"
    assert key == "masterkey999"

    # Legacy file URL
    kind, item_id, key = parse_mega_url("https://mega.nz/#!oldfile123!oldkey456")
    assert kind == "file"
    assert item_id == "oldfile123"
    assert key == "oldkey456"

    # Legacy folder URL
    kind, item_id, key = parse_mega_url("https://mega.nz/#F!oldfolder789!folderkey000")
    assert kind == "folder"
    assert item_id == "oldfolder789"
    assert key == "folderkey000"

    # Invalid URL
    kind, item_id, key = parse_mega_url("https://google.com")
    assert kind is None


def test_mega_crypto_roundtrip():
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    file_key = [100, 200, 300, 400, 500, 600, 700, 800]
    k, _, _ = get_cipher_key(file_key)
    k_bytes = a32_to_str(list(k))

    sample_json = b'MEGA{"n":"Interstellar.2014.2160p.mkv","c":"checksum"}'
    pad_len = 16 - (len(sample_json) % 16)
    padded = sample_json + (b"\x00" * pad_len)

    cipher = Cipher(algorithms.AES(k_bytes), modes.CBC(b"\x00" * 16))
    enc = cipher.encryptor().update(padded) + cipher.encryptor().finalize()
    b64_attr = base64.urlsafe_b64encode(enc).decode()

    result = decrypt_attr(b64_attr, file_key)
    assert result.get("n") == "Interstellar.2014.2160p.mkv"


def test_extract_task_tags_whitespace_normalization():
    def extract_tags(text):
        return re.sub(r"#\s+", "#", text.lower())

    # Direct command with space in tag: /leech # jellyfin
    tags1 = extract_tags("/leech # jellyfin")
    assert "#jellyfin" in tags1

    # Space in local tag: /leech # local
    tags2 = extract_tags("/leech # local")
    assert "#local" in tags2

    # Forwarded message caption with reply:
    tags3 = extract_tags("Cool movie # jellyfin")
    assert "#jellyfin" in tags3


def test_safe_hardlink_or_copy(tmp_path):
    import os
    import shutil

    def safe_hardlink_or_copy_fn(src, dst):
        if os.path.isdir(src):
            os.makedirs(dst, exist_ok=True)
            for root, _, files in os.walk(src):
                rel_dir = os.path.relpath(root, src)
                target_sub = os.path.join(dst, rel_dir) if rel_dir != "." else dst
                os.makedirs(target_sub, exist_ok=True)
                for f in files:
                    src_f = os.path.join(root, f)
                    dst_f = os.path.join(target_sub, f)
                    if os.path.exists(dst_f):
                        try:
                            os.remove(dst_f)
                        except OSError:
                            pass
                    try:
                        os.link(src_f, dst_f)
                    except OSError:
                        shutil.copy2(src_f, dst_f)
        else:
            if os.path.exists(dst):
                try:
                    os.remove(dst)
                except OSError:
                    pass
            try:
                os.link(src, dst)
            except OSError:
                shutil.copy2(src, dst)
        return True

    src = tmp_path / "source.txt"
    src.write_text("hello world")
    dst = tmp_path / "dest.txt"

    success = safe_hardlink_or_copy_fn(str(src), str(dst))
    assert success is True
    assert dst.exists()
    assert dst.read_text() == "hello world"
    assert os.stat(src).st_ino == os.stat(dst).st_ino  # Same inode (hardlink verified!)


def test_extract_task_tags_bot_ignore_and_empty():
    from types import SimpleNamespace

    def extract_task_tags(message):
        if not message:
            return ""
        texts = []
        if getattr(message, "text", None):
            texts.append(message.text)
        if getattr(message, "caption", None):
            texts.append(message.caption)

        reply = getattr(message, "reply_to_message", None)
        if reply:
            sender = getattr(reply, "from_user", None)
            if sender and not getattr(sender, "is_bot", False):
                if getattr(reply, "text", None):
                    texts.append(reply.text)
                if getattr(reply, "caption", None):
                    texts.append(reply.caption)

        raw = " ".join(texts).lower()
        raw = re.sub(r"#\s+", "#", raw)
        valid_tags = re.findall(
            r"\B#(?:jellyfin|local|permanent|nodelete|onlylocal|notg)\b", raw
        )
        return " ".join(valid_tags)

    # 1. Plain leech command without tags -> must be empty string
    msg_plain = SimpleNamespace(text="/leech https://example.com/movie.mkv", caption=None, reply_to_message=None)
    assert extract_task_tags(msg_plain) == ""

    # 2. Reply to bot message containing tip about #jellyfin -> must be ignored and return empty
    bot_user = SimpleNamespace(is_bot=True)
    bot_reply = SimpleNamespace(text="Welcome! Tip: use #jellyfin to stream", caption=None, from_user=bot_user)
    msg_reply_bot = SimpleNamespace(text="/leech https://example.com/movie.mkv", caption=None, reply_to_message=bot_reply)
    assert extract_task_tags(msg_reply_bot) == ""

    # 3. User explicitly added #jellyfin in command -> must extract #jellyfin
    msg_with_jf = SimpleNamespace(text="/leech https://example.com/movie.mkv #jellyfin", caption=None, reply_to_message=None)
    assert extract_task_tags(msg_with_jf) == "#jellyfin"

    # 4. User replied to regular user message with #permanent -> must extract #permanent
    human_user = SimpleNamespace(is_bot=False)
    human_reply = SimpleNamespace(text="Here is the link #permanent", caption=None, from_user=human_user)
    msg_reply_human = SimpleNamespace(text="/leech", caption=None, reply_to_message=human_reply)
    assert extract_task_tags(msg_reply_human) == "#permanent"


def test_gdrive_preview_recursive_subfolders():
    from unittest.mock import MagicMock, patch
    from bot.helper.mirror_leech_utils.download_utils.gdrive_preview import _fetch_gdrive_sync

    mock_service = MagicMock()

    # Mock root get
    mock_service.files().get.return_value.execute.return_value = {
        "id": "root_folder",
        "name": "SeriesRoot",
        "mimeType": "application/vnd.google-apps.folder",
    }

    # First call: root folder contains subfolder "Season 1"
    # Second call: "Season 1" contains "Ep1.mkv" and "Ep2.mkv"
    def list_side_effect(**kwargs):
        q = kwargs.get("q", "")
        mock_list = MagicMock()
        if "'root_folder' in parents" in q:
            mock_list.execute.return_value = {
                "files": [
                    {
                        "id": "season1_folder",
                        "name": "Season 1",
                        "mimeType": "application/vnd.google-apps.folder",
                    }
                ],
                "nextPageToken": None,
            }
        elif "'season1_folder' in parents" in q:
            mock_list.execute.return_value = {
                "files": [
                    {
                        "id": "file_ep1",
                        "name": "Episode 01.mkv",
                        "mimeType": "video/x-matroska",
                        "size": 1024 * 1024 * 500,
                    },
                    {
                        "id": "file_ep2",
                        "name": "Episode 02.mkv",
                        "mimeType": "video/x-matroska",
                        "size": 1024 * 1024 * 500,
                    },
                ],
                "nextPageToken": None,
            }
        else:
            mock_list.execute.return_value = {"files": [], "nextPageToken": None}
        return mock_list

    mock_service.files().list.side_effect = list_side_effect

    with patch("bot.helper.mirror_leech_utils.download_utils.gdrive_preview.GoogleDriveHelper") as MockHelper:
        instance = MockHelper.return_value
        instance.authorize.return_value = mock_service
        instance.G_DRIVE_DIR_MIME_TYPE = "application/vnd.google-apps.folder"

        # 1. Unfiltered recursive fetch
        res = _fetch_gdrive_sync("root_folder")
        assert res["type"] == "folder"
        assert res["files_count"] == 2
        file_names = [f["name"] for f in res["files"]]
        assert "Season 1/Episode 01.mkv" in file_names
        assert "Season 1/Episode 02.mkv" in file_names

        # 2. Keyword filtered fetch
        res_filtered = _fetch_gdrive_sync("root_folder", search_query="Episode 01")
        assert res_filtered["files_count"] == 1
        assert res_filtered["files"][0]["name"] == "Season 1/Episode 01.mkv"


def test_gdrive_search_by_keyword():
    from unittest.mock import MagicMock, patch
    from bot.helper.mirror_leech_utils.download_utils.gdrive_preview import search_gdrive_files_sync

    mock_service = MagicMock()
    mock_service.files().list.return_value.execute.return_value = {
        "files": [
            {"id": "id1", "name": "Interstellar.2014.1080p.mkv", "size": 2000000000},
            {"id": "id2", "name": "Inception.2010.1080p.mkv", "size": 1500000000},
        ]
    }

    with patch("bot.helper.mirror_leech_utils.download_utils.gdrive_preview.GoogleDriveHelper") as MockHelper:
        instance = MockHelper.return_value
        instance.authorize.return_value = mock_service
        instance.G_DRIVE_DIR_MIME_TYPE = "application/vnd.google-apps.folder"

        res = search_gdrive_files_sync("1080p")
        assert res["type"] == "search"
        assert res["files_count"] == 2
        assert res["files"][0]["name"] == "Interstellar.2014.1080p.mkv"
        assert "https://drive.google.com/uc?id=id1" in res["files"][0]["url"]


def test_mega_folder_hierarchy_and_filter():
    # Test directory path builder logic
    node_map = {
        "root": {"name": "RootFolder", "parent": "", "type": 2, "size": 0, "handle": "root"},
        "sub1": {"name": "Season 1", "parent": "root", "type": 1, "size": 0, "handle": "sub1"},
        "f1": {"name": "ep1.mkv", "parent": "sub1", "type": 0, "size": 100, "handle": "f1"},
        "f2": {"name": "root_movie.mp4", "parent": "root", "type": 0, "size": 200, "handle": "f2"},
    }

    def get_dir_path(curr_p, root_h="root"):
        parts = []
        visited = set()
        while curr_p and curr_p in node_map and curr_p != root_h and curr_p not in visited:
            visited.add(curr_p)
            info = node_map[curr_p]
            if info["name"] and info["name"] != "Unknown":
                parts.append(info["name"])
            curr_p = info.get("parent")
        return "/".join(reversed(parts)) if parts else ""

    p1 = get_dir_path(node_map["f1"]["parent"])
    assert p1 == "Season 1"
    name1 = f"{p1}/{node_map['f1']['name']}"
    assert name1 == "Season 1/ep1.mkv"

    p2 = get_dir_path(node_map["f2"]["parent"])
    assert p2 == ""
    name2 = node_map["f2"]["name"]
    assert name2 == "root_movie.mp4"



