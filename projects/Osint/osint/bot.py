"""
Telegram Bot Interface for OSINT Toolkit.
Allows users to perform automated intelligence gathering, domain/IP/SSL/email/phone/username
reconnaissance, and file/photo EXIF & GPS analysis directly via Telegram.
"""

import asyncio
import html
import io
import logging
import os
import re
import tempfile
from typing import Any, List, Optional

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from osint.classifier import TargetType
from osint.reporter import ReportExporter
from osint.scanner import OsintScanner, ScanResult

logger = logging.getLogger(__name__)

DEFAULT_BOT_TOKEN = ""
MAX_TG_MSG_LENGTH = 4000


def safe_html(text: Any) -> str:
    """Escapes HTML special characters for Telegram HTML parse mode."""
    if text is None:
        return ""
    return html.escape(str(text), quote=False)


def format_security_posture_html(sp: Any) -> str:
    """Formats security score and findings summary in HTML."""
    if not sp:
        return ""
    if sp.score >= 90:
        badge = "🟢"
    elif sp.score >= 70:
        badge = "🟡"
    else:
        badge = "🔴"

    return (
        f"🛡️ <b>Security Posture:</b> {badge} <b>{sp.score}/100</b> ({safe_html(sp.rating)})\n"
        f"   Findings: 🔴 {sp.critical_count} Crit | 🟠 {sp.high_count} High | "
        f"🟡 {sp.medium_count} Med | 🔵 {sp.low_count} Low\n"
    )


