"""
Tests for DomainRecon module.
"""

from unittest.mock import patch, MagicMock
from osint.domain import DomainRecon, DomainReconResult


def test_domain_recon_init():
    recon = DomainRecon(timeout=1.5, max_threads=5)
    assert recon.timeout == 1.5
    assert recon.max_threads == 5


def test_analyze_email_security_spf():
    recon = DomainRecon()

    # Strict
    txt_records = ["v=spf1 include:_spf.google.com -all"]
    spf, status, _, _ = recon.analyze_email_security("test.com", txt_records)
    assert spf == txt_records[0]
    assert "Strict" in status

    # Soft fail
    txt_records = ["v=spf1 include:_spf.google.com ~all"]
    spf, status, _, _ = recon.analyze_email_security("test.com", txt_records)
    assert "Soft Fail" in status

    # Vulnerable
    txt_records = ["v=spf1 +all"]
    spf, status, _, _ = recon.analyze_email_security("test.com", txt_records)
    assert "Vulnerable" in status

    # No SPF
    txt_records = ["some other text record"]
    spf, status, _, _ = recon.analyze_email_security("test.com", txt_records)
    assert spf is None
    assert status is None


@patch("dns.resolver.Resolver.resolve")
def test_analyze_email_security_dmarc(mock_resolve):
    recon = DomainRecon()
    mock_item = MagicMock()
    mock_item.to_text.return_value = '"v=DMARC1; p=reject; rua=mailto:dmarc@test.com"'
    mock_resolve.return_value = [mock_item]

    _, _, dmarc, policy = recon.analyze_email_security("test.com", [])
    assert dmarc == "v=DMARC1; p=reject; rua=mailto:dmarc@test.com"
    assert "Reject" in policy


@patch("socket.gethostbyname_ex")
def test_enumerate_subdomains(mock_gethostbyname):
    recon = DomainRecon()

    def side_effect(host):
        if host == "www.test.com":
            return ("www.test.com", [], ["1.2.3.4"])
        elif host == "mail.test.com":
            return ("mail.test.com", [], ["1.2.3.5"])
        raise Exception("NXDOMAIN")

    mock_gethostbyname.side_effect = side_effect

    found = recon.enumerate_subdomains("test.com", wordlist=["www", "mail", "nonexistent"])
    sub_names = [f["subdomain"] for f in found]
    assert "www.test.com" in sub_names
    assert "mail.test.com" in sub_names
    assert len(found) == 2


@patch("urllib.request.urlopen")
def test_inspect_http_headers(mock_urlopen):
    recon = DomainRecon()
    mock_response = MagicMock()
    mock_response.status = 200
    mock_response.headers = {
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "Content-Security-Policy": "default-src 'self'",
        "Server": "nginx/1.24.0",
        "X-Powered-By": "Express",
    }
    mock_urlopen.return_value.__enter__.return_value = mock_response

    analysis = recon.inspect_http_headers("example.com")
    assert analysis is not None
    assert analysis.status_code == 200
    assert analysis.server == "nginx/1.24.0"
    assert analysis.powered_by == "Express"
    assert "Strict-Transport-Security" in analysis.present_headers
    assert "X-Frame-Options" in analysis.missing_headers
    assert analysis.score > 0


def test_domain_recon_result_to_dict():
    result = DomainReconResult(
        domain="example.com",
        dns_records={"A": ["93.184.216.34"]},
        spf_record="v=spf1 -all",
        spf_status="Strict (Hard Fail: -all)",
    )
    d = result.to_dict()
    assert d["domain"] == "example.com"
    assert d["dns_records"]["A"] == ["93.184.216.34"]
    assert d["spf_status"] == "Strict (Hard Fail: -all)"
