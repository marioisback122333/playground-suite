#!/usr/bin/env python3
# OSINT Toolkit CLI v1.0.0
"""
OSINT Toolkit CLI
Open Source Intelligence Gathering & Reconnaissance Suite.
"""

import argparse
import ipaddress
import os
import sys
from typing import Any, List, Optional, Union

from osint.classifier import TargetType
from osint.reporter import ConsoleReporter, ReportExporter
from osint.scanner import OsintScanner, ScanResult


def is_valid_ip(ip: Any, version: Optional[int] = None) -> bool:
    """
    Check if the provided string or object is a valid IP address.

    Args:
        ip: The IP address string or ipaddress object to validate.
        version: Optional IP version to check against (4 or 6). If None, allows either.

    Returns:
        True if valid IP address (matching version if specified), False otherwise.
    """
    if isinstance(ip, (ipaddress.IPv4Address, ipaddress.IPv6Address)):
        if version is not None and ip.version != version:
            return False
        return True
    if not isinstance(ip, str) or not ip.strip():
        return False
    try:
        parsed = ipaddress.ip_address(ip.strip())
        if version is not None and parsed.version != version:
            return False
        return True
    except (ValueError, AttributeError):
        return False


def is_valid_ipv4(ip: Any) -> bool:
    """Check if the provided input is a valid IPv4 address."""
    return is_valid_ip(ip, version=4)


def is_valid_ipv6(ip: Any) -> bool:
    """Check if the provided input is a valid IPv6 address."""
    return is_valid_ip(ip, version=6)


validate_ip = is_valid_ip


