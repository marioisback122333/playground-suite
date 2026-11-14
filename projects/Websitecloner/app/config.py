import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env if present
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))
SNAPSHOTS_DIR = DATA_DIR / "snapshots"
SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()

# Web server settings
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))

# Auto-detect public URL for GitHub Codespaces or fallback to env / localhost
codespace_name = os.getenv("CODESPACE_NAME")
codespace_domain = os.getenv("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
env_public = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")

if env_public and not any(h in env_public for h in ("localhost", "127.0.0.1")):
    PUBLIC_BASE_URL = env_public
elif codespace_name:
    PUBLIC_BASE_URL = f"https://{codespace_name}-{PORT}.{codespace_domain}"
else:
    PUBLIC_BASE_URL = env_public or f"http://localhost:{PORT}"

# Cloner configuration
DEFAULT_MAX_DEPTH = int(os.getenv("MAX_DEPTH", "1"))
DEFAULT_MAX_PAGES = int(os.getenv("MAX_PAGES", "30"))
DEFAULT_CONCURRENCY = int(os.getenv("MAX_CONCURRENCY", "6"))
MAX_FILE_SIZE_BYTES = int(os.getenv("MAX_FILE_SIZE_MB", "50")) * 1024 * 1024
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "30"))

DEFAULT_USER_AGENT = os.getenv(
    "USER_AGENT",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 WaybackArchiveEngine/2.0"
)
