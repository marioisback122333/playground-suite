"""Handler for Linkvertise and associated domains."""

import base64
import binascii
import re
from typing import Any, List, Optional
from urllib.parse import parse_qs, unquote, urlencode, urlparse
import httpx
from bypass_link_bot.handlers.base import BaseHandler


class LinkvertiseHandler(BaseHandler):
    name: str = "Linkvertise"
    priority: int = 85
    supported_domains: List[str] = [
        "linkvertise.com", "linkvertise.net", "link-to.net",
        "up-to-down.net", "direct-link.net", "file-link.net",
        "link-center.net", "linkvertise.download"
    ]

    def can_handle(self, url: str) -> bool:
        netloc = urlparse(url).netloc.lower().split(":")[0]
        return any(netloc == domain or netloc.endswith("." + domain) for domain in self.supported_domains)

    @staticmethod
    def _extract_param_url(url: str) -> Optional[str]:
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        if "r" in qs and qs["r"]:
            val = unquote(qs["r"][0]).strip()
            try:
                decoded = base64.urlsafe_b64decode(
                    val + ("=" * (-len(val) % 4))
                ).decode("utf-8")
            except (binascii.Error, UnicodeDecodeError, ValueError):
                return None
            if decoded.startswith(("http://", "https://")):
                return decoded
        return None

    @staticmethod
    def _target_from_payload(payload: Any) -> Optional[str]:
        """Extract a destination from the nested shapes used by Linkvertise APIs."""
        target_keys = {
            "target", "target_url", "targetUrl", "destination", "destination_url",
            "destinationUrl", "redirect_url", "redirectUrl", "url",
        }
        if isinstance(payload, dict):
            for key, value in payload.items():
                if key in target_keys and isinstance(value, str):
                    candidate = value.strip()
                    if candidate.startswith(("http://", "https://")):
                        return candidate
                found = LinkvertiseHandler._target_from_payload(value)
                if found:
                    return found
        elif isinstance(payload, list):
            for value in payload:
                found = LinkvertiseHandler._target_from_payload(value)
                if found:
                    return found
        return None

    async def _try_linkvertise_api(self, client: httpx.AsyncClient, path: str) -> Optional[str]:
        # The public page and the API both use /{publisher_id}/{link_slug}.
        parts = [p for p in path.strip("/").split("/") if p]
        if parts and parts[0].lower() == "download":
            parts.pop(0)
        if len(parts) >= 2:
            user_id, slug = parts[0], parts[1]
            api_urls = (
                f"https://publisher.linkvertise.com/api/v1/redirect/link/static/{user_id}/{slug}",
                f"https://publisher.linkvertise.com/api/v1/redirect/link/{user_id}/{slug}",
            )
            try:
                for api_url in api_urls:
                    res = await client.get(
                        api_url,
                        follow_redirects=False,
                        timeout=8.0,
                        headers={
                            "Accept": "application/json",
                            "Referer": f"https://linkvertise.com/{user_id}/{slug}",
                        },
                    )
                    if res.status_code != 200:
                        continue
                    target = self._target_from_payload(res.json())
                    if target:
                        return target
            except (httpx.HTTPError, ValueError, TypeError, AttributeError):
                return None
        return None

    async def _try_public_bypass_apis(self, client: httpx.AsyncClient, url: str) -> Optional[str]:
        apis = [
            ("https://bypass.city/api/bypass", {"url": url}),
            ("https://api.bypass.vip/bypass", {"url": url}),
        ]
        for api, params in apis:
            try:
                res = await client.get(
                    f"{api}?{urlencode(params)}",
                    timeout=8.0,
                    headers={"Accept": "application/json"},
                )
                if res.status_code == 200:
                    data = res.json()
                    if isinstance(data, dict):
                        for key in ("destination", "target", "result", "url"):
                            val = data.get(key)
                            if isinstance(val, str) and val.startswith(("http://", "https://")):
                                return val
            except (httpx.HTTPError, ValueError, TypeError, AttributeError):
                continue
        return None

    @staticmethod
    def _extract_embedded_url(html: str) -> Optional[str]:
        """Find a destination exposed in page metadata or serialized state."""
        patterns = (
            r'<meta[^>]+(?:property|name)=["\'](?:og:url|twitter:url|destination)["\'][^>]+content=["\']([^"\']+)',
            r'"(?:target|target_url|destination|destination_url|redirect_url)"\s*:\s*"((?:https?:\\?/\\?/)[^"]+)"',
            r"(?:https?:)?//(?:www\.)?(?:pastebin|mediafire|mega)\.[^\"'\\s<]+",
        )
        for pattern in patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if not match:
                continue
            candidate = match.group(1) if match.lastindex else match.group(0)
            candidate = bytes(candidate, "utf-8").decode("unicode_escape")
            candidate = candidate.replace("\\/", "/")
            if candidate.startswith(("http://", "https://")):
                return candidate
        return None

    async def bypass(self, client: httpx.AsyncClient, url: str) -> Optional[str]:
        # Check immediate query param
        direct = self._extract_param_url(url)
        if direct:
            return direct

        parsed = urlparse(url)

        # Try Linkvertise internal API
        res_api = await self._try_linkvertise_api(client, parsed.path)
        if res_api:
            return res_api

        # Try Public bypass resolvers
        res_resolver = await self._try_public_bypass_apis(client, url)
        if res_resolver:
            return res_resolver

        try:
            res = await client.get(url, follow_redirects=True)
            direct_redirected = self._extract_param_url(str(res.url))
            if direct_redirected:
                return direct_redirected
            return self._extract_embedded_url(res.text)
        except (httpx.HTTPError, UnicodeError, ValueError, TypeError):
            return None
