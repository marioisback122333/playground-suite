"""
Comprehensive test suite for VibeCoder Autonomous Coding System.
"""

import os
import shutil
import pytest
import subprocess
from pathlib import Path

from vibecoder.config import settings, WORKSPACE_ROOT, PROJECTS_DIR
from vibecoder.core.project_manager import project_manager
from vibecoder.core.engine_manager import engine_manager
from vibecoder.core import git_ops, test_runner, shell_runner
from vibecoder.telegram_bot.ui import keyboards, formatters
from vibecoder.core.engines.base import EngineResult
from vibecoder.core.test_runner import TestReport

TEST_PROJECT_NAME = "test_vibe_unit_proj"
TEST_PROJECT_PATH = PROJECTS_DIR / TEST_PROJECT_NAME

@pytest.fixture(scope="session", autouse=True)
def setup_and_teardown():
    # Setup
    if TEST_PROJECT_PATH.exists():
        shutil.rmtree(TEST_PROJECT_PATH, ignore_errors=True)
    yield
    # Teardown
    if TEST_PROJECT_PATH.exists():
        shutil.rmtree(TEST_PROJECT_PATH, ignore_errors=True)

def test_settings_manager():
    orig = settings.get("default_engine")
    settings.set("default_engine", "antigravity")
    assert settings.get("default_engine") == "antigravity"
    
    settings.set("auto_test", True)
    assert settings.get("auto_test") is True

def test_project_scaffolding_and_git():
    ok, msg, p_path = project_manager.create_project(TEST_PROJECT_NAME, template="python")
    assert ok is True
    assert Path(p_path).exists()
    assert (Path(p_path) / "main.py").exists()
    assert (Path(p_path) / "tests" / "test_main.py").exists()

    # Verify Git initialization
    assert git_ops.is_git_repo(p_path) is True
    st = git_ops.get_status(p_path)
    assert st["clean"] is True
    assert st["branch"] in ("main", "master")

def test_project_switching_and_listing():
    projects = project_manager.list_projects()
    assert len(projects) > 0
    names = [p["name"] for p in projects]
    assert TEST_PROJECT_NAME in names

    ok, msg = project_manager.set_active_project(TEST_PROJECT_NAME)
    assert ok is True
    active = project_manager.get_active_project()
    assert active["name"] == TEST_PROJECT_NAME

def test_file_reading_and_security():
    ok, content = project_manager.read_file(str(TEST_PROJECT_PATH), "main.py")
    assert ok is True
    assert "FastAPI" in content

    # Traversal security check
    ok_hack, _ = project_manager.read_file(str(TEST_PROJECT_PATH), "../../../etc/passwd")
    assert ok_hack is False

def test_git_diff_and_revert():
    # Make a modification
    test_file = TEST_PROJECT_PATH / "main.py"
    original = test_file.read_text()
    test_file.write_text(original + "\n# Test vibe modification\n")

    st = git_ops.get_status(str(TEST_PROJECT_PATH))
    assert st["clean"] is False
    assert "main.py" in st["modified"]

    diff = git_ops.get_diff(str(TEST_PROJECT_PATH))
    assert "Test vibe modification" in diff

    # Revert
    ok, rev_msg = git_ops.revert_all(str(TEST_PROJECT_PATH))
    assert ok is True
    st_after = git_ops.get_status(str(TEST_PROJECT_PATH))
    assert st_after["clean"] is True

def test_automated_test_runner():
    rep = test_runner.run_project_tests(str(TEST_PROJECT_PATH))
    assert rep.passed is True
    assert rep.runner == "pytest"

@pytest.mark.asyncio
async def test_shell_runner():
    code, out, dur = await shell_runner.execute_shell("echo hello vibecoder", cwd=str(TEST_PROJECT_PATH))
    assert code == 0
    assert "hello vibecoder" in out

def test_engine_manager_registry():
    engines = engine_manager.list_engines()
    engine_ids = [e["id"] for e in engines]
    assert "antigravity" in engine_ids
    assert "aider" in engine_ids
    assert "copilot" in engine_ids
    assert "ensemble" in engine_ids

    engine = engine_manager.get_engine("antigravity")
    assert engine.name == "antigravity"

