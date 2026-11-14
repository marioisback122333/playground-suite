"""
Tests for EmailRecon module.
"""

from unittest.mock import patch, MagicMock
from osint.email_recon import EmailRecon, EmailReconResult


def test_email_recon_init():
    recon = EmailRecon(timeout=2.0)
    assert recon.timeout == 2.0


def test_disposable_email_detection():
    recon = EmailRecon()
    res = recon.scan("throwaway123@mailinator.com", check_gravatar_flag=False)
    assert res.is_disposable is True
    assert res.is_valid_format is True
    assert res.domain == "mailinator.com"
    assert res.user == "throwaway123"

    res_legit = recon.scan("user@mycompany.org", check_gravatar_flag=False)
    assert res_legit.is_disposable is False


def test_identify_provider():
    recon = EmailRecon()
    google_mx = [{"preference": 1, "exchange": "aspmx.l.google.com"}]
    assert recon.identify_provider(google_mx) == "Google Workspace"

    ms_mx = [{"preference": 10, "exchange": "company-com.mail.protection.outlook.com"}]
    assert recon.identify_provider(ms_mx) == "Microsoft 365 / Outlook"

    proton_mx = [{"preference": 10, "exchange": "mail.protonmail.ch"}]
    assert recon.identify_provider(proton_mx) == "ProtonMail"

    unknown_mx = [{"preference": 10, "exchange": "mail.customserver.internal"}]
    assert recon.identify_provider(unknown_mx) is None


@patch("urllib.request.urlopen")
def test_check_gravatar_found(mock_urlopen):
    mock_resp = MagicMock()
    mock_resp.status = 200
    mock_urlopen.return_value.__enter__.return_value = mock_resp

    recon = EmailRecon()
    has_grav, profile_url, avatar_url = recon.check_gravatar("user@example.com")
    assert has_grav is True
    assert "gravatar.com" in profile_url
    assert "gravatar.com" in avatar_url


def test_email_recon_result_to_dict():
    res = EmailReconResult(
        email="dev@company.com",
        user="dev",
        domain="company.com",
        is_valid_format=True,
        is_disposable=False,
        identified_provider="Google Workspace",
        has_gravatar=False,
    )
    d = res.to_dict()
    assert d["email"] == "dev@company.com"
    assert d["identified_provider"] == "Google Workspace"
    assert d["is_valid_format"] is True
