"""Pytest fixtures shared across the new test suite."""

from __future__ import annotations

import sys
from pathlib import Path

# The mltb package expects to be imported with the project root on
# sys.path; make sure that's true regardless of where pytest is run.
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from types import ModuleType

if "bot" not in sys.modules:
    bot_pkg = ModuleType("bot")
    bot_pkg.__path__ = [str(_ROOT / "bot")]
    bot_pkg.LOGGER = type("L", (), {
        "info": lambda *a, **k: None,
        "warning": lambda *a, **k: None,
        "error": lambda *a, **k: None,
    })
    bot_pkg.bot_loop = None
    import asyncio as _aio
    bot_pkg.user_data = {}
    bot_pkg.task_dict = {}
    bot_pkg.task_dict_lock = _aio.Lock()
    bot_pkg.queue_dict_lock = _aio.Lock()
    bot_pkg.same_directory_lock = _aio.Lock()
    bot_pkg.cpu_eater_lock = _aio.Lock()
    bot_pkg.status_dict = {}
    bot_pkg.bot_start_time = 0
    bot_pkg.DOWNLOAD_DIR = "/storage/downloads"
    bot_pkg.intervals = {"status": {}, "qb": "", "jd": "", "nzb": "", "stopAll": False}
    bot_pkg.aria2_options = {}
    bot_pkg.qbit_options = {}
    bot_pkg.nzb_options = {}
    bot_pkg.queued_dl = {}
    bot_pkg.queued_up = {}
    bot_pkg.rss_dict = {}
    bot_pkg.auth_chats = {}
    bot_pkg.excluded_extensions = ["aria2", "!qB"]
    bot_pkg.included_extensions = []
    bot_pkg.drives_names = []
    bot_pkg.drives_ids = []
    bot_pkg.index_urls = []
    bot_pkg.sudo_users = []
    bot_pkg.non_queued_dl = set()
    bot_pkg.non_queued_up = set()
    bot_pkg.multi_tags = set()
    bot_pkg.threads = 2
    bot_pkg.cores = "0"
    sys.modules["bot"] = bot_pkg

if "aiofiles" not in sys.modules:
    af = ModuleType("aiofiles")
    sys.modules["aiofiles"] = af

if "aioshutil" not in sys.modules:
    aios = ModuleType("aioshutil")
    aios.rmtree = lambda *a, **k: None
    aios.move = lambda *a, **k: None
    sys.modules["aioshutil"] = aios

if "magic" not in sys.modules:
    magic_mod = ModuleType("magic")
    magic_mod.Magic = type("Magic", (), {"from_file": lambda *a, **k: "application/octet-stream"})
    sys.modules["magic"] = magic_mod

if "aioaria2" not in sys.modules:
    aioaria2 = ModuleType("aioaria2")
    aioaria2.Aria2WebsocketClient = type("Aria2WebsocketClient", (), {})
    sys.modules["aioaria2"] = aioaria2

if "aioqbt" not in sys.modules:
    aioqbt = ModuleType("aioqbt")
    aioqbt_client = ModuleType("aioqbt.client")
    aioqbt_client.create_client = lambda *a, **k: None
    aioqbt.client = aioqbt_client
    sys.modules["aioqbt"] = aioqbt
    sys.modules["aioqbt.client"] = aioqbt_client

if not hasattr(sys.modules["aiofiles"], "open"):
    sys.modules["aiofiles"].open = lambda *a, **k: None

class DynamicModule(ModuleType):
    def __getattr__(self, name):
        val = lambda *a, **k: None
        setattr(self, name, val)
        return val

import os as _sync_os

class DynamicPathModule(ModuleType):
    def __getattr__(self, name):
        if name in ("isfile", "isdir", "exists"):
            fn = getattr(_sync_os.path, name)
            async def _afn(p):
                return fn(p)
            setattr(self, name, _afn)
            return _afn
        if name == "getsize":
            async def _asize(p):
                return _sync_os.path.getsize(p) if _sync_os.path.exists(p) else 0
            setattr(self, name, _asize)
            return _asize
        val = lambda *a, **k: None
        setattr(self, name, val)
        return val

af_path = DynamicPathModule("aiofiles.os.path")
sys.modules["aiofiles.os.path"] = af_path

af_os = sys.modules.get("aiofiles.os")
if af_os is None or not isinstance(af_os, DynamicModule):
    af_os = DynamicModule("aiofiles.os")
    sys.modules["aiofiles.os"] = af_os
af_os.path = af_path

