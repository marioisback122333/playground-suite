"""Core engine for recursively bypassing links and unwrapping redirection chains."""

import re
import time
from typing import List, Optional, Set, Dict, Any
from urllib.parse import urlparse
import httpx
from bypass_link_bot.models import BypassResult, HopInfo
from bypass_link_bot.handlers import ALL_HANDLERS, BaseHandler
from bypass_link_bot.config import settings


# Regex to detect URLs within arbitrary message text
URL_REGEX = re.compile(
    r'(?:https?://|www\.)[a-zA-Z0-9.\-_]+(?::\d+)?(?:/[^\s<>"\'{}|\\^`\[\]]*)?',
    re.IGNORECASE
)


def extract_urls(text: str) -> List[str]:
    """Extract all URLs from a block of text."""
    urls = []
    for match in URL_REGEX.finditer(text):
        url = match.group(0).rstrip(".,;:!?)")
        if url.startswith("www."):
            url = "https://" + url
        if url.startswith("http://") or url.startswith("https://"):
            urls.append(url)
    return urls


class BypassEngine:
    """Universal link bypass engine handling multi-layered redirects and protection."""

    def __init__(self, handlers: Optional[List[BaseHandler]] = None):
        if handlers is None:
            self.handlers = list(ALL_HANDLERS)
        else:
            self.handlers = sorted(handlers, key=lambda h: h.priority, reverse=True)

    def get_supported_info(self) -> List[Dict[str, Any]]:
        """Return information about all registered handlers and supported domains."""
        info = []
        for h in self.handlers:
            info.append({
                "handler": h.name,
                "priority": h.priority,
                "domains": getattr(h, "supported_domains", [])
            })
        return info

    async def bypass(
        self,
        url: str,
        max_hops: int = 15,
        timeout: float = 15.0,
        headers: Optional[dict] = None,
        custom_client: Optional[httpx.AsyncClient] = None
    ) -> BypassResult:
        """Recursively bypass a link across multiple hops until target is reached."""
        start_time = time.perf_counter()
        
        # Normalize URL
        curr_url = url.strip()
        if not curr_url.startswith("http://") and not curr_url.startswith("https://"):
            curr_url = "https://" + curr_url

        default_headers = {
            "User-Agent": settings.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "Accept-Language": "en-US,en;q=0.9",
            "Sec-Ch-Ua": '"Chromium";v="122", "Not(A:Brand";v="24", "Google Chrome";v="122"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1",
        }
        if headers:
            default_headers.update(headers)

        hops: List[HopInfo] = []
        visited: Set[str] = set()
        error_msg: Optional[str] = None

        own_client = False
        client = custom_client
        if client is None:
            client = httpx.AsyncClient(
                headers=default_headers,
                timeout=timeout,
                verify=True
            )
            own_client = True

        try:
            step = 0
            while step < max_hops:
                # Cycle check
                normalized_curr = curr_url.rstrip("/")
                if normalized_curr in visited:
                    break
                visited.add(normalized_curr)

                step += 1
                hop_resolved = False

                # Maintain Referer across hops for multi-step websites
                client.headers["Referer"] = curr_url

                for handler in self.handlers:
                    if not handler.can_handle(curr_url):
                        continue

                    hop_start = time.perf_counter()
                    try:
                        next_url = await handler.bypass(client, curr_url)
                    except Exception as h_exc:
                        next_url = None

                    hop_dur = (time.perf_counter() - hop_start) * 1000.0

                    if next_url and next_url.strip() and next_url.strip() != curr_url:
                        clean_next = next_url.strip()
                        hops.append(HopInfo(
                            step=step,
                            handler=handler.name,
                            source_url=curr_url,
                            target_url=clean_next,
                            status_code=None,
                            duration_ms=round(hop_dur, 2)
                        ))
                        curr_url = clean_next
                        hop_resolved = True
                        break  # Hop was successful, re-evaluate next URL with handlers

                if not hop_resolved:
                    # No handler could unwrap further; we have reached the destination
                    break

        except Exception as exc:
            error_msg = str(exc)
        finally:
            if own_client:
                await client.aclose()

        total_dur = (time.perf_counter() - start_time) * 1000.0
        bypassed = len(hops) > 0 and curr_url.rstrip("/") != url.rstrip("/")
        success = bypassed and (error_msg is None)
        if not bypassed and error_msg is None:
            error_msg = "No bypassable redirect or target link could be resolved for this URL."

        return BypassResult(
            success=success,
            original_url=url,
            destination_url=curr_url,
            total_hops=len(hops),
            total_duration_ms=round(total_dur, 2),
            hops=hops,
            error=error_msg,
            metadata={"bypassed": bypassed}
        )


# Global default engine instance
default_engine = BypassEngine()
