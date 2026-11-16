import re
from html import escape
from copy import copy
from time import monotonic
from urllib.parse import urlparse
from secrets import token_hex
from pyrogram.filters import regex

from .. import LOGGER, bot_loop
from ..helper.ext_utils.bot_utils import new_task
from ..helper.telegram_helper.bot_commands import BotCommands
from ..helper.telegram_helper.filters import CustomFilters
from ..helper.telegram_helper.button_build import ButtonMaker
from ..helper.telegram_helper.message_utils import send_message, edit_message, delete_message

# Active link tip sessions: session_id -> {url, user_id, domain_key}
TIP_SESSIONS = {}

DOMAIN_INFO = {
    "mega": {
        "title": "☁️ MEGA Cloud Storage",
        "desc": "MEGA files and folders can be previewed before downloading or mirrored via JDownloader.",
        "commands": [
            ("preview", f"/{BotCommands.MegaPreviewCommand[0]} <link>", "Interactive file/folder preview & selective file download"),
            ("jdleech", f"/{BotCommands.JdLeechCommand[0]} <link>", "Download via JDownloader (Recommended for MEGA) to Telegram"),
            ("jdmirror", f"/{BotCommands.JdMirrorCommand[0]} <link>", "Mirror MEGA files via JDownloader"),
            ("mmirror", f"/{BotCommands.MegaMirrorCommand[0]} <link>", "Mirror directly to your MEGA account & get public link"),
            ("dmirror", f"/{BotCommands.GdMirrorCommand[0]} <link>", "Mirror directly to Google Drive & get share link"),
            ("jf", f"/{BotCommands.JfLeechCommand[0]} <link>", "Download to Telegram & save to Jellyfin for instant streaming"),
            ("leech", f"/{BotCommands.LeechCommand[0]} <link>", "Download & upload directly to Telegram"),
        ],
        "tags": ["#jellyfin (stream)", "#permanent (keep forever)", "#onlylocal (skip TG)"],
        "buttons": [
            ("🔍 Preview & Select", "preview"),
            ("📥 JD Leech (Best)", "jdleech"),
            ("🗂 JD Mirror", "jdmirror"),
            ("📥 Leech to TG", "leech"),
            ("🗂 Drive Mirror", "dmirror"),
            ("☁️ MEGA Mirror", "mmirror"),
            ("🎬 Leech + Jellyfin", "jf"),
        ]
    },
    "youtube": {
        "title": "▶️ YouTube Video / Audio",
        "desc": "YouTube videos, playlists, and audio streams via yt-dlp.",
        "commands": [
            ("yl", f"/{BotCommands.YtdlLeechCommand[0]} <link>", "Leech video with resolution selection (1080p, 720p, etc.)"),
            ("audio", f"/{BotCommands.YtdlLeechCommand[0]} <link> (audio)", "Extract and download best quality audio/MP3"),
            ("jf", f"/{BotCommands.JfLeechCommand[0]} <link>", "Download video and save directly to Jellyfin"),
            ("leech", f"/{BotCommands.LeechCommand[0]} <link>", "Direct video download to Telegram"),
        ],
        "tags": ["#jellyfin (save to streaming)", "#permanent (retain file)"],
        "buttons": [
            ("📥 Leech Video", "yl"),
            ("🎵 Audio Only (MP3)", "audio"),
            ("🎬 Save to Jellyfin", "jf"),
        ]
    },
    "torrent": {
        "title": "🧲 BitTorrent / Magnet",
        "desc": "High-speed torrent downloads via qBittorrent / Aria2 engine.",
        "commands": [
            ("ql", f"/{BotCommands.QbLeechCommand[0]} <link>", "Download torrent using qBittorrent engine"),
            ("jf", f"/{BotCommands.JfLeechCommand[0]} <link>", "Download & add to Jellyfin for instant media streaming"),
            ("select", f"/{BotCommands.LeechCommand[0]} <link> -s", "Select specific files/episodes from torrent"),
            ("leech", f"/{BotCommands.LeechCommand[0]} <link>", "Default torrent leech to Telegram"),
        ],
        "tags": ["#jellyfin (auto-stream)", "#permanent (seed/keep)", "#onlylocal (save only)"],
        "buttons": [
            ("📥 Leech via qBit", "ql"),
            ("🎬 Leech + Jellyfin", "jf"),
            ("🎛️ Select Files (-s)", "select"),
        ]
    },
    "gdrive": {
        "title": "📁 Google Drive",
        "desc": "Google Drive files, shared drives, and folders.",
        "commands": [
            ("preview", f"/{BotCommands.MegaPreviewCommand[0]} <link>", "Interactive folder preview & selective file download"),
            ("clone", f"/{BotCommands.CloneCommand} <link>", "Instant server-side clone to your Google Drive"),
            ("mmirror", f"/{BotCommands.MegaMirrorCommand[0]} <link>", "Mirror Google Drive files directly to MEGA"),
            ("count", f"/{BotCommands.CountCommand} <link>", "Calculate total file count and total directory size"),
            ("jf", f"/{BotCommands.JfLeechCommand[0]} <link>", "Download and add to Jellyfin media server"),
            ("leech", f"/{BotCommands.LeechCommand[0]} <link>", "Download & upload to Telegram"),
        ],
        "tags": ["#jellyfin", "#permanent", "#onlylocal"],
        "buttons": [
            ("🔍 Preview & Select", "preview"),
            ("📥 Leech to TG", "leech"),
            ("🗂 Drive Clone", "clone"),
            ("☁️ Mirror to MEGA", "mmirror"),
            ("🎬 Jellyfin Leech", "jf"),
        ]
    },
    "video_direct": {
        "title": "🎥 Direct Video File",
        "desc": "Direct media file streamable on your Jellyfin server.",
        "commands": [
            ("jf", f"/{BotCommands.JfLeechCommand[0]} <link>", "Download to TG & stream instantly on Jellyfin!"),
            ("leech", f"/{BotCommands.LeechCommand[0]} <link>", "Download & send to Telegram"),
            ("onlylocal", f"/{BotCommands.LeechCommand[0]} <link> #onlylocal", "Save to Jellyfin ONLY (skip Telegram upload)"),
        ],
        "tags": ["#jellyfin (instant streaming)", "#permanent (keep forever)", "#nodelete"],
        "buttons": [
            ("🎬 Leech + Jellyfin", "jf"),
            ("📥 Leech to TG", "leech"),
            ("⚡ Only Jellyfin", "onlylocal"),
        ]
    },
    "cloud_host": {
        "title": "⚡ Cloud File Host",
        "desc": "Supported direct cloud file locker (Mediafire, Gofile, Buzzheavier, Pixeldrain, etc.).",
        "commands": [
            ("leech", f"/{BotCommands.LeechCommand[0]} <link>", "High-speed download & upload to Telegram"),
            ("jf", f"/{BotCommands.JfLeechCommand[0]} <link>", "Download to TG & save to Jellyfin media server"),
            ("rename", f"/{BotCommands.LeechCommand[0]} <link> -n NewName", "Custom file rename before upload"),
        ],
        "tags": ["#jellyfin", "#permanent"],
        "buttons": [
            ("📥 Leech to TG", "leech"),
            ("🎬 Leech + Jellyfin", "jf"),
        ]
    },
    "social": {
        "title": "📸 Social Media / Gallery",
        "desc": "Galleries, posts, reels, and media from Instagram, Twitter/X, Reddit, TikTok, etc.",
        "commands": [
            ("gdl", f"/{BotCommands.GallerydlLeechCommand[0]} <link>", "Download photo albums, carousels & full posts"),
            ("yl", f"/{BotCommands.YtdlLeechCommand[0]} <link>", "Download video clips, reels & stories"),
        ],
        "tags": ["#jellyfin"],
        "buttons": [
            ("🖼️ Leech Gallery (Images)", "gdl"),
            ("🎥 Leech Video (Clip)", "yl"),
        ]
    },
    "telegram": {
        "title": "✈️ Telegram Message / Media",
        "desc": "Telegram public or restricted post links.",
        "commands": [
            ("leech", f"/{BotCommands.LeechCommand[0]} <t.me link>", "Leech file/media from Telegram message"),
            ("jf", f"/{BotCommands.JfLeechCommand[0]} <t.me link>", "Download and save to Jellyfin server"),
        ],
        "tags": ["#jellyfin", "#permanent"],
        "buttons": [
            ("📥 Leech File", "leech"),
            ("🎬 Save to Jellyfin", "jf"),
        ]
    },
    "usenet": {
        "title": "📰 Usenet / NZB",
        "desc": "Usenet NZB files and newsgroup downloads via SABnzbd.",
        "commands": [
            ("nl", f"/{BotCommands.NzbLeechCommand[0]} <link>", "Download via SABnzbd engine"),
            ("search", f"/{BotCommands.NzbSearchCommand} <query>", "Search configured NZB indexers"),
            ("jf", f"/{BotCommands.JfLeechCommand[0]} <link>", "Download and add to Jellyfin"),
        ],
        "tags": ["#jellyfin", "#permanent"],
        "buttons": [
            ("📥 Leech NZB", "nl"),
            ("🎬 Leech + Jellyfin", "jf"),
        ]
    },
    "generic": {
        "title": "🔗 Web URL Link",
        "desc": "Choose direct-file download or inspect a supported public video page. Some sites require account setup or are unsupported.",
        "commands": [
            ("leech", f"/{BotCommands.LeechCommand[0]} <link>", "Download a direct file and send it to Telegram"),
            ("yl", f"/{BotCommands.YtdlLeechCommand[0]} <link>", "Inspect a supported public video page and choose a format"),
            ("jf", f"/{BotCommands.JfLeechCommand[0]} <link>", "Download and stream on Jellyfin media server"),
        ],
        "tags": ["#jellyfin", "#permanent", "#onlylocal"],
        "buttons": [
            ("📥 Download direct file", "leech"),
            ("🎥 Download video from page", "yl"),
            ("🎬 Leech + Jellyfin", "jf"),
        ]
    },
}


