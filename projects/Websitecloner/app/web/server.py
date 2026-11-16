import os
import base64
import secrets
import mimetypes
import urllib.parse
import aiohttp
import logging
from pathlib import Path
from typing import Optional
from bs4 import BeautifulSoup
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, field_validator

from app.config import TELEGRAM_BOT_TOKEN, PUBLIC_BASE_URL, DEFAULT_USER_AGENT
from app.cloner.models import SnapshotMetadata
from app.cloner.engine import WebsiteCloner, export_single_file_html
from app.cloner.banner import inject_banner_into_html
from app.cloner.rewriter import guess_asset_type
from app.storage.manager import storage
from app.host.controller import host_controller

logger = logging.getLogger("WaybackServer")

app = FastAPI(
    title="Wayback Website Cloner API",
    description="Clone any website completely offline like Wayback Machine and host on-demand.",
    version="2.0.0",
)

@app.middleware("http")
async def require_admin_login(request: Request, call_next):
    """Protect the control plane when deployed by the suite; archives stay shareable."""
    password = os.getenv("ADMIN_PASSWORD", "")
    if password and not request.url.path.startswith("/archive/"):
        header = request.headers.get("authorization", "")
        try:
            scheme, encoded = header.split(" ", 1)
            user, supplied = base64.b64decode(encoded, validate=True).decode().split(":", 1)
            authorized = scheme.lower() == "basic" and secrets.compare_digest(user, "admin") and secrets.compare_digest(supplied, password)
        except (ValueError, UnicodeError, TypeError):
            authorized = False
        if not authorized:
            return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="Archive admin"'})
    return await call_next(request)


TEMPLATES_DIR = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


