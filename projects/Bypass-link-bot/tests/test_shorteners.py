"""Tests for link shorteners."""

import pytest
import httpx
from bypass_link_bot.shorteners import shorten_url


@pytest.mark.asyncio
async def test_shorten_tinyurl_mock(monkeypatch):
    async def mock_get(self, url, *args, **kwargs):
        return httpx.Response(200, text="https://tinyurl.com/abcxyz123")

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    res = await shorten_url("https://my-long-website.org/some/very/long/path/file.html", service="tinyurl")
    assert res.success is True
    assert res.short_url == "https://tinyurl.com/abcxyz123"
    assert res.service == "tinyurl"


@pytest.mark.asyncio
async def test_shorten_isgd_mock(monkeypatch):
    async def mock_get(self, url, *args, **kwargs):
        return httpx.Response(200, text="https://is.gd/short123")

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    res = await shorten_url("https://my-long-website.org/path", service="isgd")
    assert res.success is True
    assert res.short_url == "https://is.gd/short123"
    assert res.service == "is.gd"