def extract_pasted_links(message):
    text = message.text or message.caption or ""
    if text.lstrip().startswith("/"):
        return []
    candidates = []
    for entity in (getattr(message, "entities", None) or getattr(message, "caption_entities", None) or []):
        if getattr(entity, "url", None):
            candidates.append(entity.url)
        elif str(getattr(getattr(entity, "type", None), "value", "")).lower() == "url":
            raw = text.encode("utf-16-le")
            candidates.append(raw[entity.offset*2:(entity.offset+entity.length)*2].decode("utf-16-le"))
    candidates.extend(re.findall(r"(?:https?://|magnet:\?|www\.)[^\s<>]+", text, re.I))
    links = []
    for url in candidates:
        url = url.strip().rstrip(".,")
        if re.search(r"\s", url) or urlparse(url).scheme.lower() not in ("", "http", "https", "magnet"):
            continue
        for closing, opening in [("(", ")"), ("[", "]")]:
            while url.endswith(opening) and url.count(opening) > url.count(closing):
                url = url[:-1]
        if not url.lower().startswith(("https://", "http://", "magnet:?")):
            url = "https://" + url
        parsed = urlparse(url)
        if (parsed.scheme in ("http", "https") and parsed.hostname) or url.lower().startswith("magnet:?"):
            if url not in links: links.append(url)
    return links


