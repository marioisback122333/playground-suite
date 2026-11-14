"""
Unit and integration tests for Telegram Bot module (osint.bot).
"""

from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from osint.bot import (
    DEFAULT_BOT_TOKEN,
    MAX_TG_MSG_LENGTH,
    OsintTelegramBot,
    build_application,
    format_scan_result_html,
    format_security_posture_html,
    safe_html,
)
from osint.classifier import TargetType
from osint.scanner import ScanResult
from osint.security_score import SecurityPostureResult


def test_safe_html():
    assert safe_html("Hello <World> & Co") == "Hello &lt;World&gt; &amp; Co"
    assert safe_html(None) == ""
    assert safe_html(123) == "123"


def test_format_security_posture_html():
    sp_high = SecurityPostureResult(
        score=95, rating="EXCELLENT", critical_count=0, high_count=0, medium_count=1, low_count=0
    )
    html_out = format_security_posture_html(sp_high)
    assert "🟢" in html_out
    assert "95/100" in html_out
    assert "EXCELLENT" in html_out

    sp_med = SecurityPostureResult(
        score=75, rating="ACCEPTABLE", critical_count=0, high_count=1, medium_count=1, low_count=0
    )
    assert "🟡" in format_security_posture_html(sp_med)

    sp_low = SecurityPostureResult(
        score=40, rating="HIGH RISK", critical_count=2, high_count=3, medium_count=1, low_count=0
    )
    assert "🔴" in format_security_posture_html(sp_low)
    assert format_security_posture_html(None) == ""


def test_format_scan_result_html_domain():
    res = ScanResult(
        target="example.com",
        target_type=TargetType.DOMAIN,
        timestamp="2026-09-13T00:00:00Z",
        duration_seconds=1.23,
        data={
            "domain": {
                "ip_addresses": ["93.184.215.14"],
                "mx_records": [{"exchange": "mail.example.com"}],
                "spf": {"raw": "v=spf1 -all"},
                "dmarc": {"policy": "reject"},
                "subdomains": [{"subdomain": "api.example.com"}],
            },
            "ssl": {
                "host": "example.com",
                "days_until_expiration": 90,
                "is_expired": False,
                "issuer_org": "DigiCert",
                "tls_version": "TLSv1.3",
                "subject_alt_names": ["example.com", "www.example.com"],
            },
            "web": {
                "title": "Example Domain",
                "server": "ECS",
                "technologies": [{"name": "Nginx"}],
            }
        },
    )
    msg = format_scan_result_html(res)
    assert "example.com" in msg
    assert "DOMAIN" in msg
    assert "93.184.215.14" in msg
    assert "mail.example.com" in msg
    assert "TLSv1.3" in msg
    assert "Example Domain" in msg
    assert len(msg) <= MAX_TG_MSG_LENGTH


def test_format_scan_result_html_ip():
    res = ScanResult(
        target="8.8.8.8",
        target_type=TargetType.IPV4,
        timestamp="2026-09-13T00:00:00Z",
        duration_seconds=0.45,
        data={
            "network": {
                "ip": "8.8.8.8",
                "version": 4,
                "cloud_provider": "Google Cloud",
                "asn": "AS15169",
                "asn_org": "Google LLC",
                "hostname": "dns.google",
                "open_ports": [{"port": 53, "service": "domain", "banner": "DNS Server"}],
            }
        },
    )
    msg = format_scan_result_html(res)
    assert "8.8.8.8" in msg
    assert "Google LLC" in msg
    assert "dns.google" in msg
    assert "Port <code>53</code>" in msg


def test_format_scan_result_html_file_exif_gps():
    res = ScanResult(
        target="photo.jpg",
        target_type=TargetType.FILE,
        timestamp="2026-09-13T00:00:00Z",
        duration_seconds=0.1,
        data={
            "file": {
                "file_name": "photo.jpg",
                "file_size_bytes": 1048576,
                "mime_type": "image/jpeg",
                "sha256": "abc123def456",
                "exif_data": {"Model": "iPhone 15 Pro", "DateTime": "2026-01-01 12:00:00"},
                "gps": {
                    "latitude": 37.7749,
                    "longitude": -122.4194,
                    "maps_url": "https://maps.google.com/?q=37.7749,-122.4194",
                },
                "secrets_detected": [{"type": "AWS Access Key", "snippet": "AKIA***"}],
            }
        },
    )
    msg = format_scan_result_html(res)
    assert "photo.jpg" in msg
    assert "iPhone 15 Pro" in msg
    assert "37.7749" in msg
    assert "-122.4194" in msg
    assert "Google Maps" in msg
    assert "AWS Access Key" in msg


