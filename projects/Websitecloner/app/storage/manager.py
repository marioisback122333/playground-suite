import json
import os
import shutil
import zipfile
from uuid import uuid4
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlparse

from app.config import SNAPSHOTS_DIR
from app.cloner.models import SnapshotMetadata, SnapshotStatus
from app.cloner.rewriter import sanitize_filename


class StorageManager:
    """Manages snapshot files, project directories, metadata, and ZIP archives."""

    def __init__(self, base_dir: Path = SNAPSHOTS_DIR):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def generate_project_id(self, url: str) -> str:
        """Create a clean, human-readable, timestamped project ID."""
        parsed = urlparse(url)
        domain = parsed.netloc.replace(":", "_").replace(".", "_") or "site"
        domain = sanitize_filename(domain)[:24]
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        return f"{ts}_{domain}_{uuid4().hex[:8]}"

    def get_project_dir(self, project_id: str) -> Path:
        """Returns the base directory for a project."""
        # Prevent path traversal
        clean_id = sanitize_filename(project_id)
        return self.base_dir / clean_id

    def get_site_dir(self, project_id: str) -> Path:
        """Returns the directory containing cloned website assets."""
        return self.get_project_dir(project_id) / "site"

    def get_metadata_path(self, project_id: str) -> Path:
        return self.get_project_dir(project_id) / "metadata.json"

    def init_project(self, url: str, depth: int = 1) -> SnapshotMetadata:
        """Initialize directory and metadata for a new snapshot project."""
        project_id = self.generate_project_id(url)
        p_dir = self.get_project_dir(project_id)
        site_dir = self.get_site_dir(project_id)
        p_dir.mkdir(parents=True, exist_ok=True)
        site_dir.mkdir(parents=True, exist_ok=True)

        parsed = urlparse(url)
        meta = SnapshotMetadata(
            project_id=project_id,
            title=f"Archive of {parsed.netloc}",
            original_url=url,
            canonical_domain=parsed.netloc,
            depth=depth,
            status=SnapshotStatus.PENDING,
        )
        self.save_metadata(meta)
        return meta

    def save_metadata(self, meta: SnapshotMetadata) -> None:
        p_path = self.get_metadata_path(meta.project_id)
        p_path.parent.mkdir(parents=True, exist_ok=True)
        with open(p_path, "w", encoding="utf-8") as f:
            json.dump(meta.model_dump(), f, indent=2)

    def get_project(self, project_id: str) -> Optional[SnapshotMetadata]:
        m_path = self.get_metadata_path(project_id)
        if not m_path.exists():
            return None
        try:
            with open(m_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return SnapshotMetadata(**data)
        except Exception:
            return None

    def list_projects(self) -> List[SnapshotMetadata]:
        projects = []
        if not self.base_dir.exists():
            return []
        for item in self.base_dir.iterdir():
            if item.is_dir():
                m_path = item / "metadata.json"
                if m_path.exists():
                    try:
                        with open(m_path, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        projects.append(SnapshotMetadata(**data))
                    except Exception:
                        continue
        # Sort newest first by created_at or project_id
        projects.sort(key=lambda x: x.created_at, reverse=True)
        return projects

    def save_file(self, project_id: str, rel_path: str, data: bytes) -> Path:
        """Save a downloaded asset file under the project's site/ directory."""
        site_dir = self.get_site_dir(project_id)
        # Ensure path is safely within site_dir
        clean_rel = rel_path.lstrip("/\\")
        dest = (site_dir / clean_rel).resolve()
        if not dest.is_relative_to(site_dir.resolve()):
            raise ValueError("Archive file path escapes its snapshot")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "wb") as f:
            f.write(data)
        return dest

    def get_file(self, project_id: str, rel_path: str) -> Optional[bytes]:
        site_dir = self.get_site_dir(project_id)
        clean_rel = rel_path.lstrip("/\\")
        target = (site_dir / clean_rel).resolve()
        # Path traversal guard
        try:
            target.relative_to(site_dir.resolve())
        except ValueError:
            return None
        if target.exists() and target.is_file():
            return target.read_bytes()
        return None

    def delete_project(self, project_id: str) -> bool:
        p_dir = self.get_project_dir(project_id)
        if p_dir.exists():
            shutil.rmtree(p_dir, ignore_errors=True)
        zip_file = self.base_dir / f"{project_id}.zip"
        if zip_file.exists():
            zip_file.unlink(missing_ok=True)
        return True

    def create_zip_archive(self, project_id: str) -> Optional[Path]:
        """Compress the project site directory into a standalone .zip file."""
        meta = self.get_project(project_id)
        if not meta:
            return None
        site_dir = self.get_site_dir(project_id)
        if not site_dir.exists():
            return None

        zip_dest = self.get_project_dir(project_id) / f"{project_id}.zip"
        with zipfile.ZipFile(zip_dest, "w", zipfile.ZIP_DEFLATED) as zipf:
            for root, _, files in os.walk(site_dir):
                for file in files:
                    file_path = Path(root) / file
                    arcname = file_path.relative_to(site_dir)
                    zipf.write(file_path, arcname=str(arcname))
            # Also include metadata.json in the zip
            meta_path = self.get_metadata_path(project_id)
            if meta_path.exists():
                zipf.write(meta_path, arcname="wayback_metadata.json")

        return zip_dest

    def update_hosting(
        self,
        project_id: str,
        is_hosted: bool,
        port: Optional[int] = None,
        hosted_url: Optional[str] = None,
    ) -> Optional[SnapshotMetadata]:
        meta = self.get_project(project_id)
        if not meta:
            return None
        meta.is_hosted = is_hosted
        meta.hosted_port = port if is_hosted else None
        meta.hosted_url = hosted_url if is_hosted else None
        self.save_metadata(meta)
        return meta


storage = StorageManager()
