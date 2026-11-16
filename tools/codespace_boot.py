#!/usr/bin/env python3
"""Prepare/start the suite automatically using a repository-scoped Codespaces secret."""
import base64
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite

ALLOWED_FILES = {
    'mirror-leech-telegram-bot/config.py',
    'mirror-leech-telegram-bot/rclone.conf',
    'mirror-leech-telegram-bot/credentials.json',
    'mirror-leech-telegram-bot/token.pickle',
    'mirror-leech-telegram-bot/cookies.txt',
}


def import_saved_configuration(payload):
    data = json.loads(payload)
    credentials = data.get('credentials', {})
    disabled = data.get('disabled', {})
    files = data.get('files', {})
    if not isinstance(credentials, dict) or not isinstance(disabled, dict) or not isinstance(files, dict):
        raise ValueError('Invalid saved configuration format')
    if any(name not in ALLOWED_FILES for name in files):
        raise ValueError('Unsupported saved configuration file')
    decoded = {name: base64.b64decode(value, validate=True) for name, value in files.items()}
    suite.STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Local changes win on restarts. Secrets populate a fresh Codespace only.
    if not (suite.STATE/'credentials.json').exists():
        suite.private_json(suite.STATE/'credentials.json', credentials)
    if not (suite.STATE/'disabled.json').exists():
        suite.private_json(suite.STATE/'disabled.json', disabled)
    for name, content in decoded.items():
        target = suite.ROOT/name
        if target.exists():
            continue
        if name.endswith('/config.py') and data.get('source_root'):
            content = content.replace((data['source_root']+'/').encode(), (str(suite.ROOT)+'/').encode())
        target.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(target, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
        with os.fdopen(fd, 'wb') as file:
            file.write(content)


def main():
    payload = os.environ.pop('PLAYGROUND_SUITE_BOOTSTRAP', '')
    if payload:
        import_saved_configuration(payload)
    names = list(suite.SERVICES)
    if sys.argv[1:] == ['prepare']:
        suite.configure(names, non_interactive=True)
        suite.install(names)
        (suite.STATE/'prepared').touch()
        return
    if sys.argv[1:] != ['start']:
        raise ValueError('Expected prepare or start')
    dependencies_missing = any(not suite.python_for(name).exists() for name in names if suite.SERVICES[name][1]) or not (suite.ROOT/'projects/Animal-tinder-web-app/dist/index.html').exists()
    if not (suite.STATE/'prepared').exists() or dependencies_missing:
        suite.configure(names, non_interactive=True)
        suite.install(names)
        (suite.STATE/'prepared').touch()
    errors = []
    for name in names:
        try:
            if name == 'media':
                import subprocess
                legacy = suite.STATE/'legacy-media.json'
                if legacy.exists():
                    relative = json.loads(legacy.read_text())['compose_file']
                    compose = (suite.ROOT/relative).resolve()
                    if not compose.is_relative_to(suite.ROOT):
                        raise ValueError('Invalid legacy Compose path')
                    suite.run(['docker','compose','-f',compose,'up','-d','--wait','--wait-timeout','120'],cwd=suite.ROOT,env=suite.env_for('media'))
                    continue
                result = subprocess.run(['docker','compose','-f',str(suite.ROOT/'compose.suite.yml'),'ps','--status','running','--services'],capture_output=True,text=True,check=True)
                if {'media-bot','jellyfin'} <= set(result.stdout.split()):
                    continue
            suite.start([name])
        except Exception:
            # Startup errors can contain credential-bearing provider URLs.
            errors.append(name)
            print(f'{name}: startup failed; inspect its private local log')
    suite.private_json(suite.STATE/'startup-report.json', {'failed_services': errors})
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
