"""
Telegram Bot Controller for Telegram Message Forwarder.
Allows managing target groups, duration interval in minutes,
and controlling forwarding directly via Telegram bot chat commands.
"""

from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path
from typing import Any, Dict, Optional

from telethon import TelegramClient, events
from telethon.errors import (
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    SessionPasswordNeededError,
)
from telethon.tl.types import Message

from forwarder_config import ForwarderConfig, normalize_chat_id
from telegram_forwarder import TelegramMessageForwarder

logger = logging.getLogger("BotController")


def format_dispatch_results(result: Dict[str, Any], sender_label: str) -> str:
    """Format rich human-readable forwarding results including successes, failures, and reasons."""
    success_list = result.get("success", [])
    failed_list = result.get("failed", [])
    success_details = result.get("success_details", [])
    failed_details = result.get("failed_details", [])

    lines = [
        "📊 **Message Forwarding Report**",
        f"👤 Sent via: **{sender_label}**\n",
    ]

    if success_list:
        lines.append(f"✅ **Successful ({len(success_list)}):**")
        for item in success_details:
            title = item.get("title") or str(item.get("id"))
            chat_id = item.get("id")
            lines.append(f"• **{title}** (`{chat_id}`)")
        if not success_details:
            for tid in success_list:
                lines.append(f"• `{tid}`")
        lines.append("")

    if failed_list:
        lines.append(f"❌ **Failed ({len(failed_list)}):**")
        for item in failed_details:
            title = item.get("title") or str(item.get("id"))
            chat_id = item.get("id")
            reason = item.get("reason", "Unknown error")
            lines.append(f"• **{title}** (`{chat_id}`)\n  ⚠️ *Reason:* {reason}")
        if not failed_details:
            for tid in failed_list:
                lines.append(f"• `{tid}`")
        lines.append("")

    if not success_list and not failed_list:
        lines.append("ℹ️ No target groups were processed.")

    return "\n".join(lines).strip()


