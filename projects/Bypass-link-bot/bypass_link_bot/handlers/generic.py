"""Generic handler for HTTP redirects, meta refresh, script redirects, and bridge pages."""

import re
import base64
from typing import Optional, List
from urllib.parse import urlparse, urljoin, parse_qs, unquote
import httpx
from bs4 import BeautifulSoup
from bypass_link_bot.handlers.base import BaseHandler


KNOWN_DESTINATIONS = (
    "mega.nz", "drive.google.com", "mediafire.com", "pixeldrain.com",
    "dropbox.com", "github.com", "gitlab.com", "zippyshare.com",
    "1fichier.com", "rapidgator.net", "gofile.io", "uploadhaven.com",
    "pastebin.com", "rentry.co"
)


class GenericRedirectHandler(BaseHandler):
    name: str = "GenericRedirect"
    priority: int = 10  # Fallback handler
    
    # Common shortener domains
    supported_domains: List[str] = [
        "bit.ly", "tinyurl.com", "t.co", "cutt.ly", "is.gd", "v.gd",
        "rb.gy", "shorturl.at", "cleanuri.com", "git.io", "ow.ly",
        "buff.ly", "rebrand.ly", "s.id", "soo.gd", "clck.ru",
        "t.ly", "bl.ink", "tiny.cc", "goo.gl", "qr.ae", "trib.al"
    ]

    def can_handle(self, url: str) -> bool:
        # Generic handler can process any valid HTTP/HTTPS URL
        return url.startswith("http://") or url.startswith("https://")

    async def bypass(self, client: httpx.AsyncClient, url: str) -> Optional[str]:
        # 1. Try HEAD request first without following redirect to see immediate Location
        try:
            head_res = await client.head(url, follow_redirects=False)
            if head_res.is_redirect:
                loc = head_res.headers.get("Location")
                if loc:
                    resolved = urljoin(url, loc.strip())
                    if resolved.rstrip("/") != url.rstrip("/"):
                        return resolved
        except Exception:
            pass

        # 2. Perform GET request with redirect following
        try:
            get_res = await client.get(url, follow_redirects=True)
            final_url = str(get_res.url)

            # If URL changed during HTTP redirect
            if final_url.rstrip("/") != url.rstrip("/"):
                return final_url

            html = get_res.text
            soup = BeautifulSoup(html, "html.parser")

            # 3. Check for Meta Refresh tag in HTML (including noscript)
            meta_refresh = soup.find("meta", attrs={"http-equiv": re.compile(r"refresh", re.I)})
            if meta_refresh:
                content = meta_refresh.get("content", "")
                match = re.search(r"url\s*=\s*['\"]?([^'\";\s>]+)", content, re.I)
                if match:
                    dest = match.group(1).strip()
                    if dest:
                        resolved = urljoin(final_url, dest)
                        if resolved.rstrip("/") != url.rstrip("/"):
                            return resolved

            # 4. Check for JavaScript window/document/top location redirects
            js_patterns = [
                r'window\.location(?:\.href)?\s*=\s*["\']([^"\']+)["\']',
                r'window\.location\.replace\(["\']([^"\']+)["\']\)',
                r'window\.location\.assign\(["\']([^"\']+)["\']\)',
                r'document\.location(?:\.href)?\s*=\s*["\']([^"\']+)["\']',
                r'document\.location\.replace\(["\']([^"\']+)["\']\)',
                r'top\.location(?:\.href)?\s*=\s*["\']([^"\']+)["\']',
                r'location\.href\s*=\s*["\']([^"\']+)["\']',
                r'location\.replace\(["\']([^"\']+)["\']\)',
                r'location\.assign\(["\']([^"\']+)["\']\)',
                r'location\s*=\s*["\']([^"\']+)["\']',
                r'window\.open\(["\']([^"\']+)["\']\s*,\s*["\']_(?:self|top)["\']\)',
                r'setTimeout\s*\(\s*(?:function\(\)\s*\{)?\s*(?:window\.)?location(?:\.href)?\s*=\s*["\']([^"\']+)["\']',
            ]
            for pat in js_patterns:
                for match in re.finditer(pat, html, re.I):
                    js_dest = match.group(1).strip()
                    if js_dest and not js_dest.startswith("javascript:") and js_dest != "#":
                        resolved = urljoin(final_url, js_dest)
                        if resolved.rstrip("/") != url.rstrip("/"):
                            return resolved

            # 5. Check for base64 encoded redirects in atob(...)
            atob_matches = re.findall(r'atob\(["\']([A-Za-z0-9+/=]{16,})["\']\)', html)
            for b64_token in atob_matches:
                try:
                    dec = base64.b64decode(b64_token.encode()).decode("utf-8", errors="ignore").strip()
                    if dec.startswith("http://") or dec.startswith("https://"):
                        if dec.rstrip("/") != url.rstrip("/"):
                            return dec
                except Exception:
                    pass

            # 6. Check for auto-submitting redirect form
            form = soup.find("form", id=re.compile(r"redirect|forward|link", re.I)) or soup.find("form", action=True)
            if form:
                action = form.get("action", "")
                if action and action != "#":
                    method = form.get("method", "GET").upper()
                    post_url = urljoin(final_url, action)
                    if post_url.rstrip("/") != url.rstrip("/"):
                        data = {inp.get("name"): inp.get("value", "") for inp in form.find_all("input") if inp.get("name")}
                        try:
                            if method == "POST":
                                form_res = await client.post(post_url, data=data, follow_redirects=True)
                            else:
                                form_res = await client.get(post_url, params=data, follow_redirects=True)
                            form_final = str(form_res.url)
                            if form_final.rstrip("/") != url.rstrip("/"):
                                return form_final
                        except Exception:
                            pass

            # 7. Check for prominent outbound destination links
            for a in soup.find_all("a", href=True):
                href = a["href"].strip()
                if href.startswith("http://") or href.startswith("https://"):
                    netloc = urlparse(href).netloc.lower().split(":")[0]
                    if any(dest in netloc for dest in KNOWN_DESTINATIONS):
                        return href

            # 8. Check for download / get-link buttons with data attributes
            for el in soup.find_all(attrs={"data-url": True}):
                d_url = el["data-url"].strip()
                if (d_url.startswith("http://") or d_url.startswith("https://")) and d_url.rstrip("/") != url.rstrip("/"):
                    return d_url

            for el in soup.find_all(attrs={"data-href": True}):
                d_href = el["data-href"].strip()
                if (d_href.startswith("http://") or d_href.startswith("https://")) and d_href.rstrip("/") != url.rstrip("/"):
                    return d_href

        except Exception:
            pass

        return None
