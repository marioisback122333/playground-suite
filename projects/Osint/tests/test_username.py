"""
Tests for UsernameRecon module.
"""

from unittest.mock import patch, MagicMock
import urllib.error
from osint.username import UsernameRecon, PlatformProfile


def test_username_recon_init():
    recon = UsernameRecon(timeout=1.0, max_threads=4)
    assert recon.timeout == 1.0
    assert recon.max_threads == 4


@patch("urllib.request.urlopen")
def test_check_platform_found(mock_urlopen):
    mock_resp = MagicMock()
    mock_resp.status = 200
    mock_resp.read.return_value = b'{"login": "testuser"}'
    mock_urlopen.return_value.__enter__.return_value = mock_resp

    recon = UsernameRecon()
    platform = {"name": "GitHub", "url": "https://github.com/{}", "check_type": "status_code", "valid_status": [200]}
    profile = recon.check_platform("testuser", platform)

    assert profile.platform == "GitHub"
    assert profile.exists is True
    assert profile.status_code == 200
    assert profile.url == "https://github.com/testuser"


@patch("urllib.request.urlopen")
def test_check_platform_not_found_404(mock_urlopen):
    mock_urlopen.side_effect = urllib.error.HTTPError(
        url="https://github.com/nonexistent_user",
        code=404,
        msg="Not Found",
        hdrs={},
        fp=None,
    )

    recon = UsernameRecon()
    platform = {"name": "GitHub", "url": "https://github.com/{}", "check_type": "status_code", "valid_status": [200]}
    profile = recon.check_platform("nonexistent_user", platform)

    assert profile.platform == "GitHub"
    assert profile.exists is False
    assert profile.status_code == 404


def test_username_recon_scan_mocked():
    recon = UsernameRecon()
    mock_platforms = [
        {"name": "PlatA", "url": "https://a.com/{}", "check_type": "status_code", "valid_status": [200]},
        {"name": "PlatB", "url": "https://b.com/{}", "check_type": "status_code", "valid_status": [200]},
    ]

    with patch.object(recon, "check_platform") as mock_check:
        mock_check.side_effect = [
            PlatformProfile(platform="PlatA", url="https://a.com/dev", exists=True, status_code=200),
            PlatformProfile(platform="PlatB", url="https://b.com/dev", exists=False, status_code=404),
        ]
        res = recon.scan("dev", platforms=mock_platforms)
        assert res.username == "dev"
        assert res.total_checked == 2
        assert res.found_count == 1
        d = res.to_dict()
        assert d["found_count"] == 1
        assert len(d["profiles"]) == 2