class TelegramBotController:
    """Controls the Telegram message forwarder using bot commands."""

    def __init__(self, forwarder: TelegramMessageForwarder):
        self.forwarder = forwarder
        self.config = forwarder.config
        self.bot_client = forwarder.get_bot_client()
        self._periodic_task: Optional[asyncio.Task] = None
        self._handlers_registered: bool = False
        self._login_states: Dict[int, Dict[str, Any]] = {}
        self._forward_wizard_states: Dict[int, Dict[str, Any]] = {}
        self._last_dispatch_result: Optional[Dict[str, Any]] = None

    def register_handlers(self) -> None:
        """Register command handlers on the bot client."""
        if self._handlers_registered:
            return
        client = self.bot_client

        @client.on(events.NewMessage(pattern=r"^/(?:start|help)(?:@\w+)?(?:\s.*)?$"))
        async def handle_start(event: events.NewMessage.Event) -> None:
            logger.info("Received /start command from %s", event.sender_id)
            help_text = (
                "🤖 **Telegram Message Forwarder Bot**\n\n"
                "A simple system to forward messages to your list of groups.\n\n"
                "🚀 **How to Use:**\n"
                "1️⃣ **Add Target Groups**: `/addtarget <chat_id>` (e.g. `/addtarget -1001234567890`)\n"
                "2️⃣ **Start Forwarding**: Type `/forward` (or `/fprward`)\n"
                "   • Bot will ask you to forward/send the message you want to transfer.\n"
                "   • Then it will ask you for the interval in minutes.\n"
                "   • Then it starts forwarding immediately!\n\n"
                "⚙️ **All Commands:**\n"
                "• `/forward` - Start 2-step forwarding setup wizard\n"
                "• `/stop` - Stop automated forwarding loop\n"
                "• `/addtarget <chat_id>` - Add group ID to target list\n"
                "• `/removetarget <chat_id>` - Remove group ID from list\n"
                "• `/targets` - View all configured target group IDs\n"
                "• `/login` - Log into your personal account (for private & anti-bot groups)\n"
                "• `/logout` - Log out your personal account\n"
                "• `/sender [myself|bot]` - Toggle sender identity (`/sender myself` sends as yourself only)\n"
                "• `/mygroups` - List all your joined groups & IDs\n"
                "• `/status` - Check current forwarder status & active sender\n"
                "• `/cancel` - Cancel active setup wizard"
            )
            await event.reply(help_text)

        @client.on(events.NewMessage(pattern=r"^/login(?:@\w+)?(?:\s.*)?$"))
        async def handle_login_cmd(event: events.NewMessage.Event) -> None:
            logger.info("Received /login command from %s", event.sender_id)
            user_cli = self.forwarder.get_user_client()
            if not user_cli.is_connected():
                await user_cli.connect()
            if await user_cli.is_user_authorized():
                me = await user_cli.get_me()
                self.config.set_sender_mode("user")
                self.config.save(self.forwarder.config_path)
                await event.reply(
                    f"✅ **You are already logged in!**\n\n"
                    f"👤 Account: **{me.first_name}** (@{me.username or 'none'}, ID: `{me.id}`)\n"
                    f"🛡️ Active Mode: **Myself Only** (`user`)\n\n"
                    f"All messages in this mode are sent directly from **yourself**.\n"
                    f"To switch accounts, send `/logout` first."
                )
                return

            self._login_states[event.sender_id] = {"step": "waiting_phone"}
            await event.reply(
                "📱 **Telegram In-Bot Login (Send as Myself)**\n\n"
                "Please enter your **phone number** with country code:\n"
                "*(e.g. `+1234567890` or `+919876543210`)*\n\n"
                "Send `/cancel` at any point to abort."
            )

        @client.on(events.NewMessage(pattern=r"^/cancel(?:@\w+)?(?:\s.*)?$"))
        async def handle_cancel_cmd(event: events.NewMessage.Event) -> None:
            logger.info("Received /cancel command from %s", event.sender_id)
            cancelled = False
            if event.sender_id in self._login_states:
                del self._login_states[event.sender_id]
                cancelled = True
            if event.sender_id in self._forward_wizard_states:
                del self._forward_wizard_states[event.sender_id]
                cancelled = True

            if cancelled:
                await event.reply("❌ Current setup wizard has been cancelled.")
            else:
                await event.reply("ℹ️ No active setup to cancel.")

        @client.on(events.NewMessage(pattern=r"^/logout(?:@\w+)?(?:\s.*)?$"))
        async def handle_logout_cmd(event: events.NewMessage.Event) -> None:
            logger.info("Received /logout command from %s", event.sender_id)
            user_cli = self.forwarder._user_client
            session_file = Path(f"{self.config.session_name}.session")
            if user_cli or session_file.exists():
                try:
                    if user_cli and user_cli.is_connected():
                        await user_cli.log_out()
                except Exception:
                    pass
                if session_file.exists():
                    session_file.unlink(missing_ok=True)
                self.forwarder._user_client = None
                self.config.set_sender_mode("bot")
                self.config.save(self.forwarder.config_path)
                await event.reply(
                    "👋 **Logged out successfully!**\n"
                    "Your session has been cleared and sender mode is reverted to Bot account."
                )
            else:
                await event.reply("ℹ️ No active user session is logged in.")

        @client.on(events.NewMessage(pattern=r"^/(?:sender|sendas)(?:@\w+)?(?:\s+(.+))?"))
        async def handle_sender_mode(event: events.NewMessage.Event) -> None:
            logger.info("Received /sender command from %s", event.sender_id)
            arg = (event.pattern_match.group(1) or "").strip().lower()
            if not arg:
                curr = self.config.sender_mode
                label = "👤 Myself Only (user account)" if curr == "user" else ("🤖 Bot Account" if curr == "bot" else "⚡ Auto")
                await event.reply(
                    f"ℹ️ Current Sender Mode: **{label}**\n\n"
                    f"To change mode, send:\n"
                    f"• `/sender myself` - Send strictly as yourself (bypasses bot bans)\n"
                    f"• `/sender bot` - Send as the bot account\n"
                    f"• `/sender auto` - Auto-detect (myself if logged in, else bot)"
                )
                return

            try:
                new_mode = self.config.set_sender_mode(arg)
                self.config.save(self.forwarder.config_path)
                if new_mode == "user":
                    user_authed = bool(self.forwarder._user_client and await self.forwarder._user_client.is_user_authorized())
                    warning = "" if user_authed else "\n⚠️ *Note: You are not logged in yet. Send /login in this chat to log in!*"
                    await event.reply(
                        f"🛡️ **Mode set to: Send as Myself Only (`user`)!**\n"
                        f"All messages and photos will now be sent strictly from your personal account.{warning}"
                    )
                elif new_mode == "bot":
                    await event.reply("🤖 **Mode set to: Bot Account (`bot`)!**\nMessages will be sent by @Testwala1Bot.")
                else:
                    await event.reply("⚡ **Mode set to: Auto (`auto`)!**\nUses your account if logged in, otherwise bot.")
            except ValueError as e:
                await event.reply(f"❌ {e}")

        @client.on(events.NewMessage)
        async def handle_conversations(event: events.NewMessage.Event) -> None:
            sender_id = event.sender_id
            text = (event.raw_text or "").strip()

            # Ignore non-cancel slash commands so their dedicated command handlers trigger
            if text.startswith("/") and text.lower() != "/cancel":
                return

            # 1. Forward Setup Wizard
            if sender_id in self._forward_wizard_states:
                if text.lower() == "/cancel":
                    del self._forward_wizard_states[sender_id]
                    await event.reply("❌ Forward setup has been cancelled.")
                    return

                wiz_state = self._forward_wizard_states[sender_id]
                step = wiz_state.get("step")

                if step == "waiting_message":
                    wiz_state["message"] = event.message
                    wiz_state["step"] = "waiting_interval"
                    await event.reply(
                        "⏱️ **Interval Setup (Step 2 of 2)**\n\n"
                        "Got your message!\n"
                        "Now please enter the **duration interval in minutes** between sends:\n\n"
                        "• Enter a number like `5` (or `10`, `60`) to repeat every X minutes\n"
                        "• Enter `0` or `now` to send it immediately once\n\n"
                        "*(Send `/cancel` at any time to abort)*"
                    )
                    return

                elif step == "waiting_interval":
                    input_text = text.lower()
                    if input_text in ["0", "now", "once", "send"]:
                        # Send once immediately
                        msg_to_send = wiz_state.get("message")
                        text_to_send = wiz_state.get("text")
                        cap_to_send = wiz_state.get("caption")
                        del self._forward_wizard_states[sender_id]

                        active_client = await self.forwarder.get_active_dispatch_client()
                        is_user = bool(self.forwarder._user_client and await self.forwarder._user_client.is_user_authorized())
                        sender_label = "👤 Your User Account" if is_user else "🤖 Bot Account"

                        await event.reply(f"🚀 Forwarding once via **{sender_label}** to {len(self.config.target_chats)} target groups...")
                        if msg_to_send:
                            res = await self.forwarder.forward_message_to_targets(
                                msg_to_send,
                                target_chats=self.config.target_chats,
                                as_copy=self.config.send_as_copy or bool(cap_to_send),
                                caption_override=cap_to_send,
                                client=active_client,
                            )
                        elif text_to_send:
                            res = await self.forwarder.broadcast_text_to_targets(
                                text_to_send,
                                target_chats=self.config.target_chats,
                                client=active_client,
                            )
                        else:
                            await event.reply("⚠️ No message found to forward.")
                            return

                        self._last_dispatch_result = res
                        report = format_dispatch_results(res, sender_label)
                        await event.reply(report)
                        return

                    # Parse numeric interval in minutes
                    try:
                        mins = float(input_text)
                        if mins <= 0:
                            raise ValueError
                    except ValueError:
                        await event.reply("⚠️ Please enter a positive number of minutes (e.g. `5` or `10`), or `0` to send once.")
                        return

                    msg_to_send = wiz_state.get("message")
                    text_to_send = wiz_state.get("text")
                    cap_to_send = wiz_state.get("caption")
                    del self._forward_wizard_states[sender_id]

                    self.config.set_interval(mins)
                    self.config.save(self.forwarder.config_path)

                    active_client = await self.forwarder.get_active_dispatch_client()
                    is_user = bool(self.forwarder._user_client and await self.forwarder._user_client.is_user_authorized())
                    sender_label = "👤 Your User Account" if is_user else "🤖 Bot Account"

                    # If previous periodic task is running, stop it
                    if self.forwarder.is_running:
                        self.forwarder.stop()
                        if self._periodic_task:
                            self._periodic_task.cancel()
                            self._periodic_task = None

                    # Run Initial Run #1 immediately so user gets immediate, full visibility
                    await event.reply(
                        f"🚀 **Starting Forwarder!**\n"
                        f"Executing initial send to **{len(self.config.target_chats)} target groups**..."
                    )

                    if msg_to_send:
                        res1 = await self.forwarder.forward_message_to_targets(
                            msg_to_send,
                            target_chats=self.config.target_chats,
                            as_copy=self.config.send_as_copy or bool(cap_to_send),
                            caption_override=cap_to_send,
                            client=active_client,
                        )
                    elif text_to_send:
                        res1 = await self.forwarder.broadcast_text_to_targets(
                            text_to_send,
                            target_chats=self.config.target_chats,
                            client=active_client,
                        )
                    else:
                        await event.reply("⚠️ No message found to forward.")
                        return

                    self._last_dispatch_result = res1
                    report1 = format_dispatch_results(res1, sender_label)

                    await event.reply(
                        f"✨ **Initial Run Report:**\n\n"
                        f"{report1}\n\n"
                        f"⏱️ **Periodic schedule activated!**\n"
                        f"• Frequency: **Every {mins} minutes**\n"
                        f"• Next automated run scheduled in **{mins} minutes**\n"
                        f"*(Send `/stop` anytime to halt)*"
                    )

                    # Automated run notifier
                    async def notify_periodic(run_res: Dict[str, Any], count: int) -> None:
                        self._last_dispatch_result = run_res
                        p_report = format_dispatch_results(run_res, sender_label)
                        try:
                            await client.send_message(
                                sender_id,
                                f"⏰ **Automated Run #{count} Completed**\n\n"
                                f"{p_report}\n\n"
                                f"Next automated run in **{mins} minutes** (Send `/stop` to halt)."
                            )
                        except Exception as n_err:
                            logger.warning("Could not send automated run update to %s: %s", sender_id, n_err)

                    # Start periodic forwarding loop (with skip_first_run=True since Run #1 was executed above)
                    self._periodic_task = asyncio.create_task(
                        self.forwarder.run_periodic_forwarder(
                            interval_minutes=mins,
                            target_chats=self.config.target_chats,
                            message_obj=msg_to_send,
                            message_text=text_to_send,
                            as_copy=self.config.send_as_copy or bool(cap_to_send),
                            client=active_client,
                            progress_callback=notify_periodic,
                            skip_first_run=True,
                        )
                    )
                    return

            # 2. Login Conversation
            if sender_id not in self._login_states:
                return

            state = self._login_states[sender_id]
            user_cli = self.forwarder.get_user_client()
            if not user_cli.is_connected():
                await user_cli.connect()

            step = state.get("step")

            if step == "waiting_phone":
                phone = re.sub(r"[\s\-\(\)]", "", text)
                if not re.fullmatch(r"\+?\d{7,16}", phone):
                    await event.reply("⚠️ Invalid phone number format. Please provide full international format, e.g. `+1234567890`.")
                    return
                if not phone.startswith("+"):
                    phone = f"+{phone}"

                try:
                    await event.reply(f"⏳ Requesting Telegram verification code for `{phone}`...")
                    res = await user_cli.send_code_request(phone)
                    state["phone"] = phone
                    state["phone_code_hash"] = res.phone_code_hash
                    state["step"] = "waiting_code"
                    await event.reply(
                        f"📩 **Verification Code Sent to {phone}!**\n\n"
                        f"Please reply here with the code you received in Telegram.\n"
                        f"*(Tip: You can separate digits with spaces like `1 2 3 4 5` if Telegram restricts code sharing)*\n\n"
                        f"Send `/cancel` to abort."
                    )
                except PhoneNumberInvalidError:
                    await event.reply("❌ The phone number you entered is invalid. Please check and try again, or send `/cancel`.")
                except Exception as e:
                    logger.error("Error requesting code: %s", e)
                    await event.reply(f"❌ Error requesting login code: {e}\nPlease check and try again, or send `/cancel`.")

            elif step == "waiting_code":
                code = re.sub(r"\D", "", text)
                if not code:
                    await event.reply("⚠️ Please enter the digits of your verification code (e.g. `12345` or `1 2 3 4 5`).")
                    return

                try:
                    await user_cli.sign_in(
                        phone=state["phone"],
                        code=code,
                        phone_code_hash=state["phone_code_hash"],
                    )
                    me = await user_cli.get_me()
                    del self._login_states[sender_id]
                    self.config.set_sender_mode("user")
                    self.config.save(self.forwarder.config_path)
                    await event.reply(
                        f"🎉 **Login Successful!**\n\n"
                        f"👤 Connected as: **{me.first_name}** (@{me.username or 'none'}, ID: `{me.id}`)\n"
                        f"🛡️ Mode enabled: **Send as Myself Only** (`user`)\n\n"
                        f"✅ All forwards and broadcasts will now be sent **directly from YOUR account**, bypassing all bot restrictions in private groups!\n\n"
                        f"Send `/mygroups` to see all your group IDs."
                    )
                except SessionPasswordNeededError:
                    state["step"] = "waiting_password"
                    await event.reply(
                        "🔒 **Two-Step Verification (2FA) Required**\n\n"
                        "This account has Cloud 2FA enabled. Please reply with your **2FA Password**:"
                    )
                except PhoneCodeInvalidError:
                    await event.reply("❌ Invalid verification code. Please double-check and send the code again (e.g. `1 2 3 4 5`), or send `/cancel`.")
                except PhoneCodeExpiredError:
                    del self._login_states[sender_id]
                    await event.reply("❌ The verification code has expired. Please send `/login` to start again.")
                except Exception as e:
                    logger.error("Error signing in with code: %s", e)
                    await event.reply(f"❌ Error verifying code: {e}\nTry again or send `/cancel`.")

            elif step == "waiting_password":
                pwd = text
                try:
                    await user_cli.sign_in(password=pwd)
                    me = await user_cli.get_me()
                    del self._login_states[sender_id]
                    self.config.set_sender_mode("user")
                    self.config.save(self.forwarder.config_path)
                    await event.reply(
                        f"🎉 **Login Successful with 2FA!**\n\n"
                        f"👤 Connected as: **{me.first_name}** (@{me.username or 'none'}, ID: `{me.id}`)\n"
                        f"🛡️ Mode enabled: **Send as Myself Only** (`user`)\n\n"
                        f"✅ All messages will now be sent directly from your account!"
                    )
                except PasswordHashInvalidError:
                    await event.reply("❌ Incorrect 2FA password. Please try again, or send `/cancel`.")
                except Exception as e:
                    logger.error("Error signing in with password: %s", e)
                    await event.reply(f"❌ Error during 2FA sign in: {e}\nTry again or send `/cancel`.")

        @client.on(events.NewMessage(pattern=r"^/addtarget(?:\s+(.+))?"))
        async def handle_add_target(event: events.NewMessage.Event) -> None:
            arg = event.pattern_match.group(1)
            if not arg:
                await event.reply("⚠️ Usage: `/addtarget <group_or_channel_id>` (e.g. `/addtarget -1001234567890`)")
                return
            chat_id = arg.strip()
            norm_id = normalize_chat_id(chat_id)
            title = None
            try:
                cli = await self.forwarder.get_active_dispatch_client()
                ent = await self.forwarder.resolve_target_entity(cli, norm_id)
                if hasattr(ent, "title") and ent.title:
                    title = ent.title
                elif hasattr(cli, "get_entity"):
                    full = await cli.get_entity(ent)
                    title = getattr(full, "title", None) or getattr(full, "name", None)
            except Exception as e:
                logger.debug("Could not resolve title for new target: %s", e)

            added = self.config.add_target(norm_id)
            self.config.save(self.forwarder.config_path)
            title_str = f" (**{title}**)" if title else ""
            if added:
                await event.reply(f"✅ Added target: `{norm_id}`{title_str}\nTotal targets: **{len(self.config.target_chats)}**")
            else:
                await event.reply(f"ℹ️ Target `{norm_id}`{title_str} is already in the list.")

        @client.on(events.NewMessage(pattern=r"^/removetarget(?:\s+(.+))?"))
        async def handle_remove_target(event: events.NewMessage.Event) -> None:
            arg = event.pattern_match.group(1)
            if not arg:
                await event.reply("⚠️ Usage: `/removetarget <group_or_channel_id>`")
                return
            chat_id = arg.strip()
            removed = self.config.remove_target(chat_id)
            self.config.save(self.forwarder.config_path)
            if removed:
                await event.reply(f"🗑️ Removed target: `{normalize_chat_id(chat_id)}`\nTotal targets remaining: {len(self.config.target_chats)}")
            else:
                await event.reply(f"⚠️ Target `{chat_id}` not found in list.")

        @client.on(events.NewMessage(pattern=r"^/targets(?:@\w+)?(?:\s.*)?$"))
        async def handle_list_targets(event: events.NewMessage.Event) -> None:
            if not self.config.target_chats:
                await event.reply("ℹ️ No target groups configured yet. Use `/addtarget <chat_id>` to add some.")
                return
            msg = "📋 **Configured Target Groups / Channels:**\n"
            for i, target in enumerate(self.config.target_chats, 1):
                msg += f"{i}. `{target}`\n"
            await event.reply(msg)

        @client.on(events.NewMessage(pattern=r"^/source(?:@\w+)?(?:\s+(.+))?"))
        async def handle_set_source(event: events.NewMessage.Event) -> None:
            arg = event.pattern_match.group(1)
            if not arg:
                src = self.config.source_chats[0] if self.config.source_chats else "None"
                await event.reply(f"ℹ️ Current source channel: `{src}`\nTo change: `/source <channel_id>`")
                return
            self.config.source_chats = [normalize_chat_id(arg.strip())]
            self.config.save(self.forwarder.config_path)
            await event.reply(f"✅ Source channel set to: `{self.config.source_chats[0]}`")

        @client.on(events.NewMessage(pattern=r"^/interval(?:@\w+)?(?:\s+(.+))?"))
        async def handle_set_interval(event: events.NewMessage.Event) -> None:
            arg = event.pattern_match.group(1)
            if not arg:
                await event.reply(f"ℹ️ Current interval: **{self.config.interval_minutes} minutes**\nTo change: `/interval <minutes>` (e.g. `/interval 10`)")
                return
            try:
                mins = float(arg.strip())
                if mins <= 0:
                    raise ValueError
                self.config.set_interval(mins)
                self.config.save(self.forwarder.config_path)
                await event.reply(f"⏱️ Forwarding interval updated to: **{mins} minutes** ({mins * 60:.0f} seconds)")
            except ValueError:
                await event.reply("❌ Invalid duration. Please provide a positive number of minutes, e.g. `/interval 5`")

        @client.on(events.NewMessage(pattern=r"^/mode(?:@\w+)?(?:\s+(.+))?"))
        async def handle_set_mode(event: events.NewMessage.Event) -> None:
            arg = (event.pattern_match.group(1) or "").strip().lower()
            if arg in ["copy", "clone"]:
                self.config.send_as_copy = True
                self.config.save(self.forwarder.config_path)
                await event.reply("✅ Mode set to: **Copy** (messages re-sent without 'Forwarded from' header)")
            elif arg in ["forward", "official"]:
                self.config.send_as_copy = False
                self.config.save(self.forwarder.config_path)
                await event.reply("✅ Mode set to: **Forward** (official Telegram forward tag preserved)")
            else:
                curr = "Copy" if self.config.send_as_copy else "Forward"
                await event.reply(f"ℹ️ Current mode: **{curr}**\nUse `/mode forward` or `/mode copy` to toggle.")

        @client.on(events.NewMessage(pattern=r"^/f(?:or|pr)ward(?:@\w+)?(?:\s+(.+))?"))
        async def handle_manual_forward(event: events.NewMessage.Event) -> None:
            if not self.config.target_chats:
                await event.reply(
                    "⚠️ **No target groups added yet!**\n\n"
                    "Please add at least one target group first using:\n"
                    "`/addtarget <group_id>` (e.g. `/addtarget -1001234567890`)\n"
                    "*(Or send `/mygroups` to pick from your joined groups)*."
                )
                return

            reply_msg = await event.get_reply_message()
            text_arg = event.pattern_match.group(1)

            if reply_msg:
                self._forward_wizard_states[event.sender_id] = {
                    "step": "waiting_interval",
                    "message": reply_msg,
                    "caption": text_arg.strip() if text_arg else None,
                }
                await event.reply(
                    "📩 **Got your replied message!**\n\n"
                    "⏱️ **Step 2: Enter Duration Interval**\n"
                    "Please enter the **interval in minutes** between sends:\n\n"
                    "• Enter a number like `5` (or `10`, `60`) to repeat every X minutes\n"
                    "• Enter `0` or `now` to send immediately once\n\n"
                    "*(Send `/cancel` at any time to abort)*"
                )
                return

            if event.message.media:
                self._forward_wizard_states[event.sender_id] = {
                    "step": "waiting_interval",
                    "message": event.message,
                    "caption": text_arg.strip() if text_arg else "",
                }
                await event.reply(
                    "📷 **Got your photo/media!**\n\n"
                    "⏱️ **Step 2: Enter Duration Interval**\n"
                    "Please enter the **interval in minutes** between sends:\n\n"
                    "• Enter a number like `5` (or `10`, `60`) to repeat every X minutes\n"
                    "• Enter `0` or `now` to send immediately once\n\n"
                    "*(Send `/cancel` at any time to abort)*"
                )
                return

            if text_arg:
                self._forward_wizard_states[event.sender_id] = {
                    "step": "waiting_interval",
                    "text": text_arg.strip(),
                }
                await event.reply(
                    f"📝 **Got your message:** \"{text_arg.strip()}\"\n\n"
                    "⏱️ **Step 2: Enter Duration Interval**\n"
                    "Please enter the **interval in minutes** between sends:\n\n"
                    "• Enter a number like `5` (or `10`, `60`) to repeat every X minutes\n"
                    "• Enter `0` or `now` to send immediately once\n\n"
                    "*(Send `/cancel` at any time to abort)*"
                )
                return

            # Default simple wizard: ask user for message first!
            self._forward_wizard_states[event.sender_id] = {"step": "waiting_message"}
            await event.reply(
                "📨 **Forward Setup (Step 1 of 2)**\n\n"
                "Please forward or send the message, photo, or document that you want to transfer to your target groups.\n\n"
                "*(Send `/cancel` at any time to abort)*"
            )

        @client.on(events.NewMessage(pattern=r"^/forward_last(?:@\w+)?(?:\s.*)?$"))
        async def handle_forward_last(event: events.NewMessage.Event) -> None:
            if not self.config.source_chats:
                await event.reply("⚠️ No source channel configured. Set one with `/source <channel_id>`.")
                return
            src_id = self.config.source_chats[0]
            active_client = await self.forwarder.get_active_dispatch_client()

            try:
                msgs = await active_client.get_messages(src_id, limit=1)
                if not msgs:
                    await event.reply(f"⚠️ No messages found in source `{src_id}`.")
                    return
                latest_msg = msgs[0]
                await event.reply(f"Forwarding latest message ID {latest_msg.id} from `{src_id}` to targets...")
                res = await self.forwarder.forward_message_to_targets(
                    latest_msg,
                    source_chat=src_id,
                    target_chats=self.config.target_chats,
                    as_copy=self.config.send_as_copy,
                    client=active_client,
                )
                await event.reply(f"✅ Finished! Success: {len(res['success'])}, Failed: {len(res['failed'])}")
            except Exception as e:
                await event.reply(f"❌ Error fetching from source `{src_id}`: {e}")

        @client.on(events.NewMessage(pattern=r"^/startforwarder(?:@\w+)?(?:\s.*)?$"))
        async def handle_start_forwarder(event: events.NewMessage.Event) -> None:
            if self.forwarder.is_running:
                await event.reply("⚠️ Periodic forwarder is already active!")
                return
            if not self.config.target_chats:
                await event.reply("⚠️ Please add target groups first using `/addtarget <chat_id>`.")
                return
            if not self.config.source_chats and not self.config.periodic_message_text:
                await event.reply("⚠️ Please configure a `/source <channel_id>` or a broadcast text message first.")
                return

            active_client = await self.forwarder.get_active_dispatch_client()
            is_user = bool(self.forwarder._user_client and await self.forwarder._user_client.is_user_authorized())

            self._periodic_task = asyncio.create_task(
                self.forwarder.run_periodic_forwarder(
                    interval_minutes=self.config.interval_minutes,
                    source_chat=self.config.source_chats[0] if self.config.source_chats else None,
                    target_chats=self.config.target_chats,
                    message_text=self.config.periodic_message_text,
                    as_copy=self.config.send_as_copy,
                    client=active_client,
                )
            )
            await event.reply(
                f"🚀 **Periodic Forwarder Started!**\n"
                f"⏱️ Interval: **{self.config.interval_minutes} minutes**\n"
                f"🎯 Target groups: **{len(self.config.target_chats)}**\n"
                f"👤 Sender: **{'Your User Account (Allowed in anti-bot groups)' if is_user else 'Bot Account'}**"
            )

        @client.on(events.NewMessage(pattern=r"^/mygroups(?:@\w+)?(?:\s.*)?$"))
        async def handle_my_groups(event: events.NewMessage.Event) -> None:
            is_user = bool(self.forwarder._user_client and await self.forwarder._user_client.is_user_authorized())
            if not is_user:
                await event.reply(
                    "⚠️ **You are not logged in as a User!**\n\n"
                    "In groups where bots are blocked, you must log in with your account.\n"
                    "Send `/login` in this chat or run `python login.py`.\n"
                    "Once logged in, send `/mygroups` again to view all your group IDs!"
                )
                return

            await event.reply("🔍 Fetching all groups and channels your user account is in...")
            try:
                dialogs = await self.forwarder.list_user_dialogs(limit=50)
                if not dialogs:
                    await event.reply("ℹ️ No joined groups found.")
                    return

                msg = "📋 **Your Joined Groups & Channels:**\n\n"
                for i, d in enumerate(dialogs, 1):
                    kind = "Channel" if d["is_channel"] else "Group"
                    msg += f"{i}. [{kind}] **{d['title']}**\n`{d['id']}`\n"
                    if len(msg) > 3500:
                        await event.reply(msg)
                        msg = ""
                if msg:
                    msg += "\n💡 *Copy any ID and send:* `/addtarget <chat_id>`"
                    await event.reply(msg)
            except Exception as e:
                await event.reply(f"❌ Error fetching dialogs: {e}")

        @client.on(events.NewMessage(pattern=r"^/loginhelp(?:@\w+)?(?:\s.*)?$"))
        async def handle_login_help(event: events.NewMessage.Event) -> None:
            help_msg = (
                "🔐 **How to Send Messages to Groups Where Bots Are Blocked**\n\n"
                "Telegram bots are restricted from joining or sending to private or anti-bot groups.\n"
                "To send messages to those groups, **you use yourself as the forwarder** by logging into your Telegram account:\n\n"
                "1️⃣ Send `/login` right here in this chat.\n"
                "2️⃣ Reply with your phone number (e.g. `+1234567890`) and verification code.\n"
                "3️⃣ Once done, your account session is saved. All messages and forwards will now be sent **directly from YOUR account**, bypassing all bot restrictions!\n"
                "4️⃣ Send `/mygroups` here to see the IDs of all your private groups!"
            )
            await event.reply(help_msg)

        @client.on(events.NewMessage(pattern=r"^/(?:stop|stopforwarder)(?:@\w+)?(?:\s.*)?$"))
        async def handle_stop_forwarder(event: events.NewMessage.Event) -> None:
            if not self.forwarder.is_running:
                await event.reply("ℹ️ Periodic forwarder is not currently running.")
                return
            self.forwarder.stop()
            if self._periodic_task:
                self._periodic_task.cancel()
                self._periodic_task = None
            await event.reply("⏹️ Periodic forwarder has been stopped.")

        @client.on(events.NewMessage(pattern=r"^/status(?:@\w+)?(?:\s.*)?$"))
        async def handle_status(event: events.NewMessage.Event) -> None:
            status_emoji = "🟢 Running" if self.forwarder.is_running else "🔴 Stopped"
            mode_str = "Copy (No Forward Tag)" if self.config.send_as_copy else "Forward (Official Header)"
            user_authed = bool(self.forwarder._user_client and await self.forwarder._user_client.is_user_authorized())

            mode_val = (self.config.sender_mode or "auto").lower()
            if mode_val == "user":
                mode_desc = "👤 Myself Only (`user`)"
            elif mode_val == "bot":
                mode_desc = "🤖 Bot Account Only (`bot`)"
            else:
                mode_desc = "⚡ Auto (`auto`)"

            if user_authed:
                user_info = "✅ Connected (Active)"
            else:
                user_info = "⚠️ Not logged in (Send /login to log in)"

            last_run_info = ""
            if self._last_dispatch_result:
                s_count = len(self._last_dispatch_result.get("success", []))
                f_count = len(self._last_dispatch_result.get("failed", []))
                last_run_info = f"\n• Last Run: **{s_count} succeeded, {f_count} failed** (Send `/lastreport` for details)"

            status_msg = (
                f"📊 **Forwarder Status Dashboard**\n\n"
                f"• Status: **{status_emoji}**\n"
                f"• Sender Mode: **{mode_desc}**\n"
                f"• User Account Status: **{user_info}**\n"
                f"• Duration Interval: **{self.config.interval_minutes} minutes**\n"
                f"• Dispatch Style: **{mode_str}**\n"
                f"• Target Groups Count: **{len(self.config.target_chats)}**\n"
                f"• Source Channel: `{self.config.source_chats[0] if self.config.source_chats else 'None'}`\n"
                f"• Inter-Group Delay: **{self.config.delay_between_chats_sec}s**"
                f"{last_run_info}\n\n"
                f"💡 *Tip:* Use `/sender myself` to force sending from your account only!"
            )
            await event.reply(status_msg)

        @client.on(events.NewMessage(pattern=r"^/lastreport(?:@\w+)?(?:\s.*)?$"))
        async def handle_last_report(event: events.NewMessage.Event) -> None:
            if not self._last_dispatch_result:
                await event.reply("ℹ️ No forward has been executed yet during this session.")
                return
            is_user = bool(self.forwarder._user_client and await self.forwarder._user_client.is_user_authorized())
            sender_label = "👤 Your User Account" if is_user else "🤖 Bot Account"
            report = format_dispatch_results(self._last_dispatch_result, sender_label)
            await event.reply(f"📋 **Last Forwarding Run Report:**\n\n{report}")

        self._handlers_registered = True


