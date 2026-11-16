import pytest
from starlette.testclient import TestClient
from app.web.server import _rewrite_archive_root_urls, app
from app.storage.manager import storage


@pytest.fixture
def client():
    return TestClient(app)


def test_dashboard_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Wayback Machine Cloner" in response.text


def test_api_list_projects(client):
    response = client.get("/api/projects")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_rewrite_fetched_html_resources_into_archive():
    html = '<html><head><script src="/assets/test.js"></script></head><body><img src="/images/logo.svg"></body></html>'

    rewritten = _rewrite_archive_root_urls(html, "snapshot-123")

    assert 'src="/archive/snapshot-123/assets/test.js"' in rewritten
    assert 'src="/archive/snapshot-123/images/logo.svg"' in rewritten


def test_api_project_lifecycle(client):
    # Initialize a test project directly
    meta = storage.init_project("https://apitester.org")
    storage.save_file(
        meta.project_id,
        "index.html",
        b"<html><body><h1>API Test Archive</h1></body></html>",
    )

    try:
        # 1. Get project
        res = client.get(f"/api/projects/{meta.project_id}")
        assert res.status_code == 200
        assert res.json()["project_id"] == meta.project_id

        # 2. Toggle host
        res_host = client.post(f"/api/projects/{meta.project_id}/host")
        assert res_host.status_code == 200
        assert res_host.json()["is_hosted"] is True

        # 3. Serve with Wayback Banner
        res_archive = client.get(f"/archive/{meta.project_id}/index.html")
        assert res_archive.status_code == 200
        assert "wayback-archive-banner" in res_archive.text
        assert "API Test Archive" in res_archive.text

        # 4. Serve Pristine Raw
        res_raw = client.get(f"/archive/{meta.project_id}/raw/index.html")
        assert res_raw.status_code == 200
        assert "wayback-archive-banner" not in res_raw.text
        assert "API Test Archive" in res_raw.text

        # 5. Download ZIP
        res_zip = client.get(f"/api/projects/{meta.project_id}/download")
        assert res_zip.status_code == 200
        assert res_zip.headers["content-type"] == "application/zip"

    finally:
        storage.delete_project(meta.project_id)


def test_admin_auth_protects_control_plane(client, monkeypatch):
    monkeypatch.setenv('ADMIN_PASSWORD', 'test-admin-password')
    assert client.get('/api/projects').status_code == 401
    assert client.delete('/api/projects/anything').status_code == 401
    assert client.get('/api/projects', auth=('admin', 'wrong')).status_code == 401
    assert client.get('/api/projects', auth=('admin', 'test-admin-password')).status_code == 200
    assert client.get('/api/projects', headers={'Authorization': 'Basic !!!'}).status_code == 401


def test_runtime_mathjax_asset_stays_in_snapshot(client):
    meta = storage.init_project('https://example.org')
    storage.save_file(meta.project_id, 'assets/mathjax/tex-svg-full.js', b'window.mathReady = true;')
    try:
        response = client.get('/assets/mathjax/tex-svg-full.js', headers={'Referer':f'http://testserver/archive/{meta.project_id}/raw/exam.html'})
        assert response.status_code == 200
        assert response.content == b'window.mathReady = true;'
        assert 'javascript' in response.headers['content-type']
        assert client.get('/assets/mathjax/tex-svg-full.js').status_code == 404
        assert client.get('/assets/mathjax/tex-svg-full.js', headers={'Referer':f'https://untrusted.example/archive/{meta.project_id}/'}).status_code == 404
    finally:
        storage.delete_project(meta.project_id)


def test_raw_preview_preserves_text_and_has_no_toolbar(client):
    meta = storage.init_project('https://example.org')
    original = '<!doctype html><meta charset="utf-8"><b>Café — हिन्दी $x^2$ &amp; symbols</b>'.encode()
    storage.save_file(meta.project_id,'index.html',original)
    try:
        response=client.get(f'/archive/{meta.project_id}/raw/index.html')
        assert response.content == original
        assert b'wayback-archive-banner' not in response.content
    finally:
        storage.delete_project(meta.project_id)
