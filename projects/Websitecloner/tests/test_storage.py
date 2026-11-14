import pytest
import shutil
from pathlib import Path
from app.storage.manager import StorageManager
from app.cloner.models import SnapshotStatus


@pytest.fixture
def temp_storage(tmp_path):
    mgr = StorageManager(base_dir=tmp_path / "snapshots")
    yield mgr
    shutil.rmtree(tmp_path, ignore_errors=True)


def test_init_and_get_project(temp_storage):
    meta = temp_storage.init_project("https://testdomain.com", depth=1)
    assert meta.canonical_domain == "testdomain.com"
    assert meta.status == SnapshotStatus.PENDING

    loaded = temp_storage.get_project(meta.project_id)
    assert loaded is not None
    assert loaded.project_id == meta.project_id
    assert loaded.original_url == "https://testdomain.com"


def test_save_and_get_file(temp_storage):
    meta = temp_storage.init_project("https://example.com")
    saved_path = temp_storage.save_file(
        meta.project_id, "css/main.css", b"body { color: red; }"
    )
    assert saved_path.exists()

    content = temp_storage.get_file(meta.project_id, "css/main.css")
    assert content == b"body { color: red; }"


def test_list_projects(temp_storage):
    p1 = temp_storage.init_project("https://site-a.com")
    p2 = temp_storage.init_project("https://site-b.com")

    projects = temp_storage.list_projects()
    assert len(projects) == 2
    ids = [p.project_id for p in projects]
    assert p1.project_id in ids
    assert p2.project_id in ids


def test_zip_archive_creation(temp_storage):
    meta = temp_storage.init_project("https://archived.org")
    temp_storage.save_file(meta.project_id, "index.html", b"<h1>Hello Archive</h1>")
    temp_storage.save_file(meta.project_id, "style.css", b"h1 { font-size: 20px; }")

    zip_path = temp_storage.create_zip_archive(meta.project_id)
    assert zip_path is not None
    assert zip_path.exists()
    assert zip_path.stat().st_size > 0


def test_delete_project(temp_storage):
    meta = temp_storage.init_project("https://temp-delete.com")
    p_id = meta.project_id
    assert temp_storage.get_project(p_id) is not None

    temp_storage.delete_project(p_id)
    assert temp_storage.get_project(p_id) is None