class CloneRequest(BaseModel):
    url: str
    depth: int = Field(default=1, ge=0, le=2)
    max_pages: int = Field(default=30, ge=1, le=200)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        url = value.strip()
        if not url:
            raise ValueError("A website URL is required")
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        return url


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Renders the web dashboard."""
    projects = storage.list_projects()
    hosted_count = sum(1 for p in projects if p.is_hosted)
    total_bytes = sum(p.total_size_bytes for p in projects)
    total_mb = round(total_bytes / (1024 * 1024), 2)
    bot_active = bool(TELEGRAM_BOT_TOKEN and TELEGRAM_BOT_TOKEN != "your_bot_token_here")

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "projects": projects,
            "hosted_count": hosted_count,
            "total_storage_mb": total_mb,
            "bot_active": bot_active,
            "public_url": PUBLIC_BASE_URL,
        },
    )


@app.get("/api/projects")
async def get_projects():
    """Lists all archived projects."""
    return storage.list_projects()


@app.get("/api/projects/{project_id}")
async def get_project(project_id: str):
    """Gets details for a specific project."""
    meta = storage.get_project(project_id)
    if not meta:
        raise HTTPException(status_code=404, detail="Project not found")
    return meta


@app.post("/api/clone")
async def trigger_clone(payload: CloneRequest):
    """Clones a website and creates a Wayback-style snapshot."""
    try:
        cloner = WebsiteCloner(
            target_url=payload.url,
            depth=payload.depth,
            max_pages=payload.max_pages,
        )
        meta = await cloner.clone()
        return meta
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/projects/{project_id}/host")
async def toggle_host(project_id: str):
    """Toggles hosting for a project."""
    meta = storage.get_project(project_id)
    if not meta:
        raise HTTPException(status_code=404, detail="Project not found")

    success, is_hosted, msg = await host_controller.toggle_hosting(project_id)
    if not success:
        raise HTTPException(status_code=500, detail=msg)

    updated_meta = storage.get_project(project_id)
    return {
        "project_id": project_id,
        "is_hosted": is_hosted,
        "hosted_url": updated_meta.hosted_url if updated_meta else None,
        "message": msg,
    }


@app.get("/api/projects/{project_id}/download")
async def download_zip(project_id: str):
    """Downloads the complete offline ZIP archive for a project."""
    zip_path = storage.create_zip_archive(project_id)
    if not zip_path or not zip_path.exists():
        raise HTTPException(status_code=404, detail="Archive not found or empty")
    return FileResponse(
        zip_path,
        media_type="application/zip",
        filename=f"{project_id}.zip",
    )


@app.get("/api/projects/{project_id}/single-html")
async def download_single_html(project_id: str):
    """Downloads single self-contained HTML file."""
    html = export_single_file_html(project_id)
    if not html:
        raise HTTPException(status_code=404, detail="Could not generate single-file HTML")
    meta = storage.get_project(project_id)
    filename = f"{meta.canonical_domain if meta else project_id}_snapshot.html"
    return Response(
        content=html,
        media_type="text/html",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.delete("/api/projects/{project_id}")
async def delete_project(project_id: str):
    """Deletes a project snapshot."""
    meta = storage.get_project(project_id)
    if not meta:
        raise HTTPException(status_code=404, detail="Project not found")
    storage.delete_project(project_id)
    return {"status": "success", "deleted": project_id}


# =========================================================================
# Wayback Machine Snapshot Browsing Routes
# =========================================================================

async def _fetch_and_cache_remote(meta: SnapshotMetadata, site_dir: Path, clean_path: str) -> Optional[Path]:
    """Fetch a missing asset on-demand from the original website and store it in the archive."""
    if not meta.original_url:
        return None
    try:
        if not clean_path or clean_path == meta.entry_file:
            return None

        # Build remote URL cleanly by quoting path segments
        encoded_segments = [urllib.parse.quote(part) for part in clean_path.split("/") if part]
        encoded_path = "/".join(encoded_segments)
        remote_url = urllib.parse.urljoin(meta.original_url, encoded_path)

        timeout = aiohttp.ClientTimeout(total=20)
        headers = {
            "User-Agent": DEFAULT_USER_AGENT,
            "Accept": "*/*",
        }
        connector = aiohttp.TCPConnector()
        async with aiohttp.ClientSession(timeout=timeout, headers=headers, connector=connector) as session:
            async with session.get(remote_url, allow_redirects=True) as resp:
                if resp.status == 200:
                    content = await resp.read()
                    target_file = (site_dir / clean_path).resolve()
                    # Prevent path traversal
                    target_file.relative_to(site_dir)
                    target_file.parent.mkdir(parents=True, exist_ok=True)
                    target_file.write_bytes(content)

                    # Update project metadata
                    meta.total_assets += 1
                    meta.total_size_bytes += len(content)
                    content_type = resp.headers.get("Content-Type", "")
                    g_type = guess_asset_type(clean_path, content_type)
                    meta.asset_counts[g_type.value] = meta.asset_counts.get(g_type.value, 0) + 1
                    storage.save_metadata(meta)
                    logger.info(f"On-demand fetched and cached: {clean_path} ({len(content)} bytes)")
                    return target_file
    except Exception as e:
        logger.debug(f"On-demand remote fetch skipped/failed for {clean_path}: {e}")
    return None


def _rewrite_archive_root_urls(html: str, project_id: str) -> str:
    """Keep root-relative resources inside the archive when serving fetched HTML."""
    soup = BeautifulSoup(html, "lxml")
    archive_prefix = f"/archive/{urllib.parse.quote(project_id, safe='')}/"

    for element in soup.find_all(True):
        for attribute in ("href", "src", "action", "poster"):
            value = element.get(attribute)
            if isinstance(value, str) and value.startswith("/") and not value.startswith("//"):
                element[attribute] = archive_prefix + value.lstrip("/")

        srcset = element.get("srcset")
        if isinstance(srcset, str):
            rewritten = []
            for candidate in srcset.split(","):
                parts = candidate.strip().split(None, 1)
                if parts and parts[0].startswith("/") and not parts[0].startswith("//"):
                    parts[0] = archive_prefix + parts[0].lstrip("/")
                rewritten.append(" ".join(parts))
            element["srcset"] = ", ".join(rewritten)

    return str(soup)


async def _resolve_snapshot_file(project_id: str, file_path: str):
    """Safely resolve requested path within project's site/ directory."""
    meta = storage.get_project(project_id)
    if not meta:
        return None, None, None

    site_dir = storage.get_site_dir(project_id).resolve()
    if not file_path or file_path == "/":
        file_path = meta.entry_file

    clean_path = file_path.lstrip("/\\")
    target = (site_dir / clean_path).resolve()

    # Directory check (e.g. /about/ -> /about/index.html)
    if target.is_dir():
        target = target / "index.html"

    # Security check: Prevent path traversal
    try:
        target.relative_to(site_dir)
    except ValueError:
        return None, None, None

    if not target.exists() or not target.is_file():
        # Attempt On-Demand Fetch & Cache from the original website
        cached_file = await _fetch_and_cache_remote(meta, site_dir, clean_path)
        if cached_file and cached_file.exists():
            return meta, cached_file, clean_path

        # Fallback to index.html for client-side SPA routes only. Missing
        # resources must remain 404s so a failed click is not disguised as the
        # landing page.
        suffix = Path(clean_path).suffix.lower()
        if suffix:
            return None, None, None
        fallback = site_dir / meta.entry_file
        if fallback.exists():
            target = fallback
        else:
            return None, None, None

    return meta, target, clean_path


