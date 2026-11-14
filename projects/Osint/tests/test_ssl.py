"""
Tests for SslRecon module.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import Encoding

from osint.ssl_recon import SslRecon, SslCertificateInfo


def _generate_test_der_cert():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Test Org"),
        x509.NameAttribute(NameOID.COMMON_NAME, "test.example.com"),
    ])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=30))
        .add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName("test.example.com"),
                x509.DNSName("sub.example.com"),
            ]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    return cert.public_bytes(Encoding.DER)


def test_ssl_info_to_dict():
    info = SslCertificateInfo(
        host="example.com",
        port=443,
        subject={"commonName": "example.com"},
        issuer={"commonName": "DigiCert"},
        days_until_expiration=120,
        is_expired=False,
        subject_alt_names=["example.com", "www.example.com"],
        tls_version="TLSv1.3",
    )
    d = info.to_dict()
    assert d["host"] == "example.com"
    assert d["subject"]["commonName"] == "example.com"
    assert d["days_until_expiration"] == 120
    assert d["is_expired"] is False
    assert "www.example.com" in d["subject_alt_names"]


def test_parse_der_cert():
    der_bytes = _generate_test_der_cert()
    recon = SslRecon()
    info = SslCertificateInfo(host="test.example.com", port=443)
    recon._parse_der_cert(der_bytes, info)

    assert info.subject.get("commonName") == "test.example.com"
    assert info.issuer.get("organizationName") == "Test Org"
    assert info.is_expired is False
    assert info.days_until_expiration is not None and info.days_until_expiration > 0
    assert "test.example.com" in info.subject_alt_names
    assert "sub.example.com" in info.subject_alt_names


@patch("socket.create_connection")
@patch("ssl.create_default_context")
def test_ssl_scan_mock(mock_ctx, mock_create_conn):
    der_bytes = _generate_test_der_cert()
    mock_ssock = MagicMock()
    mock_ssock.version.return_value = "TLSv1.3"
    mock_ssock.cipher.return_value = ("TLS_AES_256_GCM_SHA384", "TLSv1.3", 256)
    mock_ssock.getpeercert.return_value = der_bytes

    mock_ctx.return_value.wrap_socket.return_value.__enter__.return_value = mock_ssock
    mock_create_conn.return_value.__enter__.return_value = MagicMock()

    recon = SslRecon()
    info = recon.scan("test.example.com", 443)

    assert info.host == "test.example.com"
    assert info.tls_version == "TLSv1.3"
    assert "TLS_AES_256_GCM_SHA384" in info.cipher
    assert "test.example.com" in info.subject_alt_names
    assert info.error is None
