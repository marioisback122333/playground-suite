"""Handler for direct download extraction from file hosters (Mediafire, Pixeldrain)."""

import re
from typing import Optional, List
from urllib.parse import urlparse
import httpx
from bs4 import BeautifulSoup
from bypass_link_bot.handlers.base import BaseHandler


class FileHosterHandler(BaseHandler):
    name: str = "FileHosterDirect"
    priority: int = 65
    supported_domains: List[str] = [
        "mediafire.com", "pixeldrain.com"
    ]

    def can_handle(self, url: str) -> bool:
        netloc = urlparse(url).netloc.lower().split(":")[0]
        return any(netloc == domain or netloc.endswith("." + domain) for domain in self.supported_domains)

    async def bypass(self, client: httpx.AsyncClient, url: str) -> Optional[str]:
        parsed = urlparse(url)
        netloc = parsed.netloc.lower()

        # Pixeldrain direct API
        if "pixeldrain.com" in netloc:
            match = re.search(r"/(?:u|d)/([a-zA-Z0-9_-]+)", parsed.path)
            if match:
                file_id = match.group(1)
                return f"https://pixeldrain.com/api/file/{file_id}?download"

        # Mediafire direct download link scraping
        if "mediafire.com" in netloc:
            res = await client.get(url, follow_redirects=True)
            soup = BeautifulSoup(res.text, "html.parser")
            
            # Common download button IDs and classes
            btn = soup.find("a", id="downloadButton") or soup.find("a", class_=re.compile(r"download_link|input endsWithDownload"))
            if btn and btn.get("href"):
                return btn["href"]

            # Fallback regex in page source
            match = re.search(r'aria-label="Download file"\s+href="([^"]+)"', res.text)
            if match:
                return match.group(1)
            
            match_dl = re.search(r'https?://download\d+\.mediafire\.com/[^\s"\']+', res.text)
            if match_dl:
                return match_dl.group(0)

        return None
