#!/usr/bin/env python3
"""Create a fresh source-only repository snapshot without legacy Git history."""
import ast
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
EXCLUDE_DIRS = {'.git','.suite','.venv','venv','node_modules','dist','__pycache__','.pytest_cache','jellyfin','downloads','accounts','sabnzbd','qBittorrent','.aider.tags.cache.v4'}
SUFFIXES = {'.py','.sh','.md','.txt','.json','.html','.css','.js','.jsx','.ts','.tsx','.svg','.toml','.yml','.yaml','.ini','.cfg'}
SPECIAL = {'.gitignore','.dockerignore','Dockerfile','LICENSE','_headers'}
EXCLUDE_NAMES = {'config.py','cookies.txt','test_yt_cookies.txt','credentials.json','token.pickle','rclone.conf','forwarder_config.json','jellyfin_url.txt','last_broadcast_url.txt','device.txt'}
TOKEN_PATTERNS = [r'\b\d{8,12}:[A-Za-z0-9_-]{30,}\b', r'\bAIza[A-Za-z0-9_-]{30,}\b', r'\bgh[pousr]_[A-Za-z0-9_]{20,}\b', r'\bgithub_pat_[A-Za-z0-9_]{20,}\b',r'\bsk-(?:or-v1-)?[A-Za-z0-9_-]{20,}\b']

def export(destination):
    destination=Path(destination).resolve()
    if destination.exists(): raise ValueError('Destination must be new')
    destination.mkdir(parents=True)
    import json
    secrets = []
    credential_file = ROOT/'.suite/credentials.json'
    if credential_file.exists():
        for values in json.loads(credential_file.read_text()).values():
            secrets.extend(value for key,value in values.items() if isinstance(value,str) and len(value)>=16 and any(word in key for word in ('TOKEN','HASH','KEY','PASS')))
    count=0
    for file in ROOT.rglob('*'):
        rel=file.relative_to(ROOT)
        if any(part in EXCLUDE_DIRS for part in rel.parts): continue
        if rel.parts[0] == 'storage' or rel.parts[:2] == ('mirror-leech-telegram-bot','storage'): continue
        if '.github' in rel.parts and rel.parts[0] != '.github': continue
        if file.is_symlink() or not file.is_file(): continue
        if file.name.startswith('.env') or file.name.startswith('.aider'): continue
        if file.name in EXCLUDE_NAMES and rel != Path('vibecoder/config.py') and rel != Path('projects/Websitecloner/app/config.py') and rel != Path('projects/Bypass-link-bot/bypass_link_bot/config.py'): continue
        if file.suffix not in SUFFIXES and file.name not in SPECIAL: continue
        if file.suffix == '.txt' and not (file.name.startswith('requirements') or file.name in ('CMakeLists.txt','robots.txt')): continue
        if file.suffix == '.json' and file.name not in {'package.json','package-lock.json','devcontainer.json','tsconfig.json'}: continue
        text=file.read_text()
        for secret in secrets: text=text.replace(secret,'')
        for pattern in TOKEN_PATTERNS: text=re.sub(pattern,'',text)
        if file.suffix == '.py': ast.parse(text,filename=str(rel))
        dest=destination/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(text)
        dest.chmod(file.stat().st_mode & 0o777)
        count+=1
    # Include projects directly; they must not be hidden by the old parent's ignore rule.
    (destination/'.gitignore').write_text('''.suite/\n.venv/\nvenv/\nnode_modules/\ndist/\n__pycache__/\n.pytest_cache/\n*.pyc\n*.log\n*.pid\n.env*\n!.env.example\n*.session*\n*.enc\n*.tar.gz\n/storage/\njellyfin/config/\n**/cookies.txt\n**/test_yt_cookies.txt\n**/credentials.json\n**/token.pickle\n**/rclone.conf\n**/forwarder_config.json\nmirror-leech-telegram-bot/config.py\nmirror-leech-telegram-bot/qBittorrent/\nmirror-leech-telegram-bot/sabnzbd/\n''')
    example = (ROOT/'.env.example').read_text()
    for pattern in TOKEN_PATTERNS: example=re.sub(pattern,'',example)
    (destination/'.env.example').write_text(example)
    (destination/'docs').mkdir(exist_ok=True)
    shutil.copyfile(destination/'README.md',destination/'docs/LEGACY_MEDIA.md')
    shutil.copyfile(destination/'SUITE.md',destination/'README.md')
    for script in ('install.sh','setup_codespace.sh'):
        (destination/script).write_text('#!/usr/bin/env bash\nset -euo pipefail\nROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"\nexec bash "$ROOT/setup.sh" setup "$@"\n')
    (destination/'transport.sh').write_text('#!/usr/bin/env bash\nset -euo pipefail\nROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"\ncase "${1:-}" in backup|restore) exec bash "$ROOT/setup.sh" "$@" ;; *) echo "Usage: transport.sh backup|restore ARCHIVE.enc" >&2; exit 2 ;; esac\n')
    (destination/'transport.sh').chmod(0o755)
    (destination/'vibecoder/transport/transport.sh').write_text('#!/usr/bin/env bash\nset -euo pipefail\nROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"\nexec bash "$ROOT/transport.sh" "$@"\n')
    print(f'Exported {count} source files to {destination}')

if __name__=='__main__': export(sys.argv[1])
