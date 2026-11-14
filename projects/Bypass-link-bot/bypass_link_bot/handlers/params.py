"""Handler for parameter-embedded and Base64-encoded redirection URLs."""

import re
import base64
from typing import Optional, List
from urllib.parse import urlparse, parse_qs, unquote
import httpx
from bypass_link_bot.handlers.base import BaseHandler


class ParameterExtractorHandler(BaseHandler):
    name: str = "ParamExtractor"
    priority: int = 90  # Check before making heavy network calls

    # Common query parameters used to pass destination URL
    TARGET_KEYS = [
        "url", "dest", "destination", "target", "link",
        "redirect", "redirect_url", "redirect_to", "out", "r", "u", "to", "go",
        "download", "file", "dl", "d", "forward", "href", "uri", "q",
        "site", "website", "token", "source", "src", "path"
    ]

    @classmethod
    def _try_decode_b64(cls, val: str) -> Optional[str]:
        if not val or len(val) < 8:
            return None
        # Clean padding
        val_clean = val.strip()
        pad = len(val_clean) % 4
        if pad:
            val_clean += "=" * (4 - pad)
        try:
            decoded = base64.b64decode(val_clean.encode("utf-8"), validate=False).decode("utf-8", errors="ignore")
            if decoded.startswith("http://") or decoded.startswith("https://"):
                return decoded
        except Exception:
            pass
        return None

    def can_handle(self, url: str) -> bool:
        # Check if URL query contains target parameters or path contains base64/goto
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        for k in self.TARGET_KEYS:
            if k in qs and qs[k]:
                val = unquote(qs[k][0])
                if val.startswith("http://") or val.startswith("https://"):
                    return True
                if self._try_decode_b64(val):
                    return True
        
        # Check if entire query string contains embedded URL like ?https://...
        unquoted_query = unquote(parsed.query)
        match_query = re.search(r"https?://[^\s&]+", unquoted_query)
        if match_query and match_query.group(0) != url:
            return True

        # Check path for /goto/<base64> or /redirect/<base64> or /out/<base64>
        path_parts = parsed.path.strip("/").split("/")
        if len(path_parts) >= 2 and path_parts[0] in ["goto", "redirect", "out", "link", "go"]:
            if self._try_decode_b64(path_parts[1]):
                return True
            if path_parts[1].startswith("http"):
                return True

        return False

    async def bypass(self, client: httpx.AsyncClient, url: str) -> Optional[str]:
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)

        for k in self.TARGET_KEYS:
            if k in qs and qs[k]:
                val = unquote(qs[k][0])
                if val.startswith("http://") or val.startswith("https://"):
                    return val
                b64_val = self._try_decode_b64(val)
                if b64_val:
                    return b64_val

        path_parts = parsed.path.strip("/").split("/")
        if len(path_parts) >= 2 and path_parts[0] in ["goto", "redirect", "out", "link", "go"]:
            b64_val = self._try_decode_b64(path_parts[1])
            if b64_val:
                return b64_val
            if path_parts[1].startswith("http"):
                return unquote(path_parts[1])

        unquoted_query = unquote(parsed.query)
        match_query = re.search(r"https?://[^\s&]+", unquoted_query)
        if match_query and match_query.group(0).rstrip("/") != url.rstrip("/"):
            return match_query.group(0)

        return None
