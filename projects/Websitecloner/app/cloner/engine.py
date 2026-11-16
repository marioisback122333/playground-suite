import asyncio
import os
import posixpath
import base64
from datetime import datetime, timezone
from typing import Dict, Set, List, Tuple, Optional, Callable, Awaitable
from urllib.parse import urlparse
import aiohttp
from bs4 import BeautifulSoup

from app.config import (
    DEFAULT_USER_AGENT,
    REQUEST_TIMEOUT,
    DEFAULT_CONCURRENCY,
    MAX_FILE_SIZE_BYTES,
    DEFAULT_MAX_DEPTH,
    DEFAULT_MAX_PAGES,
)
from app.cloner.models import SnapshotMetadata, SnapshotStatus, AssetType, AssetRecord
from app.cloner.rewriter import (
    URLMapper,
    LinkRewriter,
    guess_asset_type,
    calculate_relative_link,
)
from app.storage.manager import storage, StorageManager


class WebsiteCloner:
    """
    High-performance, asynchronous website cloning engine.
    Archives websites with complete offline assets (HTML, CSS, JS, Images, Fonts)
    like the Wayback Machine.
    """

    def __init__(
        self,
        target_url: str,
        depth: int = DEFAULT_MAX_DEPTH,
        max_pages: int = DEFAULT_MAX_PAGES,
        concurrency: int = DEFAULT_CONCURRENCY,
        storage_mgr: StorageManager = storage,
        progress_cb: Optional[Callable[[str], Awaitable[None]]] = None,
    ):
        # Normalize target URL
        if not target_url.startswith(("http://", "https://")):
            target_url = "https://" + target_url

        self.target_url = target_url
        self.depth = depth
        self.max_pages = max_pages
        self.concurrency = concurrency
        self.storage = storage_mgr
        self.progress_cb = progress_cb

        self.mapper = URLMapper(self.target_url)
        self.rewriter = LinkRewriter(self.mapper)

        # State tracking
        self.visited_page_urls: Set[str] = set()
        self.page_html_cache: Dict[str, str] = {}  # url -> raw html
        self.page_url_map: Dict[str, str] = {}    # page_url -> local_path

        self.asset_url_map: Dict[str, str] = {}   # asset_url -> local_path
        self.asset_records: Dict[str, AssetRecord] = {}
        self.asset_queue: Dict[str, AssetType] = {}

        self.total_bytes = 0
        self.asset_counts: Dict[str, int] = {
            "html": 0,
            "css": 0,
            "js": 0,
            "image": 0,
            "font": 0,
            "media": 0,
            "other": 0,
        }

    async def _notify(self, message: str):
        if self.progress_cb:
            try:
                await self.progress_cb(message)
            except Exception:
                pass

    async def clone(self) -> SnapshotMetadata:
        """Execute full cloning workflow."""
        meta = self.storage.init_project(self.target_url, depth=self.depth)
        meta.status = SnapshotStatus.CLONING
        self.storage.save_metadata(meta)

        timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
        headers = {
            "User-Agent": DEFAULT_USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }

        connector = aiohttp.TCPConnector(limit=self.concurrency * 2)

        async with aiohttp.ClientSession(
            timeout=timeout, headers=headers, connector=connector
        ) as session:
            try:
                await self._notify(f"🚀 Starting clone of {self.target_url}...")

                # Phase 1: Crawl HTML pages
                await self._crawl_pages(session, meta)
                if self.target_url not in self.page_html_cache:
                    raise ValueError("The starting page could not be captured. Check the URL, TLS certificate, access restrictions, or whether the site requires a browser login.")

                # Phase 2: Download all collected assets
                await self._notify(f"📦 Downloading {len(self.asset_queue)} assets...")
                await self._download_assets(session, meta)

                # Phase 3: Rewrite and save CSS assets
                await self._notify("⚙️ Rewriting CSS assets...")
                await self._rewrite_and_save_css(meta)

                # Phase 4: Rewrite and save HTML pages
                await self._notify("📝 Rewriting and storing HTML snapshots...")
                await self._rewrite_and_save_html(meta)

                # Complete metadata
                meta.status = SnapshotStatus.COMPLETED
                meta.pages_crawled = len(self.page_html_cache)
                meta.total_assets = len(self.asset_records)
                meta.total_size_bytes = self.total_bytes
                meta.asset_counts = self.asset_counts
                self.storage.save_metadata(meta)

                await self._notify(
                    f"✅ Snapshot completed! {meta.pages_crawled} pages, "
                    f"{meta.total_assets} assets ({meta.human_size()})"
                )
                return meta

            except Exception as e:
                meta.status = SnapshotStatus.FAILED
                meta.error_message = str(e)
                self.storage.save_metadata(meta)
                await self._notify(f"❌ Cloning failed: {e}")
                raise

    async def _crawl_pages(self, session: aiohttp.ClientSession, meta: SnapshotMetadata):
        """Breadth-first crawl of HTML pages up to configured depth."""
        # queue item: (url, current_depth)
        queue: List[Tuple[str, int]] = [(self.target_url, 0)]
        self.visited_page_urls.add(self.target_url)

        # Setup entry page mapping
        self.page_url_map[self.target_url] = "index.html"

        while queue and len(self.page_url_map) <= self.max_pages:
            current_url, cur_depth = queue.pop(0)

            try:
                async with session.get(current_url, allow_redirects=True) as resp:
                    if resp.status >= 400:
                        continue
                    ct = resp.headers.get("Content-Type", "").lower()
                    if "text/html" not in ct and "xhtml" not in ct:
                        continue

                    # Read content
                    content_bytes = await resp.read()
                    charset = resp.charset or "utf-8"
                    try:
                        html_text = content_bytes.decode(charset, errors="replace")
                    except Exception:
                        html_text = content_bytes.decode("utf-8", errors="replace")

                    self.page_html_cache[current_url] = html_text

                    # Extract title on home page
                    if current_url == self.target_url:
                        soup = BeautifulSoup(html_text, "lxml")
                        t_tag = soup.find("title")
                        if t_tag and t_tag.string:
                            meta.title = t_tag.string.strip()[:100]

                    # Extract assets and links
                    assets, links = self.rewriter.extract_assets_and_links(
                        html_text, str(resp.url)
                    )

                    for asset_url, a_type in assets:
                        if asset_url not in self.asset_queue and asset_url not in self.asset_records:
                            self.asset_queue[asset_url] = a_type

                    # Follow links if depth permits
                    if cur_depth < self.depth:
                        for link in links:
                            if (
                                link not in self.visited_page_urls
                                and len(self.page_url_map) < self.max_pages
                            ):
                                self.visited_page_urls.add(link)
                                local_p = self.mapper.url_to_local_path(
                                    link, is_html_page=True
                                )
                                self.page_url_map[link] = local_p
                                queue.append((link, cur_depth + 1))

            except Exception:
                continue

    async def _download_assets(
        self, session: aiohttp.ClientSession, meta: SnapshotMetadata
    ):
        """Download all queued assets with concurrency control."""
        semaphore = asyncio.Semaphore(self.concurrency)
        css_discovered_assets: List[Tuple[str, AssetType]] = []

        async def fetch_single_asset(url: str, a_type: AssetType):
            async with semaphore:
                try:
                    async with session.get(url, allow_redirects=True) as resp:
                        if resp.status >= 400:
                            return
                        
                        ct = resp.headers.get("Content-Type", "")
                        content = await resp.read()
                        if len(content) > MAX_FILE_SIZE_BYTES:
                            return

                        local_p = self.mapper.url_to_local_path(url, is_html_page=False)
                        self.asset_url_map[url] = local_p

                        rec = AssetRecord(
                            url=url,
                            local_path=local_p,
                            asset_type=a_type,
                            content_type=ct,
                            size_bytes=len(content),
                        )
                        self.asset_records[url] = rec
                        self.total_bytes += len(content)
                        self.asset_counts[a_type.value] = (
                            self.asset_counts.get(a_type.value, 0) + 1
                        )

                        # Save file initially
                        self.storage.save_file(meta.project_id, local_p, content)

                        # If CSS, parse sub-assets (fonts, images, imports)
                        if a_type == AssetType.CSS:
                            try:
                                css_text = content.decode("utf-8", errors="ignore")
                                sub_assets = self.rewriter.extract_css_assets(
                                    css_text, str(resp.url)
                                )
                                for s_url, s_type in sub_assets:
                                    css_discovered_assets.append((s_url, s_type))
                            except Exception:
                                pass
                except Exception:
                    pass

        # First pass of assets
        tasks = [
            fetch_single_asset(url, a_type)
            for url, a_type in list(self.asset_queue.items())
        ]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        # Second pass: assets found in CSS (e.g. fonts, background images)
        new_css_tasks = []
        for s_url, s_type in css_discovered_assets:
            if s_url not in self.asset_records and s_url not in self.asset_url_map:
                new_css_tasks.append(fetch_single_asset(s_url, s_type))
        if new_css_tasks:
            await asyncio.gather(*new_css_tasks, return_exceptions=True)

    async def _rewrite_and_save_css(self, meta: SnapshotMetadata):
        """Rewrite relative URLs inside downloaded CSS files and overwrite them."""
        for url, rec in self.asset_records.items():
            if rec.asset_type == AssetType.CSS:
                try:
                    raw_bytes = self.storage.get_file(meta.project_id, rec.local_path)
                    if not raw_bytes:
                        continue
                    css_text = raw_bytes.decode("utf-8", errors="ignore")
                    rewritten = self.rewriter.rewrite_css(
                        css_text,
                        url,
                        rec.local_path,
                        self.asset_url_map,
                    )
                    self.storage.save_file(
                        meta.project_id, rec.local_path, rewritten.encode("utf-8")
                    )
                except Exception:
                    continue

    async def _rewrite_and_save_html(self, meta: SnapshotMetadata):
        """Rewrite all internal links and assets for HTML pages and write to storage."""
        for page_url, html_raw in self.page_html_cache.items():
            local_path = self.page_url_map.get(page_url, "index.html")
            try:
                rewritten_html = self.rewriter.rewrite_html(
                    html_raw,
                    page_url,
                    local_path,
                    self.asset_url_map,
                    self.page_url_map,
                )
                html_bytes = rewritten_html.encode("utf-8")
                self.storage.save_file(meta.project_id, local_path, html_bytes)
                self.total_bytes += len(html_bytes)
                self.asset_counts["html"] = self.asset_counts.get("html", 0) + 1
            except Exception:
                # Fallback to saving original html if rewrite has an issue
                self.storage.save_file(
                    meta.project_id, local_path, html_raw.encode("utf-8", errors="replace")
                )


