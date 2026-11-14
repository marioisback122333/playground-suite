from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class SnapshotStatus(str, Enum):
    PENDING = "pending"
    CLONING = "cloning"
    COMPLETED = "completed"
    FAILED = "failed"


class AssetType(str, Enum):
    HTML = "html"
    CSS = "css"
    JS = "js"
    IMAGE = "image"
    FONT = "font"
    MEDIA = "media"
    OTHER = "other"


class AssetRecord(BaseModel):
    url: str
    local_path: str
    asset_type: AssetType
    content_type: str = "application/octet-stream"
    size_bytes: int = 0
    downloaded: bool = True


class SnapshotMetadata(BaseModel):
    project_id: str
    title: str = "Archived Website"
    original_url: str
    canonical_domain: str = ""
    timestamp_wayback: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    )
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    status: SnapshotStatus = SnapshotStatus.PENDING
    error_message: Optional[str] = None
    depth: int = 1
    pages_crawled: int = 0
    total_assets: int = 0
    total_size_bytes: int = 0
    entry_file: str = "index.html"
    is_hosted: bool = False
    hosted_port: Optional[int] = None
    hosted_url: Optional[str] = None
    asset_counts: Dict[str, int] = Field(default_factory=dict)

    def human_size(self) -> str:
        bytes_val = float(self.total_size_bytes)
        for unit in ["B", "KB", "MB", "GB"]:
            if bytes_val < 1024.0:
                return f"{bytes_val:.1f} {unit}"
            bytes_val /= 1024.0
        return f"{bytes_val:.1f} TB"

    def human_date(self) -> str:
        try:
            dt = datetime.fromisoformat(self.created_at)
            return dt.strftime("%b %d, %Y %H:%M:%S UTC")
        except Exception:
            return self.created_at
