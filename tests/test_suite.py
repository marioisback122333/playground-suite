import importlib.util
import io
import json
from pathlib import Path
import tarfile

import pytest

spec=importlib.util.spec_from_file_location('suite',Path(__file__).resolve().parents[1]/'tools/suite.py')
suite=importlib.util.module_from_spec(spec)
spec.loader.exec_module(suite)

@pytest.fixture
def workspace(tmp_path,monkeypatch):
    root=tmp_path/'source'
    root.mkdir()
    monkeypatch.setattr(suite,'ROOT',root)
    monkeypatch.setattr(suite,'STATE',root/'.suite')
    return root

def test_legacy_config_is_not_executed(workspace):
    config=workspace/'config.py'
    config.write_text('TOKEN="saved"\nraise RuntimeError("must not run")\n')
    assert suite.literal_config(config)=={'TOKEN':'saved'}

def test_noninteractive_reuses_private_credentials(workspace):
    suite.private_json(suite.STATE/'credentials.json',{'vibecoder':{'VIBE_BOT_TOKEN':'saved','OWNER_ID':'123'}})
    suite.configure(['vibecoder'],True)
    assert suite.credentials()['vibecoder']['VIBE_BOT_TOKEN']=='saved'
    assert (suite.STATE/'credentials.json').stat().st_mode & 0o777 == 0o600

def test_distinct_bot_tokens_are_required(workspace):
    suite.private_json(suite.STATE/'credentials.json',{'links-bot':{'TELEGRAM_BOT_TOKEN':'same'},'osint-bot':{'TELEGRAM_BOT_TOKEN':'same'}})
    with pytest.raises(ValueError,match='share a bot token'): suite.configure(['links-bot'],True)

def test_environment_cannot_leak_other_bot_token(workspace,monkeypatch):
    monkeypatch.setenv('BOT_TOKEN','other-bot')
    monkeypatch.setenv('TELEGRAM_BOT_TOKEN','other-bot')
    assert 'BOT_TOKEN' not in suite.env_for('archiver')
    assert suite.env_for('archiver')['TELEGRAM_BOT_TOKEN'] == ''

def test_encrypted_migration_roundtrip(workspace,tmp_path,monkeypatch):
    (workspace/'storage/vibecoder').mkdir(parents=True)
    (workspace/'storage/vibecoder/settings.json').write_text(json.dumps({'active_project':str(workspace/'projects/demo')}))
    (workspace/'source.py').write_text('print("portable")')
    suite.private_json(suite.STATE/'credentials.json',{'secret':'keep-this-private'})
    (workspace/'node_modules').mkdir()
    (workspace/'node_modules/ignored').write_text('large dependency')
    destination=tmp_path/'migration.enc'
    suite.backup(destination,'temporary-test-passphrase')
    assert b'keep-this-private' not in destination.read_bytes()
    with pytest.raises(ValueError,match='Wrong passphrase'):
        suite.restore(destination,'wrong-long-test-password')
    new=tmp_path/'destination'
    new.mkdir()
    monkeypatch.setattr(suite,'ROOT',new)
    monkeypatch.setattr(suite,'STATE',new/'.suite')
    suite.restore(destination,'temporary-test-passphrase')
    assert (new/'source.py').exists()
    assert json.loads((new/'storage/vibecoder/settings.json').read_text())['active_project'] == str(new/'projects/demo')
    assert suite.credentials()=={'secret':'keep-this-private'}
    assert not (new/'node_modules').exists()
    with pytest.raises(ValueError,match='Destination files exist'):
        suite.restore(destination,'temporary-test-passphrase')

def test_restore_rejects_traversal(workspace,tmp_path):
    import hashlib
    import hmac
    import subprocess
    plain=tmp_path/'malicious.tar.gz'
    with tarfile.open(plain,'w:gz') as archive:
        item=tarfile.TarInfo('../escape.txt')
        item.size=1
        archive.addfile(item,io.BytesIO(b'x'))
    encrypted=tmp_path/'malicious.enc'
    password='long-test-password'
    subprocess.run(['openssl','enc','-aes-256-cbc','-salt','-pbkdf2','-iter','200000','-in',str(plain),'-out',str(encrypted),'-pass','stdin'],input=(password+'\n').encode(),check=True)
    salt=b's'*32
    key=hashlib.pbkdf2_hmac('sha256',password.encode(),salt,200000)
    mac=hmac.new(key,encrypted.read_bytes(),digestmod='sha256').digest()
    with encrypted.open('ab') as f: f.write(salt+mac)
    with pytest.raises(ValueError,match='Unsafe archive'): suite.restore(encrypted,password)
    assert not (workspace.parent/'escape.txt').exists()


def test_sqlite_wal_is_included_in_migration(workspace,tmp_path,monkeypatch):
    import sqlite3
    database=workspace/'state.db'
    connection=sqlite3.connect(database)
    connection.execute('pragma journal_mode=wal')
    connection.execute('create table state(value text)')
    connection.execute("insert into state values ('committed')")
    connection.commit()
    destination=tmp_path/'sqlite.enc'
    suite.backup(destination,'sqlite-test-passphrase')
    target=tmp_path/'restored'
    target.mkdir()
    monkeypatch.setattr(suite,'ROOT',target)
    suite.restore(destination,'sqlite-test-passphrase')
    with sqlite3.connect(target/'state.db') as restored:
        assert restored.execute('select value from state').fetchone()[0]=='committed'
    connection.close()


def test_named_setup_accepts_service_after_flags(workspace, monkeypatch):
    from unittest.mock import Mock

    configure = Mock()
    install = Mock()
    start = Mock()
    monkeypatch.setattr(suite, "configure", configure)
    monkeypatch.setattr(suite, "install", install)
    monkeypatch.setattr(suite, "start", start)
    monkeypatch.setattr(suite.sys, "argv", ["setup.sh", "setup", "--non-interactive", "--start", "links-web"])

    suite.main()

    configure.assert_called_once_with(["links-web"], True)
    install.assert_called_once_with(["links-web"])
    start.assert_called_once_with(["links-web"])


def test_disabled_service_is_not_started(workspace,monkeypatch):
    suite.private_json(suite.STATE/'disabled.json',{'links-bot':'rejected'})
    def unexpected_launch(*args,**kwargs):
        pytest.fail('Disabled bot must not be launched')
    monkeypatch.setattr(suite.subprocess,'Popen',unexpected_launch)
    suite.start(['links-bot'])


def test_service_start_is_idempotent_and_stop_works(workspace,monkeypatch):
    import socket
    with socket.socket() as probe:
        probe.bind(('127.0.0.1',0))
        port=probe.getsockname()[1]
    monkeypatch.setattr(suite,'SERVICES',{'test-web':('.',None,['-m','http.server',str(port),'--bind','127.0.0.1'],port,[])})
    try:
        suite.start(['test-web'])
        assert suite.running('test-web')
        first=json.loads((suite.STATE/'test-web.pid').read_text())
        suite.start(['test-web'])
        assert json.loads((suite.STATE/'test-web.pid').read_text())==first
    finally:
        suite.stop(['test-web'])
    assert not suite.running('test-web')
