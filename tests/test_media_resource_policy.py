import ast
import importlib.util
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock
import pytest
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('resource_policy',ROOT/'mirror-leech-telegram-bot/bot/helper/ext_utils/resource_policy.py')
policy=importlib.util.module_from_spec(spec);spec.loader.exec_module(policy)

@pytest.mark.parametrize('dl,up,state,total,per,expected',[(0,3,'dl',3,1,True),(2,1,'up',3,2,True),(0,1,'dl',3,1,False),(1,0,'dl',3,1,True),(10,0,'dl',0,0,False)])
def test_queue_respects_total_even_when_state_has_room(dl,up,state,total,per,expected):
    assert policy.queue_is_full(dl,up,state,total,per)==expected

def test_disk_budget_includes_download_and_reserve():
    assert policy.required_free_gb(2,3*1024**3)==5
    assert policy.required_free_gb(2,-1)==2

@pytest.mark.asyncio
@pytest.mark.parametrize('cleanup',[False,True])
async def test_restart_cleanup_requires_explicit_opt_in(cleanup):
    path=ROOT/'mirror-leech-telegram-bot/bot/helper/ext_utils/files_utils.py'
    tree=ast.parse(path.read_text());function=next(node for node in tree.body if isinstance(node,ast.AsyncFunctionDef) and node.name=='prepare_download_directory')
    clean = AsyncMock()
    pause = AsyncMock()
    clean_staging = AsyncMock()
    clean_staging_transfers = AsyncMock()
    env = {
        "Config": NS(CLEAN_DOWNLOADS_ON_START=cleanup),
        "clean_all": clean,
        "clean_stale_staging": clean_staging,
        "remove_stale_backend_transfers": clean_staging_transfers,
        "TorrentManager": NS(pause_all=pause),
        "aiomakedirs": AsyncMock(),
        "DOWNLOAD_DIR": "/tmp/test",
        "LOGGER": NS(info=lambda *a: None),
    }
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), "exec"), env)
    await env["prepare_download_directory"]()
    assert clean.await_count == int(cleanup)
    assert pause.await_count == int(not cleanup)
    assert clean_staging.await_count == int(not cleanup)
    assert clean_staging_transfers.await_count == int(not cleanup)


def test_explicit_token_cannot_be_replaced_by_old_token_file():
    path=ROOT/'mirror-leech-telegram-bot/bot/core/config_manager.py'
    tree=ast.parse(path.read_text())
    cls=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=='Config')
    method=next(node for node in cls.body if isinstance(node,ast.FunctionDef) and node.name=='_load_bot_token_file')
    model=ast.ClassDef(name='Config',bases=[],keywords=[],body=[method],decorator_list=[])
    env={}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[model],type_ignores=[])),str(path),'exec'),env)
    env['Config'].BOT_TOKEN='explicit-token'
    env['Config']._load_bot_token_file()  # Must not reach any filesystem globals.
    assert env['Config'].BOT_TOKEN=='explicit-token'
