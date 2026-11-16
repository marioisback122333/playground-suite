#!/usr/bin/env python3
"""Portable setup and encrypted migration for the Playground suite (stdlib only)."""
import argparse
import ast
import getpass
import hashlib
import hmac
import io
import json
import os
from pathlib import Path
import shutil
import signal
import secrets
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / '.suite'
# name: directory, requirements file, launch arguments, port, required credentials
SERVICES = {
 'manager': ('.','requirements.txt',['-m','tools.manager_bot'],None,['TELEGRAM_BOT_TOKEN','OWNER_ID']),
 'vibecoder': ('.', 'requirements.txt', ['-m','vibecoder.telegram_bot.bot'], None, ['VIBE_BOT_TOKEN','OWNER_ID']),
 'archiver': ('projects/Websitecloner','requirements.txt',['-m','uvicorn','app.web.server:app','--host','127.0.0.1','--port','8101'],8101,[]),
 'archiver-bot': ('projects/Websitecloner','requirements.txt',['-m','app.bot.runner'],None,['TELEGRAM_BOT_TOKEN']),
 'arcade': ('projects/Chromewebsite',None,['-m','http.server','8102','--bind','127.0.0.1'],8102,[]),
 'forwarder': ('projects/Googletransfer','requirements.txt',['telegram_forwarder.py'],None,['TELEGRAM_BOT_TOKEN','TELEGRAM_API_ID','TELEGRAM_API_HASH']),
 'links-web': ('projects/Bypass-link-bot','requirements.txt',['-m','uvicorn','bypass_link_bot.web:app','--host','127.0.0.1','--port','8103'],8103,[]),
 'links-bot': ('projects/Bypass-link-bot','requirements.txt',['-m','bypass_link_bot.bot'],None,['TELEGRAM_BOT_TOKEN']),
 'osint-bot': ('projects/Osint','requirements.txt',['bot.py'],None,['TELEGRAM_BOT_TOKEN']),
 'animal-api': ('projects/Osint','requirements.txt',['-m','uvicorn','animal_tinder.web:app','--host','127.0.0.1','--port','8104'],8104,[]),
 'animal-web': ('projects/Animal-tinder-web-app',None,['npm','run','preview','--','--host','127.0.0.1','--port','8105','--strictPort'],8105,[]),
 'demo': ('projects/e2e_vibe_demo','requirements.txt',['-m','uvicorn','main:app','--host','127.0.0.1','--port','8106'],8106,[]),
 'media': ('mirror-leech-telegram-bot',None,[],8096,['BOT_TOKEN','OWNER_ID','TELEGRAM_API','TELEGRAM_HASH']),
}

def run(args, **kwargs):
    subprocess.run([str(a) for a in args], check=True, **kwargs)

def private_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path)+'.tmp', os.O_WRONLY|os.O_CREAT|os.O_TRUNC, 0o600)
    with os.fdopen(fd,'w') as f:
        json.dump(data,f,indent=2)
    os.replace(str(path)+'.tmp',path)
    path.chmod(0o600)

def credentials():
    file = STATE/'credentials.json'
    return json.loads(file.read_text()) if file.exists() else {}

def literal_config(path):
    """Read legacy Python constants without executing configuration code."""
    result = {}
    if not path.exists(): return result
    for node in ast.parse(path.read_text()).body:
        if isinstance(node,ast.Assign):
            for target in node.targets:
                if isinstance(target,ast.Name):
                    try: result[target.id] = ast.literal_eval(node.value)
                    except (ValueError,TypeError): pass
    return result

def dotenv(path):
    result = {}
    if path.exists():
        for line in path.read_text().splitlines():
            key, sep, value = line.strip().partition('=')
            if sep and key and not key.startswith('#'):
                result[key.removeprefix('export ')] = value.strip().strip('\"\'')
    return result

