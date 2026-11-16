import pytest
from unittest.mock import patch
from app.cloner.engine import WebsiteCloner
from app.storage.manager import StorageManager
from app.cloner.models import SnapshotStatus

@pytest.mark.asyncio
async def test_unreachable_homepage_is_failed_not_completed(tmp_path):
    storage=StorageManager(tmp_path)
    with patch.object(WebsiteCloner,'_crawl_pages',return_value=None):
        with pytest.raises(ValueError,match='starting page'):
            await WebsiteCloner('https://example.invalid',storage_mgr=storage).clone()
    assert storage.list_projects()[0].status==SnapshotStatus.FAILED

def test_same_url_captures_have_different_ids(tmp_path):
    storage=StorageManager(tmp_path)
    assert storage.init_project('https://example.com').project_id!=storage.init_project('https://example.com').project_id

def test_downloaded_file_cannot_escape_snapshot(tmp_path):
    with pytest.raises(ValueError,match='escapes'):
        StorageManager(tmp_path).save_file('snapshot','../../escaped',b'bad')