def test_telegram_formatters_and_escaping():
    proj = {"name": "test<proj>", "files_count": 5}
    git_st = {"branch": "main", "clean": True, "summary": "Clean <branch>"}
    card = formatters.format_dashboard(proj, "Antigravity & Gemini", git_st)
    assert "&lt;proj&gt;" in card
    assert "&amp;" in card

    # Test vibe result formatter with executed_commands and accomplishments
    from vibecoder.core.engines.antigravity_engine import format_tool_command
    assert format_tool_command("run_command", {"CommandLine": "pytest -v"}) == "$ pytest -v"
    assert format_tool_command("view_file", {"AbsolutePath": "/workspace/main.py"}) == "view_file (main.py)"
    assert format_tool_command("replace_file_content", {"TargetFile": "/workspace/cli.py"}) == "edit_file (cli.py)"

    res = EngineResult(
        success=True,
        engine="Antigravity (Gemini 3.8)",
        prompt="Build feature",
        output="Done <feature>",
        modified_files=["main.py"],
        diff_stat="1 file changed, 10 insertions(+)",
        test_report=TestReport(True, "pytest", "1 passed", "OK", 0.5),
        duration=1.2,
        executed_commands=["$ pytest -v", "view_file (main.py)", "edit_file (cli.py)"]
    )
    res_card = formatters.format_vibe_result(res)
    assert "𝗩𝗶𝗯𝗲 𝗖𝗼𝗱𝗶𝗻𝗴 𝗖𝗼𝗺𝗽𝗹𝗲𝘁𝗲!" in res_card
    assert "main.py" in res_card
    assert "&lt;feature&gt;" in res_card
    assert "📋 <b>What Was Accomplished:</b>" in res_card
    assert "💻 <b>Executed Commands:</b>" in res_card
    assert "view_file (main.py)" in res_card

def test_telegram_keyboards():
    main_kb = keyboards.main_menu_keyboard()
    assert len(main_kb.inline_keyboard) >= 5

    eng_kb = keyboards.engine_selection_keyboard(engine_manager.list_engines())
    assert len(eng_kb.inline_keyboard) >= 4

    vibe_kb = keyboards.vibe_result_keyboard()
    assert any(btn.callback_data == "session_reset" for row in vibe_kb.inline_keyboard for btn in row)

@pytest.mark.asyncio
async def test_conversation_caching_and_efficiency():
    from vibecoder.core.engines.antigravity_engine import AntigravityEngine
    eng = AntigravityEngine()
    test_dir = "/tmp/dummy_project"
    assert eng.get_conversation_id(test_dir) is None
    eng._conversations[test_dir] = "dummy-conv-1234"
    assert eng.get_conversation_id(test_dir) == "dummy-conv-1234"
    eng.reset_conversation(test_dir)
    assert eng.get_conversation_id(test_dir) is None

    # Test engine_manager reset
    engine_manager.reset_conversation()

    # Test async non-blocking test runner
    report = await test_runner.async_run_project_tests(str(TEST_PROJECT_PATH))
    assert report.passed is True

def test_transport_backup_script():
    transport_sh = WORKSPACE_ROOT / "transport.sh"
    assert transport_sh.exists()
    assert os.access(str(transport_sh), os.X_OK)

    # Test backup command
    proc = subprocess.run([str(transport_sh), "backup"], capture_output=True, text=True)
    assert proc.returncode == 0
    latest = WORKSPACE_ROOT / "vibecoder_backup_latest.tar.gz"
    assert latest.exists()
    assert latest.stat().st_size > 1000

