#!/usr/bin/env python3
"""Temporary password-gated browser access; fixed local targets, one-hour lifetime."""
import argparse
import asyncio
import base64
import json
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import suite

TARGETS={'archiver':(8101,18101),'links-web':(8103,18103),'jellyfin':(8096,18096)}


def password():
    value=suite.credentials().get('archiver',{}).get('ADMIN_PASSWORD')
    if not value:raise ValueError('Configure the archiver admin password before exposing any service')
    return value


def allowed(header):
    try:
        scheme,encoded=header.split(' ',1)
        username,supplied=base64.b64decode(encoded,validate=True).decode().split(':',1)
        return scheme.lower()=='basic' and secrets.compare_digest(username.encode(),b'admin') and secrets.compare_digest(supplied.encode(),password().encode())
    except (ValueError,UnicodeError):return False


async def proxy(name):
    from aiohttp import web,ClientSession,ClientTimeout,WSMsgType
    target,port=TARGETS[name]
    session=ClientSession(timeout=ClientTimeout(total=None,sock_connect=10,sock_read=120))
    async def handle(request):
        if not allowed(request.headers.get('Authorization','')):
            return web.Response(status=401,headers={'WWW-Authenticate':'Basic realm="Temporary Suite Access"','Cache-Control':'no-store'})
        url=f'http://127.0.0.1:{target}'+request.raw_path
        hop={'host','connection','upgrade','keep-alive','transfer-encoding','proxy-authorization','proxy-authenticate','te','trailer','content-length'}
        headers={k:v for k,v in request.headers.items() if k.lower() not in hop}
        if name!='archiver':headers.pop('Authorization',None)
        # Preserve the browser origin for same-origin snapshot asset routing.
        headers['Host']=request.host
        try:
            if request.headers.get('Upgrade','').lower()=='websocket':
                async with session.ws_connect(url,headers=headers) as upstream:
                    downstream=web.WebSocketResponse();await downstream.prepare(request)
                    async def relay(source,dest):
                        async for message in source:
                            if message.type==WSMsgType.TEXT:await dest.send_str(message.data)
                            elif message.type==WSMsgType.BINARY:await dest.send_bytes(message.data)
                            elif message.type in (WSMsgType.CLOSE,WSMsgType.ERROR):break
                    tasks=[asyncio.create_task(relay(downstream,upstream)),asyncio.create_task(relay(upstream,downstream))]
                    done,pending=await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
                    for task in pending:task.cancel()
                    await asyncio.gather(*tasks,return_exceptions=True)
                    return downstream
            async with session.request(request.method,url,headers=headers,data=request.content.iter_chunked(65536),allow_redirects=False,auto_decompress=False) as response:
                response_headers={k:v for k,v in response.headers.items() if k.lower() not in hop}
                response_headers['Cache-Control']='private, no-store'
                result=web.StreamResponse(status=response.status,headers=response_headers)
                await result.prepare(request)
                async for chunk in response.content.iter_chunked(65536):await result.write(chunk)
                await result.write_eof();return result
        except Exception:return web.Response(status=502,text='Local service unavailable')
    app=web.Application(client_max_size=16*1024*1024);app.router.add_route('*','/{path:.*}',handle)
    runner=web.AppRunner(app,access_log=None);await runner.setup()
    await web.TCPSite(runner,'127.0.0.1',port).start()
    try:await asyncio.sleep(3600)
    finally:await runner.cleanup();await session.close()


def alive(record):
    try:
        fields=Path(f'/proc/{record["pid"]}/stat').read_text().rsplit(')',1)[1].split()
        return fields[0]!='Z' and fields[19]==record['start']
    except FileNotFoundError:return False


def record(proc):
    return {'pid':proc.pid,'start':Path(f'/proc/{proc.pid}/stat').read_text().rsplit(')',1)[1].split()[19]}


def stop():
    file=suite.STATE/'temporary-tunnels.json'
    if not file.exists():return
    values=json.loads(file.read_text())
    for value in values.values():
        for key in ('proxy','tunnel'):
            if alive(value[key]):os.killpg(value[key]['pid'],signal.SIGTERM)
    file.unlink()
    print('Temporary public links stopped')


def start():
    import urllib.request,urllib.error
    password()
    state=suite.STATE/'temporary-tunnels.json'
    if state.exists():
        previous=json.loads(state.read_text())
        if all(alive(v['proxy']) and alive(v['tunnel']) and v['expires']>time.time() for v in previous.values()):
            for name,value in previous.items():print(name,value['url'])
            return
        stop()
    binary=__import__('shutil').which('cloudflared')
    if not binary:raise ValueError('cloudflared is not installed')
    python=suite.ROOT/'projects/Websitecloner/.venv/bin/python'
    suite.STATE.mkdir(exist_ok=True,mode=0o700)
    results={}
    try:
        for name,(target,port) in TARGETS.items():
            log=suite.STATE/f'temporary-{name}.log'
            with log.open('wb') as output:
                proxy_proc=subprocess.Popen([str(python),str(Path(__file__).resolve()),'proxy',name],stdout=output,stderr=output,start_new_session=True)
            log.chmod(0o600)
            results[name]={'proxy':record(proxy_proc),'tunnel':{'pid':0,'start':''},'url':'','expires':time.time()+3600}
            for attempt in range(40):
                if proxy_proc.poll() is not None:raise RuntimeError('Password gateway failed to start')
                try:
                    urllib.request.urlopen(f'http://127.0.0.1:{port}',timeout=1)
                    raise RuntimeError('Gateway unexpectedly allowed anonymous access')
                except urllib.error.HTTPError as exc:
                    if exc.code==401:break
                    raise
                except OSError:time.sleep(.1)
            else:raise RuntimeError('Gateway readiness failed')
            tunnel_log=suite.STATE/f'cloudflare-{name}.log'
            with tunnel_log.open('wb') as output:
                tunnel=subprocess.Popen(['timeout','3600',binary,'tunnel','--no-autoupdate','--url',f'http://127.0.0.1:{port}','--protocol','http2'],stdout=output,stderr=output,start_new_session=True)
            tunnel_log.chmod(0o600);results[name]['tunnel']=record(tunnel)
            for attempt in range(80):
                if tunnel.poll() is not None:raise RuntimeError('Cloudflare tunnel failed to start')
                matches=re.findall(r'https://[a-z0-9-]+\.trycloudflare\.com',tunnel_log.read_text())
                if matches:
                    results[name]['url']=matches[-1];break
                time.sleep(.5)
            else:raise RuntimeError('Cloudflare did not provide a URL')
        suite.private_json(state,results)
    except Exception:
        suite.private_json(state,results);stop();raise
    private_file=suite.STATE/'temporary-web-password.txt'
    fd=os.open(private_file,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w') as f:f.write(password()+'\n')
    for name,value in results.items():print(name,value['url'])
    print('Expires after one hour. Username: admin. Password: .suite/temporary-web-password.txt')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=['start','stop','proxy']);parser.add_argument('name',nargs='?',choices=list(TARGETS));args=parser.parse_args()
    if args.action=='proxy':asyncio.run(proxy(args.name))
    elif args.action=='stop':stop()
    else:start()
