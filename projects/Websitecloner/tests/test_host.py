import pytest
from app.storage.manager import StorageManager
from app.host.controller import HostController


@pytest.fixture
def host_setup(tmp_path):
    mgr = StorageManager(base_dir=tmp_path / "snapshots")
    ctrl = HostController(storage_mgr=mgr)
    return mgr, ctrl


@pytest.mark.asyncio
async def test_toggle_hosting(host_setup):
    mgr, ctrl = host_setup
    meta = mgr.init_project("https://hostme.com")
    mgr.save_file(meta.project_id, "index.html", b"<h1>Hosted!</h1>")

    # 1. Start hosting
    success, is_hosted, url = await ctrl.toggle_hosting(meta.project_id)
    assert success is True
    assert is_hosted is True
    assert f"/archive/{meta.project_id}/raw/index.html" in url

    # Verify storage record updated
    updated = mgr.get_project(meta.project_id)
    assert updated.is_hosted is True

    # 2. Stop hosting
    success, is_hosted, msg = await ctrl.toggle_hosting(meta.project_id)
    assert success is True
    assert is_hosted is False

    updated2 = mgr.get_project(meta.project_id)
    assert updated2.is_hosted is False