@pytest.mark.asyncio
async def test_auth_manager(monkeypatch):
    from vibecoder.core.auth_manager import auth_manager
    # Test openrouter auth check with mock
    async def mock_or():
        return {"authenticated": True, "status": "Active 🟢", "details": "Free Tier (Verified)"}
    monkeypatch.setattr(auth_manager, "check_openrouter_auth", mock_or)
    or_st = await auth_manager.check_openrouter_auth()
    assert or_st["authenticated"] is True
    assert "Free Tier" in or_st["details"]

    # Test auth keyboards
    auth_kb = keyboards.auth_menu_keyboard()
    assert len(auth_kb.inline_keyboard) >= 4
    device_kb = keyboards.copilot_device_keyboard("https://github.com/login/device")
    assert len(device_kb.inline_keyboard) >= 2

    # Test formatter
    st_dict = {
        "gemini": {"status": "Active 🟢", "details": "Ready"},
        "copilot": {"status": "Active 🟢", "details": "Auto mode"},
        "openrouter": {"status": "Active 🟢", "details": "Free Tier"}
    }
    card = formatters.format_auth_status(st_dict)
    assert "Active 🟢" in card
    assert "GitHub Copilot" in card
    assert "Google Antigravity" in card

    # Test token validation failure for empty input
    ok, err = await auth_manager.set_copilot_token("")
    assert ok is False
    ok_gem, err_gem = await auth_manager.set_gemini_auth("")
    assert ok_gem is False

def test_git_remote_and_github_sync():
    # Test setting and reading remote URL
    ok, msg = git_ops.set_remote_url(str(TEST_PROJECT_PATH), "https://github.com/mysterioussoul-level/test-repo.git")
    assert ok is True
    remote = git_ops.get_remote_url(str(TEST_PROJECT_PATH))
    assert remote == "https://github.com/mysterioussoul-level/test-repo.git"

    # Test git menu keyboard contains pull and publish buttons
    git_kb = keyboards.git_menu_keyboard()
    button_texts = [btn.text for row in git_kb.inline_keyboard for btn in row]
    assert any("Git Pull" in t for t in button_texts)
    assert any("Git Push" in t for t in button_texts)
    assert any("GitHub Publish" in t for t in button_texts)

@pytest.mark.asyncio
async def test_cloudflared_tunnel_manager():
    from vibecoder.core.tunnel_manager import tunnel_manager
    ports = tunnel_manager.get_active_ports()
    assert isinstance(ports, list)
    
    # Test PID checks
    assert tunnel_manager._is_pid_running(9999999) is False
    assert tunnel_manager._is_pid_running(os.getpid()) is True

    # Test formatter
    dummy_tunnels = [{
        "port": 8000,
        "url": "https://test-vibe.trycloudflare.com",
        "pid": 12345,
        "service": "FastAPI App",
        "started_at": 1000.0,
        "uptime": 120
    }]
    card = formatters.format_tunnels_view(dummy_tunnels, ports, "test_proj")
    assert "test-vibe.trycloudflare.com" in card
    assert "Port 8000" in card

    # Test keyboard
    kb = keyboards.tunnels_menu_keyboard(dummy_tunnels, ports)
    button_urls = [btn.url for row in kb.inline_keyboard for btn in row if btn.url]
    assert "https://test-vibe.trycloudflare.com" in button_urls
    button_callbacks = [btn.callback_data for row in kb.inline_keyboard for btn in row if btn.callback_data]
    assert "tunnel_stop:8000" in button_callbacks
    assert "tunnel_serve_project" in button_callbacks
    assert "tunnel_custom_prompt" in button_callbacks

