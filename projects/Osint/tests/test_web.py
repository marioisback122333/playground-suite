"""
Tests for WebRecon module.
"""

from unittest.mock import patch
from osint.web_recon import (
    WebRecon,
    WebReconResult,
    RobotsTxtInfo,
    SecurityTxtInfo,
    TechFingerprint,
)


def test_fingerprint_technologies():
    recon = WebRecon()
    headers = {
        "Server": "nginx/1.24.0",
        "X-Powered-By": "Next.js",
        "cf-ray": "834190123abcdef",
    }
    body = (
        "<html><head><title>Test App</title></head>"
        "<body><div id='__NEXT_DATA__'></div>"
        "<script src='https://www.googletagmanager.com/gtm.js'></script>"
        "<link rel='stylesheet' href='https://cdn.example.com/tailwind.css'>"
        "</body></html>"
    )
    techs = recon.fingerprint_technologies(headers, body)
    tech_names = [t.name for t in techs]

    assert "nginx/1.24.0" in tech_names
    assert "Next.js" in tech_names
    assert "Cloudflare CDN" in tech_names
    assert "Google Tag Manager" in tech_names


def test_inspect_robots_txt():
    recon = WebRecon()
    mock_body = (
        "User-agent: *\n"
        "Disallow: /admin\n"
        "Disallow: /api/v1/private\n"
        "Disallow: /normal-page\n"
        "Allow: /public\n"
        "Sitemap: https://example.com/sitemap.xml\n"
    )

    with patch.object(recon, "_fetch_url", return_value=(200, {}, mock_body)):
        info = recon.inspect_robots_txt("https://example.com")
        assert info.present is True
        assert len(info.disallowed_paths) == 3
        assert len(info.allowed_paths) == 1
        assert "https://example.com/sitemap.xml" in info.sitemaps
        # Sensitive paths detected
        assert "/admin" in info.sensitive_paths_detected
        assert "/api/v1/private" in info.sensitive_paths_detected


def test_inspect_security_txt():
    recon = WebRecon()
    mock_body = (
        "Contact: mailto:security@example.com\n"
        "Policy: https://example.com/security-policy\n"
        "Encryption: https://example.com/pgp-key.txt\n"
        "Expires: 2027-01-01T00:00:00.000Z\n"
    )

    with patch.object(recon, "_fetch_url", return_value=(200, {}, mock_body)):
        info = recon.inspect_security_txt("https://example.com")
        assert info.present is True
        assert info.contact == "mailto:security@example.com"
        assert info.policy == "https://example.com/security-policy"
        assert info.encryption == "https://example.com/pgp-key.txt"
        assert info.expires == "2027-01-01T00:00:00.000Z"


def test_inspect_sitemap():
    recon = WebRecon()
    mock_body = "<?xml version='1.0'?><urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'></urlset>"
    with patch.object(recon, "_fetch_url", return_value=(200, {}, mock_body)):
        present, url = recon.inspect_sitemap("https://example.com")
        assert present is True
        assert url == "https://example.com/sitemap.xml"


def test_web_scan_orchestration():
    recon = WebRecon()
    html_body = "<html><head><title>Home Page</title></head><body>Hello world</body></html>"
    headers = {
        "Server": "Apache/2.4",
        "Set-Cookie": "session=xyz123; HttpOnly; Secure; SameSite=Lax",
    }

    with patch.object(recon, "_fetch_url", return_value=(200, headers, html_body)), \
         patch.object(recon, "inspect_robots_txt", return_value=RobotsTxtInfo(present=False)), \
         patch.object(recon, "inspect_security_txt", return_value=SecurityTxtInfo(present=False)), \
         patch.object(recon, "inspect_sitemap", return_value=(False, None)):

        res = recon.scan("https://example.com")
        assert res.status_code == 200
        assert res.title == "Home Page"
        assert res.host == "example.com"
        assert len(res.cookies) == 1
        assert res.cookies[0]["name"] == "session"
        assert res.cookies[0]["http_only"] is True
        assert res.cookies[0]["secure"] is True


def test_web_recon_result_to_dict():
    result = WebReconResult(
        target_url="https://example.com",
        host="example.com",
        status_code=200,
        title="Test",
        technologies=[TechFingerprint(name="React", category="Frontend Framework", evidence="react-root")],
        robots_txt=RobotsTxtInfo(present=True, url="https://example.com/robots.txt"),
    )
    d = result.to_dict()
    assert d["target_url"] == "https://example.com"
    assert d["host"] == "example.com"
    assert d["status_code"] == 200
    assert len(d["technologies"]) == 1
    assert d["robots_txt"]["present"] is True
