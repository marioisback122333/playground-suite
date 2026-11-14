"""
Tests for IpRecon module.
"""

from unittest.mock import patch, MagicMock
from osint.ip import IpRecon, OpenPortInfo, IpReconResult


def test_ip_recon_init():
    recon = IpRecon(timeout=0.5, max_threads=5)
    assert recon.timeout == 0.5
    assert recon.max_threads == 5


@patch("socket.gethostbyaddr")
def test_reverse_dns(mock_gethostbyaddr):
    mock_gethostbyaddr.return_value = ("dns.google", ["8.8.8.8"], ["8.8.8.8"])
    recon = IpRecon()
    hostname, aliases = recon.reverse_dns("8.8.8.8")
    assert hostname == "dns.google"
    assert aliases == ["8.8.8.8"]


@patch("socket.socket")
def test_scan_port_open(mock_socket_cls):
    mock_sock = MagicMock()
    mock_sock.connect_ex.return_value = 0
    mock_sock.recv.return_value = b"SSH-2.0-OpenSSH_8.9p1 Ubuntu\r\n"
    mock_socket_cls.return_value.__enter__.return_value = mock_sock

    recon = IpRecon()
    info = recon.scan_port("127.0.0.1", 22, "SSH")
    assert info is not None
    assert info.port == 22
    assert info.service == "SSH"
    assert "SSH-2.0-OpenSSH" in info.banner


@patch("socket.socket")
def test_scan_port_closed(mock_socket_cls):
    mock_sock = MagicMock()
    mock_sock.connect_ex.return_value = 111  # Connection refused
    mock_socket_cls.return_value.__enter__.return_value = mock_sock

    recon = IpRecon()
    info = recon.scan_port("127.0.0.1", 9999, "UNKNOWN")
    assert info is None


def test_ip_scan_private():
    recon = IpRecon()
    res = recon.scan("192.168.1.1", scan_ports=False, lookup_whois=False)
    assert res.ip == "192.168.1.1"
    assert res.is_private is True
    assert res.is_loopback is False
    assert res.version == 4


def test_ip_scan_loopback():
    recon = IpRecon()
    res = recon.scan("127.0.0.1", scan_ports=False, lookup_whois=False)
    assert res.is_loopback is True


def test_ip_recon_result_to_dict():
    res = IpReconResult(
        ip="8.8.8.8",
        version=4,
        is_private=False,
        is_loopback=False,
        is_global=True,
        hostname="dns.google",
        open_ports=[OpenPortInfo(port=53, service="DNS", banner=None)],
    )
    d = res.to_dict()
    assert d["ip"] == "8.8.8.8"
    assert d["open_ports"][0]["port"] == 53
    assert d["hostname"] == "dns.google"
