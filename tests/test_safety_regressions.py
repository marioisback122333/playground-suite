"""Regression checks that use temporary projects rather than live bot state."""

import json
import importlib.util
from pathlib import Path

import pytest

from vibecoder.core import test_runner
from vibecoder.core.project_manager import project_manager
from vibecoder.core.self_improvement.patcher import SurgicalPatcher
from vibecoder.telegram_bot.ui.formatters import format_test_report_view


def test_file_access_rejects_sibling_prefix_and_symlink(tmp_path):
    project = tmp_path / "app"
    sibling = tmp_path / "app-private"
    project.mkdir()
    sibling.mkdir()
    (sibling / "secret.txt").write_text("private")
    (project / "link").symlink_to(sibling, target_is_directory=True)
    for name in ("../app-private/secret.txt", "link/secret.txt"):
        ok, _ = project_manager.read_file(str(project), name)
        assert not ok


def test_file_read_is_bounded(tmp_path):
    (tmp_path / "large.txt").write_text("a" * 100)
    ok, content = project_manager.read_file(str(tmp_path), "large.txt", max_bytes=5)
    assert ok
    assert content.startswith("aaaaa\n")
    assert "Truncated" in content


@pytest.mark.parametrize("content,target", [
    ("x = 1\nx = 1\n", "x = 1"),
    ("x = 1  \nx = 1  \n", "x = 1\n"),
])
def test_ambiguous_patch_does_not_change_content(content, target):
    ok, updated, reason = SurgicalPatcher().replace_block(content, target, "x = 2")
    assert not ok
    assert updated == content
    assert reason.startswith("ambiguous_")


def test_silent_compiler_failure_is_failure(tmp_path, monkeypatch):
    (tmp_path / "main.py").write_text("x = 1")
    monkeypatch.setattr(test_runner, "run_cmd", lambda *a, **kw: (1, ""))
    report = test_runner.run_project_tests(str(tmp_path))
    assert report.passed is False
    assert report.status == "failed"


def test_empty_project_is_unverified(tmp_path):
    report = test_runner.run_project_tests(str(tmp_path))
    assert report.passed is False
    assert report.to_dict()["status"] == "unverified"
    assert "Unverified" in format_test_report_view(report, "empty")


def test_compilation_is_labelled_separately_from_tests(tmp_path, monkeypatch):
    (tmp_path / "main.py").write_text("x = 1")
    monkeypatch.setattr(test_runner, "run_cmd", lambda *a, **kw: (0, ""))
    report = test_runner.run_project_tests(str(tmp_path))
    assert report.status == "syntax_only"
    assert "Syntax checked only" in format_test_report_view(report, "python")


def test_npm_detection_uses_scripts_not_arbitrary_test_key(tmp_path, monkeypatch):
    (tmp_path / "package.json").write_text(json.dumps({"test": "metadata"}))
    def unexpected_command(*args, **kwargs):
        pytest.fail("A metadata field must not trigger npm test")
    monkeypatch.setattr(test_runner, "run_cmd", unexpected_command)
    assert test_runner.run_project_tests(str(tmp_path)).status == "unverified"


def test_invalid_package_json_is_reported(tmp_path):
    (tmp_path / "package.json").write_text("{")
    report = test_runner.run_project_tests(str(tmp_path))
    assert not report.passed
    assert report.summary == "Invalid package.json"


def test_jellyfin_refresh_uses_header_not_url(monkeypatch):
    source = Path(__file__).resolve().parents[1] / "scripts" / "storage_manager.py"
    spec = importlib.util.spec_from_file_location("storage_manager_under_test", source)
    manager = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(manager)
    monkeypatch.setattr(manager, "JELLYFIN_API_KEY", "test-only-key")
    requests = []
    class Response:
        status = 204
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
    def capture(request, **kwargs):
        requests.append(request)
        return Response()
    monkeypatch.setattr(manager.urllib.request, "urlopen", capture)
    manager.notify_jellyfin_refresh()
    assert len(requests) == 1
    assert "test-only-key" not in requests[0].full_url
    assert requests[0].get_header("X-emby-token") == "test-only-key"
    monkeypatch.setattr(manager, "JELLYFIN_API_KEY", "")
    manager.notify_jellyfin_refresh()
    assert len(requests) == 1


@pytest.mark.asyncio
async def test_migration_menu_uses_encrypted_terminal_flow(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from vibecoder.telegram_bot.handlers import backup
    query = SimpleNamespace(answer=AsyncMock(), edit_message_text=AsyncMock())
    update = SimpleNamespace(effective_user=SimpleNamespace(id=123), callback_query=query)
    monkeypatch.setattr(backup, 'is_authorized', lambda user_id: True)
    await backup.send_backup_document_callback(update, None)
    text = query.edit_message_text.call_args.args[0]
    assert 'playground-migration.enc' in text
    assert 'tar -xzf' not in text
    monkeypatch.setattr(backup, 'is_authorized', lambda user_id: False)
    query.edit_message_text.reset_mock()
    await backup.sync_github_callback(update, None)
    query.edit_message_text.assert_not_called()
