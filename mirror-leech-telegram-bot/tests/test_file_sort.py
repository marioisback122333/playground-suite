import sys
from pathlib import Path
from types import ModuleType
import pytest

bot_dir = Path(__file__).resolve().parent.parent / "bot"
if "bot" not in sys.modules or not hasattr(sys.modules["bot"], "LOGGER"):
    bot_pkg = ModuleType("bot")
    bot_pkg.__path__ = [str(bot_dir)]
    bot_pkg.LOGGER = type("L", (), {
        "info": staticmethod(lambda *a, **k: None),
        "error": staticmethod(lambda *a, **k: None),
        "warning": staticmethod(lambda *a, **k: None),
    })
    sys.modules["bot"] = bot_pkg

from bot.helper.mirror_leech_utils.download_utils.file_sort import (
    get_file_type_info,
    sort_files_by_video_and_size,
    VIDEO_EXTS,
)



def test_get_file_type_info_videos():
    video_names = [
        "movie.mkv", "EPISODE.01.MP4", "clip.avi", "video.mov",
        "stream.ts", "web.webm", "recording.m4v", "disc.iso"
    ]
    for name in video_names:
        is_video, icon, cat = get_file_type_info(name)
        assert is_video is True, f"Failed for {name}"
        assert icon == "🎬"
        assert cat == "video"


def test_get_file_type_info_mime_type():
    file_dict = {"name": "blob_file", "mimeType": "video/x-matroska"}
    is_video, icon, cat = get_file_type_info(file_dict)
    assert is_video is True
    assert icon == "🎬"


def test_get_file_type_info_non_videos():
    assert get_file_type_info("track.mp3") == (False, "🎵", "audio")
    assert get_file_type_info("track.flac") == (False, "🎵", "audio")
    assert get_file_type_info("subs.srt") == (False, "📑", "subtitle")
    assert get_file_type_info("subs.ass") == (False, "📑", "subtitle")
    assert get_file_type_info("bundle.zip") == (False, "📦", "archive")
    assert get_file_type_info("poster.jpg") == (False, "🖼️", "image")
    assert get_file_type_info("notes.txt") == (False, "📄", "other")


def test_sort_files_by_video_and_size_default():
    files = [
        {"name": "Sub.srt", "size": 30000},
        {"name": "Sample.mp4", "size": 20000000},
        {"name": "Movie.1080p.mkv", "size": 2500000000},
        {"name": "Poster.jpg", "size": 2000000},
        {"name": "OST.flac", "size": 40000000},
        {"name": "Episode.01.mkv", "size": 500000000},
    ]

    sorted_files = sort_files_by_video_and_size(files, sort_mode="video")

    expected_order = [
        "Movie.1080p.mkv",  # Video, 2.5 GB
        "Episode.01.mkv",   # Video, 500 MB
        "Sample.mp4",       # Video, 20 MB
        "OST.flac",         # Non-video, 40 MB
        "Poster.jpg",       # Non-video, 2 MB
        "Sub.srt",          # Non-video, 30 KB
    ]

    actual_order = [f["name"] for f in sorted_files]
    assert actual_order == expected_order

    # Check that icons were added
    assert sorted_files[0]["icon"] == "🎬"
    assert sorted_files[1]["icon"] == "🎬"
    assert sorted_files[2]["icon"] == "🎬"
    assert sorted_files[3]["icon"] == "🎵"
    assert sorted_files[4]["icon"] == "🖼️"
    assert sorted_files[5]["icon"] == "📑"


def test_sort_files_by_size_mode():
    files = [
        {"name": "Sub.srt", "size": 30000},
        {"name": "Sample.mp4", "size": 20000000},
        {"name": "Movie.1080p.mkv", "size": 2500000000},
        {"name": "Poster.jpg", "size": 2000000},
        {"name": "OST.flac", "size": 40000000},
    ]

    sorted_files = sort_files_by_video_and_size(files, sort_mode="size")

    expected_order = [
        "Movie.1080p.mkv",  # 2.5 GB
        "OST.flac",         # 40 MB
        "Sample.mp4",       # 20 MB
        "Poster.jpg",       # 2 MB
        "Sub.srt",          # 30 KB
    ]

    actual_order = [f["name"] for f in sorted_files]
    assert actual_order == expected_order


def test_sort_files_by_name_mode():
    files = [
        {"name": "zebra.mkv", "size": 100},
        {"name": "apple.mp4", "size": 200},
        {"name": "banana.txt", "size": 50},
    ]

    sorted_files = sort_files_by_video_and_size(files, sort_mode="name")
    actual_order = [f["name"] for f in sorted_files]
    assert actual_order == ["apple.mp4", "banana.txt", "zebra.mkv"]


def test_sort_files_empty_and_single():
    assert sort_files_by_video_and_size([]) == []
    single = [{"name": "alone.mkv", "size": 500}]
    res = sort_files_by_video_and_size(single)
    assert len(res) == 1
    assert res[0]["name"] == "alone.mkv"
    assert res[0]["icon"] == "🎬"


def test_sort_files_by_type_size_mode():
    files = [
        {"name": "Notes.txt", "size": 1000},                 # other
        {"name": "BigArchive.zip", "size": 900000000},        # archive (900MB)
        {"name": "SmallArchive.rar", "size": 100000000},      # archive (100MB)
        {"name": "SmallMovie.mp4", "size": 500000000},        # video (500MB)
        {"name": "BigMovie.mkv", "size": 2000000000},         # video (2GB)
        {"name": "PosterLarge.png", "size": 20000000},        # image (20MB)
        {"name": "Icon.jpg", "size": 2000000},                # image (2MB)
        {"name": "Podcast.flac", "size": 80000000},           # audio (80MB)
        {"name": "English.srt", "size": 50000},               # subtitle (50KB)
        {"name": "Readme.pdf", "size": 5000000},              # other (5MB)
    ]

    sorted_files = sort_files_by_video_and_size(files, sort_mode="type_size")
    expected_order = [
        # 1. Videos (size descending)
        "BigMovie.mkv",
        "SmallMovie.mp4",
        # 2. Archives (size descending)
        "BigArchive.zip",
        "SmallArchive.rar",
        # 3. Images (size descending)
        "PosterLarge.png",
        "Icon.jpg",
        # 4. Audio (size descending)
        "Podcast.flac",
        # 5. Subtitles (size descending)
        "English.srt",
        # 6. Others (size descending)
        "Readme.pdf",
        "Notes.txt",
    ]
    actual_order = [f["name"] for f in sorted_files]
    assert actual_order == expected_order

    # Also test "type" alias produces identical ordering
    sorted_type_alias = sort_files_by_video_and_size(files, sort_mode="type")
    assert [f["name"] for f in sorted_type_alias] == expected_order