def detect_domain_key(url):
    if url.lower().startswith("magnet:?"):
        return "torrent"
    parsed = urlparse(url if "://" in url else "https://" + url)
    host = (parsed.hostname or "").lower()
    path = parsed.path.lower()
    def domain(*names):
        return any(host == name or host.endswith("." + name) for name in names)
    if path.endswith(".torrent"): return "torrent"
    if path.endswith(".nzb"): return "usenet"
    if domain("mega.nz", "mega.co.nz"): return "mega"
    if domain("youtube.com", "youtu.be"): return "youtube"
    if domain("drive.google.com", "docs.google.com", "drive.usercontent.google.com"): return "gdrive"
    if domain("t.me", "telegram.me"): return "telegram"
    if domain("instagram.com", "twitter.com", "x.com", "reddit.com", "tiktok.com", "pinterest.com", "pixiv.net"): return "social"
    if domain("mediafire.com", "gofile.io", "buzzheavier.com", "pixeldrain.com", "1fichier.com", "terabox.com", "1024tera.com", "krakenfiles.com", "fastupload.io"): return "cloud_host"
    if re.search(r"\.(mkv|mp4|webm|avi|mov|flv|ts|m4v|wmv)$", path): return "video_direct"
    return "generic"


def prune_tip_sessions():
    now = monotonic()
    for sid, session in list(TIP_SESSIONS.items()):
        if session.get("expires", 0) <= now:
            TIP_SESSIONS.pop(sid, None)
    while len(TIP_SESSIONS) >= 1000:
        TIP_SESSIONS.pop(next(iter(TIP_SESSIONS)))


