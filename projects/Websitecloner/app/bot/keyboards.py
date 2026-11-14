from typing import List
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup
from app.cloner.models import SnapshotMetadata


def get_main_reply_keyboard() -> ReplyKeyboardMarkup:
    """Persistent bottom keyboard for quick actions."""
    keyboard = [
        ["📁 My Cloned Projects", "🌐 Clone New Site"],
        ["📊 Archive Status", "ℹ️ Help"],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


def get_clone_options_keyboard(url: str = "") -> InlineKeyboardMarkup:
    """Options when a URL is submitted for cloning."""
    def clone_callback(depth: int) -> str:
        callback = f"do_clone:{depth}:{url}"
        # Telegram measures callback_data in UTF-8 bytes, not characters.
        return callback if url and len(callback.encode("utf-8")) <= 64 else f"do_clone:{depth}"

    clone_cb_0 = clone_callback(0)
    clone_cb_1 = clone_callback(1)
    clone_cb_2 = clone_callback(2)
    buttons = [
        [
            InlineKeyboardButton(
                "⚡ Single Page (Fast, Complete Assets)",
                callback_data=clone_cb_0,
            )
        ],
        [
            InlineKeyboardButton(
                "🌐 Standard Archive (Depth 1 Subpages)",
                callback_data=clone_cb_1,
            )
        ],
        [
            InlineKeyboardButton(
                "🕷️ Deep Archive (Depth 2)",
                callback_data=clone_cb_2,
            )
        ],
        [
            InlineKeyboardButton("❌ Cancel", callback_data="cancel_clone")
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_projects_list_keyboard(projects: List[SnapshotMetadata]) -> InlineKeyboardMarkup:
    """List of all archived projects as clickable buttons."""
    buttons = []
    for p in projects:
        host_badge = "🟢 " if p.is_hosted else ""
        domain = p.canonical_domain or p.original_url[:25]
        size = p.human_size()
        label = f"{host_badge}🏛️ {domain} ({size})"
        buttons.append([
            InlineKeyboardButton(label, callback_data=f"select_project:{p.project_id}")
        ])

    if not buttons:
        buttons.append([
            InlineKeyboardButton("✨ No clones yet! Clone your first site", callback_data="prompt_clone")
        ])

    buttons.append([
        InlineKeyboardButton("➕ Clone New Website", callback_data="prompt_clone"),
        InlineKeyboardButton("🔄 Refresh List", callback_data="list_projects"),
    ])
    return InlineKeyboardMarkup(buttons)


def get_project_detail_keyboard(meta: SnapshotMetadata) -> InlineKeyboardMarkup:
    """
    Detailed actions available ONLY when a specific project is selected.
    Includes Hosting, Live View, ZIP download, and Single-file export.
    """
    buttons = []

    # Row 1: Hosting Toggle Button
    if meta.is_hosted:
        buttons.append([
            InlineKeyboardButton("🛑 Stop Hosting", callback_data=f"action:unhost:{meta.project_id}"),
        ])
    else:
        buttons.append([
            InlineKeyboardButton("🚀 Host This Site", callback_data=f"action:host:{meta.project_id}"),
        ])

    # Row 2: Live View Buttons
    row_view = []
    if meta.is_hosted and meta.hosted_url:
        row_view.append(InlineKeyboardButton("🌐 Open Live Site", url=meta.hosted_url))
    row_view.append(
        InlineKeyboardButton("👁️ Archive Link", callback_data=f"act:link:{meta.project_id}")
    )
    buttons.append(row_view)

    # Row 3: Export & Download (short prefixes to stay strictly <= 64 bytes)
    buttons.append([
        InlineKeyboardButton("📦 Download ZIP", callback_data=f"act:zip:{meta.project_id}"),
        InlineKeyboardButton("📄 Single HTML", callback_data=f"act:html:{meta.project_id}"),
    ])

    # Row 4: Manifest and Delete (short prefixes to stay strictly <= 64 bytes)
    buttons.append([
        InlineKeyboardButton("📊 Assets Info", callback_data=f"act:info:{meta.project_id}"),
        InlineKeyboardButton("🗑️ Delete", callback_data=f"act:del_ask:{meta.project_id}"),
    ])

    # Row 5: Back
    buttons.append([
        InlineKeyboardButton("⬅️ Back to Projects", callback_data="list_projects"),
    ])

    return InlineKeyboardMarkup(buttons)


def get_delete_confirm_keyboard(project_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⚠️ Yes, Permanently Delete", callback_data=f"action:delete:{project_id}"),
            InlineKeyboardButton("Cancel", callback_data=f"select_project:{project_id}"),
        ]
    ])
