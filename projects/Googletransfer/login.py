"""
Interactive Telegram User Account Login (Userbot Mode).
Enables sending and forwarding messages to PRIVATE GROUPS and groups where bots are blocked,
by logging into your personal Telegram account.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError

from forwarder_config import ForwarderConfig


async def main() -> None:
    print("=" * 65)
    print(" 📱 TELEGRAM USER LOGIN (USERBOT FORWARDER MODE)")
    print("=" * 65)
    print("This connects your personal Telegram account so messages are sent")
    print("from YOU directly — bypassing bot restrictions in private groups.\n")

    config = ForwarderConfig.load()
    if not config.api_id or not config.api_hash:
        print("❌ Error: API_ID and API_HASH are required in forwarder_config.json.")
        print("Get them for free at: https://my.telegram.org")
        sys.exit(1)

    session_name = config.session_name
    client = TelegramClient(session_name, config.api_id, config.api_hash)
    await client.connect()

    if await client.is_user_authorized():
        me = await client.get_me()
        config.set_sender_mode("user")
        config.save()
        print(f"✅ Already logged in as: {me.first_name} (@{me.username or 'no_username'})")
        print(f"User ID: {me.id}")
        print(f"Session saved at: {session_name}.session\n")
    else:
        phone = input("📱 Enter your phone number with country code (e.g. +1234567890): ").strip()
        if not phone:
            print("❌ Phone number cannot be empty.")
            return

        print(f"Sending login code to {phone} via Telegram...")
        await client.send_code_request(phone)

        code = input("🔑 Enter the verification code Telegram sent you: ").strip()
        try:
            await client.sign_in(phone, code)
        except SessionPasswordNeededError:
            print("🔒 Two-step verification (2FA) is enabled.")
            password = input("Enter your 2FA Cloud Password: ").strip()
            await client.sign_in(password=password)

        me = await client.get_me()
        config.set_sender_mode("user")
        config.save()
        print("\n🎉 SUCCESSFUL LOGIN!")
        print(f"Connected as: {me.first_name} (@{me.username or 'no_username'}, ID: {me.id})")
        print(f"Session saved to: {session_name}.session")

    print("\n🔍 Fetching your joined groups and channels (including private groups)...")
    count = 0
    print("-" * 65)
    print(f"{'#':<4} {'Type':<10} {'Title':<30} {'ID'}")
    print("-" * 65)
    async for dialog in client.iter_dialogs(limit=50):
        if dialog.is_group or dialog.is_channel:
            count += 1
            kind = "Channel" if dialog.is_channel else "Group"
            title = dialog.title[:28] + (".." if len(dialog.title) > 28 else "")
            print(f"{count:<4} {kind:<10} {title:<30} {dialog.id}")

    print("-" * 65)
    if count == 0:
        print("No groups found for this account.")
    else:
        print(f"Found {count} groups/channels.")
        print("💡 TIP: Copy any group ID above and send `/addtarget <ID>` to @Testwala1Bot.")
        print("All messages will now be sent directly from YOUR user account!")

    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