def format_scan_result_html(result: ScanResult) -> str:
    """Renders a structured, beautiful HTML summary of the scan result for Telegram."""
    lines: List[str] = [
        "🔍 <b>OSINT Reconnaissance Result</b>",
        f"🎯 <b>Target:</b> <code>{safe_html(result.target)}</code>",
        f"📁 <b>Type:</b> <code>{safe_html(result.target_type.value.upper())}</code>  |  "
        f"⏱️ <code>{result.duration_seconds:.2f}s</code>\n",
    ]

    if result.security_posture:
        lines.append(format_security_posture_html(result.security_posture))

    data = result.data

    # 1. Domain Intelligence
    if "domain" in data:
        dom = data["domain"]
        lines.append("🌐 <b>Domain Intelligence:</b>")
        if dom.get("ip_addresses"):
            ips = ", ".join(f"<code>{safe_html(ip)}</code>" for ip in dom["ip_addresses"][:4])
            lines.append(f"• <b>IPs:</b> {ips}")
        if dom.get("mx_records"):
            mx_list = ", ".join(safe_html(m.get("exchange", "")) for m in dom["mx_records"][:3])
            lines.append(f"• <b>MX:</b> {mx_list}")
        if dom.get("spf"):
            spf = dom["spf"]
            lines.append(f"• <b>SPF:</b> <code>{safe_html(spf.get('raw', 'None'))}</code>")
        if dom.get("dmarc"):
            dmarc = dom["dmarc"]
            lines.append(f"• <b>DMARC:</b> policy=<code>{safe_html(dmarc.get('policy', 'none'))}</code>")
        subs = dom.get("subdomains", [])
        if subs:
            lines.append(f"• <b>Subdomains:</b> {len(subs)} discovered")
            sample_subs = ", ".join(f"<code>{safe_html(s.get('subdomain', ''))}</code>" for s in subs[:5])
            lines.append(f"  ↳ {sample_subs}")
        lines.append("")

    # 2. IP & Network Intelligence
    if "network" in data:
        net = data["network"]
        lines.append("🖥️ <b>IP & Network Intelligence:</b>")
        lines.append(f"• <b>IP:</b> <code>{safe_html(net.get('ip'))}</code> (IPv{net.get('version')})")
        if net.get("cloud_provider"):
            lines.append(f"• <b>Cloud / Hosting:</b> {safe_html(net.get('cloud_provider'))}")
        if net.get("asn"):
            lines.append(f"• <b>ASN:</b> {safe_html(net.get('asn'))} ({safe_html(net.get('asn_org', ''))})")
        if net.get("hostname"):
            lines.append(f"• <b>Reverse DNS:</b> <code>{safe_html(net.get('hostname'))}</code>")
        open_ports = net.get("open_ports", [])
        if open_ports:
            lines.append(f"• <b>Open Ports ({len(open_ports)}):</b>")
            for p in open_ports[:8]:
                banner_str = f" ({safe_html(p.get('banner'))})" if p.get("banner") else ""
                lines.append(f"  ↳ Port <code>{p['port']}</code>/{safe_html(p.get('service', 'tcp'))}{banner_str}")
        lines.append("")

    # 3. SSL / TLS Certificate
    if "ssl" in data:
        s = data["ssl"]
        lines.append("🔒 <b>SSL/TLS Certificate:</b>")
        if s.get("error"):
            lines.append(f"• <i>Status:</i> {safe_html(s.get('error'))}")
        else:
            exp_days = s.get("days_until_expiration")
            exp_status = "⚠️ Expired" if s.get("is_expired") else f"✅ Valid ({exp_days} days left)"
            lines.append(f"• <b>Status:</b> {exp_status}")
            if s.get("issuer_org"):
                lines.append(f"• <b>Issuer:</b> {safe_html(s.get('issuer_org'))}")
            if s.get("tls_version"):
                lines.append(f"• <b>Protocol:</b> {safe_html(s.get('tls_version'))}")
            sans = s.get("subject_alt_names", [])
            if sans:
                lines.append(f"• <b>SANs ({len(sans)}):</b> <code>{safe_html(', '.join(sans[:4]))}</code>")
        lines.append("")

    # 4. Web Surface
    if "web" in data:
        w = data["web"]
        lines.append("🕸️ <b>Web Surface:</b>")
        if w.get("title"):
            lines.append(f"• <b>Title:</b> {safe_html(w.get('title'))}")
        if w.get("server"):
            lines.append(f"• <b>Server:</b> <code>{safe_html(w.get('server'))}</code>")
        tech = w.get("technologies", [])
        if tech:
            tech_str = ", ".join(safe_html(t.get("name", "")) for t in tech[:6])
            lines.append(f"• <b>Tech Stack:</b> {tech_str}")
        lines.append("")

    # 5. Email Intelligence
    if "email" in data:
        em = data["email"]
        lines.append("📧 <b>Email Intelligence:</b>")
        lines.append(f"• <b>Valid Syntax:</b> {'✅ Yes' if em.get('is_valid_format') else '❌ No'}")
        lines.append(f"• <b>Disposable:</b> {'⚠️ Yes (TempMail)' if em.get('is_disposable') else '✅ No'}")
        if em.get("identified_provider"):
            lines.append(f"• <b>Provider:</b> {safe_html(em.get('identified_provider'))}")
        if em.get("is_role_based"):
            lines.append(f"• <b>Role Account:</b> Yes ({safe_html(em.get('role_category'))})")
        if em.get("has_gravatar"):
            lines.append("• <b>Gravatar:</b> Linked profile found")
        lines.append("")

    # 6. Phone Intelligence
    if "phone" in data:
        ph = data["phone"]
        lines.append("📱 <b>Phone Intelligence:</b>")
        lines.append(f"• <b>Valid:</b> {'✅ Yes' if ph.get('is_valid') else '❌ No'}")
        if ph.get("e164_format"):
            lines.append(f"• <b>E.164:</b> <code>{safe_html(ph.get('e164_format'))}</code>")
        if ph.get("carrier"):
            lines.append(f"• <b>Carrier:</b> {safe_html(ph.get('carrier'))}")
        if ph.get("location"):
            lines.append(f"• <b>Location:</b> {safe_html(ph.get('location'))}")
        if ph.get("timezones"):
            lines.append(f"• <b>Timezone:</b> {safe_html(', '.join(ph.get('timezones', [])))}")
        lines.append("")

    # 7. Username Social Footprint
    if "username" in data:
        usr = data["username"]
        found = usr.get("found_count", 0)
        total = usr.get("total_checked", 0)
        lines.append(f"👤 <b>Social Presence (@{safe_html(usr.get('username'))}):</b>")
        lines.append(f"• <b>Found:</b> <b>{found}</b> / {total} platforms")
        for p in usr.get("profiles", []):
            if p.get("exists"):
                p_name = safe_html(p.get("platform"))
                p_url = safe_html(p.get("url"))
                lines.append(f'  ↳ <b>{p_name}:</b> <a href="{p_url}">{p_url}</a>')
        lines.append("")

    # 8. Cryptocurrency & Cryptographic Hash
    if "crypto" in data:
        c = data["crypto"]
        lines.append("🪙 <b>Crypto / Hash Intelligence:</b>")
        lines.append(f"• <b>Category:</b> {safe_html(c.get('category', '').capitalize())}")
        lines.append(f"• <b>Identified Type:</b> <code>{safe_html(c.get('primary_type'))}</code>")
        lines.append(f"• <b>Format Valid:</b> {'✅ Yes' if c.get('is_valid_format') else '❌ No'}")
        for exp in c.get("explorer_urls", [])[:3]:
            lines.append(f"  ↳ <a href=\"{safe_html(exp['url'])}\">{safe_html(exp['name'])}</a>")
        lines.append("")

    # 9. MAC Address Intelligence
    if "mac" in data:
        m = data["mac"]
        lines.append("📟 <b>MAC Address Intelligence:</b>")
        lines.append(f"• <b>Normalized:</b> <code>{safe_html(m.get('normalized'))}</code>")
        lines.append(f"• <b>Vendor / OUI:</b> <b>{safe_html(m.get('vendor'))}</b> ({safe_html(m.get('oui'))})")
        lines.append(f"• <b>Transmission:</b> {safe_html(m.get('transmission_type'))}")
        lines.append("")

    # 10. File Metadata & Forensics
    if "file" in data:
        f = data["file"]
        lines.append("📁 <b>File Metadata & Forensics:</b>")
        lines.append(f"• <b>File Name:</b> <code>{safe_html(f.get('file_name'))}</code>")
        size_kb = f.get("file_size_bytes", 0) / 1024
        lines.append(f"• <b>Size:</b> {size_kb:.2f} KB | <b>MIME:</b> <code>{safe_html(f.get('mime_type'))}</code>")
        if f.get("sha256"):
            lines.append(f"• <b>SHA-256:</b> <code>{safe_html(f.get('sha256'))}</code>")
        if f.get("exif_data"):
            exif = f["exif_data"]
            cam = exif.get("Model") or exif.get("Make")
            if cam:
                lines.append(f"• <b>Camera:</b> {safe_html(cam)}")
            dt = exif.get("DateTimeOriginal") or exif.get("DateTime")
            if dt:
                lines.append(f"• <b>Date Taken:</b> {safe_html(dt)}")
        if f.get("gps"):
            gps = f["gps"]
            lat, lon = gps.get("latitude"), gps.get("longitude")
            lines.append("📍 <b>GPS Geolocation:</b>")
            lines.append(f"  ↳ Lat: <code>{lat}</code>, Lon: <code>{lon}</code>")
            if gps.get("maps_url"):
                lines.append(f"  ↳ <a href=\"{safe_html(gps['maps_url'])}\">Google Maps</a> | "
                             f"<a href=\"{safe_html(gps.get('osm_url', ''))}\">OpenStreetMap</a>")
        secrets = f.get("secrets_detected", [])
        if secrets:
            lines.append(f"⚠️ <b>Leaked Credentials Detected ({len(secrets)}):</b>")
            for sec in secrets[:4]:
                lines.append(f"  ↳ <b>{safe_html(sec.get('type'))}:</b> <code>{safe_html(sec.get('snippet'))}</code>")
        lines.append("")

    if result.errors:
        lines.append("⚠️ <b>Warnings/Errors:</b>")
        for err in result.errors[:3]:
            lines.append(f"• <i>{safe_html(err)}</i>")

    return "\n".join(lines).strip()


