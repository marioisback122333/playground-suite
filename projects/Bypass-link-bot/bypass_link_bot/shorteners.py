"""Clean link shortening service (TinyURL, is.gd)."""

from typing import Optional
from urllib.parse import quote
import httpx
from bypass_link_bot.models import ShortenResult


async def shorten_tinyurl(url: str, client: httpx.AsyncClient) -> str:
    """Shorten URL using TinyURL API."""
    api_url = f"https://tinyurl.com/api-create.php?url={quote(url, safe='')}"
    res = await client.get(api_url, timeout=10.0)
    if res.status_code == 200:
        short = res.text.strip()
        if short.startswith("http"):
            return short
    raise ValueError(f"TinyURL failed with status {res.status_code}: {res.text}")


async def shorten_isgd(url: str, client: httpx.AsyncClient) -> str:
    """Shorten URL using is.gd API."""
    api_url = f"https://is.gd/create.php?format=simple&url={quote(url, safe='')}"
    res = await client.get(api_url, timeout=10.0)
    if res.status_code == 200:
        short = res.text.strip()
        if short.startswith("http"):
            return short
    raise ValueError(f"is.gd failed with status {res.status_code}: {res.text}")


async def shorten_url(
    url: str,
    service: str = "tinyurl",
    client: Optional[httpx.AsyncClient] = None
) -> ShortenResult:
    """Shorten a long URL into an ad-free short link."""
    own_client = False
    if client is None:
        client = httpx.AsyncClient(timeout=10.0)
        own_client = True

    try:
        service_lower = service.lower()
        if service_lower == "isgd" or service_lower == "is.gd":
            short_url = await shorten_isgd(url, client)
            used_service = "is.gd"
        else:
            short_url = await shorten_tinyurl(url, client)
            used_service = "tinyurl"

        return ShortenResult(
            success=True,
            original_url=url,
            short_url=short_url,
            service=used_service,
            error=None
        )
    except Exception as exc:
        return ShortenResult(
            success=False,
            original_url=url,
            short_url="",
            service=service,
            error=str(exc)
        )
    finally:
        if own_client:
            await client.aclose()
