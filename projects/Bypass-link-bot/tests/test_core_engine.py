"""Tests for BypassEngine and URL extractors."""

import pytest
from bypass_link_bot.core import BypassEngine, extract_urls
from bypass_link_bot.handlers.base import BaseHandler


class MockShortenerA(BaseHandler):
    name = "MockShortenerA"
    priority = 50

    def can_handle(self, url: str) -> bool:
        return "step1.com" in url

    async def bypass(self, client, url: str):
        return "https://step2.com/redirect?dest=https%3A%2F%2Ffinal-destination.org%2Fresource"


class MockShortenerB(BaseHandler):
    name = "MockShortenerB"
    priority = 40

    def can_handle(self, url: str) -> bool:
        return "step2.com" in url

    async def bypass(self, client, url: str):
        return "https://final-destination.org/resource"


class LoopHandler(BaseHandler):
    name = "LoopHandler"
    priority = 100

    def can_handle(self, url: str) -> bool:
        return "loop.com" in url

    async def bypass(self, client, url: str):
        # Always redirects back to itself
        return "https://loop.com/infinite"


def test_extract_urls():
    text = "Hello! Please bypass https://short.io/1 and also visit www.target.com/page. Thanks!"
    urls = extract_urls(text)
    assert len(urls) == 2
    assert "https://short.io/1" in urls
    assert "https://www.target.com/page" in urls


@pytest.mark.asyncio
async def test_bypass_engine_multi_hop():
    engine = BypassEngine(handlers=[MockShortenerA(), MockShortenerB()])
    res = await engine.bypass("https://step1.com/go", max_hops=5)

    assert res.success is True
    assert res.destination_url == "https://final-destination.org/resource"
    assert res.total_hops == 2
    assert res.hops[0].handler == "MockShortenerA"
    assert res.hops[1].handler == "MockShortenerB"


@pytest.mark.asyncio
async def test_bypass_engine_loop_prevention():
    engine = BypassEngine(handlers=[LoopHandler()])
    res = await engine.bypass("https://loop.com/infinite", max_hops=5)

    # Should detect cycle without freezing
    assert res.total_hops <= 1


def test_engine_supported_info():
    engine = BypassEngine()
    info = engine.get_supported_info()
    assert len(info) >= 8
    handler_names = [item["handler"] for item in info]
    assert "Adfly" in handler_names
    assert "Linkvertise" in handler_names
    assert "Ouo" in handler_names
    assert "SocialUnlock" in handler_names


@pytest.mark.asyncio
async def test_bypass_engine_unbypassable_url():
    class DummyNoopHandler(BaseHandler):
        name = "Noop"
        priority = 1
        def can_handle(self, url: str) -> bool:
            return False
        async def bypass(self, client, url: str):
            return None

    engine = BypassEngine(handlers=[DummyNoopHandler()])
    res = await engine.bypass("https://static-destination.com/page")
    assert res.success is False
    assert res.destination_url == "https://static-destination.com/page"
    assert res.total_hops == 0
    assert "No bypassable redirect" in res.error
