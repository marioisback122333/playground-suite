from pathlib import Path
from shutil import rmtree
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from bot.helper.ext_utils import files_utils
from bot.helper.ext_utils import large_file_staging as staging
from bot.helper.ext_utils import bot_utils


@pytest.fixture
def staging_volume(tmp_path, monkeypatch):
    with TemporaryDirectory(dir="/dev/shm") as directory:
        root = Path(directory)
        if root.stat().st_dev == tmp_path.stat().st_dev:
            pytest.skip("The test needs two filesystems.")
        monkeypatch.setenv("LARGE_DOWNLOAD_DIR", str(root))
        monkeypatch.setattr(staging, "_reservations", {})
        monkeypatch.setattr(staging.Config, "MIN_FREE_SPACE_GB", 2)
        monkeypatch.setattr(staging, "disk_usage", lambda path: SimpleNamespace(free=8 * staging.GIB))
        yield root


def task(tmp_path, mid, size=0, **options):
    return SimpleNamespace(dir=str(tmp_path / str(mid)), mid=mid, size=size, **options)


def test_small_file_stays_local_and_large_file_uses_other_filesystem(tmp_path, staging_volume):
    small = task(tmp_path, 1, staging.GIB - 1)
    large = task(tmp_path, 2, staging.GIB)
    assert staging.reserve_staging(small, small.dir) == small.dir
    assert not list(staging_volume.iterdir())

    result = staging.reserve_staging(large, large.dir + "/sub/")
    assert Path(large.dir).parent == staging_volume
    assert result == large.dir + "/sub/"
    assert staging.is_staged(large.dir)
    assert staging.reserve_staging(large, result) == result


@pytest.mark.asyncio
async def test_concurrent_reservations_and_upload_cleanup(tmp_path, staging_volume, monkeypatch):
    first = task(tmp_path, 1, 2 * staging.GIB, is_leech=True)
    second = task(tmp_path, 2, 3 * staging.GIB, on_download_error=AsyncMock())
    regular_path = second.dir
    first_path = Path(staging.reserve_staging(first, first.dir))
    (first_path / "download.bin").write_bytes(b"uploaded")

    assert await staging.stage_download(second, second.dir) is None
    second.on_download_error.assert_awaited_once()
    assert second.dir == regular_path
    assert list(staging_volume.iterdir()) == [first_path]

    async def clean(path, ignore_errors):
        rmtree(path, ignore_errors=ignore_errors)

    monkeypatch.setattr(files_utils, "aiormtree", clean)
    await files_utils.clean_download(first.dir)
    assert not first_path.exists()
    assert not staging.is_staged(first.dir)
    assert await staging.stage_download(second, second.dir) == second.dir
    assert Path(second.dir).parent == staging_volume


@pytest.mark.asyncio
async def test_startup_cleanup_discards_only_bot_staging_directories(tmp_path, staging_volume, monkeypatch):
    interrupted = task(tmp_path, 1, use_temporary_storage=True)
    directory = Path(staging.reserve_staging(interrupted, interrupted.dir))
    payload = directory / "partial.mp4"
    payload.write_bytes(b"partial")
    staging.release_staging(interrupted.dir, keep_files=True)
    assert payload.exists()

    unrelated = staging_volume / "other"
    unrelated.mkdir()
    target = tmp_path / "durable"
    target.mkdir()
    link = staging_volume / "job-9-abcdefgh"
    link.symlink_to(target, target_is_directory=True)

    async def clean(path, ignore_errors):
        rmtree(path, ignore_errors=ignore_errors)

    monkeypatch.setattr(files_utils, "aiormtree", clean)
    await files_utils.clean_stale_staging()
    assert not directory.exists()
    assert unrelated.is_dir()
    assert link.is_symlink()
    assert target.is_dir()


def test_same_filesystem_cannot_be_used_for_staging(tmp_path, monkeypatch):
    root = tmp_path / "scratch"
    root.mkdir()
    monkeypatch.setenv("LARGE_DOWNLOAD_DIR", str(root))
    listener = task(tmp_path, 1, staging.GIB)
    assert staging.reserve_staging(listener, listener.dir) == listener.dir
    listener.use_temporary_storage = True
    with pytest.raises(staging.StagingError, match="volume is unavailable"):
        staging.reserve_staging(listener, listener.dir)
    assert not list(root.iterdir())


@pytest.mark.asyncio
async def test_http_size_probe_reads_headers_without_downloading_body(monkeypatch):
    class MediaStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            raise AssertionError("The size probe must only read the headers.")
            yield b""

    def respond(request):
        return httpx.Response(200, headers={
            "Content-Type": "video/mp4", "Content-Length": str(staging.GIB),
        }, stream=MediaStream())

    client = httpx.AsyncClient
    monkeypatch.setattr(bot_utils, "AsyncClient", lambda **kwargs: client(
        transport=httpx.MockTransport(respond), **kwargs,
    ))
    assert await bot_utils.get_content_info("https://example.test/media.mp4") == ("video/mp4", staging.GIB)


def test_tmp_flag_leaves_the_url_intact():
    args = {"link": "", "-tmp": False, "-n": ""}
    bot_utils.arg_parser(["https://example.test/media.mp4", "-tmp", "-n", "video.mp4"], args)
    assert args == {"link": "https://example.test/media.mp4", "-tmp": True, "-n": "video.mp4"}