def build_tip_message(url, domain_key, session_id, auto_extract=False):
    info = DOMAIN_INFO.get(domain_key, DOMAIN_INFO["generic"])
    parsed = urlparse(url) if url.startswith("http") else None
    domain_host = escape(parsed.hostname or "Link") if parsed else "Magnet"

    cmds_str = ""
    for _, cmd, desc in info["commands"]:
        cmds_str += f"├ <code>{escape(cmd)}</code>\n│  ↳ <i>{desc}</i>\n"

    tags_str = " ╎ ".join(f"<code>{t}</code>" for t in info["tags"])
    ext_badge = "ON ✅" if auto_extract else "OFF ⬜"

    title = info["title"]
    desc = info["desc"]
    msg = (
        f"╭──「 {title} 」\n"
        f"│ 🌐 <b>Domain:</b> <code>{domain_host}</code>\n"
        f"│ ℹ️ <b>Info:</b> {desc}\n"
        f"├────────────────────────\n"
        f"│ 📋 <b>RECOMMENDED COMMANDS:</b>\n"
        f"{cmds_str}"
        f"├────────────────────────\n"
        f"│ 📦 <b>Auto-Extract (-e):</b> <code>{ext_badge}</code>\n"
        f"│ 🏷️ <b>TAGS:</b> {tags_str}\n"
        f"╰────────────────────────\n\n"
        f"👇 <i>Choose an action. Transfers start only after your selection.</i>\n"
        f"<i>Cloud destinations need configured accounts. This menu expires in 15 minutes.</i>"
    )

    buttons = ButtonMaker()
    buttons.data_button(f"📦 Extract: {ext_badge}", f"ltip_ext_{session_id}")
    for label, action in info["buttons"]:
        buttons.data_button(label, f"ltip_{action}_{session_id}")
    buttons.data_button("🗂 Mirror · default destination", f"ltip_mirror_{session_id}")
    if domain_key == "gdrive":
        buttons.data_button("📊 Count files", f"ltip_count_{session_id}")
    buttons.data_button("❌ Dismiss", f"ltip_cancel_{session_id}")
    return msg, buttons.build_menu(2)


@new_task
async def send_link_tip(client, message, target_url):
    if not message.from_user or getattr(message.from_user, "is_bot", False):
        return
    prune_tip_sessions()
    domain_key = detect_domain_key(target_url)
    session_id = token_hex(8)
    TIP_SESSIONS[session_id] = {
        "url": target_url,
        "user_id": message.from_user.id if message.from_user else 0,
        "domain_key": domain_key,
        "auto_extract": False,
        "expires": monotonic() + 900,
        "chat_id": message.chat.id,
        "message": message,
    }
    msg_text, reply_markup = build_tip_message(target_url, domain_key, session_id, auto_extract=False)
    result = await send_message(message, msg_text, buttons=reply_markup)
    if session_id in TIP_SESSIONS:
        TIP_SESSIONS[session_id]["menu_id"] = getattr(result, "id", None)


@new_task
async def auto_link_tip_listener(client, message):
    text = message.text or message.caption or ""
    if not text or text.strip().startswith("/"):
        return
    sender = getattr(message, "from_user", None)
    if sender and getattr(sender, "is_bot", False):
        return

    links = extract_pasted_links(message)
    for url in links[:5]:
        await send_link_tip(client, message, url)
    if len(links) > 5:
        await send_message(message, "Showing the first 5 unique links. Send the rest in another message.")


