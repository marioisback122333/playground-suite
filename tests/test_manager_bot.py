import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock
import pytest

spec=importlib.util.spec_from_file_location('manager_bot',Path(__file__).resolve().parents[1]/'tools/manager_bot.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

@pytest.fixture
def state(tmp_path,monkeypatch):
    monkeypatch.setattr(m.suite,'STATE',tmp_path)
    m.suite.private_json(tmp_path/'credentials.json',{'vibecoder':{'OWNER_ID':'123','VIBE_BOT_TOKEN':'private-test-token'},'demo':{}})
    return tmp_path

def update(delete=None,chat='private',actor=123):
    return NS(effective_user=NS(id=actor),effective_chat=NS(type=chat),effective_message=NS(text='new-private-value',document=None,delete=delete or AsyncMock()))

def test_owner_only_private_chat(state):
    assert m.authorized(update())
    assert not m.authorized(update(actor=456))
    assert not m.authorized(update(chat='group'))

def test_logs_redact_saved_keys_and_patterns(state):
    assert 'private-test-token' not in m.redact('token private-test-token')
    assert 'sensitive-value' not in m.redact('password=sensitive-value')

@pytest.mark.asyncio
async def test_deletion_failure_blocks_save(state):
    context=NS(user_data={'manager_pending':('vibecoder','GEMINI_API_KEY',m.time.time()+120)},bot=NS(send_message=AsyncMock()))
    await m.credential_input(update(delete=AsyncMock(side_effect=RuntimeError())),context)
    assert 'GEMINI_API_KEY' not in m.suite.credentials()['vibecoder']

@pytest.mark.asyncio
async def test_successful_save_deletes_input_and_does_not_echo_secret(state):
    context=NS(user_data={'manager_pending':('vibecoder','GEMINI_API_KEY',m.time.time()+120)},bot=NS(send_message=AsyncMock()))
    event=update()
    await m.credential_input(event,context)
    event.effective_message.delete.assert_awaited_once()
    assert m.suite.credentials()['vibecoder']['GEMINI_API_KEY']=='new-private-value'
    assert 'new-private-value' not in str(context.bot.send_message.call_args_list)
    import sqlite3
    with sqlite3.connect(state/'manager-audit.sqlite') as db:
        assert 'new-private-value' not in str(db.execute('select * from events').fetchall())