@pytest.mark.asyncio
async def test_hosting_buttons_and_custom_port_flow():
    from vibecoder.telegram_bot.handlers.tunnel_menu import (
        tunnels_menu_handler,
        tunnel_custom_prompt_callback,
        tunnel_start_callback,
        tunnel_stop_callback
    )
    from vibecoder.telegram_bot.handlers.vibe import vibe_message_handler
    from vibecoder.config import OWNER_ID
    from unittest.mock import AsyncMock, MagicMock, patch
    import telegram

    # 1. Test /host <port> direct command
    update = MagicMock()
    update.effective_user.id = OWNER_ID
    update.callback_query = None
    mock_status = MagicMock()
    mock_status.edit_text = AsyncMock()
    update.message.reply_text = AsyncMock(return_value=mock_status)
    context = MagicMock()
    context.args = ["8080"]
    context.user_data = {}

    with patch("vibecoder.telegram_bot.handlers.tunnel_menu.tunnel_manager.start_tunnel", AsyncMock(return_value=(True, "OK", "https://mock.trycloudflare.com"))):
        await tunnels_menu_handler(update, context)
        update.message.reply_text.assert_called_once()
        mock_status.edit_text.assert_called_once()
        call_msg = mock_status.edit_text.call_args[0][0]
        assert "mock.trycloudflare.com" in call_msg
        assert "8080" in call_msg

    # 2. Test tunnels_menu_handler callback with 'Message is not modified' error handled gracefully
    query_update = MagicMock()
    query_update.effective_user.id = OWNER_ID
    query_update.callback_query = MagicMock()
    query_update.callback_query.answer = AsyncMock()
    query_update.callback_query.edit_message_text = AsyncMock(
        side_effect=telegram.error.BadRequest("Message is not modified")
    )
    context.args = []
    # Should not raise exception
    await tunnels_menu_handler(query_update, context)

    # 3. Test tunnel_custom_prompt_callback
    query_update.callback_query.edit_message_text = AsyncMock()
    await tunnel_custom_prompt_callback(query_update, context)
    assert context.user_data.get("pending_action") == "host_custom_port"
    query_update.callback_query.edit_message_text.assert_called_once()
    assert "Host Custom" in query_update.callback_query.edit_message_text.call_args[0][0]

    # 4. Test vibe_message_handler handling host_custom_port
    vibe_update = MagicMock()
    vibe_update.effective_user.id = OWNER_ID
    vibe_update.message.text = "8000"
    vibe_status = MagicMock()
    vibe_status.edit_text = AsyncMock()
    vibe_update.message.reply_text = AsyncMock(return_value=vibe_status)
    context.user_data["pending_action"] = "host_custom_port"

    with patch("vibecoder.core.tunnel_manager.tunnel_manager.start_tunnel", AsyncMock(return_value=(True, "OK", "https://custom.trycloudflare.com"))):
        await vibe_message_handler(vibe_update, context)
        assert context.user_data.get("pending_action") is None
        vibe_status.edit_text.assert_called_once()
        assert "custom.trycloudflare.com" in vibe_status.edit_text.call_args[0][0]

def test_process_manager_detection_and_env():
    from vibecoder.core.process_manager import process_manager
    # Create sample bot script and sample.env in TEST_PROJECT_PATH
    bot_file = TEST_PROJECT_PATH / "sample_bot.py"
    bot_file.write_text(
        "import os\n"
        "token = os.getenv('SAMPLE_BOT_TOKEN')\n"
        "api_key = os.environ.get('SAMPLE_API_KEY')\n"
        "print('Bot running with', token)\n"
    )

    sample_env = TEST_PROJECT_PATH / ".env.example"
    sample_env.write_text("SAMPLE_BOT_TOKEN=your_token_here\nSAMPLE_API_KEY=xxx\n")

    # Detect entrypoints
    entries = process_manager.detect_entrypoints(str(TEST_PROJECT_PATH))
    assert "sample_bot.py" in entries

    # Detect missing configs
    missing = process_manager.detect_required_configs(str(TEST_PROJECT_PATH), "sample_bot.py")
    assert "SAMPLE_BOT_TOKEN" in missing
    assert "SAMPLE_API_KEY" in missing

    # Save a config variable into .env
    process_manager.save_config_var(str(TEST_PROJECT_PATH), "SAMPLE_BOT_TOKEN", "secret_12345")
    env_vars = process_manager.read_env_vars(str(TEST_PROJECT_PATH))
    assert env_vars.get("SAMPLE_BOT_TOKEN") == "secret_12345"

    # Missing should now only have SAMPLE_API_KEY
    missing_after = process_manager.detect_required_configs(str(TEST_PROJECT_PATH), "sample_bot.py")
    assert "SAMPLE_BOT_TOKEN" not in missing_after
    assert "SAMPLE_API_KEY" in missing_after

