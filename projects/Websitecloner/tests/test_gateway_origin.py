"""The public gateway must retain the origin used by browser asset requests."""
import asyncio
import socket
import sys
from pathlib import Path
import pytest
from aiohttp import ClientSession, web

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'tools'))
import temporary_web

@pytest.mark.asyncio
async def test_public_gateway_preserves_browser_origin(monkeypatch):
    observed=[]
    async def upstream(request):
        observed.append((request.host,request.headers.get('Referer')))
        return web.Response(text='asset')
    app=web.Application();app.router.add_get('/assets/math.js',upstream)
    runner=web.AppRunner(app);await runner.setup()
    site=web.TCPSite(runner,'127.0.0.1',0);await site.start()
    upstream_port=site._server.sockets[0].getsockname()[1]
    with socket.socket() as reserve:
        reserve.bind(('127.0.0.1',0));gateway_port=reserve.getsockname()[1]
    monkeypatch.setattr(temporary_web,'TARGETS',{'archiver':(upstream_port,gateway_port)})
    monkeypatch.setattr(temporary_web,'password',lambda:'test-gateway-password')
    task=asyncio.create_task(temporary_web.proxy('archiver'))
    try:
        import base64
        headers={'Host':'public.trycloudflare.com','Referer':'https://public.trycloudflare.com/archive/test/raw/exam.html','Authorization':'Basic '+base64.b64encode(b'admin:test-gateway-password').decode()}
        async with ClientSession() as session:
            for _ in range(50):
                try:
                    async with session.get(f'http://127.0.0.1:{gateway_port}/assets/math.js',headers=headers) as response:
                        assert response.status==200
                        assert await response.text()=='asset'
                    break
                except OSError:await asyncio.sleep(.02)
            else:pytest.fail('Gateway failed to start')
            async with session.get(f'http://127.0.0.1:{gateway_port}/assets/math.js') as response:
                assert response.status==401
        assert observed==[('public.trycloudflare.com',headers['Referer'])]
    finally:
        task.cancel()
        await asyncio.gather(task,return_exceptions=True)
        await runner.cleanup()