def export_single_file_html(project_id: str, storage_mgr: StorageManager = storage) -> Optional[str]:
    """
    Bundles the main index.html and inlines all CSS, JS, and images as data URIs
    into a single self-contained HTML file. Perfect for standalone viewing or Telegram export!
    """
    meta = storage_mgr.get_project(project_id)
    if not meta:
        return None

    index_bytes = storage_mgr.get_file(project_id, meta.entry_file)
    if not index_bytes:
        return None

    soup = BeautifulSoup(index_bytes.decode("utf-8", errors="replace"), "lxml")

    # Inline CSS <link rel="stylesheet">
    for link in soup.find_all("link", rel=lambda r: r and "stylesheet" in r):
        href = link.get("href")
        if href:
            css_bytes = storage_mgr.get_file(project_id, href)
            if css_bytes:
                style_tag = soup.new_tag("style")
                style_tag.string = css_bytes.decode("utf-8", errors="replace")
                link.replace_with(style_tag)

    # Inline JS <script src="...">
    for script in soup.find_all("script", src=True):
        src = script.get("src")
        if src:
            js_bytes = storage_mgr.get_file(project_id, src)
            if js_bytes:
                script_tag = soup.new_tag("script")
                script_tag.string = js_bytes.decode("utf-8", errors="replace")
                script.replace_with(script_tag)

    # Inline Images <img> as base64
    for img in soup.find_all("img", src=True):
        src = img.get("src")
        if src and not src.startswith("data:"):
            img_bytes = storage_mgr.get_file(project_id, src)
            if img_bytes and len(img_bytes) < 3 * 1024 * 1024:  # under 3MB
                guessed_type = guess_asset_type(src)
                mime = f"image/{posixpath.splitext(src)[1].lstrip('.') or 'jpeg'}"
                b64 = base64.b64encode(img_bytes).decode("ascii")
                img["src"] = f"data:{mime};base64,{b64}"

    return str(soup)
