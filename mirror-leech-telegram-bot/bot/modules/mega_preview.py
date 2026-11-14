import io
import json
import math
import os
import re
from asyncio import sleep

from secrets import token_hex
from pyrogram.handlers import MessageHandler, CallbackQueryHandler
from pyrogram.filters import command, regex

from .. import LOGGER, bot_loop
from ..core.telegram_manager import TgClient
from ..helper.telegram_helper.bot_commands import BotCommands
from ..helper.telegram_helper.filters import CustomFilters
from ..helper.telegram_helper.button_build import ButtonMaker
from ..helper.telegram_helper.message_utils import send_message, edit_message, delete_message
from ..helper.ext_utils.bot_utils import new_task, cmd_exec
from ..helper.ext_utils.status_utils import get_readable_file_size
from ..helper.ext_utils.links_utils import is_gdrive_link, is_gdrive_id, is_rclone_path
from ..helper.mirror_leech_utils.download_utils.mega_preview import (
    parse_mega_url,
    fetch_mega_metadata,
)
from ..helper.mirror_leech_utils.download_utils.gdrive_preview import (
    fetch_gdrive_metadata,
    search_gdrive_by_keyword,
)
from ..helper.mirror_leech_utils.download_utils.file_sort import (
    get_file_type_info,
    sort_files_by_video_and_size,
)
from .mirror_leech import Mirror


# Active preview sessions:
# session_id -> {
#   "provider": "mega" | "gdrive",
#   "url": str,
#   "name": str,
#   "user_id": int,
#   "type": "file" | "folder",
#   "files": list[dict],
#   "selected": set[int],
#   "page": int,
# }
PREVIEW_SESSIONS = {}
ITEMS_PER_PAGE = 5


def _build_folder_overview(session, session_id):
    name = session["name"]
    provider = session["provider"]
    provider_title = "☁️ MEGA FOLDER PREVIEW" if provider == "mega" else "📁 GOOGLE DRIVE FOLDER PREVIEW"
    files = session.get("files", [])
    files_count = len(files)
    total_size = sum(f.get("size", 0) for f in files)
    readable_total = get_readable_file_size(total_size)
    search_q = session.get("search_query", "")
    video_count = sum(1 for f in files if get_file_type_info(f)[0])
    vid_hint = f" ({video_count} 🎬 videos)" if video_count > 0 else ""

    files_str = ""
    for i, f in enumerate(files[:6], 1):
        icon = f.get("icon") or get_file_type_info(f)[1]
        files_str += f"│ ├ {i}. {icon} <code>{f['name']}</code> ({f['readable_size']})\n"
    if files_count > 6:
        files_str += f"│ └ <i>...and {files_count - 6} more files</i>\n"
    elif files_str:
        files_str = files_str[:-1] + "\n"

    filter_line = f"│ 🔍 <b>Filter:</b> <code>{search_q}</code>\n" if search_q else ""
    auto_extract = session.get("auto_extract", False)
    ext_badge = "ON ✅" if auto_extract else "OFF ⬜"

    caption = (
        f"╭──「 {provider_title} 」\n"
        f"│ 📂 <b>Folder:</b> <code>{name}</code>\n"
        f"{filter_line}"
        f"│ 📊 <b>Total Files:</b> <code>{files_count}</code>{vid_hint}\n"
        f"│ 💾 <b>Total Size:</b> <code>{readable_total}</code>\n"
        f"│ 🔀 <b>Sorted:</b> 🎬 Videos First (Size ⬇)\n"
        f"│ 📦 <b>Auto-Extract:</b> <code>{ext_badge}</code>\n"
        f"├────────────────────────\n"
        f"│ 📑 <b>Contents:</b>\n"
        f"{files_str}"
        f"╰────────────────────────\n\n"
        f"💡 <i>Choose selective download or full folder transfer:</i>"
    )

    buttons = ButtonMaker()
    buttons.data_button("🎛️ Select Files", f"mp_sel_{session_id}")
    buttons.data_button(f"📦 Extract: {ext_badge}", f"mp_ext_{session_id}")
    buttons.data_button("📥 Leech All", f"mp_leech_{session_id}")
    buttons.data_button("📥 JD Leech All", f"mp_jdleech_{session_id}")
    buttons.data_button("🎬 Stream (Jellyfin)", f"mp_jf_{session_id}")
    buttons.data_button("🗂 Mirror to Drive", f"mp_dmirror_{session_id}")
    buttons.data_button("☁️ Mirror to MEGA", f"mp_mmirror_{session_id}")
    buttons.data_button("🗂 JD Mirror All", f"mp_jdmirror_{session_id}")
    buttons.data_button("❌ Cancel", f"mp_cancel_{session_id}")
    return caption, buttons.build_menu(2)



