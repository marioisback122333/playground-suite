"""
Unified OSINT scanner orchestrator and execution engine.
Integrates domain, IP, SSL, email, phone, username, file, MAC, crypto, and web intelligence
with automated security posture and risk assessment scoring.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import time
from typing import Any, Dict, List, Optional, Union

from osint.classifier import TargetClassifier, TargetType
from osint.crypto_recon import CryptoRecon
from osint.domain import DomainRecon
from osint.email_recon import EmailRecon
from osint.ip import IpRecon
from osint.mac_recon import MacRecon
from osint.metadata import MetadataRecon
from osint.phone_recon import PhoneRecon
from osint.security_score import SecurityPostureResult, SecurityScorer
from osint.ssl_recon import SslRecon
from osint.username import UsernameRecon
from osint.web_recon import WebRecon


@dataclass
class ScanResult:
    target: str
    target_type: TargetType
    timestamp: str
    duration_seconds: float
    data: Dict[str, Any] = field(default_factory=dict)
    security_posture: Optional[SecurityPostureResult] = None
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target": self.target,
            "target_type": self.target_type.value,
            "timestamp": self.timestamp,
            "duration_seconds": round(self.duration_seconds, 3),
            "data": self.data,
            "security_posture": self.security_posture.to_dict() if self.security_posture else None,
            "errors": self.errors,
        }


class OsintScanner:
    """Orchestrates intelligence gathering tasks across targets and modules."""

    def __init__(self, timeout: float = 3.0, max_threads: int = 15):
        self.timeout = timeout
        self.max_threads = max_threads
        self.domain_recon = DomainRecon(timeout=timeout, max_threads=max_threads)
        self.ip_recon = IpRecon(timeout=timeout, max_threads=max_threads)
        self.ssl_recon = SslRecon(timeout=timeout)
        self.email_recon = EmailRecon(timeout=timeout)
        self.phone_recon = PhoneRecon()
        self.username_recon = UsernameRecon(timeout=timeout, max_threads=max_threads)
        self.metadata_recon = MetadataRecon()
        self.mac_recon = MacRecon()
        self.crypto_recon = CryptoRecon()
        self.web_recon = WebRecon(timeout=timeout)

    def scan(
        self,
        target: str,
        target_type: Optional[TargetType] = None,
        deep_scan: bool = True,
        ports: Optional[Union[Dict[int, str], List[int]]] = None,
        ssl_port: int = 443,
    ) -> ScanResult:
        """
        Auto-detects or accepts target type and performs full intelligence discovery.
        """
        start_time = time.time()
        detected_type = target_type or TargetClassifier.classify(target)
        timestamp = datetime.now(timezone.utc).isoformat()

        data: Dict[str, Any] = {}
        errors: list[str] = []

        try:
            if detected_type == TargetType.DOMAIN:
                clean_target = TargetClassifier.clean_target(target)
                domain_res = self.domain_recon.scan(clean_target, enumerate_subs=deep_scan)
                data["domain"] = domain_res.to_dict()
                ssl_res = self.ssl_recon.scan(clean_target, port=ssl_port)
                data["ssl"] = ssl_res.to_dict()
                # Run web surface recon if deep scan
                if deep_scan:
                    web_res = self.web_recon.scan(clean_target)
                    data["web"] = web_res.to_dict()

            elif detected_type == TargetType.SSL:
                clean_target = TargetClassifier.clean_target(target)
                ssl_res = self.ssl_recon.scan(clean_target, port=ssl_port)
                data["ssl"] = ssl_res.to_dict()

            elif detected_type in (TargetType.IPV4, TargetType.IPV6, TargetType.CIDR):
                clean_target = TargetClassifier.clean_target(target)
                ip_res = self.ip_recon.scan(clean_target, scan_ports=deep_scan, ports=ports)
                data["network"] = ip_res.to_dict()
                # Check if ssl_port is open for SSL
                if any(p.port == ssl_port for p in ip_res.open_ports):
                    ssl_res = self.ssl_recon.scan(clean_target, port=ssl_port)
                    data["ssl"] = ssl_res.to_dict()

            elif detected_type == TargetType.EMAIL:
                email_res = self.email_recon.scan(target)
                data["email"] = email_res.to_dict()
                # If deep scan, also perform domain recon on email domain
                if deep_scan and email_res.domain:
                    domain_res = self.domain_recon.scan(email_res.domain, enumerate_subs=False)
                    data["domain"] = domain_res.to_dict()

            elif detected_type == TargetType.PHONE:
                phone_res = self.phone_recon.scan(target)
                data["phone"] = phone_res.to_dict()

            elif detected_type == TargetType.FILE:
                file_res = self.metadata_recon.scan(target)
                data["file"] = file_res.to_dict()

            elif detected_type == TargetType.USERNAME:
                user_res = self.username_recon.scan(target)
                data["username"] = user_res.to_dict()

            elif detected_type == TargetType.MAC:
                mac_res = self.mac_recon.scan(target)
                data["mac"] = mac_res.to_dict()

            elif detected_type == TargetType.CRYPTO:
                crypto_res = self.crypto_recon.scan(target)
                data["crypto"] = crypto_res.to_dict()

            elif detected_type == TargetType.URL:
                web_res = self.web_recon.scan(target)
                data["web"] = web_res.to_dict()
                host = web_res.host
                if host:
                    domain_res = self.domain_recon.scan(host, enumerate_subs=False)
                    data["domain"] = domain_res.to_dict()

            else:
                errors.append(f"Unsupported target type: {detected_type}")

        except Exception as e:
            errors.append(str(e))

        # Evaluate automated security posture and risk
        security_posture = SecurityScorer.evaluate(data) if data else None

        duration = time.time() - start_time

        return ScanResult(
            target=target,
            target_type=detected_type,
            timestamp=timestamp,
            duration_seconds=duration,
            data=data,
            security_posture=security_posture,
            errors=errors,
        )
