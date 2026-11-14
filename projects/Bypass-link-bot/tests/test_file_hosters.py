"""Tests for file hoster direct link handler."""

import pytest
import httpx
from bypass_link_bot.handlers.file_hosters import FileHosterHandler


def test_file_hosters_can_handle():
    handler = FileHosterHandler()
    assert handler.can_handle("https://www.mediafire.com/file/abcdef/sample.zip/file")
    assert handler.can_handle("https://pixeldrain.com/u/abc12345")
    assert not handler.can_handle("https://unknown-host.com/file")


@pytest.mark.asyncio
async def test_pixeldrain_direct():
    handler = FileHosterHandler()
    url = "https://pixeldrain.com/u/k89jK4LM"
    async with httpx.AsyncClient() as client:
        res = await handler.bypass(client, url)
        assert res == "https://pixeldrain.com/api/file/k89jK4LM?download"
