"""
SSL/TLS Certificate reconnaissance and extraction module.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import socket
import ssl
from typing import Any, Dict, List, Optional


@dataclass
class SslCertificateInfo:
    host: str
    port: int
    subject: Dict[str, str] = field(default_factory=dict)
    issuer: Dict[str, str] = field(default_factory=dict)
    not_before: Optional[str] = None
    not_after: Optional[str] = None
    days_until_expiration: Optional[int] = None
    is_expired: bool = False
    subject_alt_names: List[str] = field(default_factory=list)
    serial_number: Optional[str] = None
    tls_version: Optional[str] = None
    cipher: Optional[str] = None
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "host": self.host,
            "port": self.port,
            "subject": self.subject,
            "issuer": self.issuer,
            "not_before": self.not_before,
            "not_after": self.not_after,
            "days_until_expiration": self.days_until_expiration,
            "is_expired": self.is_expired,
            "subject_alt_names": self.subject_alt_names,
            "serial_number": self.serial_number,
            "tls_version": self.tls_version,
            "cipher": self.cipher,
            "error": self.error,
        }


class SslRecon:
    """Extracts and analyzes SSL/TLS certificate metadata and SAN identities."""

    def __init__(self, timeout: float = 3.0):
        self.timeout = timeout

    def scan(self, host: str, port: int = 443) -> SslCertificateInfo:
        """Retrieves and analyzes certificate from the target."""
        info = SslCertificateInfo(host=host, port=port)
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE

        try:
            with socket.create_connection((host, port), timeout=self.timeout) as sock:
                with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                    info.tls_version = ssock.version()
                    cipher_info = ssock.cipher()
                    if cipher_info:
                        info.cipher = f"{cipher_info[0]} ({cipher_info[1]}, {cipher_info[2]} bits)"
                    # Retrieve the binary DER cert and parse with cryptography or fallback
                    der_cert = ssock.getpeercert(binary_form=True)

            if der_cert:
                self._parse_der_cert(der_cert, info)

        except Exception as e:
            info.error = str(e)

        return info

    def _parse_der_cert(self, der_bytes: bytes, info: SslCertificateInfo) -> None:
        """Parses DER-encoded certificate using cryptography library."""
        try:
            from cryptography import x509
            from cryptography.x509.oid import ExtensionOID

            cert = x509.load_der_x509_certificate(der_bytes)

            # Subject
            sub_dict = {}
            for attr in cert.subject:
                sub_dict[attr.oid._name] = attr.value
            info.subject = sub_dict

            # Issuer
            iss_dict = {}
            for attr in cert.issuer:
                iss_dict[attr.oid._name] = attr.value
            info.issuer = iss_dict

            # Validity
            info.not_before = cert.not_valid_before_utc.isoformat()
            info.not_after = cert.not_valid_after_utc.isoformat()

            now = datetime.now(timezone.utc)
            delta = (cert.not_valid_after_utc - now).days
            info.days_until_expiration = delta
            info.is_expired = delta < 0

            # Serial number
            info.serial_number = hex(cert.serial_number)

            # Subject Alternative Names (SANs)
            try:
                san_ext = cert.extensions.get_extension_for_oid(ExtensionOID.SUBJECT_ALTERNATIVE_NAME)
                info.subject_alt_names = [name.value for name in san_ext.value]
            except Exception:
                pass

        except Exception as e:
            info.error = f"Error parsing DER certificate: {e}"
