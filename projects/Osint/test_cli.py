"""
Integration and CLI execution tests.
Preserves backward compatibility tests and verifies new subcommands.
"""

import json
import os
import subprocess
import sys
import tempfile
import cli


def test_cli_execution():
    """Verify legacy --name flag works seamlessly."""
    proc = subprocess.run([sys.executable, "cli.py", "--name", "Tester"], capture_output=True, text=True)
    assert proc.returncode == 0
    assert "Tester" in proc.stdout


def test_cli_help():
    proc = subprocess.run([sys.executable, "cli.py", "--help"], capture_output=True, text=True)
    assert proc.returncode == 0
    assert "OSINT Toolkit" in proc.stdout
    assert "scan" in proc.stdout
    assert "domain" in proc.stdout


def test_cli_file_scan_json():
    proc = subprocess.run(
        [sys.executable, "cli.py", "file", "README.md", "--format", "json"],
        capture_output=True,
        text=True
    )
    assert proc.returncode == 0
    # Find JSON start in stdout (in case "Scanning README.md" is printed before it)
    json_start = proc.stdout.find("{")
    assert json_start != -1
    parsed = json.loads(proc.stdout[json_start:])
    assert parsed["target"] == "README.md"
    assert parsed["target_type"] == "file"
    assert "file" in parsed["data"]
    assert parsed["data"]["file"]["file_name"] == "README.md"


def test_cli_phone_scan_json():
    proc = subprocess.run(
        [sys.executable, "cli.py", "phone", "+16502530000", "--format", "json"],
        capture_output=True,
        text=True
    )
    assert proc.returncode == 0
    json_start = proc.stdout.find("{")
    assert json_start != -1
    parsed = json.loads(proc.stdout[json_start:])
    assert parsed["target_type"] == "phone"
    assert parsed["data"]["phone"]["is_valid"] is True


def test_cli_save_report_output():
    with tempfile.TemporaryDirectory() as tmpdir:
        out_file = os.path.join(tmpdir, "test_out.json")
        proc = subprocess.run(
            [sys.executable, "cli.py", "file", "README.md", "--output", out_file],
            capture_output=True,
            text=True
        )
        assert proc.returncode == 0
        assert os.path.exists(out_file)
        with open(out_file, "r") as f:
            data = json.load(f)
            assert data["target"] == "README.md"


def test_cli_main_direct_invocation():
    # Direct main() call without subprocess
    res = cli.main(["--name", "DirectUser"])
    assert res == 0


def test_is_valid_ip():
    # Valid IPv4 addresses
    assert cli.is_valid_ip("192.168.1.1") is True
    assert cli.is_valid_ip("8.8.8.8") is True
    assert cli.is_valid_ip("127.0.0.1") is True
    assert cli.is_valid_ip("0.0.0.0") is True
    assert cli.is_valid_ip("255.255.255.255") is True

    # Valid IPv6 addresses
    assert cli.is_valid_ip("::1") is True
    assert cli.is_valid_ip("2001:4860:4860::8888") is True
    assert cli.is_valid_ip("fe80::1") is True

    # Whitespace handling
    assert cli.is_valid_ip("  192.168.1.1  ") is True
    assert cli.is_valid_ip(" \n 8.8.8.8 \t ") is True

    # Invalid IPs and hostnames
    assert cli.is_valid_ip("256.0.0.1") is False
    assert cli.is_valid_ip("1.2.3.4.5") is False
    assert cli.is_valid_ip("999.999.999.999") is False
    assert cli.is_valid_ip("example.com") is False
    assert cli.is_valid_ip("127.0.0.1:80") is False
    assert cli.is_valid_ip("192.168.1.1/24") is False
    assert cli.is_valid_ip("not-an-ip") is False
    assert cli.is_valid_ip("") is False
    assert cli.is_valid_ip("   ") is False

    # Non-string / edge types
    assert cli.is_valid_ip(None) is False
    assert cli.is_valid_ip(12345) is False
    assert cli.is_valid_ip([]) is False
    assert cli.is_valid_ip({}) is False

    # Version-specific checks
    assert cli.is_valid_ip("192.168.1.1", version=4) is True
    assert cli.is_valid_ip("192.168.1.1", version=6) is False
    assert cli.is_valid_ip("::1", version=6) is True
    assert cli.is_valid_ip("::1", version=4) is False

    # Helper functions and aliases
    assert cli.is_valid_ipv4("192.168.1.1") is True
    assert cli.is_valid_ipv4("::1") is False
    assert cli.is_valid_ipv6("::1") is True
    assert cli.is_valid_ipv6("192.168.1.1") is False
    assert cli.validate_ip("8.8.8.8") is True


def test_cli_version_comment():
    with open("cli.py", "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]
    assert any("OSINT Toolkit CLI v1.0.0" in line for line in lines[:3])


def test_cli_version_flag():
    proc = subprocess.run([sys.executable, "cli.py", "--version"], capture_output=True, text=True)
    assert proc.returncode == 0
    assert "OSINT Toolkit CLI v1.0.0" in proc.stdout or "OSINT Toolkit CLI v1.0.0" in proc.stderr


def test_cli_mac_scan_json():
    proc = subprocess.run(
        [sys.executable, "cli.py", "mac", "00:03:93:1A:2B:3C", "--format", "json"],
        capture_output=True,
        text=True
    )
    assert proc.returncode == 0
    json_start = proc.stdout.find("{")
    assert json_start != -1
    parsed = json.loads(proc.stdout[json_start:])
    assert parsed["target_type"] == "mac"
    assert parsed["data"]["mac"]["is_valid"] is True
    assert "Apple" in parsed["data"]["mac"]["vendor"]


def test_cli_crypto_scan_json():
    proc = subprocess.run(
        [sys.executable, "cli.py", "crypto", "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed", "--format", "json"],
        capture_output=True,
        text=True
    )
    assert proc.returncode == 0
    json_start = proc.stdout.find("{")
    assert json_start != -1
    parsed = json.loads(proc.stdout[json_start:])
    assert parsed["target_type"] == "crypto"
    assert parsed["data"]["crypto"]["is_valid_format"] is True
    assert "Ethereum" in parsed["data"]["crypto"]["primary_type"]


def test_cli_parse_ports_arg():
    assert cli.parse_ports_arg(None) is None
    assert cli.parse_ports_arg("") is None
    assert cli.parse_ports_arg("80,443") == [80, 443]
    assert cli.parse_ports_arg("80, 8080-8082, 443") == [80, 443, 8080, 8081, 8082]


def test_cli_bot_help():
    proc = subprocess.run([sys.executable, "cli.py", "bot", "--help"], capture_output=True, text=True)
    assert proc.returncode == 0
    assert "--token" in proc.stdout
    assert "Telegram" in proc.stdout


def test_cli_tinder_subcommand():
    proc = subprocess.run([sys.executable, "cli.py", "tinder", "list"], capture_output=True, text=True)
    assert proc.returncode == 0
    assert "Animal Catalog" in proc.stdout
    assert "Luna" in proc.stdout
    assert "Barnaby" in proc.stdout


def test_cli_tinder_stats():
    proc = subprocess.run([sys.executable, "cli.py", "tinder", "stats"], capture_output=True, text=True)
    assert proc.returncode == 0
    assert "Animal Tinder Stats" in proc.stdout
    assert "Total Swipes" in proc.stdout
