"""
Tests for OsintScanner orchestrator.
"""

from unittest.mock import patch, MagicMock
from osint.scanner import OsintScanner
from osint.classifier import TargetType
from osint.domain import DomainReconResult
from osint.email_recon import EmailReconResult
from osint.phone_recon import PhoneReconResult
from osint.metadata import FileMetadataResult


def test_scanner_init():
    scanner = OsintScanner(timeout=2.0, max_threads=5)
    assert scanner.timeout == 2.0
    assert scanner.max_threads == 5


@patch.object(OsintScanner, "__init__", lambda self, timeout=3.0, max_threads=15: None)
def test_scan_domain_orchestration():
    scanner = OsintScanner()
    scanner.domain_recon = MagicMock()
    scanner.domain_recon.scan.return_value = DomainReconResult(domain="example.com")
    scanner.ssl_recon = MagicMock()
    mock_ssl = MagicMock()
    mock_ssl.to_dict.return_value = {"host": "example.com", "port": 443}
    scanner.ssl_recon.scan.return_value = mock_ssl

    result = scanner.scan("example.com", target_type=TargetType.DOMAIN, deep_scan=True)
    assert result.target == "example.com"
    assert result.target_type == TargetType.DOMAIN
    assert "domain" in result.data
    assert "ssl" in result.data


@patch.object(OsintScanner, "__init__", lambda self, timeout=3.0, max_threads=15: None)
def test_scan_email_orchestration():
    scanner = OsintScanner()
    scanner.email_recon = MagicMock()
    scanner.email_recon.scan.return_value = EmailReconResult(
        email="test@example.com",
        user="test",
        domain="example.com",
        is_valid_format=True,
        is_disposable=False,
    )
    scanner.domain_recon = MagicMock()
    scanner.domain_recon.scan.return_value = DomainReconResult(domain="example.com")

    result = scanner.scan("test@example.com", target_type=TargetType.EMAIL, deep_scan=True)
    assert result.target_type == TargetType.EMAIL
    assert "email" in result.data
    assert "domain" in result.data


@patch.object(OsintScanner, "__init__", lambda self, timeout=3.0, max_threads=15: None)
def test_scan_phone_orchestration():
    scanner = OsintScanner()
    scanner.phone_recon = MagicMock()
    scanner.phone_recon.scan.return_value = PhoneReconResult(
        raw_number="+16502530000",
        is_valid=True,
    )

    result = scanner.scan("+16502530000", target_type=TargetType.PHONE)
    assert result.target_type == TargetType.PHONE
    assert "phone" in result.data
    assert result.data["phone"]["is_valid"] is True


@patch.object(OsintScanner, "__init__", lambda self, timeout=3.0, max_threads=15: None)
def test_scan_file_orchestration():
    scanner = OsintScanner()
    scanner.metadata_recon = MagicMock()
    scanner.metadata_recon.scan.return_value = FileMetadataResult(
        file_path="/dummy/test.txt",
        file_name="test.txt",
        file_size_bytes=100,
    )

    result = scanner.scan("/dummy/test.txt", target_type=TargetType.FILE)
    assert result.target_type == TargetType.FILE
    assert "file" in result.data
    assert result.data["file"]["file_name"] == "test.txt"


@patch.object(OsintScanner, "__init__", lambda self, timeout=3.0, max_threads=15: None)
def test_scan_mac_orchestration():
    scanner = OsintScanner()
    scanner.mac_recon = MagicMock()
    mock_res = MagicMock()
    mock_res.to_dict.return_value = {"raw_mac": "00:1A:2B:3C:4D:5E", "vendor": "Google, Inc."}
    scanner.mac_recon.scan.return_value = mock_res

    result = scanner.scan("00:1A:2B:3C:4D:5E", target_type=TargetType.MAC)
    assert result.target_type == TargetType.MAC
    assert "mac" in result.data
    assert result.data["mac"]["vendor"] == "Google, Inc."


@patch.object(OsintScanner, "__init__", lambda self, timeout=3.0, max_threads=15: None)
def test_scan_crypto_orchestration():
    scanner = OsintScanner()
    scanner.crypto_recon = MagicMock()
    mock_res = MagicMock()
    mock_res.to_dict.return_value = {"target": "0x71C...", "category": "cryptocurrency"}
    scanner.crypto_recon.scan.return_value = mock_res

    result = scanner.scan("0x71C...", target_type=TargetType.CRYPTO)
    assert result.target_type == TargetType.CRYPTO
    assert "crypto" in result.data


@patch.object(OsintScanner, "__init__", lambda self, timeout=3.0, max_threads=15: None)
def test_scan_ssl_orchestration():
    scanner = OsintScanner()
    scanner.ssl_recon = MagicMock()
    mock_res = MagicMock()
    mock_res.to_dict.return_value = {"host": "example.com", "port": 8443}
    scanner.ssl_recon.scan.return_value = mock_res

    result = scanner.scan("example.com", target_type=TargetType.SSL, ssl_port=8443)
    assert result.target_type == TargetType.SSL
    assert "ssl" in result.data
    scanner.ssl_recon.scan.assert_called_once_with("example.com", port=8443)


@patch.object(OsintScanner, "__init__", lambda self, timeout=3.0, max_threads=15: None)
def test_scan_url_orchestration():
    scanner = OsintScanner()
    scanner.web_recon = MagicMock()
    mock_web = MagicMock()
    mock_web.host = "example.com"
    mock_web.to_dict.return_value = {"target_url": "https://example.com/app", "host": "example.com"}
    scanner.web_recon.scan.return_value = mock_web
    scanner.domain_recon = MagicMock()
    scanner.domain_recon.scan.return_value = DomainReconResult(domain="example.com")

    result = scanner.scan("https://example.com/app", target_type=TargetType.URL)
    assert result.target_type == TargetType.URL
    assert "web" in result.data
    assert "domain" in result.data