def _build_file_selector_view(session, session_id):
    name = session["name"]
    files = session.get("files", [])
    selected = session.get("selected", set())
    page = session.get("page", 0)
    sort_mode = session.get("sort_by", "video")
    total_files = len(files)
    total_pages = max(1, math.ceil(total_files / ITEMS_PER_PAGE))
    page = min(max(0, page), total_pages - 1)
    session["page"] = page

    start_idx = page * ITEMS_PER_PAGE
    end_idx = min(start_idx + ITEMS_PER_PAGE, total_files)
    page_files = files[start_idx:end_idx]

    selected_count = len(selected)
    selected_size = sum(files[i]["size"] for i in selected if i < total_files)
    readable_sel_size = get_readable_file_size(selected_size)

    if sort_mode == "video":
        sort_desc = "🎬 Videos First (Size ⬇)"
    elif sort_mode in ("type_size", "type"):
        sort_desc = "🗂 By Type (Video/Zip/Img) + Size ⬇"
    elif sort_mode == "size":
        sort_desc = "💾 Size (Largest ⬇)"
    else:
        sort_desc = "🔤 Name (A-Z)"

    lines = ""
    for idx_in_page, f in enumerate(page_files):
        global_idx = start_idx + idx_in_page
        mark = "✅" if global_idx in selected else "⬜"
        icon = f.get("icon") or get_file_type_info(f)[1]
        lines += f"│ {mark} <b>{global_idx + 1}.</b> {icon} <code>{f['name']}</code> ({f['readable_size']})\n"

    search_q = session.get("search_query", "")
    filter_line = f"│ 🔍 <b>Filter:</b> <code>{search_q}</code>\n" if search_q else ""
    auto_extract = session.get("auto_extract", False)
    ext_badge = "ON ✅" if auto_extract else "OFF ⬜"

    caption = (
        f"╭──「 🎛️ <b>FILE SELECTOR</b> 」\n"
        f"│ 📂 <b>Folder:</b> <code>{name}</code>\n"
        f"{filter_line}"
        f"│ 🔀 <b>Sort:</b> {sort_desc}\n"
        f"│ 📦 <b>Auto-Extract:</b> <code>{ext_badge}</code>\n"
        f"│ 📌 <b>Selected:</b> {selected_count} / {total_files} ({readable_sel_size})\n"
        f"│ 📄 <b>Page:</b> {page + 1} / {total_pages}\n"
        f"├────────────────────────\n"
        f"{lines}"
        f"╰────────────────────────\n\n"
        f"👇 <i>Tap the file numbers below to toggle selection:</i>"
    )

    buttons = ButtonMaker()
    # File toggle buttons for current page
    for idx_in_page, _ in enumerate(page_files):
        global_idx = start_idx + idx_in_page
        mark = "✅" if global_idx in selected else "⬜"
        buttons.data_button(f"{mark} {global_idx + 1}", f"mp_tog_{global_idx}_{session_id}")

    # Navigation buttons with sort cycle
    sort_labels = {
        "video": "🎬 Sort: Video",
        "type_size": "🗂 Sort: Type+Size",
        "size": "💾 Sort: Size",
        "name": "🔤 Sort: A-Z",
    }
    nav_buttons = []
    if page > 0:
        nav_buttons.append(("◀️ Prev", f"mp_page_{page - 1}_{session_id}"))
    nav_buttons.append((sort_labels.get(sort_mode, "🎬 Sort: Video"), f"mp_sort_{session_id}"))
    nav_buttons.append(("Select All", f"mp_selall_{session_id}"))
    nav_buttons.append(("Deselect All", f"mp_deselall_{session_id}"))
    if page < total_pages - 1:
        nav_buttons.append(("Next ▶️", f"mp_page_{page + 1}_{session_id}"))

    # Actions for selected files
    count_tag = f" ({selected_count})" if selected_count > 0 else ""
    action_buttons = [
        (f"📦 Extract: {ext_badge}", f"mp_extsel_{session_id}"),
        (f"📥 Leech{count_tag}", f"mp_leechsel_{session_id}"),
        (f"📥 JD Leech{count_tag}", f"mp_jdleechsel_{session_id}"),
        (f"🎬 Jellyfin{count_tag}", f"mp_jfsel_{session_id}"),
        (f"🗂 Drive{count_tag}", f"mp_dmirrorsel_{session_id}"),
        (f"☁️ MEGA{count_tag}", f"mp_mmirrorsel_{session_id}"),
        (f"🗂 JD Mirror{count_tag}", f"mp_jdmirrorsel_{session_id}"),
        ("🔙 Back to Overview", f"mp_back_{session_id}"),
        ("❌ Cancel", f"mp_cancel_{session_id}"),
    ]

    # Assemble menu
    all_buttons = ButtonMaker()
    for idx_in_page, _ in enumerate(page_files):
        global_idx = start_idx + idx_in_page
        mark = "✅" if global_idx in selected else "⬜"
        all_buttons.data_button(f"{mark} {global_idx + 1}", f"mp_tog_{global_idx}_{session_id}")

    menu_grid = all_buttons.build_menu(5)

    nav_b = ButtonMaker()
    for label, data in nav_buttons:
        nav_b.data_button(label, data)
    nav_grid = nav_b.build_menu(len(nav_buttons))

    act_b = ButtonMaker()
    for label, data in action_buttons:
        act_b.data_button(label, data)
    act_grid = act_b.build_menu(2)

    # Combine inline keyboard rows
    combined_keyboard = []
    if menu_grid:
        combined_keyboard.extend(menu_grid.inline_keyboard)
    if nav_grid:
        combined_keyboard.extend(nav_grid.inline_keyboard)
    if act_grid:
        combined_keyboard.extend(act_grid.inline_keyboard)

    from pyrogram.types import InlineKeyboardMarkup
    return caption, InlineKeyboardMarkup(combined_keyboard)



