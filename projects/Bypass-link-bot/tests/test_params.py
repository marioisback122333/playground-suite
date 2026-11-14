"""Tests for parameter extractor handler."""

import base64
import pytest
import httpx
from bypass_link_bot.handlers.params import ParameterExtractorHandler


@pytest.mark.asyncio
async def test_param_extractor_query_url():
    handler = ParameterExtractorHandler()
    target = "https://example.com/download/file.zip"
    url = f"https://ad-network.com/click?url={target}&tracker=123"

    assert handler.can_handle(url)
    async with httpx.AsyncClient() as client:
        res = await handler.bypass(client, url)
        assert res == target


@pytest.mark.asyncio
async def test_param_extractor_base64_query():
    handler = ParameterExtractorHandler()
    target = "https://destination.org/final-page"
    b64 = base64.b64encode(target.encode()).decode()
    url = f"https://adfly-clone.net/redirect?r={b64}"

    assert handler.can_handle(url)
    async with httpx.AsyncClient() as client:
        res = await handler.bypass(client, url)
        assert res == target


@pytest.mark.asyncio
async def test_param_extractor_path_base64():
    handler = ParameterExtractorHandler()
    target = "https://clean-site.org/resource"
    b64 = base64.b64encode(target.encode()).decode()
    url = f"https://short.co/goto/{b64}"

    assert handler.can_handle(url)
    async with httpx.AsyncClient() as client:
        res = await handler.bypass(client, url)
        assert res == target