def configure(names, non_interactive=False):
    data = credentials()
    disabled_file = STATE/'disabled.json'
    disabled = json.loads(disabled_file.read_text()) if disabled_file.exists() else {}
    for name in names:
        directory, _, _, _, required = SERVICES[name]
        saved = data.setdefault(name,{})
        legacy = dotenv(ROOT/directory/'.env')
        if name == 'vibecoder': legacy.update(dotenv(ROOT/'.env.vibe'))
        if name == 'media': legacy.update(literal_config(ROOT/directory/'config.py'))
        if name == 'forwarder':
            file = ROOT/directory/'forwarder_config.json'
            if file.exists():
                old = json.loads(file.read_text())
                legacy.update({new: old.get(oldkey,'') for new,oldkey in [('TELEGRAM_BOT_TOKEN','bot_token'),('TELEGRAM_API_ID','api_id'),('TELEGRAM_API_HASH','api_hash')]})
            legacy.setdefault('TELEGRAM_BOT_TOKEN', literal_config(ROOT/directory/'forwarder_config.py').get('DEFAULT_BOT_TOKEN',''))
        if name == 'osint-bot':
            legacy.setdefault('TELEGRAM_BOT_TOKEN',literal_config(ROOT/directory/'osint/bot.py').get('DEFAULT_BOT_TOKEN',''))
        if name == 'archiver':
            saved.setdefault('ADMIN_PASSWORD',secrets.token_urlsafe(24))
        keys = list(required)
        if name == 'media':
            saved.setdefault('QBITTORRENT_WEBUI_PASSWORD', secrets.token_urlsafe(32))
            keys += ['JELLYFIN_API_KEY']
        if name == 'vibecoder': keys += ['OPENROUTER_API_KEY','GEMINI_API_KEY']
        for key in keys:
            value = os.getenv(f'{name.upper().replace("-","_")}_{key}') or saved.get(key) or legacy.get(key) or ''
            if not non_interactive:
                entered = getpass.getpass(f'{name}: {key} ({"saved; Enter to keep" if value else "Enter to skip"}): ')
                value = entered or value
                if entered and 'TOKEN' in key: disabled.pop(name,None)
            if value: saved[key] = str(value)
        missing = [key for key in required if not saved.get(key) or saved[key] == '0']
        print(f'{name}: '+ ('missing '+', '.join(missing) if missing else 'configured'))
    # One Telegram token must never be polled by two suite services.
    tokens = {}
    for name, values in data.items():
        if name not in SERVICES or not any('TOKEN' in key for key in SERVICES[name][4]): continue
        token = values.get('VIBE_BOT_TOKEN') or values.get('TELEGRAM_BOT_TOKEN') or values.get('BOT_TOKEN')
        if token:
            if token in tokens: raise ValueError(f'{name} and {tokens[token]} share a bot token; use separate tokens')
            tokens[token] = name
    private_json(STATE/'credentials.json',data)
    private_json(disabled_file,disabled)

def python_for(name):
    directory, req, _, _, _ = SERVICES[name]
    if req: return ROOT/directory/'.venv/bin/python'
    return Path(sys.executable)

def install(names):
    for name in names:
        directory, req, _, _, _ = SERVICES[name]
        cwd = ROOT/directory
        if not cwd.exists(): raise ValueError(f'Missing source: {directory}')
        if req:
            python = python_for(name)
            if not python.exists(): run([sys.executable,'-m','venv',cwd/'.venv'])
            lock = cwd/'requirements.lock.txt'
            run([python,'-m','pip','install','-r',lock if lock.exists() else cwd/req],cwd=cwd)
        if name == 'animal-web':
            run(['npm','ci'],cwd=cwd)
            run(['npm','run','build'],cwd=cwd)
        if name == 'media':
            run(['docker','compose','-f',ROOT/'compose.suite.yml','build'],cwd=ROOT)
        print(f'{name}: installed')

def env_for(name):
    env = os.environ.copy()
    # Prevent cross-service token leakage from the caller's environment.
    for key in ['BOT_TOKEN','TELEGRAM_BOT_TOKEN','VIBE_BOT_TOKEN','OWNER_ID','TELEGRAM_API_ID','TELEGRAM_API_HASH']:
        env.pop(key,None)
    env['TELEGRAM_BOT_TOKEN'] = ''
    env.update(credentials().get(name,{}))
    env['WORKSPACE_ROOT'] = str(ROOT)
    env['PYTHONPATH'] = str(ROOT)
    env['HOST'] = '127.0.0.1'
    if name == 'archiver-bot': env['PORT'] = '8101'
    if SERVICES[name][3]: env['PORT'] = str(SERVICES[name][3])
    env['WORKSPACE_DIR'] = str(ROOT)
    env['ANIMAL_TINDER_STORAGE'] = str(STATE/'animal-tinder.json')
    return env

def running(name):
    path = STATE/f'{name}.pid'
    if not path.exists(): return False
    info = json.loads(path.read_text())
    try:
        fields = Path(f'/proc/{info["pid"]}/stat').read_text().rsplit(')',1)[1].split()
        return fields[0] != 'Z' and fields[19] == info['start']
    except FileNotFoundError: return False

