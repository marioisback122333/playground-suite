"""
Google Transfer Engine
A modular engine to transfer files from various sources (Direct Links, Google Drive,
Telegram, Torrents/Magnets) directly to Google Drive using Google Colab's high-speed bandwidth.
Includes high-efficiency network optimizations for maximum throughput.
"""

from __future__ import annotations

import os
import re
import shutil
import urllib.parse
import urllib.request
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple


class LinkType(str, Enum):
    DIRECT = "direct"
    GOOGLE_DRIVE = "google_drive"
    TELEGRAM = "telegram"
    MAGNET = "magnet"
    MEDIA_STREAM = "media_stream"
    UNKNOWN = "unknown"


@dataclass
class LinkInfo:
    raw_url: str
    link_type: LinkType
    identifier: Optional[str] = None
    suggested_filename: Optional[str] = None


class BandwidthOptimizer:
    """Utilities and parameter tuning for saturating Google datacenter bandwidth."""

    @staticmethod
    def get_aria2_flags(connections: int = 16, split: int = 16, min_split_size: str = "1M") -> List[str]:
        """
        Return optimized CLI flags for aria2c to maximize multi-stream throughput
        and prevent disk fragmentation on virtual drives.
        """
        return [
            f"-x{connections}",
            f"-s{split}",
            f"-k{min_split_size}",
            "-j4",
            "--file-allocation=none",
            "--summary-interval=10",
            "--disk-cache=64M",
            "--async-dns=true",
        ]

    @staticmethod
    def get_rclone_flags(chunk_size_mb: int = 128, transfers: int = 8, checkers: int = 16) -> List[str]:
        """
        Return tuned rclone parameters for Google Drive.
        Increasing chunk size from the 8MB default to 128MB eliminates API round-trip
        latency bottlenecks and dramatically speeds up large file uploads.
        """
        return [
            f"--drive-chunk-size={chunk_size_mb}M",
            f"--transfers={transfers}",
            f"--checkers={checkers}",
            "--buffer-size=64M",
            "--drive-upload-cutoff=128M",
            "--fast-list",
            "-P",
        ]

    @staticmethod
    def build_streaming_curl_command(url: str, output_file: str) -> str:
        """
        Stream directly from remote URL to Google Drive destination
        without saving to Colab's local VM disk (bypasses disk space limits).
        """
        return f'curl -L --fail --retry 3 "{url}" -o "{output_file}"'

    @staticmethod
    def estimate_transfer_seconds(file_size_bytes: int, speed_mbps: float = 800.0) -> float:
        """
        Estimate transfer duration given file size and expected datacenter speed in Mbps.
        Default speed is 800 Mbps (approx 100 MB/s).
        """
        if speed_mbps <= 0:
            raise ValueError("Speed must be positive")
        speed_bytes_per_sec = (speed_mbps * 1_000_000) / 8.0
        return round(file_size_bytes / speed_bytes_per_sec, 2)