class OsintTelegramBot:
    """Telegram Bot Controller for the OSINT Toolkit."""

    def __init__(self, token: str, timeout: float = 4.0):
        self.token = token
        self.scanner = OsintScanner(timeout=timeout)

    async def start_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Sends welcome message and bot usage overview."""
        user_name = update.effective_user.first_name if update.effective_user else "Investigator"
        welcome_text = (
            f"👋 <b>Welcome, {safe_html(user_name)}!</b>\n\n"
            "I am your <b>OSINT Reconnaissance Bot</b> powered by the Antigravity OSINT Toolkit.\n\n"
            "🔍 <b>How to use:</b>\n"
            "• <b>Send any target directly:</b> Send domain, IP, email, phone, username, MAC, or crypto.\n"
            "• <b>Send an image or file:</b> I will inspect EXIF, GPS coordinates, hashes, and leaks.\n\n"
            "⚡ <b>Commands:</b>\n"
            "/scan &lt;target&gt; - Auto-detect and scan target\n"
            "/domain &lt;domain&gt; - Domain, DNS & Subdomains\n"
            "/ip &lt;ip&gt; - IP geolocation & port scanning\n"
            "/ssl &lt;host&gt; - SSL/TLS certificate inspection\n"
            "/email &lt;email&gt; - Email validation & provider\n"
            "/phone &lt;number&gt; - Phone carrier & location\n"
            "/user &lt;username&gt; - Social media search\n"
            "/crypto &lt;address/hash&gt; - Crypto & hash lookup\n"
            "/mac &lt;mac&gt; - MAC vendor (OUI) lookup\n"
            "/web &lt;url&gt; - Web technologies & surface\n"
            "/report &lt;target&gt; - Export full Markdown report file\n"
            "/help - Display this help guide"
        )
        if update.effective_message:
            await update.effective_message.reply_text(welcome_text, parse_mode=ParseMode.HTML)

    async def help_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Displays detailed help and syntax."""
        help_text = (
            "📖 <b>OSINT Bot Commands & Examples:</b>\n\n"
            "• <code>/scan example.com</code> - Full domain intelligence\n"
            "• <code>/scan 8.8.8.8</code> - Full IP intelligence\n"
            "• <code>/scan admin@target.org</code> - Email footprint\n"
            "• <code>/scan +14155552671</code> - Phone carrier and location\n"
            "• <code>/scan torvalds</code> - Social accounts check\n"
            "• <code>/scan 0x71C663...</code> - Crypto wallet inspection\n"
            "• <code>/scan 00:1A:2B:3C:4D:5E</code> - MAC vendor check\n"
            "• <code>/report &lt;target&gt;</code> - Sends full Markdown report document\n\n"
            "📸 <i>Tip: Send a photo directly to extract camera metadata and GPS coordinates with map pins!</i>"
        )
        if update.effective_message:
            await update.effective_message.reply_text(help_text, parse_mode=ParseMode.HTML)

    async def _execute_scan_and_reply(
        self,
        update: Update,
        target: str,
        target_type: Optional[TargetType] = None,
        deep_scan: bool = True
    ) -> None:
        """Helper to run a scan asynchronously and deliver the response."""
        if not update.effective_message or not update.effective_chat:
            return

        status_msg = await update.effective_message.reply_text(
            f"🔎 <i>Scanning target:</i> <code>{safe_html(target)}</code>... please wait.",
            parse_mode=ParseMode.HTML
        )

        try:
            # Run scan in threadpool to keep asyncio loop responsive
            result: ScanResult = await asyncio.to_thread(
                self.scanner.scan,
                target,
                target_type=target_type,
                deep_scan=deep_scan
            )

            response_html = format_scan_result_html(result)

            if len(response_html) <= MAX_TG_MSG_LENGTH:
                await status_msg.edit_text(
                    response_html,
                    parse_mode=ParseMode.HTML,
                    disable_web_page_preview=True
                )
            else:
                # If HTML is longer than Telegram limit, send chunked summary and attach full report
                truncated = response_html[:MAX_TG_MSG_LENGTH - 100] + "\n\n<i>[Truncated - see attached report]</i>"
                await status_msg.edit_text(
                    truncated,
                    parse_mode=ParseMode.HTML,
                    disable_web_page_preview=True
                )
                # Send markdown document
                md_content = ReportExporter.to_markdown(result)
                doc_bytes = io.BytesIO(md_content.encode("utf-8"))
                clean_name = re.sub(r"[^\w\-.]", "_", target)
                doc_bytes.name = f"osint_report_{clean_name}.md"
                await update.effective_message.reply_document(
                    document=doc_bytes,
                    caption=f"📄 Full OSINT Report for <code>{safe_html(target)}</code>",
                    parse_mode=ParseMode.HTML
                )

        except Exception as exc:
            logger.exception("Error scanning target %s", target)
            await status_msg.edit_text(
                f"❌ <b>Error scanning target:</b> <code>{safe_html(str(exc))}</code>",
                parse_mode=ParseMode.HTML
            )

    async def scan_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handles /scan <target>."""
        if not context.args:
            if update.effective_message:
                await update.effective_message.reply_text(
                    "⚠️ Please specify a target to scan.\nExample: <code>/scan example.com</code>",
                    parse_mode=ParseMode.HTML
                )
            return
        target = " ".join(context.args).strip()
        await self._execute_scan_and_reply(update, target)

    async def domain_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handles /domain <domain>."""
        if not context.args:
            if update.effective_message:
                await update.effective_message.reply_text(
                    "Usage: <code>/domain example.com</code>", parse_mode=ParseMode.HTML
                )
            return
        await self._execute_scan_and_reply(update, context.args[0], target_type=TargetType.DOMAIN)

    async def ip_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handles /ip <ip>."""
        if not context.args:
            if update.effective_message:
                await update.effective_message.reply_text(
                    "Usage: <code>/ip 8.8.8.8</code>", parse_mode=ParseMode.HTML
                )
            return
        target = context.args[0].strip()
        ttype = TargetType.IPV6 if ":" in target else TargetType.IPV4
        await self._execute_scan_and_reply(update, target, target_type=ttype)

    async def ssl_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handles /ssl <host>."""
        if not context.args:
            if update.effective_message:
                await update.effective_message.reply_text(
                    "Usage: <code>/ssl example.com</code>", parse_mode=ParseMode.HTML
                )
            return
        await self._execute_scan_and_reply(update, context.args[0], target_type=TargetType.SSL)

    async def email_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handles /email <email>."""
        if not context.args:
            if update.effective_message:
                await update.effective_message.reply_text(
                    "Usage: <code>/email user@example.com</code>", parse_mode=ParseMode.HTML
                )
            return
        await self._execute_scan_and_reply(update, context.args[0], target_type=TargetType.EMAIL)

    async def phone_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handles /phone <number>."""
        if not context.args:
            if update.effective_message:
                await update.effective_message.reply_text(
                    "Usage: <code>/phone +14155552671</code>", parse_mode=ParseMode.HTML
                )
            return
        await self._execute_scan_and_reply(update, "".join(context.args), target_type=TargetType.PHONE)

    async def user_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handles /user <username>."""
        if not context.args:
            if update.effective_message:
                await update.effective_message.reply_text(
                    "Usage: <code>/user linustorvalds</code>", parse_mode=ParseMode.HTML
                )
            return
        await self._execute_scan_and_reply(update, context.args[0], target_type=TargetType.USERNAME)

    async def crypto_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handles /crypto <address/hash>."""
        if not context.args:
            if update.effective_message:
                await update.effective_message.reply_text(
                    "Usage: <code>/crypto &lt;address_or_hash&gt;</code>", parse_mode=ParseMode.HTML
                )
            return
        await self._execute_scan_and_reply(update, context.args[0], target_type=TargetType.CRYPTO)

    async def mac_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handles /mac <address>."""
        if not context.args:
            if update.effective_message:
                await update.effective_message.reply_text(
                    "Usage: <code>/mac 00:1A:2B:3C:4D:5E</code>", parse_mode=ParseMode.HTML
                )
            return
        await self._execute_scan_and_reply(update, context.args[0], target_type=TargetType.MAC)

    async def web_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handles /web <url>."""
        if not context.args:
            if update.effective_message:
                await update.effective_message.reply_text(
                    "Usage: <code>/web https://example.com</code>", parse_mode=ParseMode.HTML
                )
            return
        await self._execute_scan_and_reply(update, context.args[0], target_type=TargetType.URL)

    async def report_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handles /report <target> - runs full scan and uploads markdown report file."""
        if not context.args:
            if update.effective_message:
                await update.effective_message.reply_text(
                    "Usage: <code>/report example.com</code>", parse_mode=ParseMode.HTML
                )
            return
        target = " ".join(context.args).strip()
        if not update.effective_message:
            return

        status_msg = await update.effective_message.reply_text(
            f"📄 <i>Generating comprehensive OSINT report for:</i> <code>{safe_html(target)}</code>...",
            parse_mode=ParseMode.HTML
        )

        try:
            result: ScanResult = await asyncio.to_thread(self.scanner.scan, target)
            md_content = ReportExporter.to_markdown(result)
            doc_bytes = io.BytesIO(md_content.encode("utf-8"))
            clean_name = re.sub(r"[^\w\-.]", "_", target)
            doc_bytes.name = f"osint_report_{clean_name}.md"

            await status_msg.delete()
            await update.effective_message.reply_document(
                document=doc_bytes,
                caption=f"📄 Full OSINT Report: <code>{safe_html(target)}</code>\n"
                        f"Target Type: <code>{result.target_type.value.upper()}</code>",
                parse_mode=ParseMode.HTML
            )
        except Exception as exc:
            logger.exception("Error generating report for %s", target)
            await status_msg.edit_text(
                f"❌ <b>Error:</b> <code>{safe_html(str(exc))}</code>",
                parse_mode=ParseMode.HTML
            )

    async def text_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Auto-detects and scans any plain text message sent by the user."""
        if not update.effective_message or not update.effective_message.text:
            return
        target = update.effective_message.text.strip()
        if not target:
            return
        await self._execute_scan_and_reply(update, target)

    async def photo_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Processes incoming photos for EXIF, GPS location, and file metadata."""
        if not update.effective_message or not update.effective_message.photo:
            return

        status_msg = await update.effective_message.reply_text(
            "📷 <i>Analyzing photo metadata, EXIF, and GPS coordinates...</i>",
            parse_mode=ParseMode.HTML
        )

        try:
            # Retrieve highest resolution photo
            photo = update.effective_message.photo[-1]
            tg_file = await context.bot.get_file(photo.file_id)

            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp_file:
                tmp_path = tmp_file.name

            try:
                await tg_file.download_to_drive(tmp_path)
                result: ScanResult = await asyncio.to_thread(
                    self.scanner.scan,
                    tmp_path,
                    target_type=TargetType.FILE
                )
                response_html = format_scan_result_html(result)
                await status_msg.edit_text(
                    response_html,
                    parse_mode=ParseMode.HTML,
                    disable_web_page_preview=True
                )

                # If GPS coordinates are found, send a native Telegram map location pin!
                gps_data = result.data.get("file", {}).get("gps")
                if gps_data and "latitude" in gps_data and "longitude" in gps_data:
                    lat = gps_data["latitude"]
                    lon = gps_data["longitude"]
                    if update.effective_chat and lat is not None and lon is not None:
                        await context.bot.send_location(
                            chat_id=update.effective_chat.id,
                            latitude=lat,
                            longitude=lon
                        )
            finally:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)

        except Exception as exc:
            logger.exception("Error processing photo")
            await status_msg.edit_text(
                f"❌ <b>Error analyzing photo:</b> <code>{safe_html(str(exc))}</code>",
                parse_mode=ParseMode.HTML
            )

    async def document_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Processes uploaded documents for hashes, metadata, and secret leakage."""
        if not update.effective_message or not update.effective_message.document:
            return

        doc = update.effective_message.document
        doc_name = doc.file_name or "uploaded_file"

        status_msg = await update.effective_message.reply_text(
            f"📁 <i>Inspecting document:</i> <code>{safe_html(doc_name)}</code>...",
            parse_mode=ParseMode.HTML
        )

        try:
            tg_file = await context.bot.get_file(doc.file_id)
            suffix = os.path.splitext(doc_name)[1] or ".bin"

            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp_file:
                tmp_path = tmp_file.name

            try:
                await tg_file.download_to_drive(tmp_path)
                result: ScanResult = await asyncio.to_thread(
                    self.scanner.scan,
                    tmp_path,
                    target_type=TargetType.FILE
                )
                # Ensure the original filename is reflected in data
                if "file" in result.data:
                    result.data["file"]["file_name"] = doc_name

                response_html = format_scan_result_html(result)
                await status_msg.edit_text(
                    response_html,
                    parse_mode=ParseMode.HTML,
                    disable_web_page_preview=True
                )
            finally:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)

        except Exception as exc:
            logger.exception("Error processing document %s", doc_name)
            await status_msg.edit_text(
                f"❌ <b>Error inspecting file:</b> <code>{safe_html(str(exc))}</code>",
                parse_mode=ParseMode.HTML
            )