if "pyrogram" not in sys.modules:
    pyro = ModuleType("pyrogram")
    pyro.__path__ = []
    pyro.Client = type("Client", (), {})
    class PyroTypes(ModuleType):
        def __getattr__(self, name):
            cls = type(name, (), {"__init__": lambda self, *a, **k: None})
            setattr(self, name, cls)
            return cls
    pyro_types = PyroTypes("pyrogram.types")
    class PyroFilters(ModuleType):
        def __getattr__(self, name):
            fn = lambda *a, **k: MagicMock()
            setattr(self, name, fn)
            return fn

    pyro_filters = PyroFilters("pyrogram.filters")
    pyro_filters.create = lambda fn: fn
    pyro.filters = pyro_filters
    pyro_enums = ModuleType("pyrogram.enums")
    pyro_enums.ButtonStyle = type(
        "ButtonStyle",
        (),
        {"DEFAULT": 0, "DANGER": "red", "PRIMARY": "blue", "SUCCESS": "green"},
    )
    pyro_enums.ChatAction = type(
        "ChatAction",
        (),
        {"TYPING": 1, "UPLOAD_DOCUMENT": 2, "UPLOAD_PHOTO": 3, "UPLOAD_VIDEO": 4},
    )
    pyro.enums = pyro_enums
    pyro_handlers = ModuleType("pyrogram.handlers")
    for h in ("MessageHandler", "CallbackQueryHandler", "EditedMessageHandler", "DeletedMessagesHandler"):
        setattr(pyro_handlers, h, type(h, (), {"__init__": lambda self, *a, **k: None}))
    class PyroErrors(ModuleType):
        def __getattr__(self, name):
            err_cls = type(name, (Exception,), {"value": 1})
            setattr(self, name, err_cls)
            return err_cls

    pyro_errors = PyroErrors("pyrogram.errors")
    pyro_errors.FloodWait = type("FloodWait", (Exception,), {"value": 1})
    pyro_errors.FloodPremiumWait = type("FloodPremiumWait", (Exception,), {"value": 1})
    pyro.errors = pyro_errors
    sys.modules["pyrogram"] = pyro
    sys.modules["pyrogram.types"] = pyro_types
    sys.modules["pyrogram.filters"] = pyro_filters
    sys.modules["pyrogram.enums"] = pyro_enums
    sys.modules["pyrogram.handlers"] = pyro_handlers
    sys.modules["pyrogram.errors"] = pyro_errors

if "telegraph" not in sys.modules:
    tg = ModuleType("telegraph")
    tg.__path__ = []
    tg_aio = ModuleType("telegraph.aio")
    tg_aio.Telegraph = type("Telegraph", (), {"__init__": lambda self, *a, **k: None})
    tg.aio = tg_aio
    tg_exc = ModuleType("telegraph.exceptions")
    tg_exc.RetryAfterError = type("RetryAfterError", (Exception,), {})
    tg.exceptions = tg_exc
    sys.modules["telegraph"] = tg
    sys.modules["telegraph.aio"] = tg_aio
    sys.modules["telegraph.exceptions"] = tg_exc

try:
    import aiohttp
except ImportError:
    aiohttp = ModuleType("aiohttp")
    sys.modules["aiohttp"] = aiohttp
if not hasattr(aiohttp, "ClientSession"):
    aiohttp.ClientSession = type("ClientSession", (), {})

if "pymongo" not in sys.modules:
    pm = ModuleType("pymongo")
    pm.__path__ = []
    pm.AsyncMongoClient = type("AsyncMongoClient", (), {"__init__": lambda self, *a, **k: None})
    pm_sa = ModuleType("pymongo.server_api")
    pm_sa.ServerApi = type("ServerApi", (), {"__init__": lambda self, *a, **k: None})
    pm.server_api = pm_sa
    pm_err = ModuleType("pymongo.errors")
    pm_err.PyMongoError = type("PyMongoError", (Exception,), {})
    pm.errors = pm_err
    sys.modules["pymongo"] = pm
    sys.modules["pymongo.server_api"] = pm_sa
    sys.modules["pymongo.errors"] = pm_err

if "gallery_dl" not in sys.modules:
    gdl = ModuleType("gallery_dl")
    gdl_cfg = ModuleType("gallery_dl.config")
    gdl_cfg.clear = lambda: None
    gdl_cfg.set = lambda *a, **k: None
    gdl.config = gdl_cfg
    sys.modules["gallery_dl"] = gdl
    sys.modules["gallery_dl.config"] = gdl_cfg
