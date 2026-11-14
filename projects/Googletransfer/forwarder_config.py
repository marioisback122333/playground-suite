"""
Configuration management for the Telegram Message Forwarder.
Handles loading, saving, and validating settings for bot and user client forwarding.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, List, Optional, Union


DEFAULT_BOT_TOKEN = ""
DEFAULT_CONFIG_PATH = Path("forwarder_config.json")


def normalize_chat_id(chat: Union[str, int]) -> Union[str, int]:
    """
    Normalize Telegram group, channel, or user identifiers.
    Handles:
    - Numeric string IDs ("-1001234567890", "1234567890")
    - Standard integer IDs (-1001234567890)
    - Username handles ("@mygroup", "mygroup")
    - Telegram invite/message URLs ("https://t.me/c/1234567890/45", "https://t.me/mygroup")
    """
    if isinstance(chat, int):
        return chat

    chat_str = str(chat).strip()

    # Match Telegram private message URL: t.me/c/1234567890/45
    c_match = re.search(r"t\.me/c/(\d+)(?:/\d+)?", chat_str)
    if c_match:
        # Private channel IDs in MTProto prefix with -100
        return int(f"-100{c_match.group(1)}")

    # Match Telegram public URL: t.me/channel_name
    pub_match = re.search(r"t\.me/([a-zA-Z0-9_]{4,})(?:/\d+)?", chat_str)
    if pub_match:
        return f"@{pub_match.group(1)}"

    # If it is a purely numeric string (positive or negative)
    if re.fullmatch(r"-?\d+", chat_str):
        return int(chat_str)

    # Username format
    if chat_str.startswith("@"):
        return chat_str

    # If alphanumeric handle without @
    if re.fullmatch(r"[a-zA-Z0-9_]{4,}", chat_str):
        return f"@{chat_str}"

    return chat_str


@dataclass
class ForwarderConfig:
    api_id: Optional[int] = None
    api_hash: Optional[str] = None
    bot_token: str = DEFAULT_BOT_TOKEN
    session_name: str = "telegram_user"
    source_chats: List[Union[str, int]] = field(default_factory=list)
    target_chats: List[Union[str, int]] = field(default_factory=list)
    interval_minutes: float = 5.0
    send_as_copy: bool = False
    delay_between_chats_sec: float = 2.0
    periodic_message_text: Optional[str] = None
    sender_mode: str = "auto"  # "user" ("myself"), "bot", or "auto"

    @classmethod
    def load(cls, config_path: Union[str, Path] = DEFAULT_CONFIG_PATH) -> ForwarderConfig:
        """Load configuration from JSON file or environment variables."""
        path = Path(config_path)
        data: dict[str, Any] = {}

        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception as e:
                print(f"⚠️ Warning: Could not read {path}: {e}. Using defaults.")

        # Override with environment variables if present
        env_api_id = os.getenv("TELEGRAM_API_ID")
        if env_api_id:
            try:
                data["api_id"] = int(env_api_id)
            except ValueError:
                pass

        env_api_hash = os.getenv("TELEGRAM_API_HASH")
        if env_api_hash:
            data["api_hash"] = env_api_hash

        env_bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        if env_bot_token:
            data["bot_token"] = env_bot_token

        # Normalize chat IDs
        if "source_chats" in data and isinstance(data["source_chats"], list):
            data["source_chats"] = [normalize_chat_id(c) for c in data["source_chats"]]
        if "target_chats" in data and isinstance(data["target_chats"], list):
            data["target_chats"] = [normalize_chat_id(c) for c in data["target_chats"]]

        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    def save(self, config_path: Union[str, Path] = DEFAULT_CONFIG_PATH) -> None:
        """Save configuration to JSON file."""
        path = Path(config_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=4)

    def add_target(self, chat_id: Union[str, int]) -> bool:
        """Add a target chat/group. Returns True if added, False if duplicate."""
        normalized = normalize_chat_id(chat_id)
        if normalized not in self.target_chats:
            self.target_chats.append(normalized)
            return True
        return False

    def remove_target(self, chat_id: Union[str, int]) -> bool:
        """Remove a target chat/group."""
        normalized = normalize_chat_id(chat_id)
        if normalized in self.target_chats:
            self.target_chats.remove(normalized)
            return True
        return False

    def add_source(self, chat_id: Union[str, int]) -> bool:
        """Add a source chat/group. Returns True if added, False if duplicate."""
        normalized = normalize_chat_id(chat_id)
        if normalized not in self.source_chats:
            self.source_chats.append(normalized)
            return True
        return False

    def remove_source(self, chat_id: Union[str, int]) -> bool:
        """Remove a source chat/group."""
        normalized = normalize_chat_id(chat_id)
        if normalized in self.source_chats:
            self.source_chats.remove(normalized)
            return True
        return False

    def set_interval(self, minutes: float) -> None:
        """Set interval duration in minutes."""
        if minutes <= 0:
            raise ValueError("Interval minutes must be greater than zero")
        self.interval_minutes = float(minutes)

    def set_sender_mode(self, mode: str) -> str:
        """Set message dispatch identity ('user'/'myself', 'bot', or 'auto')."""
        cleaned = mode.strip().lower()
        if cleaned in ["user", "myself", "me"]:
            self.sender_mode = "user"
        elif cleaned in ["bot", "channel"]:
            self.sender_mode = "bot"
        elif cleaned in ["auto", "smart"]:
            self.sender_mode = "auto"
        else:
            raise ValueError(f"Invalid sender mode '{mode}'. Choose 'myself' (user), 'bot', or 'auto'.")
        return self.sender_mode