@new_task
async def mega_preview_handler(client, message):
    text = (message.text or message.caption or "").strip()
    args = text.split()
    target_url = None
    search_query = ""

    if len(args) > 1:
        target_url = args[1]
        if len(args) > 2:
            search_query = " ".join(args[2:]).strip()
    elif reply_to := message.reply_to_message:
        rep_text = reply_to.text or reply_to.caption or ""
        m = re.search(r"(https?://[^\s]+)", rep_text)
        if m:
            target_url = m.group(0).strip()
        elif rep_text:
            target_url = rep_text.split("\n", 1)[0].strip()
        if len(args) > 1:
            search_query = " ".join(args[1:]).strip()

    if not target_url:
        await send_message(
            message,
            "╭──「 🔍 <b>SMART PREVIEW & SELECTOR</b> 」\n"
            "│ Preview and selectively download from MEGA & Google Drive folders.\n"
            "├────────────────────────\n"
            "│ 📝 <i>Usage:</i>\n"
            "│ • <code>/preview &lt;url&gt; [keyword]</code>\n"
            "│ • <code>/megapreview &lt;mega_url&gt; [keyword]</code>\n"
            "│ • <code>/gdpreview &lt;gdrive_url&gt; [keyword]</code>\n"
            "│ • <code>/filesearch &lt;keyword&gt;</code> — search Drive files\n"
            "│ • <i>Or reply to any folder link with</i> <code>/preview</code>\n"
            "╰────────────────────────",
        )
        return

    # Determine provider
    is_mega = False
    is_gd = False

    kind, _, _ = parse_mega_url(target_url)
    if kind:
        is_mega = True
    elif is_gdrive_link(target_url) or is_gdrive_id(target_url):
        is_gd = True

    if not is_mega and not is_gd:
        await send_message(
            message,
            "❌ <b>Unsupported URL for Preview!</b>\n"
            "<i>Preview and selective downloads currently support MEGA and Google Drive folders/files.</i>",
        )
        return

    provider_name = "MEGA" if is_mega else "Google Drive"
    filter_hint = f" matching <code>'{search_query}'</code>" if search_query else ""
    status_msg = await send_message(
        message, f"🔍 <i>Connecting to {provider_name} & fetching contents{filter_hint}...</i>"
    )

    if is_mega:
        data = await fetch_mega_metadata(target_url, search_query)
    else:
        data = await fetch_gdrive_metadata(target_url, search_query)

    if "error" in data:
        await edit_message(
            status_msg,
            f"❌ <b>{provider_name} Preview Error:</b>\n<code>{data['error']}</code>",
        )
        return

    session_id = token_hex(4)
    raw_files = data.get("files", [])
    sorted_files = sort_files_by_video_and_size(raw_files, "video")
    session = {
        "provider": "mega" if is_mega else "gdrive",
        "url": target_url,
        "name": data.get("name", "Unknown"),
        "user_id": message.from_user.id if message.from_user else 0,
        "type": data.get("type", "file"),
        "files": sorted_files,
        "selected": set(),
        "page": 0,
        "sort_by": "video",
        "search_query": search_query,
    }
    PREVIEW_SESSIONS[session_id] = session

    if data.get("type") == "file":
        buttons = ButtonMaker()
        buttons.data_button("📥 Leech", f"mp_leech_{session_id}")
        buttons.data_button("📥 JD Leech", f"mp_jdleech_{session_id}")
        buttons.data_button("🎬 Leech + Jellyfin", f"mp_jf_{session_id}")
        buttons.data_button("🗂 Drive Mirror", f"mp_dmirror_{session_id}")
        buttons.data_button("☁️ MEGA Mirror", f"mp_mmirror_{session_id}")
        buttons.data_button("🗂 JD Mirror", f"mp_jdmirror_{session_id}")
        buttons.data_button("❌ Cancel", f"mp_cancel_{session_id}")
        reply_markup = buttons.build_menu(2)

        caption = (
            f"╭──「 💎 <b>{provider_name.upper()} FILE PREVIEW</b> 」\n"
            f"│ 📄 <b>Name:</b> <code>{data.get('name')}</code>\n"
            f"│ 💾 <b>Size:</b> <code>{data.get('readable_size')}</code>\n"
            f"│ 🖼 <b>Thumbnail:</b> {'✅ Available' if data.get('has_thumb') else '❌ None'}\n"
            f"╰────────────────────────\n\n"
            f"💡 <i>Select an action below to start downloading:</i>"
        )
        thumb_bytes = data.get("thumb_bytes")
        if thumb_bytes:
            try:
                photo_io = io.BytesIO(thumb_bytes)
                photo_io.name = "preview_thumb.jpg"
                await delete_message(status_msg)
                await client.send_photo(
                    chat_id=message.chat.id,
                    photo=photo_io,
                    caption=caption,
                    reply_markup=reply_markup,
                    reply_to_message_id=message.id,
                )
                return
            except Exception as e:
                LOGGER.warning(f"Failed to send thumbnail photo: {e}")

        await edit_message(status_msg, caption, buttons=reply_markup)

    elif data.get("type") in ["folder", "search"]:
        caption, reply_markup = _build_folder_overview(session, session_id)
        await edit_message(status_msg, caption, buttons=reply_markup)


