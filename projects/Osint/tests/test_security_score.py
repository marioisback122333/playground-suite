"""
Tests for SecurityScorer and SecurityPostureResult.
"""

from osint.security_score import (
    SecurityScorer,
    SecurityPostureResult,
    Severity,
    SecurityFinding,
)


def test_scorer_clean_data_excellent():
    scan_data = {
        "domain": {
            "spf_record": "v=spf1 -all",
            "spf_status": "Strict Fail (-all)",
            "dmarc_record": "v=DMARC1; p=reject",
            "dmarc_policy": "Reject (Strict)",
            "caa_records": [{"tag": "issue", "value": "letsencrypt.org"}],
            "http_headers": {
                "present_headers": {"Strict-Transport-Security": "max-age=31536000"},
                "missing_headers": [],
            },
        },
        "ssl": {
            "is_expired": False,
            "days_until_expiration": 90,
            "tls_version": "TLSv1.3",
        },
    }
    result = SecurityScorer.evaluate(scan_data)
    assert result.score >= 90
    assert result.rating == "EXCELLENT"
    assert result.critical_count == 0
    assert result.high_count == 0


def test_scorer_vulnerabilities_poor():
    scan_data = {
        "domain": {
            "spf_record": None,  # Missing SPF (-10)
            "dmarc_record": None,  # Missing DMARC (-10)
            "http_headers": {
                "missing_headers": ["Strict-Transport-Security", "Content-Security-Policy"],
            },
        },
        "ssl": {
            "is_expired": True,  # Expired SSL (-25)
            "tls_version": "TLSv1",  # Deprecated TLS (-15)
        },
        "network": {
            "is_global": True,
            "open_ports": [
                {"port": 23, "service": "Telnet"},  # Telnet exposed (-20)
                {"port": 3306, "service": "MySQL"},  # DB exposed (-15)
            ],
        },
        "file": {
            "file_name": "secrets.env",
            "secrets_detected": [
                {"type": "AWS Access Key ID", "line": 2, "snippet": "AKIA***"},  # Leaked secret (-30)
            ],
        },
    }
    result = SecurityScorer.evaluate(scan_data)
    assert result.score <= 40
    assert result.rating == "POOR"
    assert result.critical_count >= 1
    assert result.high_count >= 1


def test_scorer_web_and_email_findings():
    scan_data = {
        "web": {
            "robots_txt": {
                "sensitive_paths_detected": ["/admin", "/private"],
            },
            "security_txt": {
                "present": False,
            },
        },
        "email": {
            "is_disposable": True,
        },
    }
    result = SecurityScorer.evaluate(scan_data)
    assert result.medium_count >= 1  # robots.txt sensitive endpoints
    assert result.low_count >= 1  # disposable email
    assert result.info_count >= 1  # missing security.txt


def test_security_finding_to_dict():
    finding = SecurityFinding(
        severity=Severity.HIGH,
        title="Test Finding",
        description="Test description",
        remediation="Test remediation",
    )
    d = finding.to_dict()
    assert d["severity"] == "HIGH"
    assert d["title"] == "Test Finding"


def test_security_posture_result_to_dict():
    res = SecurityPostureResult(
        score=85,
        rating="GOOD",
        critical_count=0,
        high_count=1,
        medium_count=2,
        low_count=1,
        info_count=0,
    )
    d = res.to_dict()
    assert d["score"] == 85
    assert d["rating"] == "GOOD"
    assert d["high_count"] == 1