async def run_bot_controller(forwarder: TelegramMessageForwarder, keep_alive: bool = True) -> None:
    """
    Start the bot controller service with persistent keep-alive and auto-reconnect.
    Automatically recovers from network interruptions and disconnects.
    """
    # Auto-connect user account if session exists
    session_file = Path(f"{forwarder.config.session_name}.session")
    if session_file.exists():
        try:
            u_cli = forwarder.get_user_client()
            if not u_cli.is_connected():
                await u_cli.connect()
            if await u_cli.is_user_authorized():
                u_me = await u_cli.get_me()
                logger.info("👤 User account verified: %s (@%s, ID: %s)", u_me.first_name, u_me.username, u_me.id)
                print(f"👤 Logged in as User: {u_me.first_name} (@{u_me.username}). Messages will be sent from YOUR account!")
        except Exception as e:
            logger.warning("Could not auto-connect user client: %s", e)

    controller = TelegramBotController(forwarder)
    bot = controller.bot_client
    controller.register_handlers()

    retry_delay = 3.0
    max_delay = 60.0

    while True:
        try:
            logger.info("Connecting Telegram Bot Client...")
            await bot.start(bot_token=forwarder.config.bot_token)
            me = await bot.get_me()
            print(f"📨 Message Forwarder Bot is active as @{me.username} ({me.first_name}). Send /start to control it.")
            logger.info("Message Forwarder Bot is connected and listening as @%s (%s).", me.username, me.first_name)

            # Reset retry delay upon healthy connection
            retry_delay = 3.0
            await bot.run_until_disconnected()

            if not keep_alive:
                break
            logger.warning("Bot disconnected. Reconnecting in %.1f seconds...", retry_delay)

        except (KeyboardInterrupt, asyncio.CancelledError):
            logger.info("⏹️ Bot controller stopped by user.")
            break
        except Exception as e:
            logger.error("⚠️ Connection error in Message Forwarder Bot: %s", e)
            if not keep_alive:
                raise
            logger.info("🔄 Auto-reconnecting and keeping alive in %.1f seconds...", retry_delay)

        await asyncio.sleep(retry_delay)
        retry_delay = min(retry_delay * 1.5, max_delay)