@new_task
async def link_tip_command(client, message):
    text = (message.text or message.caption or "").strip()
    args = text.split(maxsplit=1)
    target_url = None

    if len(args) > 1:
        target_url = args[1].strip()
    elif reply_to := message.reply_to_message:
        rep_text = reply_to.text or reply_to.caption or ""
        m = re.search(r"(https?://[^\s]+|magnet:\?[^\s]+)", rep_text)
        if m:
            target_url = m.group(0).strip()
        elif rep_text.strip():
            target_url = rep_text.strip()

    if target_url:
        if not target_url.startswith("http://") and not target_url.startswith("https://") and not target_url.startswith("magnet:?"):
            target_url = f"https://{target_url}"
        await send_link_tip(client, message, target_url)
        return

    # If called without link: show overview guide
    overview = (
        "╭──「 💡 <b>SMART LINK & DOMAIN GUIDE</b> 」\n"
        "│ Send or reply to any link to get tailored commands!\n"
        "├────────────────────────\n"
        "│ ☁️ <b>MEGA:</b> <code>/preview &lt;link&gt;</code>, <code>/jfleech</code>\n"
        "│ ▶️ <b>YouTube:</b> <code>/yl &lt;link&gt;</code> (video/audio)\n"
        "│ 🧲 <b>Torrents:</b> <code>/ql &lt;link&gt;</code>, <code>/jfleech</code>\n"
        "│ 📁 <b>Google Drive:</b> <code>/clone</code>, <code>/leech</code>\n"
        "│ 🎥 <b>Direct Media:</b> <code>/jfleech &lt;link&gt;</code>\n"
        "│ 📸 <b>Galleries:</b> <code>/gdlleech &lt;link&gt;</code>\n"
        "│ 📰 <b>Usenet:</b> <code>/nl &lt;link&gt;</code>\n"
        "├────────────────────────\n"
        "│ 🏷️ <b>TAGS TO USE:</b>\n"
        "│ ├ <code>#jellyfin</code> — Auto-stream on Jellyfin\n"
        "│ ├ <code>#permanent</code> — Keep permanently\n"
        "│ └ <code>#onlylocal</code> — Save only, skip TG\n"
        "╰────────────────────────\n\n"
        "💡 <i>Usage:</i> <code>/tip &lt;url&gt;</code> or simply paste any link in chat!"
    )
    await send_message(message, overview)