@app.api_route("/archive/{project_id}/raw", methods=["GET", "HEAD"])
@app.api_route("/archive/{project_id}/raw/", methods=["GET", "HEAD"])
@app.api_route("/archive/{project_id}/raw/{file_path:path}", methods=["GET", "HEAD"])
async def serve_raw_archive(project_id: str, file_path: str = ""):
    """
    Serves the archived site completely untouched without Wayback toolbar banner.
    """
    meta, target, rel = await _resolve_snapshot_file(project_id, file_path)
    if not target:
        raise HTTPException(status_code=404, detail="Archived resource not found")

    mime_type, _ = mimetypes.guess_type(str(target))
    mime_type = mime_type or "application/octet-stream"

    return FileResponse(target, media_type=mime_type)


@app.api_route("/archive/{project_id}", methods=["GET", "HEAD"])
@app.api_route("/archive/{project_id}/", methods=["GET", "HEAD"])
@app.api_route("/archive/{project_id}/{file_path:path}", methods=["GET", "HEAD"])
async def serve_wayback_archive(project_id: str, file_path: str = ""):
    """
    Serves the archived site snapshot augmented with the interactive Wayback Machine toolbar.
    """
    meta, target, rel = await _resolve_snapshot_file(project_id, file_path)
    if not target:
        raise HTTPException(status_code=404, detail="Archived resource not found")

    mime_type, _ = mimetypes.guess_type(str(target))
    mime_type = mime_type or "application/octet-stream"

    # If HTML, inject Wayback banner
    if "html" in mime_type:
        raw_html = target.read_text(encoding="utf-8", errors="replace")
        if rel != meta.entry_file:
            raw_html = _rewrite_archive_root_urls(raw_html, project_id)
        augmented = inject_banner_into_html(raw_html, meta, is_raw_view=False)
        return HTMLResponse(content=augmented, status_code=200)

    # For CSS, JS, images, fonts, media
    return FileResponse(target, media_type=mime_type)


@app.api_route("/{resource_path:path}", methods=["GET", "HEAD"])
async def route_snapshot_resource(request: Request, resource_path: str):
    """Resolve original root-relative runtime resources in the referring snapshot."""
    from urllib.parse import urlsplit, quote
    referer = urlsplit(request.headers.get("referer", ""))
    segments = referer.path.split("/")
    if (referer.netloc != request.url.netloc or len(segments) < 3
            or segments[1] != "archive"
            or resource_path.split("/", 1)[0] in {"api", "docs", "redoc", "openapi.json", "archive"}):
        raise HTTPException(status_code=404, detail="Resource not found")
    project_id = segments[2]
    if not storage.get_project(project_id):
        raise HTTPException(status_code=404, detail="Snapshot not found")
    target = f"/archive/{quote(project_id, safe='')}/raw/{quote(resource_path, safe='/')}"
    if request.url.query:
        target += "?" + request.url.query
    return RedirectResponse(target, status_code=307)