def parse_ports_arg(ports_str: Optional[str]) -> Optional[List[int]]:
    """Parses comma-separated port numbers or ranges (e.g. '80,443,8000-8005')."""
    if not ports_str:
        return None
    port_list = []
    for part in ports_str.split(","):
        part = part.strip()
        if "-" in part:
            start_p, end_p = part.split("-", 1)
            try:
                port_list.extend(range(int(start_p), int(end_p) + 1))
            except ValueError:
                pass
        else:
            try:
                port_list.append(int(part))
            except ValueError:
                pass
    return sorted(list(set(port_list))) if port_list else None


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="OSINT Toolkit - Open Source Intelligence Gathering Suite",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python cli.py scan example.com
  python cli.py --target example.com
  python cli.py domain github.com --output domain_report.md
  python cli.py ip 8.8.8.8 --format json
  python cli.py ip 1.1.1.1 --ports 80,443,853,8080
  python cli.py mac 00:1A:2B:3C:4D:5E
  python cli.py crypto 0x71C66336071F71C6b4c81283925274144445c721
  python cli.py web https://example.com --format html --output report.html
  python cli.py email test@example.com
  python cli.py phone +14155552671
  python cli.py user torvalds
  python cli.py file sample.jpg
        """
    )
    parser.add_argument("--version", "-v", action="version", version="OSINT Toolkit CLI v1.0.0")
    # Legacy flags preserved for backwards compatibility
    parser.add_argument("--name", help="Name to greet (legacy compatibility)")
    parser.add_argument("--target", "-t", help="Target to scan (domain, IP, email, phone, username, file)")
    parser.add_argument("--output", "-o", help="Output file path to save report (.json, .md, .html)")
    parser.add_argument(
        "--format", "-f",
        choices=["text", "json", "markdown", "html"],
        default="text",
        help="Output format"
    )
    parser.add_argument("--timeout", type=float, default=3.0, help="Network timeout in seconds (default: 3.0)")
    parser.add_argument("--quick", action="store_true", help="Quick scan mode (skips deep subdomain/port enumeration)")
    parser.add_argument("--no-color", action="store_true", help="Disable colored console output")
    parser.add_argument("--ports", help="Custom port list or range for IP scan (e.g. 80,443,8080-8085)")

    subparsers = parser.add_subparsers(dest="command", help="Specialized reconnaissance commands")

    # scan subcommand
    scan_p = subparsers.add_parser("scan", help="Auto-detect target type and perform full reconnaissance")
    scan_p.add_argument("target", help="Target to scan")
    scan_p.add_argument("--output", "-o", help="Output file path")
    scan_p.add_argument("--format", "-f", choices=["text", "json", "markdown", "html"], default="text")
    scan_p.add_argument("--quick", action="store_true", help="Quick scan mode")
    scan_p.add_argument("--ports", help="Custom port list for network targets")

    # domain subcommand
    dom_p = subparsers.add_parser("domain", help="Domain DNS, email security, headers & subdomains")
    dom_p.add_argument("target", help="Domain to analyze")
    dom_p.add_argument("--output", "-o", help="Output file path")
    dom_p.add_argument("--format", "-f", choices=["text", "json", "markdown", "html"], default="text")
    dom_p.add_argument("--no-subs", action="store_true", help="Skip subdomain enumeration")

    # web subcommand
    web_p = subparsers.add_parser("web", help="Web surface, technology stack, robots.txt, security.txt")
    web_p.add_argument("target", help="URL or domain to analyze")
    web_p.add_argument("--output", "-o", help="Output file path")
    web_p.add_argument("--format", "-f", choices=["text", "json", "markdown", "html"], default="text")

    # ip subcommand
    ip_p = subparsers.add_parser("ip", help="IP address, reverse DNS, WHOIS & port scanning")
    ip_p.add_argument("target", help="IP address to scan")
    ip_p.add_argument("--output", "-o", help="Output file path")
    ip_p.add_argument("--format", "-f", choices=["text", "json", "markdown", "html"], default="text")
    ip_p.add_argument("--ports", help="Custom ports to scan (e.g. 80,443,8080)")
    ip_p.add_argument("--no-ports", action="store_true", help="Skip port scanning")

    # mac subcommand
    mac_p = subparsers.add_parser("mac", help="MAC address OUI vendor lookup and interface analysis")
    mac_p.add_argument("target", help="MAC address (e.g. 00:1A:2B:3C:4D:5E)")
    mac_p.add_argument("--output", "-o", help="Output file path")
    mac_p.add_argument("--format", "-f", choices=["text", "json", "markdown", "html"], default="text")

    # crypto subcommand
    cry_p = subparsers.add_parser("crypto", help="Cryptocurrency address validation & cryptographic hash lookup")
    cry_p.add_argument("target", help="Crypto address (BTC, ETH, SOL) or hash string (MD5, SHA-256)")
    cry_p.add_argument("--output", "-o", help="Output file path")
    cry_p.add_argument("--format", "-f", choices=["text", "json", "markdown", "html"], default="text")

    # ssl subcommand
    ssl_p = subparsers.add_parser("ssl", help="SSL/TLS certificate metadata and SAN discovery")
    ssl_p.add_argument("target", help="Host/domain to inspect")
    ssl_p.add_argument("--port", "-p", type=int, default=443, help="Port (default: 443)")
    ssl_p.add_argument("--output", "-o", help="Output file path")
    ssl_p.add_argument("--format", "-f", choices=["text", "json", "markdown", "html"], default="text")

    # email subcommand
    em_p = subparsers.add_parser("email", help="Email validation, MX records, role detection, and disposable check")
    em_p.add_argument("target", help="Email address to analyze")
    em_p.add_argument("--output", "-o", help="Output file path")
    em_p.add_argument("--format", "-f", choices=["text", "json", "markdown", "html"], default="text")

    # phone subcommand
    ph_p = subparsers.add_parser("phone", help="Phone number intelligence, carrier, geocoding & timezone")
    ph_p.add_argument("target", help="Phone number (e.g. +14155552671)")
    ph_p.add_argument("--output", "-o", help="Output file path")
    ph_p.add_argument("--format", "-f", choices=["text", "json", "markdown", "html"], default="text")

    # user subcommand
    usr_p = subparsers.add_parser("user", help="Username search across developer and social platforms")
    usr_p.add_argument("target", help="Username to search")
    usr_p.add_argument("--output", "-o", help="Output file path")
    usr_p.add_argument("--format", "-f", choices=["text", "json", "markdown", "html"], default="text")

    # file subcommand
    f_p = subparsers.add_parser("file", help="File metadata, cryptographic hashes, EXIF, Office & secret scanning")
    f_p.add_argument("target", help="Path to file")
    f_p.add_argument("--output", "-o", help="Output file path")
    f_p.add_argument("--format", "-f", choices=["text", "json", "markdown", "html"], default="text")

    # bot subcommand
    bot_p = subparsers.add_parser("bot", help="Run interactive Telegram OSINT Bot")
    bot_p.add_argument("--token", "-t", help="Telegram Bot API token")
    bot_p.add_argument("--timeout", type=float, default=4.0, help="Scanning timeout in seconds (default: 4.0)")

    # animal tinder subcommand
    tinder_p = subparsers.add_parser("tinder", help="🐾 Animal Tinder: Paws & Matches dating, playdates, and adoption")
    tinder_p.add_argument("tinder_cmd", nargs="?", default="swipe", choices=["swipe", "matches", "list", "stats", "web", "chat"], help="Animal Tinder subcommand")
    tinder_p.add_argument("--port", "-p", type=int, default=8000, help="Web server port")

    return parser


def run_scan(
    target: str,
    target_type: Optional[TargetType],
    deep_scan: bool,
    timeout: float = 3.0,
    ports: Optional[Union[dict, list]] = None,
    ssl_port: int = 443,
) -> ScanResult:
    scanner = OsintScanner(timeout=timeout)
    return scanner.scan(
        target,
        target_type=target_type,
        deep_scan=deep_scan,
        ports=ports,
        ssl_port=ssl_port,
    )


def output_result(
    result: ScanResult,
    reporter: ConsoleReporter,
    output_path: Optional[str] = None,
    output_format: str = "text"
) -> None:
    if output_format == "json":
        json_str = ReportExporter.to_json(result)
        print(json_str)
    elif output_format == "markdown":
        md_str = ReportExporter.to_markdown(result)
        print(md_str)
    elif output_format == "html":
        html_str = ReportExporter.to_html(result)
        print(html_str)
    else:
        reporter.display(result)

    if output_path:
        if output_path.endswith(".html") or output_format == "html":
            fmt = "html"
        elif output_path.endswith(".md") or output_format == "markdown":
            fmt = "markdown"
        else:
            fmt = "json"
        ReportExporter.save_report(result, output_path, format=fmt)
        print(f"[+] Saved report to: {output_path}")


def main(argv=None) -> int:
    parser = create_parser()
    args = parser.parse_args(argv)

    # Legacy greet output for backwards compatibility
    if args.name:
        print(f"Hello, {args.name} from VibeCoder!")

    reporter = ConsoleReporter(no_color=getattr(args, "no_color", False))

    target = getattr(args, "target", None)
    command = getattr(args, "command", None)
    output_path = getattr(args, "output", None)
    output_format = getattr(args, "format", "text")
    timeout = getattr(args, "timeout", 3.0)
    quick = getattr(args, "quick", False)
    ports_arg = getattr(args, "ports", None)
    custom_ports = parse_ports_arg(ports_arg)
    ssl_port = getattr(args, "port", 443)

    if command == "bot":
        from osint.bot import DEFAULT_BOT_TOKEN, run_bot
        token = getattr(args, "token", None) or os.environ.get("TELEGRAM_BOT_TOKEN") or DEFAULT_BOT_TOKEN
        run_bot(token=token, timeout=timeout)
        return 0

    if command == "tinder":
        from animal_tinder.cli import main as tinder_cli_main
        sub_args = []
        t_cmd = getattr(args, "tinder_cmd", None) or "swipe"
        sub_args.append(t_cmd)
        if t_cmd == "web" and getattr(args, "port", None):
            sub_args.extend(["--port", str(args.port)])
        return tinder_cli_main(sub_args)

    # If neither command nor target is provided, and no name was provided, show banner & help
    if not command and not target:
        if not args.name:
            reporter.print_banner()
            parser.print_help()
        return 0

    if target:
        print(f"Scanning {target}")

    # Map command to TargetType override if specific subcommand used
    target_type = None
    deep_scan = not quick

    if command == "domain":
        target_type = TargetType.DOMAIN
        deep_scan = not getattr(args, "no_subs", False)
    elif command == "web":
        target_type = TargetType.URL
    elif command == "ip":
        target_type = TargetType.IPV4 if ":" not in target else TargetType.IPV6
        deep_scan = not getattr(args, "no_ports", False)
    elif command == "mac":
        target_type = TargetType.MAC
    elif command == "crypto":
        target_type = TargetType.CRYPTO
    elif command == "email":
        target_type = TargetType.EMAIL
    elif command == "phone":
        target_type = TargetType.PHONE
    elif command == "user":
        target_type = TargetType.USERNAME
    elif command == "file":
        target_type = TargetType.FILE
    elif command == "ssl":
        target_type = TargetType.SSL

    result = run_scan(
        target,
        target_type=target_type,
        deep_scan=deep_scan,
        timeout=timeout,
        ports=custom_ports,
        ssl_port=ssl_port,
    )
    output_result(result, reporter, output_path=output_path, output_format=output_format)
    return 0


if __name__ == "__main__":
    sys.exit(main())