def media_config():
    path = ROOT/'mirror-leech-telegram-bot/config.py'
    if not path.exists(): shutil.copyfile(path.with_name('config_sample.py'),path)
    values = credentials().get('media',{})
    text = path.read_text()
    # Append overrides; preserve all optional legacy provider settings.
    text = text.split('\n# SUITE MANAGED CREDENTIALS\n')[0]
    text += '\n# SUITE MANAGED CREDENTIALS\nUPSTREAM_REPO = \"\"\n'
    for key in SERVICES['media'][4]:
        value = values[key]
        text += f'{key} = {int(value) if key in ("OWNER_ID","TELEGRAM_API") else repr(value)}\n'
    path.write_text(text)
    path.chmod(0o600)
    for filename in ['cookies.txt','rclone.conf','credentials.json','token.pickle']:
        file = path.parent/filename
        if not file.exists(): file.touch(mode=0o600)

def verify_token(token):
    import urllib.request
    import urllib.error
    try:
        with urllib.request.urlopen('https://api.telegram.org/bot'+token+'/getMe',timeout=15) as response:
            return json.load(response).get('ok',False)
    except urllib.error.HTTPError as exc:
        if exc.code in (401,404): return False
        raise ValueError('Telegram credential check failed; retry when the service is available') from None
    except (OSError,ValueError):
        raise ValueError('Telegram credential check could not connect; credentials were kept') from None


def start(names):
    STATE.mkdir(exist_ok=True,mode=0o700)
    disabled_file = STATE/'disabled.json'
    disabled = json.loads(disabled_file.read_text()) if disabled_file.exists() else {}
    rejected = []
    for name in names:
        if name in disabled:
            print(f'{name}: disabled; replace credentials with setup.sh configure {name}')
            continue
        env = env_for(name)
        missing = [key for key in SERVICES[name][4] if not env.get(key) or env[key] == '0']
        if missing:
            print(f'{name}: skipped; missing '+', '.join(missing)); continue
        token = next((env[key] for key in SERVICES[name][4] if 'TOKEN' in key),None)
        if token and not verify_token(token):
            disabled[name] = 'Saved token rejected by Telegram'
            private_json(disabled_file,disabled)
            rejected.append(name)
            print(f'{name}: disabled; saved token rejected by Telegram')
            continue
        if name == 'media':
            import socket
            with socket.socket() as probe:
                if probe.connect_ex(('127.0.0.1',8096)) == 0:
                    raise ValueError('Port 8096 is occupied; stop the previous media stack before switching')
            media_config()
            run(['docker','compose','-f',ROOT/'compose.suite.yml','up','-d','--wait','--wait-timeout','120'],cwd=ROOT,env=env)
            continue
        if running(name): print(f'{name}: already running'); continue
        directory, _, args, port, _ = SERVICES[name]
        if port:
            import socket
            with socket.socket() as probe:
                if probe.connect_ex(('127.0.0.1',port)) == 0:
                    raise ValueError(f'{name}: port {port} is occupied by another process')
        command = args if args[0] == 'npm' else [str(python_for(name)),*args]
        with (STATE/f'{name}.log').open('ab') as log:
            proc = subprocess.Popen(command,cwd=ROOT/directory,env=env,stdout=log,stderr=log,start_new_session=True)
        time.sleep(1)
        if proc.poll() is not None: raise RuntimeError(f'{name} exited; inspect .suite/{name}.log')
        private_json(STATE/f'{name}.pid',{'pid':proc.pid,'start':Path(f'/proc/{proc.pid}/stat').read_text().rsplit(')',1)[1].split()[19]})
        if port:
            import urllib.request
            for _ in range(60):
                if proc.poll() is not None: raise RuntimeError(f'{name} exited; inspect .suite/{name}.log')
                try:
                    with urllib.request.urlopen(f'http://127.0.0.1:{port}/',timeout=1): break
                except urllib.error.HTTPError as exc:
                    if exc.code == 401: break
                    time.sleep(.25)
                except (OSError,TimeoutError): time.sleep(.25)
            else: raise RuntimeError(f'{name}: HTTP readiness failed')
        if not port:
            time.sleep(5)
            if proc.poll() is not None: raise RuntimeError(f'{name} exited during startup; inspect .suite/{name}.log')
        print(f'{name}: started'+(f' http://127.0.0.1:{port}' if port else ' (process check; account connectivity not verified)'))
    if rejected: raise ValueError('Replace rejected bot credentials: '+', '.join(rejected))

def media_compose():
    legacy = STATE/'legacy-media.json'
    if legacy.exists():
        path = (ROOT/json.loads(legacy.read_text())['compose_file']).resolve()
        if not path.is_relative_to(ROOT):
            raise ValueError('Invalid legacy Compose path')
        return path
    return ROOT/'compose.suite.yml'


