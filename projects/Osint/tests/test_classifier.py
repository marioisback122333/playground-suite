"""
Tests for TargetClassifier.
"""

import tempfile
import os
from osint.classifier import TargetClassifier, TargetType


def test_classify_empty():
    assert TargetClassifier.classify("") == TargetType.USERNAME
    assert TargetClassifier.classify("   ") == TargetType.USERNAME


def test_classify_ip():
    assert TargetClassifier.classify("127.0.0.1") == TargetType.IPV4
    assert TargetClassifier.classify("192.168.1.1") == TargetType.IPV4
    assert TargetClassifier.classify("8.8.8.8") == TargetType.IPV4
    assert TargetClassifier.classify("2001:4860:4860::8888") == TargetType.IPV6
    assert TargetClassifier.classify("::1") == TargetType.IPV6


def test_classify_email():
    assert TargetClassifier.classify("user@example.com") == TargetType.EMAIL
    assert TargetClassifier.classify("john.doe+test@sub.domain.org") == TargetType.EMAIL


def test_classify_domain_and_url():
    assert TargetClassifier.classify("example.com") == TargetType.DOMAIN
    assert TargetClassifier.classify("sub.domain.co.uk") == TargetType.DOMAIN
    assert TargetClassifier.classify("https://example.com/some/path") == TargetType.DOMAIN
    assert TargetClassifier.classify("http://test.org") == TargetType.DOMAIN


def test_classify_phone():
    assert TargetClassifier.classify("+14155552671") == TargetType.PHONE
    assert TargetClassifier.classify("+442071838750") == TargetType.PHONE


def test_classify_file():
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(b"test data")
        temp_path = f.name

    try:
        assert TargetClassifier.classify(temp_path) == TargetType.FILE
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def test_classify_username():
    assert TargetClassifier.classify("@john_doe") == TargetType.USERNAME
    assert TargetClassifier.classify("cyber_analyst99") == TargetType.USERNAME


def test_classify_mac():
    assert TargetClassifier.classify("00:1A:2B:3C:4D:5E") == TargetType.MAC
    assert TargetClassifier.classify("00-1A-2B-3C-4D-5E") == TargetType.MAC
    assert TargetClassifier.classify("001a.2b3c.4d5e") == TargetType.MAC


def test_classify_crypto():
    assert TargetClassifier.classify("0x71C66336071F71C6b4c81283925274144445c721") == TargetType.CRYPTO
    assert TargetClassifier.classify("bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq") == TargetType.CRYPTO
    assert TargetClassifier.classify("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa") == TargetType.CRYPTO
    assert TargetClassifier.classify("TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t") == TargetType.CRYPTO
    assert TargetClassifier.classify("DH5yaieqoZN36fDVciNyRueRGvGLR3mr7L") == TargetType.CRYPTO


def test_classify_cidr():
    assert TargetClassifier.classify("192.168.1.0/24") == TargetType.CIDR
    assert TargetClassifier.classify("10.0.0.0/8") == TargetType.CIDR


def test_clean_target():
    assert TargetClassifier.clean_target("  https://api.github.com/v1  ") == "api.github.com"
    assert TargetClassifier.clean_target("http://127.0.0.1:8080/") == "127.0.0.1"
    assert TargetClassifier.clean_target("example.com") == "example.com"
    assert TargetClassifier.clean_target("") == ""