def build_application(token: str, timeout: float = 4.0) -> Application:
    """Configures and builds the python-telegram-bot Application instance."""
    bot = OsintTelegramBot(token=token, timeout=timeout)
    app = ApplicationBuilder().token(token).build()

    # Register command handlers
    app.add_handler(CommandHandler("start", bot.start_handler))
    app.add_handler(CommandHandler("help", bot.help_handler))
    app.add_handler(CommandHandler("scan", bot.scan_command))
    app.add_handler(CommandHandler("domain", bot.domain_command))
    app.add_handler(CommandHandler("ip", bot.ip_command))
    app.add_handler(CommandHandler("ssl", bot.ssl_command))
    app.add_handler(CommandHandler("email", bot.email_command))
    app.add_handler(CommandHandler("phone", bot.phone_command))
    app.add_handler(CommandHandler("user", bot.user_command))
    app.add_handler(CommandHandler("crypto", bot.crypto_command))
    app.add_handler(CommandHandler("mac", bot.mac_command))
    app.add_handler(CommandHandler("web", bot.web_command))
    app.add_handler(CommandHandler("report", bot.report_command))

    # Register message handlers
    app.add_handler(MessageHandler(filters.PHOTO, bot.photo_handler))
    app.add_handler(MessageHandler(filters.Document.ALL, bot.document_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, bot.text_handler))

    return app


def run_bot(token: Optional[str] = None, timeout: float = 4.0) -> None:
    """Launches the Telegram bot polling loop."""
    bot_token = token or os.environ.get("TELEGRAM_BOT_TOKEN") or DEFAULT_BOT_TOKEN
    logging.basicConfig(
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        level=logging.INFO
    )
    print(f"[*] Starting OSINT Telegram Bot with token: {bot_token[:10]}... (polling)")
    app = build_application(bot_token, timeout=timeout)
    app.run_polling()


if __name__ == "__main__":
    run_bot()