@new_task
async def filesearch_handler(client, message):
    text = (message.text or message.caption or "").strip()
    args = text.split(maxsplit=1)
    if len(args) < 2:
        await send_message(
            message,
            "╭──「 🔍 <b>DIRECT FILE SEARCH</b> 」\n"
            "│ Search across your Google Drive directly by keyword.\n"
            "├────────────────────────\n"
            "│ 📝 <i>Usage:</i>\n"
            "│ • <code>/filesearch &lt;keyword&gt;</code>\n"
            "│ • <code>/find &lt;keyword&gt;</code>\n"
            "│ • <code>/gdsearch &lt;keyword&gt;</code>\n"
            "├────────────────────────\n"
            "│ 💡 <i>Example:</i> <code>/filesearch 1080p</code>\n"
            "│ <i>Results allow 1-click Leech, JD Leech, Mirror, or Jellyfin streaming!</i>\n"
            "╰────────────────────────",
        )
        return

    keyword = args[1].strip()
    status_msg = await send_message(
        message, f"🔍 <i>Searching for</i> <code>{keyword}</code> <i>in Google Drive...</i>"
    )
    data = await search_gdrive_by_keyword(keyword)
    if "error" in data:
        await edit_message(status_msg, f"❌ <b>Search Error:</b>\n<code>{data['error']}</code>")
        return

    files = sort_files_by_video_and_size(data.get("files", []), "video")
    if not files:
        await edit_message(status_msg, f"⚠️ <b>No files found matching:</b> <code>{keyword}</code>")
        return

    session_id = token_hex(4)
    session = {
        "provider": "gdrive",
        "url": "",
        "name": f"Search: '{keyword}'",
        "user_id": message.from_user.id if message.from_user else 0,
        "type": "folder",
        "files": files,
        "selected": set(),
        "page": 0,
        "sort_by": "video",
        "search_query": keyword,
    }
    PREVIEW_SESSIONS[session_id] = session
    caption, reply_markup = _build_file_selector_view(session, session_id)
    await edit_message(status_msg, caption, buttons=reply_markup)


