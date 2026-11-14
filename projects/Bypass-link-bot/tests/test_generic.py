"""Tests for generic redirect handler."""

import pytest
import httpx
from bypass_link_bot.handlers.generic import GenericRedirectHandler


def test_generic_can_handle():
    handler = GenericRedirectHandler()
    assert handler.can_handle("http://bit.ly/xyz")
    assert handler.can_handle("https://t.co/abc")
    assert handler.can_handle("https://any-domain.com/path")
    assert not handler.can_handle("ftp://invalid.com")


@pytest.mark.asyncio
async def test_generic_meta_refresh(monkeypatch):
    html = '<meta http-equiv="refresh" content="3;url=https://clean-site.org/final">'
    async def mock_get(self, url, *args, **kwargs):
        return httpx.Response(200, text=html, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    handler = GenericRedirectHandler()
    async with httpx.AsyncClient() as client:
        res = await handler.bypass(client, "https://redirect-site.com/gate")

    assert res == "https://clean-site.org/final"


@pytest.mark.asyncio
async def test_generic_js_redirect(monkeypatch):
    html = '<html><script>window.location.replace("/destination/file");</script></html>'
    async def mock_get(self, url, *args, **kwargs):
        return httpx.Response(200, text=html, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    handler = GenericRedirectHandler()
    async with httpx.AsyncClient() as client:
        res = await handler.bypass(client, "https://redirect-site.com/gate")

    assert res == "https://redirect-site.com/destination/file"


@pytest.mark.asyncio
async def test_generic_outbound_destination(monkeypatch):
    html = '<html><body><a href="https://mega.nz/file/abc123xyz" class="btn-download">Download File</a></body></html>'
    async def mock_get(self, url, *args, **kwargs):
        return httpx.Response(200, text=html, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    handler = GenericRedirectHandler()
    async with httpx.AsyncClient() as client:
        res = await handler.bypass(client, "https://ad-landing-page.com/file")

    assert res == "https://mega.nz/file/abc123xyz"