def test_process_manager_lifecycle():
    import time
    from vibecoder.core.process_manager import process_manager
    # Create a simple continuous background worker
    worker_file = TEST_PROJECT_PATH / "continuous_worker.py"
    worker_file.write_text(
        "import time, sys\n"
        "print('Worker started', flush=True)\n"
        "while True:\n"
        "    time.sleep(1)\n"
    )

    # Start bot
    ok, msg, info = process_manager.start_bot(str(TEST_PROJECT_PATH), "continuous_worker.py")
    assert ok is True
    assert info is not None
    assert info.pid is not None
    assert info.status == "RUNNING"
    assert process_manager._is_pid_alive(info.pid) is True

    # List bots
    bots = process_manager.list_bots()
    matching = [b for b in bots if b["id"] == info.id]
    assert len(matching) == 1
    assert matching[0]["status"] == "RUNNING"

    # Read logs
    time.sleep(1.2)
    logs = process_manager.get_logs(info.id)
    assert "Worker started" in logs

    # Stop bot
    stop_ok, stop_msg = process_manager.stop_bot(info.id)
    assert stop_ok is True
    assert info.stopped_by_user is True

def test_bot_ui_and_keyboards():
    dummy_bots = [{
        "id": "test_proj_bot_py",
        "name": "test_proj (bot.py)",
        "status": "RUNNING",
        "pid": 5555,
        "uptime_seconds": 150,
        "restarts": 0
    }]
    candidates = ["bot.py", "main.py"]
    view = formatters.format_bots_view(dummy_bots, candidates, "test_proj")
    assert "test_proj (bot.py)" in view
    assert "PID: <code>5555</code>" in view
    assert "bot.py" in view

    kb = keyboards.bots_menu_keyboard(dummy_bots, candidates)
    callbacks = [btn.callback_data for row in kb.inline_keyboard for btn in row if btn.callback_data]
    assert "bot_logs:test_proj_bot_py" in callbacks
    assert "bot_stop:test_proj_bot_py" in callbacks
    assert "bot_run:bot.py" in callbacks

    # Check main menu keyboard has bots button
    main_kb = keyboards.main_menu_keyboard()
    main_cbs = [btn.callback_data for row in main_kb.inline_keyboard for btn in row if btn.callback_data]
    assert "menu_bots" in main_cbs

@pytest.mark.asyncio
async def test_bot_interactive_config_flow():
    from vibecoder.telegram_bot.handlers.bot_runner import handle_bot_config_input
    from vibecoder.core.process_manager import process_manager
    from unittest.mock import AsyncMock, MagicMock

    # Create dummy script
    worker_script = TEST_PROJECT_PATH / "configured_bot.py"
    worker_script.write_text(
        "import os\n"
        "t = os.getenv('SUPER_TOKEN')\n"
        "print('Super bot running with', t)\n"
    )

    # Mock Telegram Update and Context
    update = MagicMock()
    update.message = MagicMock()
    update.message.reply_text = AsyncMock()

    context = MagicMock()
    context.user_data = {
        "pending_bot_config": {
            "project_path": str(TEST_PROJECT_PATH),
            "project_name": TEST_PROJECT_NAME,
            "entrypoint": "configured_bot.py",
            "missing": ["SUPER_TOKEN", "OTHER_KEY"],
            "idx": 0
        }
    }

    # Step 1: User provides SUPER_TOKEN
    handled = await handle_bot_config_input(update, context, "secret_value_999")
    assert handled is True
    assert context.user_data["pending_bot_config"]["idx"] == 1
    # Check that .env was written
    env = process_manager.read_env_vars(str(TEST_PROJECT_PATH))
    assert env.get("SUPER_TOKEN") == "secret_value_999"

    # Step 2: User skips OTHER_KEY
    handled2 = await handle_bot_config_input(update, context, "/skip")
    assert handled2 is True
    # pending_bot_config should now be cleared
    assert "pending_bot_config" not in context.user_data

    # Cleanup bot if it started
    b_id = f"{TEST_PROJECT_NAME}_configured_bot_py"
    process_manager.stop_bot(b_id)

