import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.cloner.engine import WebsiteCloner, export_single_file_html
from app.cloner.models import SnapshotStatus
from app.storage.manager import StorageManager


class MockResponse:
    def __init__(self, text: str, status: int = 200, content_type: str = "text/html", url: str = ""):
        self._text = text
        self.status = status
        self.headers = {"Content-Type": content_type}
        self.charset = "utf-8"
        self.url = url or "https://mocksite.org/"

    async def read(self):
        return self._text.encode("utf-8")

    async def text(self):
        return self._text

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass


@pytest.mark.asyncio
async def test_cloner_workflow(tmp_path):
    mgr = StorageManager(base_dir=tmp_path / "snapshots")
    sample_html = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Mock Site Title</title>
        <link rel="stylesheet" href="/assets/style.css">
    </head>
    <body>
        <h1>Wayback Clone Test</h1>
        <img src="/img/sample.png">
        <a href="/subpage">Subpage Link</a>
    </body>
    </html>
    """
    sample_css = "body { background: #fff; }"
    sample_subpage = "<html><body><h2>Subpage</h2></body></html>"

    def mock_get(url, *args, **kwargs):
        url_str = str(url)
        if "style.css" in url_str:
            return MockResponse(sample_css, content_type="text/css", url=url_str)
        elif "sample.png" in url_str:
            return MockResponse("fake-png-data", content_type="image/png", url=url_str)
        elif "subpage" in url_str:
            return MockResponse(sample_subpage, content_type="text/html", url=url_str)
        else:
            return MockResponse(sample_html, content_type="text/html", url="https://mocksite.org/")

    with patch("aiohttp.ClientSession.get", side_effect=mock_get):
        cloner = WebsiteCloner(
            target_url="https://mocksite.org",
            depth=1,
            max_pages=5,
            storage_mgr=mgr,
        )
        meta = await cloner.clone()

        assert meta.status == SnapshotStatus.COMPLETED
        assert meta.title == "Mock Site Title"
        assert meta.pages_crawled >= 1
        assert meta.total_assets >= 1

        # Check saved index.html
        saved_index = mgr.get_file(meta.project_id, "index.html")
        assert saved_index is not None
        assert b"Wayback Clone Test" in saved_index
        # Verify style.css was downloaded and rewritten to relative link
        assert b'href="assets/style.css"' in saved_index

        # Test export_single_file_html
        single_html = export_single_file_html(meta.project_id, storage_mgr=mgr)
        assert single_html is not None
        assert "<style>" in single_html
        assert "Mock Site Title" in single_html
