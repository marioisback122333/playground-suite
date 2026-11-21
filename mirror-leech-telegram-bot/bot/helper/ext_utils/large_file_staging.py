"""Use the dedicated temporary volume for large download jobs."""

import os
import re
from pathlib import Path
from shutil import disk_usage
from tempfile import mkdtemp

from ... import LOGGER
from ...core.config_manager import Config

GIB = 1024 ** 3
LARGE_DOWNLOAD_MIN = GIB
TASK_FOLDER = re.compile(r"job-[0-9]+-[a-z0-9_]{8}")
_reservations = {}


class StagingError(RuntimeError):
    pass


def staging_root():
    root = os.getenv("LARGE_DOWNLOAD_DIR")
    return Path(root) if root else None


def is_staged(path):
    return isinstance(path, str) and path in _reservations


def release_staging(path, *, keep_files=False):
    if is_staged(path) and (keep_files or not os.path.lexists(path)):
        del _reservations[path]


def reserve_staging(listener, path, *, size=None, working_size=None):
    root = staging_root()
    size = max(0, int(size if size is not None else getattr(listener, "size", 0) or 0))
    forced = getattr(listener, "use_temporary_storage", False) is True
    if not root:
        if forced:
            raise StagingError("Temporary storage is unavailable on this bot.")
        return path
    if size < LARGE_DOWNLOAD_MIN and not forced:
        return path

    if getattr(listener, "same_dir", None) or getattr(listener, "seed", False):
        if forced:
            raise StagingError("Temporary storage is unavailable for merged batches or seeding.")
        return path

    current = listener.dir
    if is_staged(current):
        return path
    if path != current and not path.startswith(f"{current}/"):
        raise StagingError("Download path does not match the task directory.")

    working_size = max(LARGE_DOWNLOAD_MIN, working_size if working_size is not None else size)
    if any(getattr(listener, flag, False) for flag in ("extract", "compress", "join", "ffmpeg_cmds", "is_leech")):
        working_size *= 2
    reserve = int(max(1, float(getattr(Config, "MIN_FREE_SPACE_GB", 0) or 0)) * GIB)
    try:
        separate_volume = root.stat().st_dev != Path(current).parent.stat().st_dev
    except OSError:
        separate_volume = False
    if not separate_volume:
        if forced:
            raise StagingError("The temporary download volume is unavailable.")
        return path

    try:
        available = disk_usage(root).free - sum(_reservations.values())
        if working_size + reserve > available:
            raise StagingError(
                f"Temporary disk has {max(0, available) / GIB:.1f} GiB unreserved. "
                f"This transfer needs {working_size / GIB:.1f} GiB plus {reserve / GIB:.1f} GiB free."
            )
        new_dir = mkdtemp(prefix=f"job-{listener.mid}-", dir=root)
    except OSError as error:
        raise StagingError("Could not access the temporary download volume.") from error

    _reservations[new_dir] = working_size
    listener.dir = new_dir
    LOGGER.info(f"Staging task {listener.mid} on temporary disk ({working_size / GIB:.1f} GiB reserved)")
    return f"{new_dir}{path[len(current):]}"


async def stage_download(listener, path):
    try:
        return reserve_staging(listener, path)
    except StagingError as error:
        await listener.on_download_error(str(error))
        return None


def check_staging_space(path):
    if is_staged(path) and disk_usage(path).free < GIB:
        raise StagingError("Temporary disk is nearly full. Resume the job after space is freed.")


def is_staging_path(path):
    root = staging_root()
    if not root or not path:
        return False
    parts = Path(os.path.abspath(path)).parts
    root_parts = root.parts
    return (
        len(parts) > len(root_parts)
        and parts[:len(root_parts)] == root_parts
        and TASK_FOLDER.fullmatch(parts[len(root_parts)]) is not None
    )


def stale_staging_paths():
    root = staging_root()
    if root and root.is_dir():
        return [
            str(child) for child in root.iterdir()
            if TASK_FOLDER.fullmatch(child.name) and child.is_dir() and not child.is_symlink()
        ]
    return []