@new_task
async def link_tip_callback(client, query):
    from .mirror_leech import Mirror
    data = query.data.split("_")
    action = data[1] if len(data) > 1 else ""
    session_id = data[2] if len(data) > 2 else ""

    session = TIP_SESSIONS.get(session_id)
    if not session:
        await query.answer("Session expired or invalid!", show_alert=True)
        return

    if session and (not session["user_id"] or query.from_user.id != session["user_id"]):
        await query.answer("This link tip is for another user!", show_alert=True)
        return

    if session and session.get("expires", 0) <= monotonic():
        TIP_SESSIONS.pop(session_id, None)
        await query.answer("Menu expired. Paste the link again.", show_alert=True)
        return
    if session and (session.get("chat_id") != query.message.chat.id
                    or (session.get("menu_id") and session["menu_id"] != query.message.id)):
        await query.answer("This menu belongs to another message.", show_alert=True)
        return
    allowed = {"ext", "cancel", "mirror"} | {item[1] for item in DOMAIN_INFO.get(session["domain_key"], DOMAIN_INFO["generic"])["buttons"]}
    if session["domain_key"] == "gdrive":
        allowed.add("count")
    if action not in allowed:
        await query.answer("Unsupported action", show_alert=True)
        return
    if action not in ("ext", "cancel") and TIP_SESSIONS.pop(session_id, None) is None:
        await query.answer("This choice was already used.", show_alert=True)
        return
    await query.answer()

    if action == "cancel":
        TIP_SESSIONS.pop(session_id, None)
        await delete_message(query.message)
        return

    url = session["url"]
    synth_msg = copy(session.get("message") or query.message)
    synth_msg.from_user = query.from_user
    ext_flag = " -e" if session.get("auto_extract") else ""

    if action == "ext":
        session["auto_extract"] = not session.get("auto_extract", False)
        status_txt = "enabled" if session["auto_extract"] else "disabled"
        await query.answer(f"📦 Auto-extract {status_txt}!", show_alert=False)
        msg_text, reply_markup = build_tip_message(
            url,
            session.get("domain_key", "generic"),
            session_id,
            auto_extract=session["auto_extract"],
        )
        await edit_message(query.message, msg_text, buttons=reply_markup)
        return

    if action == "clone":
        from .clone import clone_node
        synth_msg.text = f"/{BotCommands.CloneCommand} {url}"
        await delete_message(query.message)
        await clone_node(client, synth_msg)
        return

    if action == "mirror":
        synth_msg.text = f"/mirror {url}{ext_flag}"
        await delete_message(query.message)
        await Mirror(client, synth_msg, is_leech=False).new_event()
        return

    if action == "preview":
        from .mega_preview import mega_preview_handler
        synth_msg.text = f"/gdpreview {url}" if session["domain_key"] == "gdrive" else f"/megapreview {url}"
        TIP_SESSIONS.pop(session_id, None)
        await delete_message(query.message)
        await mega_preview_handler(client, synth_msg)
        return

    if action == "count":
        from .gd_count import count_node
        synth_msg.text = f"/count {url}"
        TIP_SESSIONS.pop(session_id, None)
        await delete_message(query.message)
        await count_node(client, synth_msg)
        return

    if action == "yl":
        from .ytdlp import ytdl_leech
        synth_msg.text = f"/ytdlleech {url}"
        TIP_SESSIONS.pop(session_id, None)
        await delete_message(query.message)
        await ytdl_leech(client, synth_msg)
        return

    if action == "audio":
        from .ytdlp import ytdl_leech
        synth_msg.text = f'/ytdlleech {url} -opt {{"format": "bestaudio"}}'
        TIP_SESSIONS.pop(session_id, None)
        await delete_message(query.message)
        await ytdl_leech(client, synth_msg)
        return

    if action == "gdl":
        from .gallery_dl import gallery_dl_leech
        synth_msg.text = f"/gallerydlleech {url}"
        TIP_SESSIONS.pop(session_id, None)
        await delete_message(query.message)
        await gallery_dl_leech(client, synth_msg)
        return

    if action == "jdleech":
        synth_msg.text = f"/jdleech {url}{ext_flag}"
        TIP_SESSIONS.pop(session_id, None)
        await delete_message(query.message)
        await Mirror(client, synth_msg, is_jd=True, is_leech=True).new_event()
        return

    if action == "jdmirror":
        synth_msg.text = f"/jdmirror {url}{ext_flag}"
        TIP_SESSIONS.pop(session_id, None)
        await delete_message(query.message)
        await Mirror(client, synth_msg, is_jd=True, is_leech=False).new_event()
        return

    if action == "ql":
        synth_msg.text = f"/qbleech {url}{ext_flag}"
        TIP_SESSIONS.pop(session_id, None)
        await delete_message(query.message)
        await Mirror(client, synth_msg, is_qbit=True, is_leech=True).new_event()
        return

    if action == "nl":
        synth_msg.text = f"/nzbleech {url}{ext_flag}"
        TIP_SESSIONS.pop(session_id, None)
        await delete_message(query.message)
        await Mirror(client, synth_msg, is_nzb=True, is_leech=True).new_event()
        return

    if action == "select":
        synth_msg.text = f"/leech {url} -s{ext_flag}"
        TIP_SESSIONS.pop(session_id, None)
        await delete_message(query.message)
        await Mirror(client, synth_msg, is_leech=True).new_event()
        return

    if action == "jf":
        synth_msg.text = f"/leech {url} #jellyfin{ext_flag}"
        TIP_SESSIONS.pop(session_id, None)
        await delete_message(query.message)
        await Mirror(client, synth_msg, is_leech=True).new_event()
        return

    if action == "onlylocal":
        synth_msg.text = f"/leech {url} #onlylocal{ext_flag}"
        TIP_SESSIONS.pop(session_id, None)
        await delete_message(query.message)
        await Mirror(client, synth_msg, is_leech=True).new_event()
        return

    if action in ("dmirror", "mmirror"):
        from .mega_drive_setup import gdmirror_handler, megamirror_handler
        synth_msg.text = f"/{'gdmirror' if action == 'dmirror' else 'megamirror'} {url}{ext_flag}"
        await delete_message(query.message)
        await (gdmirror_handler if action == "dmirror" else megamirror_handler)(client, synth_msg)
        return

    # Default: leech
    synth_msg.text = f"/leech {url}{ext_flag}"
    TIP_SESSIONS.pop(session_id, None)
    await delete_message(query.message)
    await Mirror(client, synth_msg, is_leech=True).new_event()