def stop(names):
    for name in names:
        if name == 'media':
            run(['docker','compose','-f',media_compose(),'stop'],cwd=ROOT); continue
        if running(name):
            pid = json.loads((STATE/f'{name}.pid').read_text())['pid']
            os.killpg(pid,signal.SIGTERM)
            for _ in range(50):
                if not running(name): break
                time.sleep(.1)
            else: os.killpg(pid,signal.SIGKILL)
        (STATE/f'{name}.pid').unlink(missing_ok=True)
        print(f'{name}: stopped')

EXCLUDED = {'data-runtime','.git','.venv','venv','node_modules','__pycache__','.pytest_cache','backups','downloads','tmp','cache','transcodes','.aider.tags.cache.v4'}

def migration_files(root):
    for base, dirs, files in os.walk(root,followlinks=False):
        dirs[:] = [d for d in dirs if d not in EXCLUDED and not (Path(base)/d).is_symlink() and not (d == 'data' and Path(base).name == 'qBittorrent')]
        for filename in files:
            file = Path(base)/filename
            if file.is_symlink() or not file.is_file() or filename.endswith(('.pid','.log','.pyc','.enc','.tar.gz','-wal','-shm')): continue
            yield file

def backup(destination, password, include_media=False):
    destination = Path(destination).resolve()
    if destination.exists(): raise ValueError('Backup destination already exists')
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        plain = Path(temporary)/'state.tar.gz'
        with tarfile.open(plain,'w:gz') as archive:
            metadata = json.dumps({'source_root':str(ROOT)}).encode()
            entry = tarfile.TarInfo('.suite/migration.json')
            entry.size = len(metadata)
            entry.mode = 0o600
            archive.addfile(entry,io.BytesIO(metadata))
            for file in migration_files(ROOT):
                if file == destination: continue
                relative = file.relative_to(ROOT)
                if str(relative) in {'.suite/migration.json','.suite/prepared','.suite/legacy-media.json','.suite/startup-report.json','README.md','install.sh','setup_codespace.sh','vibecoder/transport/transport.sh'}: continue
                if not include_media and relative.parts[:2] in [('storage','jellyfin'),('storage','permanent')]: continue
                # Snapshot SQLite safely, including committed WAL transactions.
                with file.open('rb') as f: is_sqlite = f.read(16) == b'SQLite format 3\x00'
                if is_sqlite:
                    snapshot = Path(temporary)/'sqlite-copy'
                    with sqlite3.connect(f'file:{file}?mode=ro',uri=True) as source, sqlite3.connect(snapshot) as target:
                        source.backup(target)
                    archive.add(snapshot,arcname=str(relative))
                    snapshot.unlink()
                else: archive.add(file,arcname=str(relative),recursive=False)
        temporary_output = destination.with_name(destination.name+'.partial')
        try:
            run(['openssl','enc','-aes-256-cbc','-salt','-pbkdf2','-iter','200000','-in',plain,'-out',temporary_output,'-pass','stdin'],input=(password+'\n').encode())
            salt = os.urandom(32)
            key = hashlib.pbkdf2_hmac('sha256',password.encode(),salt,200000)
            mac = hmac.new(key,digestmod='sha256')
            with temporary_output.open('rb') as encrypted:
                while block := encrypted.read(1024*1024): mac.update(block)
            with temporary_output.open('ab') as encrypted: encrypted.write(salt + mac.digest())
            temporary_output.chmod(0o600)
            os.replace(temporary_output,destination)
        finally: temporary_output.unlink(missing_ok=True)
    print(f'Encrypted backup: {destination}')

