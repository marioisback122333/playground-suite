"""Tests for social unlock handler."""

import pytest
from bypass_link_bot.handlers.social_unlock import SocialUnlockHandler


def test_social_unlock_can_handle():
    handler = SocialUnlockHandler()
    assert handler.can_handle("https://sub2unlock.com/abc123")
    assert handler.can_handle("https://sub2unlock.net/link/55")
    assert handler.can_handle("https://boost.ink/99abc")
    assert handler.can_handle("https://sub4unlock.io/foo")
    assert not handler.can_handle("https://example.com/foo")


def test_social_unlock_extract_js_vars():
    html = """
    <html>
      <head><title>Unlock</title></head>
      <body>
        <script>
          var target_url = "https://mega.nz/file/ABC123#XYZ";
        </script>
      </body>
    </html>
    """
    res = SocialUnlockHandler._extract_from_html(html)
    assert res == "https://mega.nz/file/ABC123#XYZ"


def test_social_unlock_extract_dom_elements():
    html = """
    <html>
      <body>
        <a id="target" href="https://mediafire.com/file/12345/file.rar">Download</a>
      </body>
    </html>
    """
    res = SocialUnlockHandler._extract_from_html(html)
    assert res == "https://mediafire.com/file/12345/file.rar"


def test_social_unlock_extract_data_attribute():
    html = """
    <html>
      <body>
        <div id="unlock" data-url="https://drive.google.com/file/d/123/view"></div>
      </body>
    </html>
    """
    res = SocialUnlockHandler._extract_from_html(html)
    assert res == "https://drive.google.com/file/d/123/view"
