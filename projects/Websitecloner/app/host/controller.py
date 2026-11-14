import asyncio
import socket
from pathlib import Path
from typing import Dict, Optional, Tuple
from app.config import PUBLIC_BASE_URL, PORT
from app.cloner.models import SnapshotMetadata
from app.storage.manager import storage, StorageManager


def find_free_port(start_port: int = 8081, max_tries: int = 100) -> int:
    """Find an available TCP port for standalone hosting."""
    for port in range(start_port, start_port + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start_port


class HostController:
    """
    Manages hosting state and live URLs for cloned snapshot projects.
    Allows projects to be toggled online/offline directly from Telegram or Web UI.
    """

    def __init__(self, storage_mgr: StorageManager = storage):
        self.storage = storage_mgr
        # Keep runners alive so standalone sites can be stopped cleanly.
        self._standalone_servers: Dict[str, object] = {}

    def get_archive_url(self, project_id: str, raw: bool = False) -> str:
        """Returns the public web URL for this archived project."""
        mode_prefix = "raw/" if raw else ""
        meta = self.storage.get_project(project_id)
        entry = meta.entry_file if meta else "index.html"
        return f"{PUBLIC_BASE_URL}/archive/{project_id}/{mode_prefix}{entry}"

    def is_hosted(self, project_id: str) -> bool:
        meta = self.storage.get_project(project_id)
        return bool(meta and meta.is_hosted)

    async def start_hosting(
        self,
        project_id: str,
        standalone: bool = False,
        port: Optional[int] = None,
    ) -> Tuple[bool, str]:
        """
        Start hosting a cloned project.
        Returns (success: bool, access_url: str).
        """
        meta = self.storage.get_project(project_id)
        if not meta:
            return False, "Project not found"

        site_dir = self.storage.get_site_dir(project_id)
        if not site_dir.exists():
            return False, "Project site directory does not exist"

        if standalone:
            if project_id in self._standalone_servers:
                return True, meta.hosted_url or self.get_archive_url(project_id)

            chosen_port = port or find_free_port()
            try:
                # We can serve using python http.server or a simple aiohttp runner
                import aiohttp.web
                from aiohttp.web_fileresponse import FileResponse

                app = aiohttp.web.Application()

                async def handle(request):
                    rel = request.match_info.get("filename", meta.entry_file) or meta.entry_file
                    clean_rel = rel.lstrip("/")
                    target = (site_dir / clean_rel).resolve()
                    if not target.exists() or not str(target).startswith(str(site_dir.resolve())):
                        target = site_dir / meta.entry_file
                    return FileResponse(target)

                app.router.add_get("/", handle)
                app.router.add_get("/{filename:.*}", handle)

                runner = aiohttp.web.AppRunner(app)
                await runner.setup()
                site = aiohttp.web.TCPSite(runner, "0.0.0.0", chosen_port)
                await site.start()
                self._standalone_servers[project_id] = runner

                live_url = f"http://localhost:{chosen_port}"
                self.storage.update_hosting(
                    project_id=project_id,
                    is_hosted=True,
                    port=chosen_port,
                    hosted_url=live_url,
                )
                return True, live_url
            except Exception as e:
                return False, f"Failed to start standalone host: {e}"

        # Standard server-integrated hosting
        live_url = self.get_archive_url(project_id)
        self.storage.update_hosting(
            project_id=project_id,
            is_hosted=True,
            port=PORT,
            hosted_url=live_url,
        )
        return True, live_url

    async def stop_hosting(self, project_id: str) -> bool:
        """Stop hosting for a project."""
        meta = self.storage.get_project(project_id)
        if not meta:
            return False

        if project_id in self._standalone_servers:
            runner = self._standalone_servers.pop(project_id)
            await runner.cleanup()

        self.storage.update_hosting(
            project_id=project_id,
            is_hosted=False,
            port=None,
            hosted_url=None,
        )
        return True

    async def toggle_hosting(self, project_id: str) -> Tuple[bool, bool, str]:
        """
        Toggle hosting on/off.
        Returns (success: bool, is_now_hosted: bool, message_or_url: str).
        """
        meta = self.storage.get_project(project_id)
        if not meta:
            return False, False, "Project not found"

        if meta.is_hosted:
            await self.stop_hosting(project_id)
            return True, False, "Hosting stopped"
        else:
            success, url = await self.start_hosting(project_id)
            return success, True, url


host_controller = HostController()
