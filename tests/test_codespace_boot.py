import base64
import importlib.util
import json
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location('codespace_boot', Path(__file__).resolve().parents[1]/'tools/codespace_boot.py')
boot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boot)

@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(boot.suite, 'ROOT', tmp_path)
    monkeypatch.setattr(boot.suite, 'STATE', tmp_path/'.suite')
    return tmp_path

def test_import_is_private_and_preserves_local_changes(workspace):
    payload = json.dumps({'credentials': {'vibecoder': {'OWNER_ID': '123'}}, 'files': {'mirror-leech-telegram-bot/rclone.conf': base64.b64encode(b'saved').decode()}})
    boot.import_saved_configuration(payload)
    file = workspace/'mirror-leech-telegram-bot/rclone.conf'
    assert file.read_bytes() == b'saved'
    assert file.stat().st_mode & 0o777 == 0o600
    file.write_text('local change')
    boot.import_saved_configuration(payload)
    assert file.read_text() == 'local change'

def test_import_rejects_unexpected_path_before_writing(workspace):
    with pytest.raises(ValueError, match='Unsupported'):
        boot.import_saved_configuration(json.dumps({'files': {'../escape': 'eA=='}}))
    assert not (workspace/'.suite').exists()
