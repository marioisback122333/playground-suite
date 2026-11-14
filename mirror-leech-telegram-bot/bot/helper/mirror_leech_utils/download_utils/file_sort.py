import os

VIDEO_EXTS = {
    ".mkv", ".mp4", ".avi", ".mov", ".wmv", ".flv", ".webm",
    ".m4v", ".ts", ".m2ts", ".mts", ".vob", ".ogv", ".3gp",
    ".mpeg", ".mpg", ".mpe", ".mpv", ".m2v", ".divx", ".xvid",
    ".rm", ".rmvb", ".asf", ".f4v", ".iso",
}

AUDIO_EXTS = {
    ".mp3", ".flac", ".wav", ".m4a", ".aac", ".ogg", ".opus",
    ".wma", ".alac", ".aiff",
}

ARCHIVE_EXTS = {
    ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".zst",
    ".tgz", ".tbz2",
}

SUBTITLE_EXTS = {
    ".srt", ".ass", ".ssa", ".vtt", ".sub", ".idx",
}

IMAGE_EXTS = {
    ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tiff", ".svg",
}


def get_file_type_info(file_item) -> tuple[bool, str, str]:
    """
    Returns (is_video: bool, icon: str, category: str).
    Accepts a filename string or a file dict.
    """
    if isinstance(file_item, str):
        name = file_item
        mime = ""
    elif isinstance(file_item, dict):
        name = file_item.get("raw_name") or file_item.get("name") or ""
        mime = file_item.get("mimeType") or ""
    else:
        return False, "📄", "other"

    mime_lower = mime.lower()
    if mime_lower.startswith("video/"):
        return True, "🎬", "video"

    ext = os.path.splitext(name)[1].lower()
    if ext in VIDEO_EXTS:
        return True, "🎬", "video"
    elif ext in AUDIO_EXTS or mime_lower.startswith("audio/"):
        return False, "🎵", "audio"
    elif ext in ARCHIVE_EXTS:
        return False, "📦", "archive"
    elif ext in SUBTITLE_EXTS:
        return False, "📑", "subtitle"
    elif ext in IMAGE_EXTS or mime_lower.startswith("image/"):
        return False, "🖼️", "image"
    return False, "📄", "other"


def sort_files_by_video_and_size(files: list[dict], sort_mode: str = "video") -> list[dict]:
    """
    Sorts a list of file dictionaries with preference given to file category and size.

    sort_mode options:
      - "video": Video files first (size descending), followed by non-videos (size descending)
      - "type_size" (or "type"): Simultaneous sort by file category:
          Video (🎬) -> Archive/Zip (📦) -> Image (🖼️) -> Audio (🎵) -> Subtitle (📑) -> Other (📄),
          AND within each category, files are sorted by size descending (largest first).
      - "size": All files sorted by size descending
      - "name": All files sorted alphabetically by name
    """
    if not files:
        return []

    TYPE_ORDER = {
        "video": 0,
        "archive": 1,
        "image": 2,
        "audio": 3,
        "subtitle": 4,
        "other": 5,
    }

    def _key(f):
        is_video, _, cat = get_file_type_info(f)
        sz = int(f.get("size", 0))
        name = (f.get("raw_name") or f.get("name") or "").lower()

        if sort_mode == "size":
            return (-sz, name)
        elif sort_mode == "name":
            return (name, -sz)
        elif sort_mode in ("type", "type_size"):
            cat_rank = TYPE_ORDER.get(cat, 5)
            return (cat_rank, -sz, name)
        else:  # "video"
            # 0 for video (preferred first), 1 for non-video
            # -sz for largest size first
            return (0 if is_video else 1, -sz, name)

    sorted_list = sorted(files, key=_key)
    for f in sorted_list:
        if "icon" not in f:
            f["icon"] = get_file_type_info(f)[1]
    return sorted_list
