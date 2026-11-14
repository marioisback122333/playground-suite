import pytest
from app.cloner.models import SnapshotMetadata
from app.cloner.banner import generate_wayback_banner, inject_banner_into_html


def test_generate_wayback_banner():
    meta = SnapshotMetadata(
        project_id="test_snapshot_123",
        title="Sample Site",
        original_url="https://sample.com",
        canonical_domain="sample.com",
        total_assets=15,
        total_size_bytes=1024 * 1024 * 2,
    )
    banner = generate_wayback_banner(meta)
    assert "WAYBACK SNAPSHOT" in banner
    assert "https://sample.com" in banner
    assert "15 assets" in banner
    assert "2.0 MB" in banner


def test_inject_banner_into_html():
    meta = SnapshotMetadata(
        project_id="test_snapshot_456",
        title="Test Page",
        original_url="https://test.org",
        canonical_domain="test.org",
    )
    raw_html = "<html><head><title>Test</title></head><body><h1>Welcome</h1></body></html>"
    injected = inject_banner_into_html(raw_html, meta)

    assert "id=\"wayback-archive-banner\"" in injected
    assert "<h1>Welcome</h1>" in injected
    assert injected.index("id=\"wayback-archive-banner\"") < injected.index("<h1>Welcome</h1>")
