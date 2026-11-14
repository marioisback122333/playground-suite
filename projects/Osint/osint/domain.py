"""
Domain and DNS intelligence module for OSINT reconnaissance.
Includes DNS records, CAA policies, DNSSEC status, email security, HTTP headers, RDAP registrar data, and subdomains.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import socket
from typing import Any, Dict, List, Optional, Tuple
import urllib.error
import urllib.request

try:
    import dns.exception
    import dns.resolver
    HAS_DNS = True
except ImportError:
    HAS_DNS = False

COMMON_SUBDOMAINS = [
    "www", "mail", "remote", "blog", "webmail", "server",
    "ns1", "ns2", "smtp", "secure", "vpn", "api",
    "dev", "staging", "test", "portal", "admin", "app",
    "cloud", "cdn", "shop", "status", "git",
    "auth", "login", "sso", "idp", "dashboard", "internal",
    "jira", "confluence", "grafana", "kibana", "vault",
    "gitlab", "jenkins", "m", "mobile", "preview", "beta",
    "qa", "prod", "production", "corp", "intra", "direct",
    "gateway", "mx", "pop", "imap", "autodiscover",
]

SECURITY_HEADERS = [
    "Strict-Transport-Security",
    "Content-Security-Policy",
    "X-Frame-Options",
    "X-Content-Type-Options",
    "Referrer-Policy",
    "Permissions-Policy",
]


@dataclass
class SecurityHeaderAnalysis:
    url: str
    status_code: Optional[int] = None
    server: Optional[str] = None
    powered_by: Optional[str] = None
    present_headers: Dict[str, str] = field(default_factory=dict)
    missing_headers: List[str] = field(default_factory=list)
    score: int = 0  # Percentage score of present security headers


@dataclass
class DomainReconResult:
    domain: str
    dns_records: Dict[str, List[str]] = field(default_factory=dict)
    spf_record: Optional[str] = None
    spf_status: Optional[str] = None
    dmarc_record: Optional[str] = None
    dmarc_policy: Optional[str] = None
    caa_records: List[Dict[str, str]] = field(default_factory=list)
    dnssec_enabled: bool = False
    registrar_info: Dict[str, Any] = field(default_factory=dict)
    subdomains_found: List[Dict[str, Any]] = field(default_factory=list)
    http_headers: Optional[SecurityHeaderAnalysis] = None
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "domain": self.domain,
            "dns_records": self.dns_records,
            "spf_record": self.spf_record,
            "spf_status": self.spf_status,
            "dmarc_record": self.dmarc_record,
            "dmarc_policy": self.dmarc_policy,
            "caa_records": self.caa_records,
            "dnssec_enabled": self.dnssec_enabled,
            "registrar_info": self.registrar_info,
            "subdomains_found": self.subdomains_found,
            "http_headers": {
                "url": self.http_headers.url,
                "status_code": self.http_headers.status_code,
                "server": self.http_headers.server,
                "powered_by": self.http_headers.powered_by,
                "present_headers": self.http_headers.present_headers,
                "missing_headers": self.http_headers.missing_headers,
                "score": self.http_headers.score,
            } if self.http_headers else None,
            "errors": self.errors,
        }


class DomainRecon:
    """Performs DNS queries, security header inspection, and subdomain discovery."""

    def __init__(self, timeout: float = 3.0, max_threads: int = 10):
        self.timeout = timeout
        self.max_threads = max_threads

    def query_dns(self, domain: str) -> Dict[str, List[str]]:
        """Resolves common DNS record types."""
        records: Dict[str, List[str]] = {}
        record_types = ["A", "AAAA", "CNAME", "MX", "NS", "TXT", "SOA"]

        if not HAS_DNS:
            # Fallback to socket resolution for A record
            try:
                ips = socket.gethostbyname_ex(domain)[2]
                records["A"] = ips
            except Exception:
                pass
            return records

        resolver = dns.resolver.Resolver()
        resolver.timeout = self.timeout
        resolver.lifetime = self.timeout

        for r_type in record_types:
            try:
                answers = resolver.resolve(domain, r_type)
                records[r_type] = [r.to_text().strip('"') for r in answers]
            except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.exception.Timeout):
                continue
            except Exception:
                continue

        return records

    def query_caa(self, domain: str) -> List[Dict[str, str]]:
        """Resolves CAA (Certification Authority Authorization) records."""
        caa_list: List[Dict[str, str]] = []
        if not HAS_DNS:
            return caa_list

        resolver = dns.resolver.Resolver()
        resolver.timeout = self.timeout
        resolver.lifetime = self.timeout

        try:
            answers = resolver.resolve(domain, "CAA")
            for r in answers:
                tag = str(getattr(r, "tag", b"")).lstrip("b'").rstrip("'")
                val = str(getattr(r, "value", b"")).lstrip("b'").rstrip("'")
                flags = int(getattr(r, "flags", 0))
                caa_list.append({"flags": str(flags), "tag": tag, "value": val})
        except Exception:
            pass

        return caa_list

    def check_dnssec(self, domain: str) -> bool:
        """Checks if DNSSEC records (DNSKEY, DS, or RRSIG) exist for domain."""
        if not HAS_DNS:
            return False

        resolver = dns.resolver.Resolver()
        resolver.timeout = self.timeout
        resolver.lifetime = self.timeout

        for r_type in ["DNSKEY", "DS", "RRSIG"]:
            try:
                answers = resolver.resolve(domain, r_type)
                if answers:
                    return True
            except Exception:
                continue
        return False

    def lookup_rdap(self, domain: str) -> Dict[str, Any]:
        """Queries RDAP registrar information for the domain."""
        rdap_url = f"https://rdap.org/domain/{domain}"
        req = urllib.request.Request(
            rdap_url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OSINT-Toolkit/1.0"}
        )
        data: Dict[str, Any] = {}
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                if resp.status == 200:
                    payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
                    # Extract registrar name
                    registrar = None
                    for entity in payload.get("entities", []):
                        roles = entity.get("roles", [])
                        if "registrar" in roles:
                            vcard = entity.get("vcardArray", [])
                            if len(vcard) > 1:
                                for entry in vcard[1]:
                                    if entry[0] == "fn":
                                        registrar = entry[3]
                                        break
                    # Extract events (creation, expiration)
                    created_date = None
                    expiry_date = None
                    for event in payload.get("events", []):
                        action = event.get("eventAction")
                        date_str = event.get("eventDate")
                        if action == "registration":
                            created_date = date_str
                        elif action == "expiration":
                            expiry_date = date_str

                    days_left = None
                    if expiry_date:
                        try:
                            # Handle ISO timestamps with Z or offset
                            exp_dt = datetime.fromisoformat(expiry_date.replace("Z", "+00:00"))
                            now_dt = datetime.now(timezone.utc)
                            days_left = (exp_dt - now_dt).days
                        except Exception:
                            pass

                    data = {
                        "registrar": registrar,
                        "created_date": created_date,
                        "expiry_date": expiry_date,
                        "days_until_expiration": days_left,
                        "status": payload.get("status", []),
                    }
        except Exception:
            pass

        return data

    def analyze_email_security(
        self,
        domain: str,
        txt_records: List[str]
    ) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
        """Extracts and evaluates SPF and DMARC policies."""
        spf_record = None
        spf_status = None
        for txt in txt_records:
            if txt.startswith("v=spf1"):
                spf_record = txt
                if "-all" in txt:
                    spf_status = "Strict (Hard Fail: -all)"
                elif "~all" in txt:
                    spf_status = "Soft Fail (~all)"
                elif "+all" in txt:
                    spf_status = "Vulnerable (Permissive: +all)"
                elif "?all" in txt:
                    spf_status = "Neutral (?all)"
                else:
                    spf_status = "Configured"
                break

        dmarc_record = None
        dmarc_policy = None
        if HAS_DNS:
            resolver = dns.resolver.Resolver()
            resolver.timeout = self.timeout
            resolver.lifetime = self.timeout
            try:
                answers = resolver.resolve(f"_dmarc.{domain}", "TXT")
                for r in answers:
                    val = r.to_text().strip('"')
                    if val.startswith("v=DMARC1"):
                        dmarc_record = val
                        if "p=reject" in val:
                            dmarc_policy = "Reject (Enforced)"
                        elif "p=quarantine" in val:
                            dmarc_policy = "Quarantine"
                        elif "p=none" in val:
                            dmarc_policy = "Monitoring only (p=none)"
                        else:
                            dmarc_policy = "Present"
                        break
            except Exception:
                pass

        return spf_record, spf_status, dmarc_record, dmarc_policy

    def enumerate_subdomains(
        self,
        domain: str,
        wordlist: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Checks for live subdomains from a wordlist."""
        words = wordlist or COMMON_SUBDOMAINS
        found: List[Dict[str, Any]] = []

        def check_sub(sub: str) -> Optional[Dict[str, Any]]:
            subdomain = f"{sub}.{domain}"
            try:
                ips = socket.gethostbyname_ex(subdomain)[2]
                if ips:
                    return {"subdomain": subdomain, "ips": ips}
            except Exception:
                pass
            return None

        with ThreadPoolExecutor(max_workers=self.max_threads) as executor:
            future_to_sub = {executor.submit(check_sub, word): word for word in words}
            for future in as_completed(future_to_sub):
                res = future.result()
                if res:
                    found.append(res)

        # Sort for deterministic output
        found.sort(key=lambda x: x["subdomain"])
        return found

    def inspect_http_headers(self, domain: str) -> Optional[SecurityHeaderAnalysis]:
        """Analyzes HTTP/HTTPS response headers for security best practices."""
        url = f"https://{domain}"
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OSINT-Toolkit/1.0"}
        )

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                status_code = response.status
                headers = dict(response.headers)
        except urllib.error.HTTPError as e:
            status_code = e.code
            headers = dict(e.headers)
        except Exception:
            # Try HTTP if HTTPS fails
            url = f"http://{domain}"
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OSINT-Toolkit/1.0"}
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as response:
                    status_code = response.status
                    headers = dict(response.headers)
            except Exception:
                return None

        present = {}
        missing = []
        headers_lower = {k.lower(): (k, v) for k, v in headers.items()}

        for sec_header in SECURITY_HEADERS:
            if sec_header.lower() in headers_lower:
                orig_key, val = headers_lower[sec_header.lower()]
                present[orig_key] = val
            else:
                missing.append(sec_header)

        score = int((len(present) / len(SECURITY_HEADERS)) * 100) if SECURITY_HEADERS else 0

        server = headers.get("Server") or headers.get("server")
        powered_by = headers.get("X-Powered-By") or headers.get("x-powered-by")

        return SecurityHeaderAnalysis(
            url=url,
            status_code=status_code,
            server=server,
            powered_by=powered_by,
            present_headers=present,
            missing_headers=missing,
            score=score
        )

    def scan(
        self,
        domain: str,
        enumerate_subs: bool = True,
        lookup_whois: bool = True
    ) -> DomainReconResult:
        """Executes full domain reconnaissance workflow."""
        result = DomainReconResult(domain=domain)
        try:
            result.dns_records = self.query_dns(domain)
            txt_records = result.dns_records.get("TXT", [])
            spf, spf_st, dmarc, dmarc_pol = self.analyze_email_security(domain, txt_records)
            result.spf_record = spf
            result.spf_status = spf_st
            result.dmarc_record = dmarc
            result.dmarc_policy = dmarc_pol

            # CAA and DNSSEC
            result.caa_records = self.query_caa(domain)
            result.dnssec_enabled = self.check_dnssec(domain)

            # Registrar RDAP lookup
            if lookup_whois:
                result.registrar_info = self.lookup_rdap(domain)

            if enumerate_subs:
                result.subdomains_found = self.enumerate_subdomains(domain)

            result.http_headers = self.inspect_http_headers(domain)
        except Exception as e:
            result.errors.append(str(e))

        return result
