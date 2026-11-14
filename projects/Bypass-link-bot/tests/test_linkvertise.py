"""Tests for Linkvertise handler."""

import base64
from types import SimpleNamespace

import pytest
from bypass_link_bot.handlers.linkvertise import LinkvertiseHandler


def test_linkvertise_can_handle():
    handler = LinkvertiseHandler()
    assert handler.can_handle("https://linkvertise.com/12345/my-link")
    assert handler.can_handle("https://link-to.net/555/sample")
    assert handler.can_handle("https://up-to-down.net/999/download")
    assert not handler.can_handle("https://other-domain.org")


def test_linkvertise_extract_param():
    handler = LinkvertiseHandler()
    target = "https://target-destination.com/final"
    b64 = base64.b64encode(target.encode()).decode()
    url = f"https://linkvertise.com/url?r={b64}"
    extracted = handler._extract_param_url(url)
    assert extracted == target


@pytest.mark.asyncio
async def test_linkvertise_api_extracts_current_target_field():
    handler = LinkvertiseHandler()
    requests = []

    async def get(url, **kwargs):
        requests.append((url, kwargs))
        return SimpleNamespace(
            status_code=200,
            json=lambda: {
                "success": True,
                "data": {"link": {"target_type": "URL", "target": "https://example.org/final"}},
            },
        )

    result = await handler._try_linkvertise_api(
        SimpleNamespace(get=get),
        "/1072227/Hm0dyyeIV4jA",
    )

    assert result == "https://example.org/final"
    assert requests[0][0].endswith("/static/1072227/Hm0dyyeIV4jA")
    assert requests[0][1]["follow_redirects"] is False


@pytest.mark.asyncio
async def test_linkvertise_api_extracts_nested_target_variants():
    handler = LinkvertiseHandler()

    async def get(url, **kwargs):
        return SimpleNamespace(
            status_code=200,
            json=lambda: {
                "success": True,
                "data": [{"link": {"target_url": "https://example.org/nested"}}],
            },
        )

    result = await handler._try_linkvertise_api(
        SimpleNamespace(get=get),
        "/1072227/current-link",
    )

    assert result == "https://example.org/nested"


@pytest.mark.asyncio
async def test_linkvertise_public_api_url_is_encoded():
    handler = LinkvertiseHandler()
    requested_url = "https://linkvertise.com/1072227/Hm0dyyeIV4jA?o=sharing"
    requests = []

    async def get(url, **kwargs):
        requests.append(url)
        return SimpleNamespace(status_code=404, json=lambda: {})

    await handler._try_public_bypass_apis(SimpleNamespace(get=get), requested_url)

    assert "url=https%3A%2F%2Flinkvertise.com%2F1072227%2FHm0dyyeIV4jA%3Fo%3Dsharing" in requests[0]
