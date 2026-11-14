"""
Target auto-classification module for OSINT reconnaissance.
"""

from enum import Enum
import ipaddress
import os
import re
from urllib.parse import urlparse


class TargetType(str, Enum):
    IPV4 = "ipv4"
    IPV6 = "ipv6"
    CIDR = "cidr"
    DOMAIN = "domain"
    URL = "url"
    EMAIL = "email"
    PHONE = "phone"
    FILE = "file"
    USERNAME = "username"
    MAC = "mac"
    CRYPTO = "crypto"
    SSL = "ssl"


EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
DOMAIN_REGEX = re.compile(
    r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}$"
)
PHONE_REGEX = re.compile(r"^\+?[0-9\s().-]{7,25}$")
MAC_REGEX = re.compile(
    r"^([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})$|"
    r"^([0-9A-Fa-f]{4}\.){2}([0-9A-Fa-f]{4})$|"
    r"^[0-9A-Fa-f]{12}$"
)
ETH_REGEX = re.compile(r"^0x[0-9a-fA-F]{40}$")
BTC_BECH32_REGEX = re.compile(r"^bc1[a-zA-HJ-NP-Z0-9]{25,59}$", re.I)


class TargetClassifier:
    """Classifies target strings into identifiable intelligence target types."""

    @staticmethod
    def clean_target(target: str) -> str:
        """Strips surrounding whitespace, protocol schemes, or trailing slashes where appropriate."""
        if not target:
            return ""
        target = target.strip()
        # If URL with scheme, extract netloc or path for classification
        if target.startswith(("http://", "https://")):
            parsed = urlparse(target)
            return parsed.netloc.split(":")[0] if parsed.netloc else target
        return target

    @classmethod
    def classify(cls, target: str) -> TargetType:
        """
        Determines the type of target provided.
        Falls back to TargetType.USERNAME if no other pattern matches.
        """
        if not target or not target.strip():
            return TargetType.USERNAME

        cleaned = target.strip()

        # 1. Local or provided file path
        if os.path.exists(cleaned):
            return TargetType.FILE

        # 2. CIDR notation check
        if "/" in cleaned:
            try:
                ipaddress.ip_network(cleaned, strict=False)
                return TargetType.CIDR
            except ValueError:
                pass

        # Strip URL prefix if present
        domain_or_ip = cls.clean_target(cleaned)

        # 3. IP Address check
        try:
            ip_obj = ipaddress.ip_address(domain_or_ip)
            if ip_obj.version == 4:
                return TargetType.IPV4
            elif ip_obj.version == 6:
                return TargetType.IPV6
        except ValueError:
            pass

        # 4. MAC address check
        if MAC_REGEX.match(cleaned):
            return TargetType.MAC

        # 5. Email check
        if EMAIL_REGEX.match(cleaned):
            return TargetType.EMAIL

        # 6. URL with protocol scheme (treat as DOMAIN for full reconnaissance compatibility)
        if cleaned.startswith(("http://", "https://")):
            return TargetType.DOMAIN

        # 7. Cryptocurrency address check
        if ETH_REGEX.match(cleaned) or BTC_BECH32_REGEX.match(cleaned):
            return TargetType.CRYPTO
        b58_chars = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")
        # Bitcoin Legacy / P2SH (1... or 3...), Tron (T...), Doge (D...)
        if (cleaned.startswith(("1", "3")) and 26 <= len(cleaned) <= 35) or \
           (cleaned.startswith(("T", "D")) and len(cleaned) == 34 and set(cleaned).issubset(b58_chars)) or \
           (cleaned.startswith(("4", "8")) and len(cleaned) in (95, 106) and set(cleaned).issubset(b58_chars)):
            if set(cleaned).issubset(b58_chars):
                return TargetType.CRYPTO

        # 8. Domain check
        if DOMAIN_REGEX.match(domain_or_ip):
            return TargetType.DOMAIN

        # 9. Phone check
        if cleaned.startswith("+") and PHONE_REGEX.match(cleaned):
            try:
                import phonenumbers
                parsed = phonenumbers.parse(cleaned, None)
                if phonenumbers.is_possible_number(parsed):
                    return TargetType.PHONE
            except Exception:
                return TargetType.PHONE

        # 10. Username check (default fallback)
        return TargetType.USERNAME
