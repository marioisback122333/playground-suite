"""
Email intelligence, MX inspection, disposable detection, role detection, and Gravatar lookup.
"""

from dataclasses import dataclass, field
import hashlib
import re
from typing import Any, Dict, List, Optional
import urllib.error
import urllib.request

try:
    import dns.resolver
    HAS_DNS = True
except ImportError:
    HAS_DNS = False

# Known disposable / throwaway email service domains
DISPOSABLE_DOMAINS = {
    "mailinator.com", "guerrillamail.com", "tempmail.com", "10minutemail.com",
    "trashmail.com", "throwawaymail.com", "sharklasers.com", "yopmail.com",
    "dispostable.com", "getairmail.com", "nada.ltd", "mohmal.com",
    "burnermail.io", "maildrop.cc", "fakemailgenerator.com", "mytemp.email",
    "crazymailing.com", "temp-mail.org", "inboxkitten.com", "trashmail.net",
    "dropmail.me", "privaterelay.appleid.com", "emailondeck.com", "guerrillamailblock.com",
    "generator.email", "tempail.com", "temp-mail.io", "guerrillamail.net",
    "guerrillamail.org", "guerrillamail.biz", "pokemail.net", "spam4.me",
    "grr.la", "sharklasers.com", "guerrillamailblock.com", "10mail.org",
    "minuteinbox.com", "emailfake.com", "fakeinbox.com", "tempr.email",
    "discard.email", "trashmail.de", "mailcatch.com", "getnada.com",
    "inboxbear.com", "luxusmail.org", "boun.cr", "cuvox.de", "dayrep.com",
    "einrot.com", "fleckens.hu", "gustr.com", "jourrapide.com", "rhyta.com",
    "superrito.com", "teleworm.us", "armyspy.com",
}

# Role-based generic functional email accounts
ROLE_BASED_PREFIXES = {
    "admin", "administrator", "support", "help", "info", "contact",
    "billing", "invoice", "payments", "sales", "security", "abuse",
    "postmaster", "hostmaster", "webmaster", "root", "noc", "privacy",
    "compliance", "legal", "hr", "jobs", "careers", "press", "media",
    "marketing", "inquiry", "team", "office", "general", "service",
}

# Known major corporate / enterprise email hosts
PROVIDER_SIGNATURES = [
    ("Google Workspace", ["aspmx.l.google.com", "google.com", "googlemail.com"]),
    ("Microsoft 365 / Outlook", ["outlook.com", "protection.outlook.com", "office365.com"]),
    ("ProtonMail", ["protonmail.ch", "proton.me"]),
    ("Zoho Mail", ["zoho.com", "zoho.eu"]),
    ("Fastmail", ["messagingengine.com"]),
    ("Apple iCloud", ["icloud.com", "mail.me.com"]),
    ("Amazon SES", ["amazonses.com"]),
    ("Mimecast", ["mimecast.com"]),
    ("Proofpoint", ["pphosted.com"]),
]


@dataclass
class EmailReconResult:
    email: str
    user: str
    domain: str
    is_valid_format: bool
    is_disposable: bool
    is_role_based: bool = False
    role_category: Optional[str] = None
    mx_records: List[Dict[str, Any]] = field(default_factory=list)
    identified_provider: Optional[str] = None
    has_gravatar: bool = False
    gravatar_profile_url: Optional[str] = None
    gravatar_avatar_url: Optional[str] = None
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "email": self.email,
            "user": self.user,
            "domain": self.domain,
            "is_valid_format": self.is_valid_format,
            "is_disposable": self.is_disposable,
            "is_role_based": self.is_role_based,
            "role_category": self.role_category,
            "mx_records": self.mx_records,
            "identified_provider": self.identified_provider,
            "has_gravatar": self.has_gravatar,
            "gravatar_profile_url": self.gravatar_profile_url,
            "gravatar_avatar_url": self.gravatar_avatar_url,
            "errors": self.errors,
        }


class EmailRecon:
    """Performs email validation, MX lookup, disposable check, and Gravatar intelligence."""

    def __init__(self, timeout: float = 3.0):
        self.timeout = timeout

    def check_gravatar(self, email: str) -> tuple[bool, Optional[str], Optional[str]]:
        """Checks if a Gravatar profile exists for the email hash."""
        clean_email = email.strip().lower()
        email_hash = hashlib.md5(clean_email.encode("utf-8")).hexdigest()
        avatar_url = f"https://www.gravatar.com/avatar/{email_hash}?d=404"
        profile_url = f"https://en.gravatar.com/{email_hash}.json"

        has_gravatar = False
        try:
            req = urllib.request.Request(
                profile_url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OSINT-Toolkit/1.0"}
            )
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                if resp.status == 200:
                    has_gravatar = True
        except Exception:
            # Check avatar image endpoint fallback
            try:
                req = urllib.request.Request(
                    avatar_url,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OSINT-Toolkit/1.0"}
                )
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    if resp.status == 200:
                        has_gravatar = True
            except Exception:
                has_gravatar = False

        if has_gravatar:
            return True, profile_url, avatar_url
        return False, None, None

    def query_mx(self, domain: str) -> List[Dict[str, Any]]:
        """Queries DNS MX records for the given domain."""
        records = []
        if not HAS_DNS:
            return records

        resolver = dns.resolver.Resolver()
        resolver.timeout = self.timeout
        resolver.lifetime = self.timeout

        try:
            answers = resolver.resolve(domain, "MX")
            for r in sorted(answers, key=lambda x: x.preference):
                records.append({
                    "preference": r.preference,
                    "exchange": str(r.exchange).rstrip(".")
                })
        except Exception:
            pass

        return records

    def identify_provider(self, mx_records: List[Dict[str, Any]]) -> Optional[str]:
        """Identifies email infrastructure provider from MX records."""
        for mx in mx_records:
            exchange = mx.get("exchange", "").lower()
            for provider_name, signatures in PROVIDER_SIGNATURES:
                if any(sig in exchange for sig in signatures):
                    return provider_name
        return None

    def scan(self, email: str, check_gravatar_flag: bool = True) -> EmailReconResult:
        """Runs the full email intelligence scan."""
        email_clean = email.strip()
        parts = email_clean.split("@")
        user = parts[0] if len(parts) > 0 else ""
        domain = parts[1].lower() if len(parts) > 1 else ""

        is_valid = bool(re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", email_clean))
        is_disposable = domain in DISPOSABLE_DOMAINS

        # Role-based account check
        user_lower = user.lower()
        is_role = user_lower in ROLE_BASED_PREFIXES or any(
            user_lower.startswith(f"{prefix}.") or user_lower.startswith(f"{prefix}-")
            for prefix in ROLE_BASED_PREFIXES
        )
        role_category = user_lower if is_role else None

        mx_records = self.query_mx(domain) if domain else []
        provider = self.identify_provider(mx_records)

        has_gravatar, profile_url, avatar_url = False, None, None
        if check_gravatar_flag and is_valid:
            has_gravatar, profile_url, avatar_url = self.check_gravatar(email_clean)

        return EmailReconResult(
            email=email_clean,
            user=user,
            domain=domain,
            is_valid_format=is_valid,
            is_disposable=is_disposable,
            is_role_based=is_role,
            role_category=role_category,
            mx_records=mx_records,
            identified_provider=provider,
            has_gravatar=has_gravatar,
            gravatar_profile_url=profile_url,
            gravatar_avatar_url=avatar_url,
        )