class TransferEngine:
    """Core transfer orchestrator for Google Colab to Google Drive pipeline."""

    DEFAULT_COLAB_DRIVE_PATH = Path("/content/drive/MyDrive/ColabTransfers")

    CATEGORY_MAP = {
        "Videos": {".mp4", ".mkv", ".avi", ".mov", ".flv", ".webm", ".ts"},
        "Audio": {".mp3", ".flac", ".wav", ".m4a", ".aac", ".ogg"},
        "Documents": {".pdf", ".epub", ".mobi", ".docx", ".xlsx", ".pptx", ".txt"},
        "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso"},
        "Software": {".exe", ".dmg", ".pkg", ".deb", ".rpm", ".apk"},
    }

    def __init__(self, base_destination: Optional[Path] = None):
        """
        Initialize with base destination path.
        Defaults to Colab Google Drive path if in Colab, or local 'downloads' directory.
        """
        if base_destination:
            self.base_destination = Path(base_destination)
        elif Path("/content/drive/MyDrive").exists():
            self.base_destination = self.DEFAULT_COLAB_DRIVE_PATH
        else:
            self.base_destination = Path("./downloads")

    @staticmethod
    def detect_link_type(url: str) -> LinkInfo:
        """Identify the source type and relevant IDs from a given URL."""
        cleaned = url.strip()

        # Magnet links
        if cleaned.startswith("magnet:?"):
            return LinkInfo(raw_url=cleaned, link_type=LinkType.MAGNET)

        # Telegram links (e.g. https://t.me/c/123456789/45 or https://t.me/channel/45)
        tg_match = re.search(r"(?:https?://)?(?:www\.)?t\.me/(?:c/)?([^/]+)/(\d+)", cleaned)
        if tg_match:
            tg_id = f"{tg_match.group(1)}/{tg_match.group(2)}"
            return LinkInfo(raw_url=cleaned, link_type=LinkType.TELEGRAM, identifier=tg_id)

        # Google Drive links
        # Matches: /file/d/<id>, id=<id>, or folders/<id>
        gdrive_file = re.search(r"drive\.google\.com/(?:file/d/|open\?id=)([a-zA-Z0-9_-]+)", cleaned)
        if gdrive_file:
            return LinkInfo(
                raw_url=cleaned,
                link_type=LinkType.GOOGLE_DRIVE,
                identifier=gdrive_file.group(1),
            )

        gdrive_folder = re.search(r"drive\.google\.com/drive/folders/([a-zA-Z0-9_-]+)", cleaned)
        if gdrive_folder:
            return LinkInfo(
                raw_url=cleaned,
                link_type=LinkType.GOOGLE_DRIVE,
                identifier=gdrive_folder.group(1),
            )

        # Streaming media sites (e.g., YouTube, Vimeo, Twitter)
        media_match = re.search(r"(?:youtube\.com|youtu\.be|vimeo\.com|twitter\.com|x\.com)", cleaned)
        if media_match:
            return LinkInfo(raw_url=cleaned, link_type=LinkType.MEDIA_STREAM)

        # Direct HTTP/HTTPS links
        if cleaned.startswith(("http://", "https://", "ftp://")):
            parsed = urllib.parse.urlparse(cleaned)
            suggested = Path(parsed.path).name if parsed.path else None
            return LinkInfo(
                raw_url=cleaned,
                link_type=LinkType.DIRECT,
                suggested_filename=suggested or "downloaded_file",
            )

        return LinkInfo(raw_url=cleaned, link_type=LinkType.UNKNOWN)

    @classmethod
    def categorize_file(cls, filename: str) -> str:
        """Return category directory name based on file extension."""
        ext = Path(filename).suffix.lower()
        for category, extensions in cls.CATEGORY_MAP.items():
            if ext in extensions:
                return category
        return "Miscellaneous"

    @staticmethod
    def sanitize_filename(filename: str, max_length: int = 200) -> str:
        """Strip dangerous or invalid characters for cross-platform filesystems."""
        name = re.sub(r'[\\/*?:"<>|]', "_", filename).strip()
        # Remove consecutive underscores or spaces
        name = re.sub(r"\s+", " ", name)
        name = re.sub(r"_+", "_", name)
        if not name:
            name = "file"
        if len(name) > max_length:
            stem = Path(name).stem[: max_length - 10]
            ext = Path(name).suffix
            name = f"{stem}{ext}"
        return name

    def get_destination_path(self, filename: str, organize_by_type: bool = True) -> Path:
        """Compute full destination path with sanitization and optional category folder."""
        safe_name = self.sanitize_filename(filename)
        if organize_by_type:
            category = self.categorize_file(safe_name)
            target_dir = self.base_destination / category
        else:
            target_dir = self.base_destination
        target_dir.mkdir(parents=True, exist_ok=True)
        return target_dir / safe_name

    def download_direct(
        self,
        url: str,
        custom_name: Optional[str] = None,
        organize_by_type: bool = True,
        chunk_size: int = 1024 * 1024,  # 1MB
    ) -> Path:
        """
        Download a direct HTTP/HTTPS file directly into the target Google Drive destination.
        """
        parsed_url = urllib.parse.urlparse(url)
        default_name = Path(parsed_url.path).name or "download"

        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)"
            },
        )

        with urllib.request.urlopen(req) as response:
            # Check Content-Disposition for server-suggested filename
            content_disp = response.headers.get("Content-Disposition", "")
            cd_match = re.search(r'filename\*?=(?:UTF-8\'\')?["\']?([^"\';]+)["\']?', content_disp)
            if cd_match:
                server_name = urllib.parse.unquote(cd_match.group(1))
            else:
                server_name = default_name

            filename = custom_name or server_name
            target_path = self.get_destination_path(filename, organize_by_type=organize_by_type)

            with open(target_path, "wb") as f_out:
                while True:
                    chunk = response.read(chunk_size)
                    if not chunk:
                        break
                    f_out.write(chunk)

        return target_path

    def build_colab_commands(self, url: str, custom_filename: Optional[str] = None) -> Tuple[LinkType, str]:
        """
        Generate optimized bash/python execution commands for Google Colab
        leveraging aria2c, gdown, yt-dlp, or telethon with maximum efficiency flags.
        """
        info = self.detect_link_type(url)
        dest_dir = str(self.base_destination)

        if info.link_type == LinkType.DIRECT:
            fname_flag = f'-o "{custom_filename}"' if custom_filename else ""
            opt_flags = " ".join(BandwidthOptimizer.get_aria2_flags())
            cmd = (
                f'aria2c {opt_flags} --dir="{dest_dir}" '
                f'{fname_flag} "{url}"'
            ).strip()
            return (LinkType.DIRECT, cmd)

        if info.link_type == LinkType.GOOGLE_DRIVE:
            file_id = info.identifier
            cmd = (
                f'!gdown --id "{file_id}" -O "{dest_dir}/" --fuzzy'
            )
            return (LinkType.GOOGLE_DRIVE, cmd)

        if info.link_type == LinkType.MEDIA_STREAM:
            cmd = (
                f'yt-dlp --concurrent-fragments 5 -o "{dest_dir}/%(title)s.%(ext)s" "{url}"'
            )
            return (LinkType.MEDIA_STREAM, cmd)

        if info.link_type == LinkType.MAGNET:
            cmd = (
                f'aria2c --seed-time=0 --max-connection-per-server=16 --split=16 --dir="{dest_dir}" "{url}"'
            )
            return (LinkType.MAGNET, cmd)

        if info.link_type == LinkType.TELEGRAM:
            cmd = (
                f"# Telegram file link detected: {info.identifier}\n"
                f"# Use Telethon / Pyrogram client to download message media into '{dest_dir}'"
            )
            return (LinkType.TELEGRAM, cmd)

        return (LinkType.UNKNOWN, f'# Unknown URL type: {url}')