def test_credit_optimizer_classification_and_savings():
    from vibecoder.core.credit_optimizer import credit_optimizer

    # Test question vs edit classification
    q_res = credit_optimizer.classify_prompt("Explain how the database connection pooling works?")
    assert q_res["is_question"] is True
    assert q_res["requires_code_edit"] is False

    edit_res = credit_optimizer.classify_prompt("Add a new POST /api/register endpoint in main.py")
    assert edit_res["is_question"] is False
    assert edit_res["requires_code_edit"] is True

    # Test traceback compression
    dummy_pytest_out = (
        "============================= test session starts ==============================\n"
        "rootdir: /workspaces/playground\n"
        "collected 15 items\n\n"
        "tests/test_api.py ...F...\n\n"
        "=================================== FAILURES ===================================\n"
        "________________________________ test_register _________________________________\n"
        "Traceback (most recent call last):\n"
        "  File '/workspaces/playground/tests/test_api.py', line 24, in test_register\n"
        "    assert response.status_code == 200\n"
        "E   AssertionError: assert 404 == 200\n"
        "=========================== short test summary info ============================\n"
        "FAILED tests/test_api.py::test_register - AssertionError: assert 404 == 200\n"
        "1 failed, 14 passed in 0.45s\n"
    )
    compressed = credit_optimizer.compress_test_error(dummy_pytest_out)
    assert "AssertionError" in compressed
    assert "test_register" in compressed
    assert len(compressed) <= len(dummy_pytest_out)

    # Test usage recording
    credit_optimizer.record_usage("gemini", "dummy prompt", "dummy output", 1.5, is_resumed=True, tokens_saved=400)
    stats = credit_optimizer.get_stats()
    assert stats["total_requests"] > 0
    assert stats["tokens_saved"] >= 1200  # 400 + 800 for resumed

def test_credit_usage_dashboard():
    from vibecoder.core.credit_optimizer import credit_optimizer
    dashboard = credit_optimizer.format_usage_dashboard()
    assert "Credit & Model Efficiency Monitor" in dashboard
    assert "Google Antigravity" in dashboard
    assert "Tokens Saved" in dashboard

    # Test usage menu keyboard
    from vibecoder.telegram_bot.ui.keyboards import usage_menu_keyboard
    kb = usage_menu_keyboard()
    cbs = [btn.callback_data for row in kb.inline_keyboard for btn in row if btn.callback_data]
    assert "menu_usage" in cbs
    assert "session_reset" in cbs

@pytest.mark.asyncio
async def test_stop_controls_and_task_cancellation():
    from vibecoder.telegram_bot.handlers.stop_menu import format_stop_center, stop_center_keyboard, stop_command_handler
    from vibecoder.telegram_bot.handlers.vibe import vibe_stop_active_callback
    from unittest.mock import AsyncMock, MagicMock
    import asyncio

    # 1. Test format_stop_center with 0 items
    text_empty = format_stop_center([], [])
    assert "All Clear" in text_empty

    # 2. Test format_stop_center with active bots and tunnels
    dummy_bots = [{"id": "b1", "name": "WorkerBot", "pid": 1111, "uptime_seconds": 120}]
    dummy_tunnels = [{"port": 8000, "url": "https://test.trycloudflare.com"}]
    text_active = format_stop_center(dummy_bots, dummy_tunnels)
    assert "WorkerBot" in text_active
    assert "Port 8000" in text_active

    kb = stop_center_keyboard(dummy_bots, dummy_tunnels)
    cbs = [btn.callback_data for row in kb.inline_keyboard for btn in row if btn.callback_data]
    assert "stop_svc:bot:b1" in cbs
    assert "stop_svc:tunnel:8000" in cbs
    assert "stop_svc:all" in cbs

    from vibecoder.config import OWNER_ID

    # 3. Test stopping active vibe task via stop_command_handler
    async def dummy_work():
        await asyncio.sleep(5.0)

    task = asyncio.create_task(dummy_work())
    update = MagicMock()
    update.effective_user.id = OWNER_ID
    update.callback_query = None
    update.message = MagicMock()
    update.effective_chat = MagicMock()
    update.effective_chat.send_message = AsyncMock()
    update.message.reply_text = AsyncMock()
    context = MagicMock()
    context.user_data = {"active_vibe_task": task}
    context.args = []

    await stop_command_handler(update, context)
    await asyncio.sleep(0)
    assert task.cancelled() is True
    update.effective_chat.send_message.assert_called_once()
    call_args = update.effective_chat.send_message.call_args[0][0]
    assert "Vibe Coding Task Stopped" in call_args

    # 4. Test vibe_stop_active_callback resilience when query.answer raises 'Query is too old'
    import telegram
    task2 = asyncio.create_task(dummy_work())
    query_update = MagicMock()
    query_update.effective_user.id = OWNER_ID
    query_update.effective_chat = MagicMock()
    query_update.effective_chat.send_message = AsyncMock()
    query_update.callback_query = MagicMock()
    query_update.callback_query.from_user.id = OWNER_ID
    query_update.callback_query.answer = AsyncMock(
        side_effect=telegram.error.BadRequest("Query is too old and response timeout expired or query id is invalid")
    )
    query_update.callback_query.edit_message_text = AsyncMock()
    context2 = MagicMock()
    context2.user_data = {"active_vibe_task": task2}

    await vibe_stop_active_callback(query_update, context2)
    await asyncio.sleep(0)
    # Even though query.answer raised "Query is too old", the task MUST be cancelled and stopped!
    assert task2.cancelled() is True
    query_update.callback_query.edit_message_text.assert_called_once()
    cb_msg = query_update.callback_query.edit_message_text.call_args[0][0]
    assert "Vibe Coding Stopped by User" in cb_msg