@new_task
async def megasearch_handler(client, message):
    text = (message.text or message.caption or "").strip()
    args = text.split()

    if len(args) < 2:
        await send_message(
            message,
            "╭──「 ☁️ <b>MEGA FILE SEARCH</b> 」\n"
            "│ Search across your connected MEGA storage or inside a shared folder.\n"
            "├────────────────────────\n"
            "│ 📝 <i>Usage:</i>\n"
            "│ • <code>/megasearch &lt;keyword&gt;</code> — search your MEGA account\n"
            "│ • <code>/megasearch &lt;folder_url&gt; &lt;keyword&gt;</code> — search inside folder\n"
            "│ • <code>/megafind &lt;keyword&gt;</code>\n"
            "├────────────────────────\n"
            "│ 💡 <i>Example:</i> <code>/megasearch 1080p</code>\n"
            "│ <i>Results allow 1-click Leech, JD Leech, Mirror, or Jellyfin streaming!</i>\n"
            "╰────────────────────────",
        )
        return

    # Check if first arg after command is a MEGA URL
    first_arg = args[1]
    kind, _, _ = parse_mega_url(first_arg)
    if kind:
        # User specified a shared folder URL to search within
        return await mega_preview_handler(client, message)

    keyword = " ".join(args[1:]).strip()

    # Search in connected MEGA storage via rclone
    from configparser import ConfigParser
    from .mega_drive_setup import _get_primary_conf_path

    conf_path = _get_primary_conf_path()
    cfg = ConfigParser()
    if os.path.isfile(conf_path):
        cfg.read(conf_path)

    if not cfg.has_section("mega"):
        await send_message(
            message,
            "⚠️ <b>MEGA account is not connected yet!</b>\n\n"
            "Connect your MEGA account first using:\n"
            "<code>/megaset &lt;email&gt; &lt;password&gt;</code>\n\n"
            "<i>Or search inside a shared MEGA folder:</i>\n"
            "<code>/megasearch &lt;folder_url&gt; &lt;keyword&gt;</code>",
        )
        return

    status_msg = await send_message(
        message, f"🔍 <i>Searching for</i> <code>{keyword}</code> <i>in your MEGA account...</i>"
    )

    cmd = [
        "rclone",
        "lsjson",
        "mega:",
        "--recursive",
        "--files-only",
        "--include",
        f"*{keyword}*",
        "--max-depth",
        "10",
        "--config",
        conf_path,
    ]
    res, err, code = await cmd_exec(cmd)
    if code != 0:
        await edit_message(status_msg, f"❌ <b>MEGA Search Failed:</b>\n<code>{err.strip()}</code>")
        return

    try:
        raw_items = json.loads(res) if res.strip() else []
    except Exception as e:
        await edit_message(status_msg, f"❌ <b>Failed to parse MEGA results:</b>\n<code>{e}</code>")
        return

    if not raw_items:
        await edit_message(status_msg, f"⚠️ <b>No files found in MEGA matching:</b> <code>{keyword}</code>")
        return

    files = []
    total_size = 0
    for item in raw_items:
        sz = int(item.get("Size", 0))
        total_size += sz
        item_path = item.get("Path", item.get("Name", "Unknown"))
        files.append({
            "name": item_path,
            "size": sz,
            "readable_size": get_readable_file_size(sz),
            "url": f"mega:{item_path}",
        })

    files = sort_files_by_video_and_size(files, "video")

    session_id = token_hex(4)
    session = {
        "provider": "mega",
        "url": "",
        "name": f"MEGA Search: '{keyword}'",
        "user_id": message.from_user.id if message.from_user else 0,
        "type": "folder",
        "files": files,
        "selected": set(),
        "page": 0,
        "sort_by": "video",
        "search_query": keyword,
    }
    PREVIEW_SESSIONS[session_id] = session
    caption, reply_markup = _build_file_selector_view(session, session_id)
    await edit_message(status_msg, caption, buttons=reply_markup)


@new_task

