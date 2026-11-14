"""Configuration settings for Bypass Link Bot."""

import os
from typing import Optional
from pathlib import Path
from pydantic import BaseModel, Field

# Load .env file if present
env_file = Path(__file__).resolve().parent.parent / ".env"
if env_file.is_file():
    try:
        from dotenv import load_dotenv
        load_dotenv(dotenv_path=env_file)
    except ImportError:
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _safe_int(val: Optional[str], default: int) -> int:
    try:
        return int(val) if val is not None else default
    except (ValueError, TypeError):
        return default


def _safe_float(val: Optional[str], default: float) -> float:
    try:
        return float(val) if val is not None else default
    except (ValueError, TypeError):
        return default


def _safe_bool(val: Optional[str], default: bool) -> bool:
    if not val:
        return default
    return str(val).strip().lower() in ("true", "1", "yes")


class Settings(BaseModel):
    """Application settings loaded from environment variables."""
    # Telegram Bot
    telegram_bot_token: str = Field(
        default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN") or os.getenv("BOT_TOKEN", "")
    )
    
    # Server / Web
    host: str = Field(default_factory=lambda: os.getenv("HOST", "0.0.0.0"))
    port: int = Field(default_factory=lambda: _safe_int(os.getenv("PORT"), 8000))
    debug: bool = Field(default_factory=lambda: _safe_bool(os.getenv("DEBUG"), False))
    
    # Engine Settings
    default_timeout: float = Field(
        default_factory=lambda: _safe_float(os.getenv("DEFAULT_TIMEOUT"), 15.0)
    )
    max_hops: int = Field(
        default_factory=lambda: _safe_int(os.getenv("MAX_HOPS"), 15)
    )
    
    # HTTP User-Agent
    user_agent: str = Field(
        default_factory=lambda: os.getenv(
            "USER_AGENT",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
    )


settings = Settings()
