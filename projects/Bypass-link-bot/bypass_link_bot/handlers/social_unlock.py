"""Handler for social unlockers (Sub2Unlock, Boost.ink, Sub4Unlock, Mboost, etc.)."""

import re
import base64
from typing import Optional, List
from urllib.parse import urlparse, unquote
import httpx
from bs4 import BeautifulSoup
from bypass_link_bot.handlers.base import BaseHandler


class SocialUnlockHandler(BaseHandler):
    name: str = "SocialUnlock"
    priority: int = 75
    supported_domains: List[str] = [
        "sub2unlock.com", "sub2unlock.net", "sub2unlock.io",
        "sub4unlock.com", "sub4unlock.io",
        "boost.ink", "mboost.me", "unlocknow.net",
        "social-unlock.com", "sub2get.com"
    ]

    def can_handle(self, url: str) -> bool:
        netloc = urlparse(url).netloc.lower().split(":")[0]
        return any(netloc == domain or netloc.endswith("." + domain) for domain in self.supported_domains)

    @staticmethod
    def _extract_from_html(html: str) -> Optional[str]:
        # 1. Search for explicit JS variables
        patterns = [
            r'destination\s*=\s*[\'"](https?://[^\'"]+)[\'"]',
            r'target_url\s*=\s*[\'"](https?://[^\'"]+)[\'"]',
            r'target_link\s*=\s*[\'"](https?://[^\'"]+)[\'"]',
            r'the_link\s*=\s*[\'"](https?://[^\'"]+)[\'"]',
            r'download_url\s*=\s*[\'"](https?://[^\'"]+)[\'"]',
            r'var\s+url\s*=\s*[\'"](https?://[^\'"]+)[\'"]',
            r'window\.location(?:\.href)?\s*=\s*[\'"](https?://[^\'"]+)[\'"]',
            r'location\.replace\([\'"](https?://[^\'"]+)[\'"]\)',
            r'href\s*:\s*[\'"](https?://[^\'"]+)[\'"]',
        ]
        for pattern in patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                cand = match.group(1).replace("\\/", "/")
                if not any(cand.startswith(f"http://{d}") or cand.startswith(f"https://{d}") for d in ["sub2", "boost.ink", "mboost", "sub4"]):
                    return cand

        # 2. BeautifulSoup inspection for specific DOM elements
        soup = BeautifulSoup(html, "html.parser")
        
        # Check hidden or target link elements
        for elem_id in ["theLink", "target", "download-btn", "btn-download", "unlock-btn", "destination", "real-link"]:
            el = soup.find(id=elem_id)
            if el:
                href = el.get("href") or el.get("data-url") or el.get("data-href") or el.text.strip()
                if href and (href.startswith("http://") or href.startswith("https://")):
                    return href

        # Look for elements with data-url or data-href
        for el in soup.find_all(attrs={"data-url": True}):
            val = el["data-url"]
            if val.startswith("http://") or val.startswith("https://"):
                return val

        # Look for base64 encoded targets in script tags (atob(...))
        atob_matches = re.findall(r'atob\([\'"]([A-Za-z0-9+/=]{16,})[\'"]\)', html)
        for b64_token in atob_matches:
            try:
                decoded = base64.b64decode(b64_token.encode()).decode("utf-8", errors="ignore")
                if decoded.startswith("http://") or decoded.startswith("https://"):
                    return decoded
            except Exception:
                pass

        return None

    async def bypass(self, client: httpx.AsyncClient, url: str) -> Optional[str]:
        # Boost.ink special action endpoint check
        parsed = urlparse(url)
        if "boost.ink" in parsed.netloc:
            # Check boost.ink path
            slug = parsed.path.strip("/")
            if slug:
                try:
                    res_api = await client.post(
                        "https://boost.ink/action/get_link",
                        data={"slug": slug},
                        headers={"X-Requested-With": "XMLHttpRequest"}
                    )
                    if res_api.status_code == 200:
                        data = res_api.json()
                        if data.get("success") and data.get("url"):
                            return data["url"]
                except Exception:
                    pass

        # Standard fetch and scrape
        response = await client.get(url, follow_redirects=True)
        return self._extract_from_html(response.text)