async def mega_preview_callback(client, query):
    data = query.data.split("_")
    action = data[1]  # 'sel', 'tog', 'page', 'selall', 'deselall', 'back', 'leech', 'jdleech', 'jf', 'dmirror', 'mmirror', 'jdmirror', 'leechsel', 'jdleechsel', 'jfsel', 'dmirrorsel', 'mmirrorsel', 'jdmirrorsel', 'cancel'
    session_id = data[-1]

    session = PREVIEW_SESSIONS.get(session_id)
    if not session and action != "cancel":
        await query.answer("Session expired or invalid!", show_alert=True)
        return

    # Restrict to user who initiated preview
    if session and query.from_user.id != session["user_id"] and session["user_id"] != 0:
        await query.answer("This preview session is not yours!", show_alert=True)
        return

    # 1. Cancel
    if action == "cancel":
        await query.answer()
        PREVIEW_SESSIONS.pop(session_id, None)
        await edit_message(query.message, "❌ <b>Download preview cancelled.</b>")
        return

    # 2. Enter File Selector
    if action == "sel":
        await query.answer()
        caption, markup = _build_file_selector_view(session, session_id)
        await edit_message(query.message, caption, buttons=markup)
        return

    # 2b. Toggle Auto-Extract (-e)
    if action in ["ext", "extsel"]:
        session["auto_extract"] = not session.get("auto_extract", False)
        status_txt = "enabled" if session["auto_extract"] else "disabled"
        await query.answer(f"📦 Auto-extract {status_txt}!", show_alert=False)
        if action == "ext":
            caption, markup = _build_folder_overview(session, session_id)
        else:
            caption, markup = _build_file_selector_view(session, session_id)
        await edit_message(query.message, caption, buttons=markup)
        return

    # 3. Toggle Single File Selection
    if action == "tog":
        await query.answer()
        idx = int(data[2])
        selected = session.setdefault("selected", set())
        if idx in selected:
            selected.remove(idx)
        else:
            selected.add(idx)
        caption, markup = _build_file_selector_view(session, session_id)
        await edit_message(query.message, caption, buttons=markup)
        return

    # 4. Page Navigation
    if action == "page":
        await query.answer()
        new_page = int(data[2])
        session["page"] = new_page
        caption, markup = _build_file_selector_view(session, session_id)
        await edit_message(query.message, caption, buttons=markup)
        return

    # 4b. Sort Toggle (Video -> Size -> Name)
    if action == "sort":
        await query.answer()
        curr_sort = session.get("sort_by", "video")
        cycle = ["video", "type_size", "size", "name"]
        try:
            next_idx = (cycle.index(curr_sort) + 1) % len(cycle)
            next_sort = cycle[next_idx]
        except ValueError:
            next_sort = "video"
        session["sort_by"] = next_sort

        files = session.get("files", [])
        selected = session.get("selected", set())
        # Preserve selected items across re-sorting
        selected_keys = {files[i].get("url") or files[i]["name"] for i in selected if i < len(files)}

        files = sort_files_by_video_and_size(files, sort_mode=next_sort)
        session["files"] = files
        session["selected"] = {i for i, f in enumerate(files) if (f.get("url") or f["name"]) in selected_keys}

        caption, markup = _build_file_selector_view(session, session_id)
        await edit_message(query.message, caption, buttons=markup)
        return


    # 5. Select All (Current Page)
    if action == "selall":
        await query.answer()
        page = session.get("page", 0)
        files = session.get("files", [])
        total_files = len(files)
        start_idx = page * ITEMS_PER_PAGE
        end_idx = min(start_idx + ITEMS_PER_PAGE, total_files)
        selected = session.setdefault("selected", set())
        for i in range(start_idx, end_idx):
            selected.add(i)
        caption, markup = _build_file_selector_view(session, session_id)
        await edit_message(query.message, caption, buttons=markup)
        return

    # 6. Deselect All (Current Page)
    if action == "deselall":
        await query.answer()
        page = session.get("page", 0)
        files = session.get("files", [])
        total_files = len(files)
        start_idx = page * ITEMS_PER_PAGE
        end_idx = min(start_idx + ITEMS_PER_PAGE, total_files)
        selected = session.setdefault("selected", set())
        for i in range(start_idx, end_idx):
            selected.discard(i)
        caption, markup = _build_file_selector_view(session, session_id)
        await edit_message(query.message, caption, buttons=markup)
        return

    # 7. Back to Overview
    if action == "back":
        await query.answer()
        caption, markup = _build_folder_overview(session, session_id)
        await edit_message(query.message, caption, buttons=markup)
        return

    # 8. Selective actions: leechsel, jdleechsel, jfsel, dmirrorsel, mmirrorsel, jdmirrorsel
    if action in ["leechsel", "jdleechsel", "jfsel", "dmirrorsel", "mmirrorsel", "jdmirrorsel"]:
        selected = sorted(list(session.get("selected", set())))
        if not selected:
            await query.answer("⚠️ Please select at least one file first!", show_alert=True)
            return

        await query.answer()
        files = session.get("files", [])
        selected_files = [files[i] for i in selected if i < len(files)]

        is_jd = "jd" in action
        is_leech = "leech" in action or action in ["jf", "jfsel"]
        tag = " #jellyfin" if action == "jfsel" else ""
        ext_flag = " -e" if session.get("auto_extract") else ""
        up_flag = " up: drive" if action == "dmirrorsel" else (" up: mega" if action == "mmirrorsel" else "")

        act_title = "JD Leech" if action == "jdleechsel" else ("Leech" if action == "leechsel" else ("Leech + Jellyfin" if action == "jfsel" else ("Drive Mirror" if action == "dmirrorsel" else ("MEGA Mirror" if action == "mmirrorsel" else "JD Mirror"))))

        if len(selected_files) > 1:
            from ..helper.ext_utils.persistent_queue import PersistentQueueManager
            user_tag = (
                f"@{query.from_user.username}"
                if getattr(query.from_user, "username", None)
                else getattr(query.from_user, "mention", "User")
            )
            batch_id = await PersistentQueueManager.create_batch(
                name=session.get("name", "Selected_Batch"),
                chat_id=query.message.chat.id,
                user_id=query.from_user.id,
                user_tag=user_tag,
                action=action,
                tag=tag,
                auto_extract=session.get("auto_extract", False),
                up_dest="drive" if action == "dmirrorsel" else ("mega" if action == "mmirrorsel" else ""),
                files=selected_files,
                is_jd=is_jd,
                is_leech=is_leech,
            )
            PREVIEW_SESSIONS.pop(session_id, None)
            await edit_message(
                query.message,
                f"🚀 <b>Created Persistent Batch:</b> <code>{session.get('name', 'Batch')}</code>\n"
                f"📦 <b>Total Files:</b> {len(selected_files)}\n"
                f"🛡️ <i>Crash-resilient sequential download active (storage-safe & auto-resumes on restart).</i>",
            )
            await PersistentQueueManager.dispatch_next(batch_id, client)
            return

        await edit_message(
            query.message,
            f"🚀 <b>Starting {act_title} for {len(selected_files)} selected files...</b>\n"
            f"<i>Queueing download tasks...</i>",
        )

        PREVIEW_SESSIONS.pop(session_id, None)

        for sf in selected_files:
            sf_url = sf.get("url", session.get("url", ""))
            sf_name = sf.get("name", "File")
            item_is_jd = is_jd and not (is_rclone_path(sf_url) or sf_url.startswith("mega:"))
            if item_is_jd:
                cmd_text = f"/jdleech {sf_url}{tag}{ext_flag}" if is_leech else f"/jdmirror {sf_url}{up_flag}{ext_flag}"
            else:
                cmd_text = f"/leech {sf_url}{tag}{ext_flag}" if is_leech else f"/mirror {sf_url}{up_flag}{ext_flag}"

            task_msg = await send_message(
                query.message,
                f"<b>Selected File Task:</b> <code>{sf_name}</code>\n<code>{cmd_text}</code>",
            )
            if isinstance(task_msg, str):
                synth_msg = query.message
                synth_msg.from_user = query.from_user
                synth_msg.text = cmd_text
                await Mirror(client, synth_msg, is_leech=is_leech, is_jd=item_is_jd).new_event()
            else:
                task_msg.from_user = query.from_user
                task_msg.text = cmd_text
                await Mirror(client, task_msg, is_leech=is_leech, is_jd=item_is_jd).new_event()
            await sleep(0.5)
        return

    # 9. Entire Folder / Single File Actions: leech, jdleech, jf, dmirror, mmirror, jdmirror
    await query.answer()
    url = session.get("url", "")
    name = session.get("name", "Folder")
    files = session.get("files", [])
    is_jd = "jd" in action
    is_leech = "leech" in action or action in ["jf", "jfsel"]
    tag = " #jellyfin" if action == "jf" else ""
    ext_flag = " -e" if session.get("auto_extract") else ""
    up_flag = " up: drive" if action == "dmirror" else (" up: mega" if action == "mmirror" else "")

    action_name = "JD Leech" if action == "jdleech" else ("Leech (Jellyfin)" if action == "jf" else ("Leech" if is_leech else ("Drive Mirror" if action == "dmirror" else ("MEGA Mirror" if action == "mmirror" else "JD Mirror"))))

    # If this was a search results session (where url is empty), batch download all files
    if not url and files:
        await edit_message(
            query.message,
            f"🚀 <b>Starting {action_name} for all {len(files)} files from search:</b>\n<code>{name}</code>\n<i>Queueing tasks...</i>",
        )
        PREVIEW_SESSIONS.pop(session_id, None)
        for sf in files:
            sf_url = sf.get("url", "")
            sf_name = sf.get("name", "File")
            if not sf_url:
                continue
            item_is_jd = is_jd and not (is_rclone_path(sf_url) or sf_url.startswith("mega:"))
            if item_is_jd:
                cmd_text = f"/jdleech {sf_url}{tag}{ext_flag}" if is_leech else f"/jdmirror {sf_url}{up_flag}{ext_flag}"
            else:
                cmd_text = f"/leech {sf_url}{tag}{ext_flag}" if is_leech else f"/mirror {sf_url}{up_flag}{ext_flag}"
            task_msg = await send_message(
                query.message,
                f"<b>Search Item Task:</b> <code>{sf_name}</code>\n<code>{cmd_text}</code>",
            )
            if isinstance(task_msg, str):
                synth_msg = query.message
                synth_msg.from_user = query.from_user
                synth_msg.text = cmd_text
                await Mirror(client, synth_msg, is_leech=is_leech, is_jd=item_is_jd).new_event()
            else:
                task_msg.from_user = query.from_user
                task_msg.text = cmd_text
                await Mirror(client, task_msg, is_leech=is_leech, is_jd=item_is_jd).new_event()
            await sleep(0.5)
        return

    if url and files and len(files) > 1:
        from ..helper.ext_utils.persistent_queue import PersistentQueueManager
        user_tag = (
            f"@{query.from_user.username}"
            if getattr(query.from_user, "username", None)
            else getattr(query.from_user, "mention", "User")
        )
        batch_id = await PersistentQueueManager.create_batch(
            name=name,
            chat_id=query.message.chat.id,
            user_id=query.from_user.id,
            user_tag=user_tag,
            action=action,
            tag=tag,
            auto_extract=session.get("auto_extract", False),
            up_dest="drive" if action == "dmirror" else ("mega" if action == "mmirror" else ""),
            files=files,
            is_jd=is_jd,
            is_leech=is_leech,
        )
        PREVIEW_SESSIONS.pop(session_id, None)
        await edit_message(
            query.message,
            f"🚀 <b>Created Persistent Batch:</b> <code>{name}</code>\n"
            f"📦 <b>Total Files:</b> {len(files)}\n"
            f"🛡️ <i>Crash-resilient sequential download active (storage-safe & auto-resumes on restart).</i>",
        )
        await PersistentQueueManager.dispatch_next(batch_id, client)
        return

    item_is_jd = is_jd and not (is_rclone_path(url) or url.startswith("mega:"))
    if item_is_jd:
        cmd_text = f"/jdleech {url}{tag}{ext_flag}" if is_leech else f"/jdmirror {url}{up_flag}{ext_flag}"
    else:
        cmd_text = f"/leech {url}{tag}{ext_flag}" if is_leech else f"/mirror {url}{up_flag}{ext_flag}"

    await edit_message(
        query.message,
        f"🚀 <b>Starting {action_name} for:</b>\n<code>{name}</code>\n<i>Initiating download task...</i>",
    )

    PREVIEW_SESSIONS.pop(session_id, None)
    task_msg = await send_message(
        query.message,
        f"<b>Starting Task:</b> <code>{name}</code>\n<code>{cmd_text}</code>",
    )
    if isinstance(task_msg, str):
        synth_msg = query.message
        synth_msg.from_user = query.from_user
        synth_msg.text = cmd_text
        await Mirror(client, synth_msg, is_leech=is_leech, is_jd=item_is_jd).new_event()
    else:
        task_msg.from_user = query.from_user
        task_msg.text = cmd_text
        await Mirror(client, task_msg, is_leech=is_leech, is_jd=item_is_jd).new_event()

