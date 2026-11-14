"""
Telegram Message Forwarder Engine.
Supports forwarding messages to a list of channel/group IDs (both public and private),
duration-based periodic broadcasting/forwarding, and user login for restricted private groups.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

from telethon import TelegramClient, events
from telethon.errors import (
    ChannelPrivateError,
    ChatWriteForbiddenError,
    FloodWaitError,
    SessionPasswordNeededError,
    SlowModeWaitError,
    UserBannedInChannelError,
)
from telethon.tl.types import Message, MessageMediaWebPage

from forwarder_config import ForwarderConfig, normalize_chat_id

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("TelegramForwarder")


class ForwardResult(dict):
    """
    Result dictionary subclass preserving standard {"success": [...], "failed": [...]}
    equality while exposing rich .success_details and .failed_details.
    """

    def __init__(
        self,
        success: Optional[List[Union[str, int]]] = None,
        failed: Optional[List[Union[str, int]]] = None,
        success_details: Optional[List[Dict[str, Any]]] = None,
        failed_details: Optional[List[Dict[str, Any]]] = None,
    ):
        s_list = success or []
        f_list = failed or []
        super().__init__(success=s_list, failed=f_list)
        self.success_details: List[Dict[str, Any]] = success_details or []
        self.failed_details: List[Dict[str, Any]] = failed_details or []

    def get(self, key: str, default: Any = None) -> Any:
        if key == "success_details":
            return self.success_details
        if key == "failed_details":
            return self.failed_details
        return super().get(key, default)


class TelegramMessageForwarder:
    """
    Engine to manage Telegram authentication, message forwarding,
    and interval-based message broadcasts.
    """

    def __init__(
        self,
        config: Optional[ForwarderConfig] = None,
        config_path: Union[str, Path] = "forwarder_config.json",
        user_client: Optional[TelegramClient] = None,
        bot_client: Optional[TelegramClient] = None,
    ):
        self.config_path = Path(config_path)
        self.config = config or ForwarderConfig.load(self.config_path)
        self._user_client = user_client
        self._bot_client = bot_client
        self._is_running = False
        self._stop_event = asyncio.Event()

    def get_user_client(self) -> TelegramClient:
        """Initialize or return the Telethon user client."""
        if self._user_client is None:
            if not self.config.api_id or not self.config.api_hash:
                raise ValueError(
                    "API_ID and API_HASH are required for User login (to access private groups). "
                    "Obtain them from https://my.telegram.org."
                )
            self._user_client = TelegramClient(
                self.config.session_name,
                self.config.api_id,
                self.config.api_hash,
            )
        return self._user_client

    def get_bot_client(self) -> TelegramClient:
        """Initialize or return the Telethon bot client."""
        if self._bot_client is None:
            if not self.config.api_id or not self.config.api_hash:
                raise ValueError(
                    "API_ID and API_HASH are required to initialize the bot client. "
                    "Obtain them from https://my.telegram.org."
                )
            if not self.config.bot_token:
                raise ValueError("BOT_TOKEN is required to run the bot client.")
            self._bot_client = TelegramClient(
                f"{self.config.session_name}_bot",
                self.config.api_id,
                self.config.api_hash,
            )
        return self._bot_client

    async def login_user(
        self,
        phone_provider: Optional[Callable[[], str]] = None,
        code_provider: Optional[Callable[[], str]] = None,
        password_provider: Optional[Callable[[], str]] = None,
    ) -> bool:
        """
        Interactive or programmatic login for Telegram user accounts (essential for private groups).
        Prompts are wrapped with asyncio.to_thread to avoid blocking the event loop.
        """
        client = self.get_user_client()
        await client.connect()

        if await client.is_user_authorized():
            me = await client.get_me()
            logger.info("✅ Already authorized as: %s (ID: %s)", me.first_name, me.id)
            self.config.set_sender_mode("user")
            self.config.save(self.config_path)
            return True

        # Non-blocking input helpers
        async def get_input(prompt_text: str, custom_provider: Optional[Callable[[], str]] = None) -> str:
            if custom_provider:
                return custom_provider()
            return await asyncio.to_thread(input, prompt_text)

        phone = await get_input("📱 Enter your phone number with country code (e.g. +1234567890): ", phone_provider)
        phone = phone.strip()

        logger.info("Sending login code to %s...", phone)
        await client.send_code_request(phone)

        code = await get_input("🔑 Enter the Telegram verification code received: ", code_provider)
        code = code.strip()

        try:
            await client.sign_in(phone, code)
        except SessionPasswordNeededError:
            logger.info("Two-step verification (2FA) is enabled on this account.")
            pwd = await get_input("🔒 Enter your 2FA Cloud Password: ", password_provider)
            await client.sign_in(password=pwd.strip())

        me = await client.get_me()
        logger.info("🎉 Login successful! Connected as %s (@%s, ID: %s)", me.first_name, me.username, me.id)
        self.config.set_sender_mode("user")
        self.config.save(self.config_path)
        return True

    async def get_active_dispatch_client(self) -> TelegramClient:
        """
        Return the preferred dispatch client for sending messages based on sender_mode.
        Modes:
        - 'user': Send strictly as myself only (user account). Raises error if not logged in.
        - 'bot': Send strictly as the bot account.
        - 'auto': Send as myself if logged in, otherwise fall back to bot.
        """
        session_file = Path(f"{self.config.session_name}.session")
        if session_file.exists() and self._user_client is None:
            try:
                user_cli = self.get_user_client()
                if not user_cli.is_connected():
                    await user_cli.connect()
            except Exception as e:
                logger.warning("Could not auto-connect user client: %s", e)

        # Check user authorization
        user_is_authed = False
        if self._user_client:
            try:
                if not self._user_client.is_connected():
                    await self._user_client.connect()
                user_is_authed = await self._user_client.is_user_authorized()
            except Exception as e:
                logger.warning("Error checking user client authorization: %s", e)

        mode = (self.config.sender_mode or "auto").lower()

        if mode == "user":
            if user_is_authed and self._user_client:
                return self._user_client
            raise RuntimeError(
                "Mode is set to 'myself only' (user account), but you are not logged in! "
                "Send /login in the Telegram bot or run 'python login.py' in the terminal."
            )

        if mode == "bot":
            return self.get_bot_client()

        # 'auto' mode
        if user_is_authed and self._user_client:
            return self._user_client

        return self.get_bot_client()

    async def list_user_dialogs(self, limit: int = 100) -> List[Dict[str, Any]]:
        """List groups and channels the logged-in user is a member of."""
        client = self.get_user_client()
        if not client.is_connected():
            await client.connect()
        if not await client.is_user_authorized():
            raise RuntimeError("User client is not authorized. Please run 'python login.py' first.")

        dialog_list: List[Dict[str, Any]] = []
        async for dialog in client.iter_dialogs(limit=limit):
            if dialog.is_group or dialog.is_channel:
                dialog_list.append({
                    "id": dialog.id,
                    "title": dialog.title,
                    "is_group": dialog.is_group,
                    "is_channel": dialog.is_channel,
                })
        return dialog_list

    async def resolve_target_entity(self, client: TelegramClient, target: Union[int, str]):
        """Resolve a target peer entity, handling cache misses and dialog discovery."""
        target_id = normalize_chat_id(target)
        try:
            return await client.get_input_entity(target_id)
        except (ValueError, TypeError, KeyError):
            try:
                ent = await client.get_entity(target_id)
                return await client.get_input_entity(ent)
            except Exception:
                if hasattr(client, "is_bot"):
                    is_bot = await client.is_bot() if asyncio.iscoroutinefunction(client.is_bot) else client.is_bot
                    if not is_bot:
                        try:
                            await client.get_dialogs()
                            return await client.get_input_entity(target_id)
                        except Exception:
                            pass
                raise

    async def forward_message_to_targets(
        self,
        message: Union[Message, int],
        source_chat: Optional[Union[str, int]] = None,
        target_chats: Optional[List[Union[str, int]]] = None,
        as_copy: bool = False,
        caption_override: Optional[str] = None,
        client: Optional[TelegramClient] = None,
    ) -> Dict[str, List[Union[str, int]]]:
        """
        Forward or copy a Telegram message to all configured target groups/channels.
        Supports text, photos, videos, documents, and media with captions.
        Handles flood wait and permission errors gracefully.
        """
        active_client = client or await self.get_active_dispatch_client()
        if not active_client:
            raise RuntimeError("No active Telegram client available. Please login first.")

        targets = self.config.target_chats if target_chats is None else target_chats
        if not targets:
            logger.warning("No target chats specified for forwarding.")
            return {"success": [], "failed": []}

        message_to_send: Union[Message, Any] = message
        if as_copy and isinstance(message, int):
            if source_chat is None:
                raise ValueError("Source chat is required when message is provided as an integer ID")
            source_entity = await self.resolve_target_entity(active_client, source_chat)
            message_to_send = await active_client.get_messages(source_entity, ids=message)
            if isinstance(message_to_send, list):
                message_to_send = message_to_send[0] if message_to_send else None
            if message_to_send is None:
                raise ValueError(f"Message {message} could not be found in source chat {source_chat}")

        success_list: List[Union[str, int]] = []
        failed_list: List[Union[str, int]] = []
        success_details: List[Dict[str, Any]] = []
        failed_details: List[Dict[str, Any]] = []

        for target in targets:
            target_id = normalize_chat_id(target)
            target_title = str(target_id)
            retries = 3
            while retries > 0:
                try:
                    target_entity = await self.resolve_target_entity(active_client, target_id)
                    # Try getting human readable title if available
                    ent_title = getattr(target_entity, "title", None)
                    if isinstance(ent_title, str) and ent_title:
                        target_title = ent_title
                    elif hasattr(active_client, "get_entity"):
                        try:
                            full_ent = await active_client.get_entity(target_entity)
                            resolved_title = getattr(full_ent, "title", None) or getattr(full_ent, "name", None)
                            if isinstance(resolved_title, str) and resolved_title:
                                target_title = resolved_title
                        except Exception:
                            pass

                    has_media = hasattr(message_to_send, "media") and message_to_send.media
                    is_actual_file = has_media and not isinstance(message_to_send.media, MessageMediaWebPage)

                    if as_copy:
                        # Copy / direct send as myself (re-send media or text without 'Forwarded from' header)
                        if is_actual_file:
                            caption = caption_override if caption_override is not None else (getattr(message_to_send, "text", "") or getattr(message_to_send, "message", "") or "")
                            file_payload = message_to_send.media
                            if hasattr(message_to_send, "download_media"):
                                try:
                                    downloaded = await message_to_send.download_media(file=bytes)
                                    if downloaded:
                                        file_payload = downloaded
                                except Exception:
                                    pass
                            await active_client.send_file(
                                target_entity,
                                file_payload,
                                caption=caption,
                            )
                        elif hasattr(message_to_send, "text") and message_to_send.text:
                            text = caption_override if caption_override is not None else message_to_send.text
                            await active_client.send_message(target_entity, text)
                        elif hasattr(message_to_send, "message") and message_to_send.message:
                            text = caption_override if caption_override is not None else message_to_send.message
                            await active_client.send_message(target_entity, text)
                        else:
                            await active_client.send_message(target_entity, str(message_to_send))
                    else:
                        # Official Telegram Forward with copy fallback
                        if not isinstance(message_to_send, int):
                            try:
                                await active_client.forward_messages(target_entity, message_to_send)
                            except (SlowModeWaitError, ChatWriteForbiddenError, UserBannedInChannelError, ChannelPrivateError, FloodWaitError):
                                raise
                            except Exception as fwd_err:
                                logger.warning("forward_messages failed (%s), attempting direct copy fallback", fwd_err)
                                if is_actual_file:
                                    caption = caption_override if caption_override is not None else (getattr(message_to_send, "text", "") or getattr(message_to_send, "message", "") or "")
                                    file_payload = message_to_send.media
                                    if hasattr(message_to_send, "download_media"):
                                        try:
                                            dl = await message_to_send.download_media(file=bytes)
                                            if dl:
                                                file_payload = dl
                                        except Exception:
                                            pass
                                    await active_client.send_file(target_entity, file_payload, caption=caption)
                                elif hasattr(message_to_send, "text") and message_to_send.text:
                                    await active_client.send_message(target_entity, message_to_send.text)
                                elif hasattr(message_to_send, "message") and message_to_send.message:
                                    await active_client.send_message(target_entity, message_to_send.message)
                                else:
                                    await active_client.send_message(target_entity, str(message_to_send))
                        elif source_chat is not None:
                            src_entity = await self.resolve_target_entity(active_client, source_chat)
                            await active_client.forward_messages(target_entity, message_to_send, src_entity)
                        else:
                            raise ValueError("Source chat is required when message is provided as an integer ID")

                    logger.info("✅ Forwarded message to target: %s (%s)", target_title, target_id)
                    success_list.append(target_id)
                    success_details.append({"id": target_id, "title": target_title})
                    break

                except FloodWaitError as e:
                    logger.warning("⏳ FloodWaitError on %s: Sleeping for %d seconds...", target_id, e.seconds)
                    await asyncio.sleep(e.seconds + 1)
                    retries -= 1
                    if retries == 0:
                        reason = f"Telegram rate limit: need to wait {e.seconds}s (FloodWait)"
                        logger.error("❌ Flood wait retries exhausted for target %s", target_id)
                        failed_list.append(target_id)
                        failed_details.append({"id": target_id, "title": target_title, "reason": reason})
                        break
                except SlowModeWaitError as e:
                    reason = f"Slow mode active: Telegram requires a {e.seconds}s wait before sending another message in this group"
                    logger.error("❌ Slow mode error on target %s: %s", target_id, reason)
                    failed_list.append(target_id)
                    failed_details.append({"id": target_id, "title": target_title, "reason": reason})
                    break
                except ChatWriteForbiddenError as e:
                    reason = "You do not have permission to post messages in this chat (Admin-only or restricted group)"
                    logger.error("❌ Permission error on target %s: %s", target_id, reason)
                    failed_list.append(target_id)
                    failed_details.append({"id": target_id, "title": target_title, "reason": reason})
                    break
                except UserBannedInChannelError as e:
                    reason = "Your account is muted or banned from sending messages in this chat"
                    logger.error("❌ User banned on target %s: %s", target_id, reason)
                    failed_list.append(target_id)
                    failed_details.append({"id": target_id, "title": target_title, "reason": reason})
                    break
                except ChannelPrivateError as e:
                    reason = "Private channel/group: your account is not a member or was removed"
                    logger.error("❌ Channel private on target %s: %s", target_id, reason)
                    failed_list.append(target_id)
                    failed_details.append({"id": target_id, "title": target_title, "reason": reason})
                    break
                except (ValueError, TypeError, KeyError) as e:
                    reason = f"Could not find or resolve chat ({e}). Ensure your account has joined this group"
                    logger.error("❌ Resolve error on target %s: %s", target_id, reason)
                    failed_list.append(target_id)
                    failed_details.append({"id": target_id, "title": target_title, "reason": reason})
                    break
                except Exception as e:
                    reason = f"{type(e).__name__}: {e}"
                    logger.error("❌ Failed to forward to target %s: %s", target_id, reason)
                    failed_list.append(target_id)
                    failed_details.append({"id": target_id, "title": target_title, "reason": reason})
                    break

            if retries == 0 and target_id not in success_list and target_id not in failed_list:
                reason = "Flood wait retries exhausted"
                logger.error("❌ Flood wait retries exhausted for target %s", target_id)
                failed_list.append(target_id)
                failed_details.append({"id": target_id, "title": target_title, "reason": reason})

            # Rate-limiting pause between group dispatches
            if self.config.delay_between_chats_sec > 0:
                await asyncio.sleep(self.config.delay_between_chats_sec)

        return ForwardResult(
            success=success_list,
            failed=failed_list,
            success_details=success_details,
            failed_details=failed_details,
        )

    async def broadcast_text_to_targets(
        self,
        text: str,
        target_chats: Optional[List[Union[str, int]]] = None,
        client: Optional[TelegramClient] = None,
    ) -> ForwardResult:
        """Broadcast a text message directly to all target groups/channels."""
        active_client = client or await self.get_active_dispatch_client()
        if not active_client:
            raise RuntimeError("No active Telegram client available.")

        targets = target_chats or self.config.target_chats
        success_list: List[Union[str, int]] = []
        failed_list: List[Union[str, int]] = []
        success_details: List[Dict[str, Any]] = []
        failed_details: List[Dict[str, Any]] = []

        for target in targets:
            target_id = normalize_chat_id(target)
            target_title = str(target_id)
            try:
                entity = await self.resolve_target_entity(active_client, target_id)
                ent_title = getattr(entity, "title", None)
                if isinstance(ent_title, str) and ent_title:
                    target_title = ent_title
                elif hasattr(active_client, "get_entity"):
                    try:
                        full_ent = await active_client.get_entity(entity)
                        resolved_title = getattr(full_ent, "title", None) or getattr(full_ent, "name", None)
                        if isinstance(resolved_title, str) and resolved_title:
                            target_title = resolved_title
                    except Exception:
                        pass
                await active_client.send_message(entity, text)
                logger.info("✅ Sent message to target: %s (%s)", target_title, target_id)
                success_list.append(target_id)
                success_details.append({"id": target_id, "title": target_title})
            except SlowModeWaitError as e:
                reason = f"Slow mode active: Telegram requires a {e.seconds}s wait before sending another message in this group"
                logger.error("❌ Failed to send message to %s: %s", target_id, reason)
                failed_list.append(target_id)
                failed_details.append({"id": target_id, "title": target_title, "reason": reason})
            except ChatWriteForbiddenError as e:
                reason = "Write forbidden: admin-only group"
                logger.error("❌ Failed to send message to %s: %s", target_id, reason)
                failed_list.append(target_id)
                failed_details.append({"id": target_id, "title": target_title, "reason": reason})
            except Exception as e:
                reason = f"{type(e).__name__}: {e}"
                logger.error("❌ Failed to send message to %s: %s", target_id, reason)
                failed_list.append(target_id)
                failed_details.append({"id": target_id, "title": target_title, "reason": reason})

            if self.config.delay_between_chats_sec > 0:
                await asyncio.sleep(self.config.delay_between_chats_sec)

        return ForwardResult(
            success=success_list,
            failed=failed_list,
            success_details=success_details,
            failed_details=failed_details,
        )

    async def run_periodic_forwarder(
        self,
        interval_minutes: Optional[float] = None,
        source_chat: Optional[Union[str, int]] = None,
        target_chats: Optional[List[Union[str, int]]] = None,
        message_text: Optional[str] = None,
        message_obj: Optional[Union[Message, Any]] = None,
        as_copy: bool = False,
        client: Optional[TelegramClient] = None,
        progress_callback: Optional[Callable[[Dict[str, Any], int], Any]] = None,
        skip_first_run: bool = False,
    ) -> None:
        """
        Periodically forward messages or media to target groups every `interval_minutes`.
        Can be cancelled by calling stop().
        """
        interval = interval_minutes if interval_minutes is not None else self.config.interval_minutes
        if interval <= 0:
            raise ValueError("Interval must be positive")

        targets = target_chats or self.config.target_chats
        src = source_chat or (self.config.source_chats[0] if self.config.source_chats else None)
        text = message_text or self.config.periodic_message_text

        self._is_running = True
        self._stop_event.clear()
        sleep_seconds = interval * 60.0

        logger.info(
            "🚀 Starting Periodic Forwarder: Interval = %.2f minutes (%.0f seconds), Targets = %s",
            interval,
            sleep_seconds,
            targets,
        )

        active_client = client or await self.get_active_dispatch_client()
        if not active_client:
            raise RuntimeError("No Telegram client initialized for forwarder.")

        run_count = 0
        try:
            if skip_first_run:
                logger.info("First run was executed immediately; sleeping for %.2f minutes...", interval)
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=sleep_seconds)
                except asyncio.TimeoutError:
                    pass

            while not self._stop_event.is_set():
                run_count += 1
                logger.info("⏰ Executing scheduled forwarding run #%d...", run_count)
                run_res: Optional[Dict[str, Any]] = None

                if message_obj is not None:
                    run_res = await self.forward_message_to_targets(
                        message_obj,
                        target_chats=targets,
                        as_copy=as_copy,
                        client=active_client,
                    )
                elif src:
                    src_id = normalize_chat_id(src)
                    messages = await active_client.get_messages(src_id, limit=1)
                    if messages:
                        latest_msg = messages[0]
                        run_res = await self.forward_message_to_targets(
                            latest_msg,
                            source_chat=src_id,
                            target_chats=targets,
                            as_copy=as_copy,
                            client=active_client,
                        )
                    else:
                        logger.warning("No messages found in source chat %s", src_id)
                elif text:
                    run_res = await self.broadcast_text_to_targets(text, target_chats=targets, client=active_client)
                else:
                    logger.warning("Periodic runner invoked without source_chat, message_obj, or message_text.")

                if run_res is not None and progress_callback:
                    try:
                        if asyncio.iscoroutinefunction(progress_callback):
                            await progress_callback(run_res, run_count)
                        else:
                            progress_callback(run_res, run_count)
                    except Exception as cb_err:
                        logger.warning("Progress callback raised: %s", cb_err)

                logger.info("Sleeping for %.2f minutes until next run...", interval)
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=sleep_seconds)
                    break  # If stop event is set
                except asyncio.TimeoutError:
                    continue  # Timeout expired, loop runs next iteration
        finally:
            self._is_running = False
            logger.info("⏹️ Periodic forwarder stopped.")

    def stop(self) -> None:
        """Signal the periodic forwarder to halt."""
        self._is_running = False
        self._stop_event.set()

    @property
    def is_running(self) -> bool:
        return self._is_running


async def main() -> None:
    parser = argparse.ArgumentParser(description="Telegram Message Forwarder Bot")
    parser.add_argument("--login", action="store_true", help="Interactive Telegram User login (for private groups)")
    parser.add_argument("--list-groups", action="store_true", help="List all joined public/private groups with IDs")
    parser.add_argument("--bot", action="store_true", help="Launch Telegram Bot controller")
    parser.add_argument("--run", action="store_true", help="Run periodic forwarder with saved settings")
    parser.add_argument("--config", default="forwarder_config.json", help="Path to config file")
    parser.add_argument("--interval", type=float, help="Interval in minutes between forwards")
    parser.add_argument("--source", type=str, help="Source chat ID or username")
    parser.add_argument("--targets", nargs="+", help="Target group/channel IDs or handles")
    parser.add_argument("--text", type=str, help="Periodic text message to broadcast")
    parser.add_argument("--as-copy", action="store_true", help="Send as new copy instead of official forward")
    args = parser.parse_args()

    cfg = ForwarderConfig.load(args.config)
    if args.interval:
        cfg.set_interval(args.interval)
    if args.source:
        cfg.add_source(args.source)
    if args.targets:
        for t in args.targets:
            cfg.add_target(t)
    if args.text:
        cfg.periodic_message_text = args.text
    if args.as_copy:
        cfg.send_as_copy = True
    cfg.save(args.config)

    forwarder = TelegramMessageForwarder(config=cfg, config_path=args.config)

    if args.login:
        print("🔐 Starting Telegram User Login (necessary for private groups)...")
        await forwarder.login_user()
        print("✅ Session saved successfully to disk.")
        return

    if args.list_groups:
        print("📋 Fetching your joined groups and channels...")
        try:
            dialogs = await forwarder.list_user_dialogs()
            if not dialogs:
                print("No groups found.")
            for i, d in enumerate(dialogs, 1):
                gtype = "Channel" if d.get("is_channel") else "Group"
                print(f"{i}. [{gtype}] {d.get('title')} -> ID: {d.get('id')}")
        except Exception as e:
            print(f"❌ Error: {e}")
        return

    if args.run:
        print("🚀 Running Message Forwarder with Keep-Alive...")
        user_cli = forwarder.get_user_client()
        await user_cli.start()
        while True:
            try:
                await forwarder.run_periodic_forwarder(
                    interval_minutes=cfg.interval_minutes,
                    source_chat=cfg.source_chats[0] if cfg.source_chats else None,
                    target_chats=cfg.target_chats,
                    message_text=cfg.periodic_message_text,
                    as_copy=cfg.send_as_copy,
                    client=user_cli,
                )
                break
            except Exception as e:
                logger.error("Periodic forwarder crashed with %s. Restarting in 5s...", e)
                await asyncio.sleep(5)
        return

    # Default action: launch the message forwarder bot with persistent keep-alive
    from bot_controller import run_bot_controller
    print("📨 Launching Telegram Message Forwarder Bot (with persistent keep-alive)...")
    await run_bot_controller(forwarder, keep_alive=True)


if __name__ == "__main__":
    asyncio.run(main())
