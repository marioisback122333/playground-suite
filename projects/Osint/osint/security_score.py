"""
Security posture rating and automated risk assessment scoring engine.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


@dataclass
class SecurityFinding:
    severity: Severity
    title: str
    description: str
    remediation: str

    def to_dict(self) -> Dict[str, str]:
        return {
            "severity": self.severity.value,
            "title": self.title,
            "description": self.description,
            "remediation": self.remediation,
        }


@dataclass
class SecurityPostureResult:
    score: int  # 0 to 100
    rating: str  # EXCELLENT, GOOD, FAIR, POOR
    findings: List[SecurityFinding] = field(default_factory=list)
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    info_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "score": self.score,
            "rating": self.rating,
            "critical_count": self.critical_count,
            "high_count": self.high_count,
            "medium_count": self.medium_count,
            "low_count": self.low_count,
            "info_count": self.info_count,
            "findings": [f.to_dict() for f in self.findings],
        }


class SecurityScorer:
    """Evaluates scan findings across domains, networks, certs, emails, and files."""

    @classmethod
    def evaluate(cls, scan_data: Dict[str, Any]) -> SecurityPostureResult:
        findings: List[SecurityFinding] = []
        score = 100

        # 1. Evaluate Domain & DNS
        domain_data = scan_data.get("domain", {})
        if domain_data:
            # SPF check
            spf = domain_data.get("spf_record")
            spf_status = domain_data.get("spf_status") or ""
            if not spf:
                findings.append(SecurityFinding(
                    severity=Severity.MEDIUM,
                    title="Missing SPF Record",
                    description="No SPF TXT record was found. Anyone can spoof emails from this domain.",
                    remediation="Publish a TXT record with a strict SPF policy, e.g. 'v=spf1 -all'."
                ))
                score -= 10
            elif "Vulnerable" in spf_status or "+all" in spf or "?all" in spf:
                findings.append(SecurityFinding(
                    severity=Severity.MEDIUM,
                    title="Permissive or Vulnerable SPF Record",
                    description=f"SPF record contains permissive qualifier ({spf_status}), allowing spoofed senders.",
                    remediation="Change the fallback SPF mechanism to hard fail ('-all') or soft fail ('~all')."
                ))
                score -= 8

            # DMARC check
            dmarc = domain_data.get("dmarc_record")
            dmarc_policy = domain_data.get("dmarc_policy") or ""
            if not dmarc:
                findings.append(SecurityFinding(
                    severity=Severity.MEDIUM,
                    title="Missing DMARC Policy",
                    description="Domain lacks a DMARC policy record (_dmarc), leaving it open to email impersonation.",
                    remediation="Add a DMARC TXT record at _dmarc.<domain> with at least 'p=quarantine' or 'p=reject'."
                ))
                score -= 10
            elif "Monitoring only" in dmarc_policy or "p=none" in (dmarc or ""):
                findings.append(SecurityFinding(
                    severity=Severity.LOW,
                    title="DMARC Policy Set to None (Monitoring Only)",
                    description="DMARC policy is set to p=none, meaning fraudulent emails will still be delivered.",
                    remediation="Upgrade DMARC policy to 'p=quarantine' or 'p=reject' once verified."
                ))
                score -= 4

            # CAA check
            caa = domain_data.get("caa_records", [])
            if not caa and "caa_records" in domain_data:
                findings.append(SecurityFinding(
                    severity=Severity.LOW,
                    title="Missing CAA Record",
                    description="No DNS CAA record found. Any Certificate Authority can issue certs for this domain.",
                    remediation="Add a CAA DNS record restricting which CAs may issue certs for this domain."
                ))
                score -= 3

            # HTTP Headers
            headers = domain_data.get("http_headers")
            if headers:
                missing = headers.get("missing_headers", [])
                if "Strict-Transport-Security" in missing:
                    findings.append(SecurityFinding(
                        severity=Severity.LOW,
                        title="Missing HSTS Header",
                        description="HTTP Strict-Transport-Security header is absent, allowing SSL stripping.",
                        remediation="Configure web server with 'Strict-Transport-Security: max-age=31536000'."
                    ))
                    score -= 4
                if "Content-Security-Policy" in missing:
                    findings.append(SecurityFinding(
                        severity=Severity.LOW,
                        title="Missing Content-Security-Policy Header",
                        description="CSP header is missing, increasing vulnerability to XSS and injection attacks.",
                        remediation="Deploy a Content-Security-Policy header restricting valid source origins."
                    ))
                    score -= 4

        # 2. Evaluate SSL/TLS
        ssl_data = scan_data.get("ssl", {})
        if ssl_data and not ssl_data.get("error"):
            if ssl_data.get("is_expired"):
                findings.append(SecurityFinding(
                    severity=Severity.HIGH,
                    title="Expired SSL/TLS Certificate",
                    description="The server's TLS certificate has expired, triggering security warnings for visitors.",
                    remediation="Renew and deploy an active certificate immediately."
                ))
                score -= 25
            else:
                days = ssl_data.get("days_until_expiration")
                if days is not None and days < 14:
                    findings.append(SecurityFinding(
                        severity=Severity.MEDIUM,
                        title=f"SSL Certificate Expiring Soon ({days} Days Remaining)",
                        description=f"The TLS certificate will expire in {days} days.",
                        remediation="Schedule automated renewal before the certificate lapses."
                    ))
                    score -= 8

            tls_ver = ssl_data.get("tls_version", "")
            if tls_ver in ["TLSv1", "TLSv1.1", "SSLv3", "SSLv2"]:
                findings.append(SecurityFinding(
                    severity=Severity.HIGH,
                    title=f"Deprecated TLS Protocol ({tls_ver})",
                    description=f"Server negotiates obsolete and insecure protocol {tls_ver}.",
                    remediation="Disable SSLv3, TLS 1.0, and TLS 1.1; enforce TLS 1.2 and TLS 1.3 only."
                ))
                score -= 15

        # 3. Evaluate Network / Ports
        net_data = scan_data.get("network", {})
        if net_data:
            open_ports = net_data.get("open_ports", [])
            for p in open_ports:
                port_num = p.get("port")
                service = p.get("service", "")
                if port_num == 23:  # Telnet
                    findings.append(SecurityFinding(
                        severity=Severity.HIGH,
                        title="Insecure Telnet Service Exposed (Port 23)",
                        description="Telnet transmits credentials and data in cleartext over the network.",
                        remediation="Disable Telnet and replace with SSH (Port 22)."
                    ))
                    score -= 20
                elif port_num == 21:  # FTP
                    findings.append(SecurityFinding(
                        severity=Severity.MEDIUM,
                        title="Unencrypted FTP Service Exposed (Port 21)",
                        description="FTP sends authentication and payloads in plaintext without TLS.",
                        remediation="Migrate to SFTP (over SSH) or FTPS."
                    ))
                    score -= 10
                elif port_num in [6379, 27017, 3306, 5432, 1433, 1521] and net_data.get("is_global"):
                    findings.append(SecurityFinding(
                        severity=Severity.HIGH,
                        title=f"Database Exposed ({service} on Port {port_num})",
                        description=f"Port {port_num} ({service}) is directly accessible from the public internet.",
                        remediation="Bind database to localhost or private VPC, and restrict ingress via firewall."
                    ))
                    score -= 15

        # 4. Evaluate File Metadata & Leaked Secrets
        file_data = scan_data.get("file", {})
        if file_data:
            secrets = file_data.get("secrets_detected", [])
            for sec in secrets:
                fn = file_data.get("file_name", "scanned file")
                st = sec.get("type", "Token")
                findings.append(SecurityFinding(
                    severity=Severity.CRITICAL,
                    title=f"Leaked Secret Found: {st}",
                    description=f"Discovered credential or API token ({st}) in file {fn}.",
                    remediation="Immediately revoke and rotate the exposed credential, and purge from version control."
                ))
                score -= 30

        # 5. Evaluate Web Recon
        web_data = scan_data.get("web", {})
        if web_data:
            robots = web_data.get("robots_txt")
            if robots and robots.get("sensitive_paths_detected"):
                paths = ", ".join(robots.get("sensitive_paths_detected")[:3])
                findings.append(SecurityFinding(
                    severity=Severity.MEDIUM,
                    title="Sensitive Endpoints Disclosed in robots.txt",
                    description=f"robots.txt disallows sensitive paths that advertise administrative targets: {paths}",
                    remediation="Secure endpoints with authentication and remove sensitive path names from robots.txt."
                ))
                score -= 8

            sec_txt = web_data.get("security_txt")
            if sec_txt and not sec_txt.get("present"):
                findings.append(SecurityFinding(
                    severity=Severity.INFO,
                    title="Missing RFC 9116 security.txt",
                    description="No security.txt file found at /.well-known/security.txt for vulnerability disclosure.",
                    remediation="Deploy a security.txt file specifying security contact email and guidelines."
                ))

        # 6. Evaluate Email
        email_data = scan_data.get("email", {})
        if email_data:
            if email_data.get("is_disposable"):
                findings.append(SecurityFinding(
                    severity=Severity.LOW,
                    title="Disposable / Throwaway Email Address",
                    description="The email address is hosted on a known temporary or burner email domain.",
                    remediation="Flag or reject disposable email addresses during user registration."
                ))
                score -= 10

        score = max(0, min(100, score))

        if score >= 90:
            rating = "EXCELLENT"
        elif score >= 75:
            rating = "GOOD"
        elif score >= 50:
            rating = "FAIR"
        else:
            rating = "POOR"

        crit = sum(1 for f in findings if f.severity == Severity.CRITICAL)
        high = sum(1 for f in findings if f.severity == Severity.HIGH)
        med = sum(1 for f in findings if f.severity == Severity.MEDIUM)
        low = sum(1 for f in findings if f.severity == Severity.LOW)
        info = sum(1 for f in findings if f.severity == Severity.INFO)

        return SecurityPostureResult(
            score=score,
            rating=rating,
            findings=findings,
            critical_count=crit,
            high_count=high,
            medium_count=med,
            low_count=low,
            info_count=info,
        )