@pytest.mark.asyncio
async def test_vibe_message_handler_execution():
    from vibecoder.telegram_bot.handlers.vibe import vibe_message_handler
    from vibecoder.core.engines.base import EngineResult
    from vibecoder.config import OWNER_ID
    from unittest.mock import AsyncMock, MagicMock, patch

    update = MagicMock()
    update.effective_user.id = OWNER_ID
    update.message.text = "Add a test function to main.py"
    
    mock_status_msg = MagicMock()
    mock_status_msg.edit_text = AsyncMock()
    update.message.reply_text = AsyncMock(return_value=mock_status_msg)

    context = MagicMock()
    context.user_data = {}

    dummy_result = EngineResult(
        success=True,
        engine="antigravity",
        prompt="Add a test function to main.py",
        output="Done!",
        duration=1.2
    )

    with patch("vibecoder.telegram_bot.handlers.vibe.engine_manager.run_vibe", AsyncMock(return_value=dummy_result)):
        await vibe_message_handler(update, context)

    # Verify initial reply with status card was sent with stop keyboard
    update.message.reply_text.assert_called_once()
    assert update.message.reply_text.call_args.kwargs.get("reply_markup") is not None
    # Verify final result was edited into status message
    mock_status_msg.edit_text.assert_called()

def test_experience_memory_crud_and_retrieval(tmp_path):
    from vibecoder.core.self_improvement.memory import ExperienceMemory
    mem = ExperienceMemory(memory_dir=tmp_path / "memory")
    
    # 1. Test adding a lesson
    lesson = mem.add_lesson(
        rule="When writing async tests, always decorate with @pytest.mark.asyncio",
        category="testing",
        triggers=["pytest", "async", "asyncio"],
        source="user_rule",
        confidence=0.9
    )
    assert lesson.id is not None
    assert lesson.confidence == 0.9

    # 2. Test retrieval matching keywords
    matched = mem.find_relevant_lessons("Need to write an async test suite for the server")
    assert len(matched) >= 1
    assert any("pytest.mark.asyncio" in l.rule for l in matched)

    # 3. Test prompt formatting
    guide = mem.format_guidelines_for_prompt(matched)
    assert "DYNAMIC EXPERIENCE GUARDRAILS" in guide
    assert "TESTING" in guide

    # 4. Test outcome reinforcement
    mem.record_outcome([lesson.id], success=True)
    updated = [l for l in mem.list_all_lessons() if l.id == lesson.id][0]
    assert updated.times_succeeded == 1
    assert updated.confidence > 0.9

    # 5. Test stats
    stats = mem.get_stats()
    assert stats["total_lessons"] >= 1
    assert stats["total_succeeded"] >= 1