def restore(source, password, overwrite=False):
    with tempfile.TemporaryDirectory() as temporary:
        plain = Path(temporary)/'state.tar.gz'
        encrypted = Path(source)
        size = encrypted.stat().st_size
        if size < 80: raise ValueError('Invalid migration archive')
        with encrypted.open('rb') as stream:
            stream.seek(-64,2)
            salt, expected = stream.read(32), stream.read(32)
            stream.seek(0)
            key = hashlib.pbkdf2_hmac('sha256',password.encode(),salt,200000)
            mac = hmac.new(key,digestmod='sha256')
            ciphertext = Path(temporary)/'ciphertext'
            remaining = size-64
            with ciphertext.open('wb') as output:
                while remaining:
                    block = stream.read(min(1024*1024,remaining))
                    if not block: raise ValueError('Truncated migration archive')
                    mac.update(block)
                    output.write(block)
                    remaining -= len(block)
            if not hmac.compare_digest(mac.digest(),expected): raise ValueError('Wrong passphrase or damaged migration archive')
        run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',ciphertext,'-out',plain,'-pass','stdin'],input=(password+'\n').encode(),stderr=subprocess.DEVNULL)
        with tarfile.open(plain) as archive:
            members = archive.getmembers()
            for member in members:
                dest = (ROOT/member.name).resolve()
                if not dest.is_relative_to(ROOT) or not member.isfile() or '.git' in Path(member.name).parts:
                    raise ValueError('Unsafe archive entry')
                if dest.exists() and not overwrite: raise ValueError('Destination files exist; use --overwrite on a stopped workspace')
            archive.extractall(ROOT,filter='data')
        metadata = ROOT/'.suite/migration.json'
        if metadata.exists():
            previous = json.loads(metadata.read_text()).get('source_root')
            if previous and previous != str(ROOT):
                def rebase(value):
                    if isinstance(value,str) and value.startswith(previous+'/'): return str(ROOT)+value[len(previous):]
                    if isinstance(value,list): return [rebase(item) for item in value]
                    if isinstance(value,dict): return {key:rebase(item) for key,item in value.items()}
                    return value
                storage = ROOT/'storage'
                for file in storage.rglob('*.json') if storage.exists() else []:
                    try:
                        data = json.loads(file.read_text())
                    except (OSError,ValueError): continue
                    file.write_text(json.dumps(rebase(data),indent=2))
                config = ROOT/'mirror-leech-telegram-bot/config.py'
                if config.exists(): config.write_text(config.read_text().replace(previous+'/',str(ROOT)+'/'))
    print('Restored. Run setup.sh install, then setup.sh check before starting.')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['list','configure','install','setup','start','stop','status','check','backup','restore'])
    parser.add_argument('names',nargs='*',help='Service names, or one archive path for backup/restore; default all')
    parser.add_argument('--non-interactive',action='store_true')
    parser.add_argument('--start',action='store_true',help='Start services after setup')
    parser.add_argument('--overwrite',action='store_true')
    parser.add_argument('--include-media',action='store_true',help='Include saved media library in migration backup')
    args = parser.parse_args()
    STATE.mkdir(exist_ok=True,mode=0o700)
    if args.action in ('backup','restore'):
        if len(args.names) != 1: parser.error('Provide exactly one archive path')
        password = getpass.getpass('Migration passphrase: ')
        if len(password) < 12: raise ValueError('Use a passphrase of at least 12 characters')
        if args.action == 'backup':
            if password != getpass.getpass('Confirm passphrase: '): raise ValueError('Passphrases differ')
            backup(args.names[0],password,args.include_media)
        else: restore(args.names[0],password,args.overwrite)
        return
    names = args.names or list(SERVICES)
    if set(names)-SERVICES.keys(): parser.error('Unknown service name')
    if args.action == 'list':
        for name in names: print(name, SERVICES[name][0], 'port='+str(SERVICES[name][3]))
    elif args.action in ('configure','setup'):
        configure(names,args.non_interactive)
        if args.action == 'setup':
            install(names)
            if args.start: start(names)
    elif args.action == 'install': install(names)
    elif args.action == 'start': start(names)
    elif args.action == 'stop': stop(names)
    elif args.action == 'status':
        for name in names:
            if name == 'media': run(['docker','compose','-f',media_compose(),'ps'])
            else:
                disabled_file = STATE/'disabled.json'
                disabled = json.loads(disabled_file.read_text()) if disabled_file.exists() else {}
                print(f'{name}: '+('disabled (credentials rejected)' if name in disabled else 'running' if running(name) else 'stopped'))
    elif args.action == 'check':
        for name in names:
            directory, req, _, _, _ = SERVICES[name]
            if req:
                run([python_for(name),'-m','pip','check'],cwd=ROOT/directory)
                roots = [ROOT/'vibecoder', ROOT/'tools', ROOT/'scripts', ROOT/'tests'] if directory == '.' else [ROOT/directory]
                count = 0
                for source_root in roots:
                    for file in migration_files(source_root):
                        if file.suffix == '.py':
                            ast.parse(file.read_text(),filename=str(file))
                            count += 1
                print(f'{count} Python files parsed')
            elif name == 'animal-web': run(['npm','run','build'],cwd=ROOT/directory)
            elif name == 'media': run(['docker','compose','-f',ROOT/'compose.suite.yml','config','--quiet'])
            print(f'{name}: dependency/syntax check passed (not a live account test)')

if __name__ == '__main__':
    try: main()
    except (ValueError,RuntimeError,OSError,subprocess.CalledProcessError) as exc:
        print(f'Error: {exc}',file=sys.stderr)
        sys.exit(1)
