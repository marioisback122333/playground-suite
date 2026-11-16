"""Check startup policy without importing or starting the live media bot."""
import ast
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest

@pytest.mark.asyncio
@pytest.mark.parametrize('cached', [False, True])
async def test_startup_replaces_default_password_and_public_binding(cached):
    path=Path(__file__).resolve().parents[1]/'mirror-leech-telegram-bot/bot/core/startup.py'
    tree=ast.parse(path.read_text())
    function=next(n for n in tree.body if isinstance(n,ast.AsyncFunctionDef) and n.name=='update_qb_options')
    app=SimpleNamespace(preferences=AsyncMock(return_value={'listen_port':6881}),set_preferences=AsyncMock())
    options={'web_ui_password':'old-shared-value','web_ui_address':'*'} if cached else {}
    env={'LOGGER':SimpleNamespace(info=lambda *args:None),'qbit_options':options,'TorrentManager':SimpleNamespace(qbittorrent=SimpleNamespace(app=app)), 'environ':{},'token_urlsafe':lambda size:'unique-test-password'}
    exec(compile(ast.Module(body=[function],type_ignores=[]),str(path),'exec'),env)
    await env['update_qb_options']()
    applied=app.set_preferences.call_args.args[0]
    assert applied['web_ui_password']=='unique-test-password'
    assert applied['web_ui_address']=='127.0.0.1'


@pytest.mark.asyncio
@pytest.mark.parametrize('proxy', [{}, None, {'scheme':'socks5','hostname':'127.0.0.1','port':1080}])
async def test_telegram_clients_normalize_empty_proxy(proxy):
    from asyncio import Lock
    from unittest.mock import Mock
    path=Path(__file__).resolve().parents[1]/'mirror-leech-telegram-bot/bot/core/telegram_manager.py'
    tree=ast.parse(path.read_text())
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='TgClient')
    client=SimpleNamespace(start=AsyncMock(),me=SimpleNamespace(username='testbot',is_premium=False))
    factory=Mock(return_value=client)
    env={'Lock':Lock,'Client':factory,'LOGGER':SimpleNamespace(info=lambda *a:None,error=lambda *a:None),
         'Config':SimpleNamespace(BOT_TOKEN='test:placeholder',TELEGRAM_API=1,TELEGRAM_HASH='test',TG_PROXY=proxy,USER_SESSION_STRING='test-session'),
         'enums':SimpleNamespace(ParseMode=SimpleNamespace(HTML='html')),'LinkPreviewOptions':lambda **kwargs:None}
    exec(compile(ast.Module(body=[cls],type_ignores=[]),str(path),'exec'),env)
    await env['TgClient'].start_bot()
    await env['TgClient'].start_user()
    assert len(factory.call_args_list)==2
    for call in factory.call_args_list:
        assert call.kwargs['proxy']==(proxy or None)