def test_format_scan_result_html_email_phone_crypto_mac_user():
    res = ScanResult(
        target="multi_test",
        target_type=TargetType.EMAIL,
        timestamp="2026-09-13T00:00:00Z",
        duration_seconds=0.2,
        data={
            "email": {"is_valid_format": True, "is_disposable": False, "identified_provider": "ProtonMail"},
            "phone": {"is_valid": True, "e164_format": "+14155552671", "carrier": "Twilio"},
            "username": {
                "username": "tester",
                "found_count": 1,
                "total_checked": 5,
                "profiles": [{"platform": "GitHub", "url": "https://github.com/tester", "exists": True}]
            },
            "crypto": {
                "category": "cryptocurrency",
                "primary_type": "Ethereum Address",
                "is_valid_format": True,
                "explorer_urls": [{"name": "Etherscan", "url": "https://etherscan.io"}],
            },
            "mac": {
                "normalized": "00:1A:2B:3C:4D:5E",
                "vendor": "Cisco",
                "oui": "00:1A:2B",
                "transmission_type": "unicast"
            }
        },
        errors=["Minor warning"]
    )
    msg = format_scan_result_html(res)
    assert "ProtonMail" in msg
    assert "+14155552671" in msg
    assert "GitHub" in msg
    assert "Ethereum Address" in msg
    assert "Cisco" in msg
    assert "Minor warning" in msg


def test_build_application():
    app = build_application(DEFAULT_BOT_TOKEN)
    assert app is not None
    # Check that handlers were registered
    handlers = app.handlers[0]
    assert len(handlers) >= 14


@pytest.mark.asyncio
async def test_bot_start_handler():
    bot = OsintTelegramBot(token="12345:dummy")
    update = MagicMock()
    update.effective_user.first_name = "Alice"
    update.effective_message.reply_text = AsyncMock()
    context = MagicMock()

    await bot.start_handler(update, context)
    update.effective_message.reply_text.assert_called_once()
    call_text = update.effective_message.reply_text.call_args[0][0]
    assert "Welcome, Alice!" in call_text
    assert "/scan" in call_text


@pytest.mark.asyncio
async def test_bot_help_handler():
    bot = OsintTelegramBot(token="12345:dummy")
    update = MagicMock()
    update.effective_message.reply_text = AsyncMock()
    context = MagicMock()

    await bot.help_handler(update, context)
    update.effective_message.reply_text.assert_called_once()
    call_text = update.effective_message.reply_text.call_args[0][0]
    assert "OSINT Bot Commands" in call_text


@pytest.mark.asyncio
async def test_bot_scan_command_no_args():
    bot = OsintTelegramBot(token="12345:dummy")
    update = MagicMock()
    update.effective_message.reply_text = AsyncMock()
    context = MagicMock()
    context.args = []

    await bot.scan_command(update, context)
    update.effective_message.reply_text.assert_called_once()
    assert "Please specify a target" in update.effective_message.reply_text.call_args[0][0]


@pytest.mark.asyncio
async def test_bot_scan_command_with_target():
    bot = OsintTelegramBot(token="12345:dummy")
    update = MagicMock()
    status_msg = MagicMock()
    status_msg.edit_text = AsyncMock()
    update.effective_message.reply_text = AsyncMock(return_value=status_msg)
    context = MagicMock()
    context.args = ["8.8.8.8"]

    # Mock scanner.scan to return quickly
    with patch.object(bot.scanner, "scan") as mock_scan:
        mock_scan.return_value = ScanResult(
            target="8.8.8.8",
            target_type=TargetType.IPV4,
            timestamp="2026-09-13T00:00:00Z",
            duration_seconds=0.1,
            data={"network": {"ip": "8.8.8.8", "version": 4, "cloud_provider": "Google"}},
        )
        await bot.scan_command(update, context)

    status_msg.edit_text.assert_called_once()
    edited_text = status_msg.edit_text.call_args[0][0]
    assert "8.8.8.8" in edited_text
    assert "Google" in edited_text


@pytest.mark.asyncio
async def test_bot_report_command():
    bot = OsintTelegramBot(token="12345:dummy")
    update = MagicMock()
    status_msg = MagicMock()
    status_msg.delete = AsyncMock()
    update.effective_message.reply_text = AsyncMock(return_value=status_msg)
    update.effective_message.reply_document = AsyncMock()
    context = MagicMock()
    context.args = ["example.com"]

    with patch.object(bot.scanner, "scan") as mock_scan:
        mock_scan.return_value = ScanResult(
            target="example.com",
            target_type=TargetType.DOMAIN,
            timestamp="2026-09-13T00:00:00Z",
            duration_seconds=0.1,
            data={"domain": {"ip_addresses": ["93.184.215.14"]}},
        )
        await bot.report_command(update, context)

    update.effective_message.reply_document.assert_called_once()
    call_kwargs = update.effective_message.reply_document.call_args[1]
    assert "document" in call_kwargs
