"""Tests for MultiStepAdHandler and step-by-step ad resolution."""

import pytest
import httpx
from bypass_link_bot.handlers.multi_step import (
    MultiStepAdHandler,
    unpack_packer,
    extract_embedded_url,
)
from bypass_link_bot.core import BypassEngine


def test_packer_unpacker():
    # Test Dean Edwards unpacker
    packed = (
        "eval(function(p,a,c,k,e,d){while(c--)if(k[c])p=p.replace("
        "new RegExp('\\\\b'+c.toString(a)+'\\\\b','g'),k[c]);return p}"
        "('2.1(\\'0\\');',3,3,'target|go|window'.split('|')))"
    )
    unpacked = unpack_packer(packed)
    assert "window.go('target')" in unpacked


def test_extract_embedded_url():
    # Plain URL
    assert extract_embedded_url("https://mediafire.com/file/123") == "https://mediafire.com/file/123"
    # Base64 encoded URL
    b64 = "aHR0cHM6Ly9tZWRpYWZpcmUuY29tL2ZpbGUvYWJjMTIz"
    assert extract_embedded_url(b64) == "https://mediafire.com/file/abc123"


@pytest.mark.asyncio
async def test_multistep_landing_and_ajax_flow(monkeypatch):
    """Test 2-step ad site: landing page with Step 1 button, followed by /links/go AJAX form."""
    step1_html = """
    <html>
    <head><title>Step 1 of 2</title></head>
    <body>
        <h1>Step 1 of 2: Please verify</h1>
        <form id="landing" action="/verify" method="POST">
            <input type="hidden" name="_csrfToken" value="token_step1">
            <input type="hidden" name="step" value="1">
            <button type="submit">Click Here to Continue</button>
        </form>
    </body>
    </html>
    """

    step2_html = """
    <html>
    <head><title>Step 2 of 2</title></head>
    <body>
        <h1>Step 2 of 2: Your link is almost ready</h1>
        <form id="go-link" action="/links/go" method="POST">
            <input type="hidden" name="_csrfToken" value="token_step2">
            <input type="hidden" name="ad_form_data" value="form_data_xyz">
            <button type="submit" id="btn-main">Get Link</button>
        </form>
    </body>
    </html>
    """

    async def mock_get(self, url, *args, **kwargs):
        return httpx.Response(200, text=step1_html, request=httpx.Request("GET", url))

    async def mock_post(self, url, *args, **kwargs):
        url_str = str(url)
        if "/verify" in url_str:
            return httpx.Response(200, text=step2_html, request=httpx.Request("POST", url))
        elif "/links/go" in url_str:
            return httpx.Response(200, json={"status": "success", "url": "https://mega.nz/file/secret-download"}, request=httpx.Request("POST", url))
        return httpx.Response(404, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)
    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    handler = MultiStepAdHandler()
    async with httpx.AsyncClient() as client:
        res = await handler.bypass(client, "https://ad-shortener.com/step1")

    assert res == "https://mega.nz/file/secret-download"


@pytest.mark.asyncio
async def test_multistep_packed_js(monkeypatch):
    """Test multi-step ad page with packed JavaScript revealing destination."""
    packed_html = """
    <html>
    <body>
        <h1>Step 1/2: Please wait 5 seconds</h1>
        <p>Your link will appear here</p>
        <script>
        eval(function(p,a,c,k,e,d){while(c--)if(k[c])p=p.replace(new RegExp('\\\\b'+c.toString(a)+'\\\\b','g'),k[c]);return p}('2 0=\\'1://3.4/5\\';',6,6,'targetUrl|https|var|download-host|org|archive'.split('|')))
        </script>
    </body>
    </html>
    """

    async def mock_get(self, url, *args, **kwargs):
        return httpx.Response(200, text=packed_html, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    handler = MultiStepAdHandler()
    async with httpx.AsyncClient() as client:
        res = await handler.bypass(client, "https://step-ads.net/link123")

    assert res == "https://download-host.org/archive"


@pytest.mark.asyncio
async def test_multistep_button_links(monkeypatch):
    """Test multi-step ad page with 'Click here to continue' button link to step 2."""
    html = """
    <html>
    <body>
        <div class="step-counter">Step 1 of 3</div>
        <p>Scroll down to continue</p>
        <a href="https://step-ads.net/step2?token=xyz" class="btn btn-primary btn-continue">Click Here to Continue</a>
    </body>
    </html>
    """

    async def mock_get(self, url, *args, **kwargs):
        return httpx.Response(200, text=html, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    handler = MultiStepAdHandler()
    async with httpx.AsyncClient() as client:
        res = await handler.bypass(client, "https://step-ads.net/start")

    assert res == "https://step-ads.net/step2?token=xyz"


@pytest.mark.asyncio
async def test_bypass_engine_with_multistep(monkeypatch):
    """Test BypassEngine walking through step 1 -> step 2 -> final destination."""
    pages = {
        "https://step-network.com/step1": """
            <html><body>
            <h2>Step 1 of 2</h2>
            <a href="https://step-network.com/step2?t=123" class="btn get-link">Next Step</a>
            </body></html>
        """,
        "https://step-network.com/step2?t=123": """
            <html><body>
            <h2>Step 2 of 2</h2>
            <script>var destination = "https://github.com/release/v1.0.tar.gz";</script>
            </body></html>
        """
    }

    async def mock_get(self, url, *args, **kwargs):
        url_clean = str(url)
        if url_clean in pages:
            return httpx.Response(200, text=pages[url_clean], request=httpx.Request("GET", url_clean))
        return httpx.Response(200, text="<html><body>Final Release Page</body></html>", request=httpx.Request("GET", url_clean))

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    engine = BypassEngine()
    result = await engine.bypass("https://step-network.com/step1")

    assert result.success is True
    assert result.destination_url == "https://github.com/release/v1.0.tar.gz"
    assert result.total_hops >= 2