def test_context_compactor_pruning():
    from vibecoder.core.self_improvement.compactor import context_compactor
    
    # 1. Strip ANSI escape characters
    ansi_str = "\x1b[32mSUCCESS\x1b[0m: All tests passed"
    assert context_compactor.strip_ansi(ansi_str) == "SUCCESS: All tests passed"

    # 2. Compress long tracebacks
    long_trace = (
        "Traceback (most recent call last):\n"
        + "".join([f"  File \"/site-packages/_pytest/runner.py\", line {i}\n    runner.call()\n" for i in range(30)])
        + "  File \"/workspaces/app/main.py\", line 45, in test_api\n"
        + "    assert response.status_code == 200\n"
        + "AssertionError: Expected 200, got 500\n"
    )
    compressed = context_compactor.compress_traceback(long_trace, max_lines=10)
    assert "AssertionError: Expected 200, got 500" in compressed
    assert "main.py" in compressed
    assert len(compressed) < len(long_trace)
    saved = context_compactor.estimate_tokens_saved(long_trace, compressed)
    assert saved > 10

def test_surgical_patcher_and_ast_guard(tmp_path):
    from vibecoder.core.self_improvement.patcher import surgical_patcher
    
    # 1. AST Python syntax validation
    valid_py = "def hello():\n    return 'world'\n"
    ok, err = surgical_patcher.validate_syntax("hello.py", valid_py)
    assert ok is True
    assert err is None

    broken_py = "def broken(:\n    pass\n"
    ok, err = surgical_patcher.validate_syntax("broken.py", broken_py)
    assert ok is False
    assert "SyntaxError" in err

    # 2. Surgical block replacement with fuzzy whitespace resilience
    content = "line 1\n    x = 10  \n    y = 20\nline 4\n"
    target = "    x = 10\n    y = 20\n"
    repl = "    x = 100\n    y = 200\n"
    success, updated, method = surgical_patcher.replace_block(content, target, repl, fuzzy=True)
    assert success is True
    assert "x = 100" in updated
    assert "line 1" in updated
    assert "line 4" in updated

    # 3. Apply patch safely with file write and AST check
    py_file = tmp_path / "sample.py"
    py_file.write_text("def calc(a, b):\n    return a + b\n")
    p_ok, p_msg = surgical_patcher.apply_patch_safely(
        str(py_file),
        "    return a + b\n",
        "    result = a + b\n    return result\n"
    )
    assert p_ok is True
    assert "result = a + b" in py_file.read_text()

def test_self_reflector_synthesis():
    from vibecoder.core.self_improvement.reflector import self_reflector
    
    sample_error = "ImportError: cannot import name 'FastAPI' from 'fastapi'"
    extracted = self_reflector._synthesize_lesson_from_error("setup api", sample_error, ["app.py"])
    assert extracted is not None
    assert "FastAPI" in extracted["rule"]
    assert extracted["category"] == "syntax"

    # Test full trajectory reflection
    report = self_reflector.reflect_on_trajectory(
        prompt="Setup FastAPI",
        project_dir="/tmp",
        success=True,
        iterations=2,
        modified_files=["app.py"],
        executed_commands=["$ pytest"],
        error_history=[sample_error]
    )
    assert report.success is True
    assert report.iterations == 2
    assert len(report.new_lessons_learned) >= 1

@pytest.mark.asyncio
async def test_self_evolver_benchmarks():
    from vibecoder.core.self_improvement.evolver import self_evolver
    
    report = await self_evolver.run_evolution_benchmark()
    assert report.total_tasks >= 4
    assert report.passed_tasks >= 4
    assert report.efficiency_score >= 80.0
    assert len(report.task_results) >= 4

def test_telegram_self_improvement_ui():
    from vibecoder.telegram_bot.ui import formatters, keyboards
    from vibecoder.core.self_improvement.memory import experience_memory
    
    stats = experience_memory.get_stats()
    dash = formatters.format_self_improvement_dashboard(stats, "test_proj")
    assert "Total Learned Rules" in dash
    assert "Surgical Patcher" in dash

    rules_view = formatters.format_rules_view(experience_memory.list_all_lessons())
    assert "dynamically injected" in rules_view
    assert "EFFICIENCY" in rules_view

    mem_kb = keyboards.self_improvement_keyboard()
    assert len(mem_kb.inline_keyboard) >= 3

    main_kb = keyboards.main_menu_keyboard()
    # Check that menu_memory callback is present in main keyboard
    buttons_flat = [b for row in main_kb.inline_keyboard for b in row]
    assert any(b.callback_data == "menu_memory" for b in buttons_flat)







