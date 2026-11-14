"""
Tests for ConsoleReporter and ReportExporter.
"""

import json
import os
import tempfile
from osint.classifier import TargetType
from osint.scanner import ScanResult
from osint.reporter import ConsoleReporter, ReportExporter


def _create_sample_result():
    return ScanResult(
        target="example.com",
        target_type=TargetType.DOMAIN,
        timestamp="2026-09-12T12:00:00Z",
        duration_seconds=1.23,
        data={
            "domain": {
                "domain": "example.com",
                "dns_records": {"A": ["93.184.216.34"], "NS": ["a.iana-servers.net."]},
                "spf_record": "v=spf1 -all",
                "spf_status": "Strict (Hard Fail: -all)",
                "dmarc_record": "v=DMARC1; p=reject",
                "dmarc_policy": "Reject (Enforced)",
                "subdomains_found": [{"subdomain": "www.example.com", "ips": ["93.184.216.34"]}],
                "http_headers": {
                    "url": "https://example.com",
                    "status_code": 200,
                    "server": "ECS",
                    "powered_by": None,
                    "present_headers": {"Strict-Transport-Security": "max-age=31536000"},
                    "missing_headers": ["Content-Security-Policy"],
                    "score": 50,
                },
            },
            "ssl": {
                "host": "example.com",
                "port": 443,
                "subject": {"commonName": "example.com"},
                "issuer": {"organizationName": "DigiCert Inc"},
                "days_until_expiration": 90,
                "is_expired": False,
                "subject_alt_names": ["example.com", "www.example.com"],
                "tls_version": "TLSv1.3",
                "cipher": "TLS_AES_256_GCM_SHA384",
                "error": None,
            },
        },
        errors=[],
    )


def test_report_exporter_to_json():
    result = _create_sample_result()
    json_str = ReportExporter.to_json(result)
    parsed = json.loads(json_str)
    assert parsed["target"] == "example.com"
    assert parsed["target_type"] == "domain"
    assert parsed["data"]["domain"]["domain"] == "example.com"


def test_report_exporter_to_markdown():
    result = _create_sample_result()
    md_str = ReportExporter.to_markdown(result)
    assert "# OSINT Reconnaissance Report: `example.com`" in md_str
    assert "Strict (Hard Fail: -all)" in md_str
    assert "93.184.216.34" in md_str
    assert "www.example.com" in md_str
    assert "TLSv1.3" in md_str


def test_report_exporter_save_report():
    result = _create_sample_result()
    with tempfile.TemporaryDirectory() as tmpdir:
        json_path = os.path.join(tmpdir, "report.json")
        ReportExporter.save_report(result, json_path, format="json")
        assert os.path.exists(json_path)
        with open(json_path, "r") as f:
            data = json.load(f)
            assert data["target"] == "example.com"

        md_path = os.path.join(tmpdir, "report.md")
        ReportExporter.save_report(result, md_path, format="markdown")
        assert os.path.exists(md_path)
        with open(md_path, "r") as f:
            content = f.read()
            assert "# OSINT Reconnaissance Report" in content


def test_console_reporter_render():
    reporter = ConsoleReporter(no_color=True)
    result = _create_sample_result()
    # Ensure display runs without exception
    reporter.display(result)

    # Test with rich if available
    rich_reporter = ConsoleReporter(no_color=False)
    rich_reporter.display(result)
