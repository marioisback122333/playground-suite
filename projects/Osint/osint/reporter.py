"""
Reporting and visualization module for OSINT reconnaissance results.
Supports Rich terminal styling, JSON, Markdown, and standalone interactive HTML generation.
"""

import html
import json
from typing import Any, Dict, List
from osint.scanner import ScanResult

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    HAS_RICH = True
except ImportError:
    HAS_RICH = False


class ConsoleReporter:
    """Renders formatted reports to the console using rich or plain text."""

    def __init__(self, no_color: bool = False):
        self.no_color = no_color
        if HAS_RICH and not no_color:
            self.console = Console()
        else:
            self.console = None

    def print_banner(self) -> None:
        """Prints tool banner."""
        banner = (
            "   ___  ____ ___ _   _ _____   ____       _ _         \n"
            "  / _ \\/ ___|_ _| \\ | |_   _| / ___|  ___(_) |_ ___   \n"
            " | | | \\___ \\| ||  \\| | | |   \\___ \\ / __| | __/ _ \\  \n"
            " | |_| |___) | || |\\  | | |    ___) | (__| | ||  __/  \n"
            "  \\___/|____/___|_| \\_| |_|   |____/ \\___|_|\\__\\___|  \n"
            "        Open Source Intelligence Gathering Suite"
        )
        if self.console:
            self.console.print(f"[bold cyan]{banner}[/bold cyan]")
        else:
            print(banner)

    def display(self, result: ScanResult) -> None:
        """Renders the scan result to terminal."""
        if not self.console:
            self._display_plain(result)
            return

        # Header panel
        header_text = (
            f"[bold]Target:[/bold] [yellow]{result.target}[/yellow]  |  "
            f"[bold]Type:[/bold] [cyan]{result.target_type.value.upper()}[/cyan]  |  "
            f"[bold]Duration:[/bold] [green]{result.duration_seconds:.2f}s[/green]"
        )
        self.console.print(Panel(header_text, title="[bold green]Scan Summary[/bold green]", expand=False))

        # Security Posture Panel if available
        if result.security_posture:
            self._display_security_posture(result.security_posture)

        data = result.data

        if "domain" in data:
            self._display_domain(data["domain"])
        if "ssl" in data:
            self._display_ssl(data["ssl"])
        if "web" in data:
            self._display_web(data["web"])
        if "network" in data:
            self._display_ip(data["network"])
        if "email" in data:
            self._display_email(data["email"])
        if "phone" in data:
            self._display_phone(data["phone"])
        if "username" in data:
            self._display_username(data["username"])
        if "file" in data:
            self._display_file(data["file"])
        if "mac" in data:
            self._display_mac(data["mac"])
        if "crypto" in data:
            self._display_crypto(data["crypto"])

        if result.errors:
            err_table = Table(title="Errors / Warnings", style="red")
            err_table.add_column("Details")
            for err in result.errors:
                err_table.add_row(err)
            self.console.print(err_table)

    def _display_security_posture(self, sp: Any) -> None:
        color = "green" if sp.score >= 90 else ("yellow" if sp.score >= 75 else "red")
        summary = (
            f"Score: [{color} bold]{sp.score}/100[/] ({sp.rating}) | "
            f"Findings: [red bold]{sp.critical_count} Critical[/], [orange3]{sp.high_count} High[/], "
            f"[yellow]{sp.medium_count} Medium[/], [cyan]{sp.low_count} Low[/]"
        )
        self.console.print(Panel(summary, title="[bold]Automated Security Posture Rating[/bold]", expand=False))

        if sp.findings:
            table = Table(title="Security & Risk Findings", style="bold")
            table.add_column("Severity", style="bold")
            table.add_column("Finding", style="bold white")
            table.add_column("Remediation", style="dim")
            sev_colors = {
                "CRITICAL": "[red bold]CRITICAL[/]",
                "HIGH": "[orange3 bold]HIGH[/]",
                "MEDIUM": "[yellow]MEDIUM[/]",
                "LOW": "[cyan]LOW[/]",
                "INFO": "[dim]INFO[/]",
            }
            for f in sp.findings:
                table.add_row(sev_colors.get(f.severity.value, f.severity.value), f.title, f.remediation)
            self.console.print(table)

    def _display_domain(self, d: Dict[str, Any]) -> None:
        dns_records = d.get("dns_records", {})
        if dns_records:
            table = Table(title=f"DNS Records for {d.get('domain')}", style="blue")
            table.add_column("Type", style="bold cyan")
            table.add_column("Values", style="white")
            for r_type, values in dns_records.items():
                table.add_row(r_type, "\n".join(values))
            self.console.print(table)

        # Email security & DNSSEC
        spf = d.get("spf_record") or "Not configured"
        spf_status = d.get("spf_status") or "None"
        dmarc = d.get("dmarc_record") or "Not configured"
        dmarc_pol = d.get("dmarc_policy") or "None"
        dnssec = "[green]Enabled[/green]" if d.get("dnssec_enabled") else "[yellow]Disabled / Not Configured[/yellow]"

        sec_table = Table(title="Domain Security Policies & DNSSEC", style="magenta")
        sec_table.add_column("Check", style="bold")
        sec_table.add_column("Status / Policy", style="green")
        sec_table.add_column("Raw Record / Details")
        sec_table.add_row("SPF", spf_status, spf)
        sec_table.add_row("DMARC", dmarc_pol, dmarc)
        sec_table.add_row("DNSSEC", dnssec, "Cryptographic zone authentication")

        caa = d.get("caa_records", [])
        if caa:
            caa_summary = "; ".join(f"{c['tag']} {c['value']}" for c in caa)
            sec_table.add_row("CAA", "[green]Configured[/green]", caa_summary)
        else:
            sec_table.add_row("CAA", "[yellow]Not Configured[/yellow]", "No CA restrictions in place")

        self.console.print(sec_table)

        # RDAP Registrar
        reg = d.get("registrar_info", {})
        if reg and reg.get("registrar"):
            reg_table = Table(title=f"Registrar Information (RDAP): {d.get('domain')}", style="cyan")
            reg_table.add_column("Field", style="bold")
            reg_table.add_column("Value")
            reg_table.add_row("Registrar", reg.get("registrar") or "N/A")
            reg_table.add_row("Created", reg.get("created_date") or "N/A")
            reg_table.add_row("Expires", reg.get("expiry_date") or "N/A")
            if reg.get("days_until_expiration") is not None:
                reg_table.add_row("Days to Expiration", f"{reg.get('days_until_expiration')} days")
            self.console.print(reg_table)

        # Subdomains
        subs = d.get("subdomains_found", [])
        if subs:
            sub_table = Table(title=f"Discovered Subdomains ({len(subs)})", style="green")
            sub_table.add_column("Subdomain", style="bold")
            sub_table.add_column("IP Addresses")
            for s in subs:
                sub_table.add_row(s["subdomain"], ", ".join(s.get("ips", [])))
            self.console.print(sub_table)

        # HTTP headers
        headers = d.get("http_headers")
        if headers:
            hdr_table = Table(title=f"HTTP Security Headers (Score: {headers.get('score')}%)", style="cyan")
            hdr_table.add_column("Security Header", style="bold")
            hdr_table.add_column("Status", style="bold")
            hdr_table.add_column("Value / Details")
            for k, v in headers.get("present_headers", {}).items():
                hdr_table.add_row(k, "[green]Present[/green]", str(v)[:80])
            for k in headers.get("missing_headers", []):
                hdr_table.add_row(k, "[red]Missing[/red]", "-")
            self.console.print(hdr_table)

    def _display_web(self, w: Dict[str, Any]) -> None:
        techs = w.get("technologies", [])
        if techs:
            tech_table = Table(title="Web Technology Fingerprint", style="bold blue")
            tech_table.add_column("Technology", style="bold cyan")
            tech_table.add_column("Category", style="yellow")
            tech_table.add_column("Evidence / Source")
            for t in techs:
                tech_table.add_row(t["name"], t["category"], t["evidence"])
            self.console.print(tech_table)

        robots = w.get("robots_txt")
        if robots and robots.get("present"):
            r_table = Table(title="robots.txt Intelligence", style="magenta")
            r_table.add_column("Directive", style="bold")
            r_table.add_column("Entries")
            disallowed = robots.get("disallowed_paths", [])
            sensitive = robots.get("sensitive_paths_detected", [])
            r_table.add_row("Disallowed Paths", f"{len(disallowed)} paths listed")
            if sensitive:
                r_table.add_row("[red bold]Sensitive Disclosed[/]", ", ".join(sensitive[:5]))
            self.console.print(r_table)

        sec_txt = w.get("security_txt")
        if sec_txt and sec_txt.get("present"):
            s_table = Table(title="RFC 9116 security.txt Disclosed", style="green")
            s_table.add_column("Field", style="bold")
            s_table.add_column("Value")
            if sec_txt.get("contact"):
                s_table.add_row("Contact", sec_txt.get("contact"))
            if sec_txt.get("policy"):
                s_table.add_row("Policy", sec_txt.get("policy"))
            self.console.print(s_table)

    def _display_ssl(self, s: Dict[str, Any]) -> None:
        if s.get("error"):
            self.console.print(f"[red][!] SSL Connection Error:[/red] {s.get('error')}")
            return

        table = Table(title=f"SSL/TLS Certificate ({s.get('host')}:{s.get('port')})", style="green")
        table.add_column("Property", style="bold")
        table.add_column("Value")

        subject = ", ".join(f"{k}={v}" for k, v in s.get("subject", {}).items())
        issuer = ", ".join(f"{k}={v}" for k, v in s.get("issuer", {}).items())
        sans = ", ".join(s.get("subject_alt_names", [])[:10])
        if len(s.get("subject_alt_names", [])) > 10:
            sans += f" ... (+{len(s.get('subject_alt_names')) - 10} more)"

        days = s.get("days_until_expiration")
        status = "[red]EXPIRED[/red]" if s.get("is_expired") else f"[green]Valid ({days} days remaining)[/green]"

        table.add_row("Subject", subject or "N/A")
        table.add_row("Issuer", issuer or "N/A")
        table.add_row("Status", status)
        table.add_row("Valid From", s.get("not_before") or "N/A")
        table.add_row("Valid Until", s.get("not_after") or "N/A")
        table.add_row("TLS Version", s.get("tls_version") or "N/A")
        table.add_row("Cipher", s.get("cipher") or "N/A")
        table.add_row("SANs", sans or "None")

        self.console.print(table)

    def _display_ip(self, net: Dict[str, Any]) -> None:
        table = Table(title=f"Network & IP Reconnaissance: {net.get('ip')}", style="blue")
        table.add_column("Field", style="bold")
        table.add_column("Value")

        table.add_row("IP Version", f"IPv{net.get('version')}")
        scope = "Private" if net.get("is_private") else ("Loopback" if net.get("is_loopback") else "Public / Global")
        table.add_row("Scope", scope)
        table.add_row("Reverse DNS (PTR)", net.get("hostname") or "None")

        if net.get("cloud_provider"):
            table.add_row("Cloud / Hosting", f"[bold cyan]{net.get('cloud_provider')}[/]")

        geo = net.get("geolocation", {})
        if geo and geo.get("country"):
            loc_str = f"{geo.get('city')}, {geo.get('region')}, {geo.get('country')} ({geo.get('country_code')})"
            table.add_row("Geolocation", loc_str)
            if geo.get("organization") or geo.get("isp"):
                table.add_row("ISP / Org", f"{geo.get('organization') or geo.get('isp')}")

        asn = net.get("asn_info", {})
        if asn and not asn.get("error") and asn.get("asn"):
            table.add_row("ASN", f"AS{asn.get('asn')} - {asn.get('asn_description')}")
            table.add_row("Network CIDR", str(asn.get("asn_cidr")))

        subnet = net.get("subnet_info")
        if subnet:
            table.add_row("Subnet Netmask", subnet.get("netmask"))
            hosts_str = f"{subnet.get('usable_hosts')} ({subnet.get('first_host')} - {subnet.get('last_host')})"
            table.add_row("Usable Hosts", hosts_str)

        self.console.print(table)

        open_ports = net.get("open_ports", [])
        if open_ports:
            port_table = Table(title=f"Open Ports Detected ({len(open_ports)})", style="yellow")
            port_table.add_column("Port", style="bold cyan")
            port_table.add_column("Service", style="bold")
            port_table.add_column("Banner / Info")
            for p in open_ports:
                port_table.add_row(str(p["port"]), p["service"], p.get("banner") or "-")
            self.console.print(port_table)

    def _display_email(self, em: Dict[str, Any]) -> None:
        table = Table(title=f"Email Intelligence: {em.get('email')}", style="cyan")
        table.add_column("Attribute", style="bold")
        table.add_column("Value")

        table.add_row("Format Valid", "[green]Yes[/green]" if em.get("is_valid_format") else "[red]No[/red]")
        disp = "[red]YES (Disposable)[/red]" if em.get("is_disposable") else "[green]No (Legitimate Host)[/green]"
        table.add_row("Disposable Email", disp)

        if em.get("is_role_based"):
            table.add_row("Role Account", f"[yellow]Yes ({em.get('role_category')})[/yellow]")

        table.add_row("Identified Provider", em.get("identified_provider") or "Unknown / Custom")
        table.add_row("Gravatar Found", "[green]Yes[/green]" if em.get("has_gravatar") else "No")
        if em.get("gravatar_profile_url"):
            table.add_row("Gravatar Profile", em.get("gravatar_profile_url"))

        self.console.print(table)

        mx_records = em.get("mx_records", [])
        if mx_records:
            mx_table = Table(title="MX Routing Servers", style="blue")
            mx_table.add_column("Priority", style="bold")
            mx_table.add_column("Exchange Host")
            for m in mx_records:
                mx_table.add_row(str(m.get("preference")), m.get("exchange"))
            self.console.print(mx_table)

    def _display_phone(self, p: Dict[str, Any]) -> None:
        if p.get("error"):
            self.console.print(f"[red][!] Phone Error:[/red] {p.get('error')}")
            return

        table = Table(title=f"Phone Intelligence: {p.get('raw_number')}", style="magenta")
        table.add_column("Attribute", style="bold")
        table.add_column("Value")

        is_v = "[green]Yes[/green]" if p.get("is_valid") else "[yellow]Possible but unverified[/yellow]"
        table.add_row("Valid Number", is_v)
        table.add_row("E.164 Format", p.get("e164_format") or "-")
        table.add_row("International Format", p.get("international_format") or "-")
        table.add_row("National Format", p.get("national_format") or "-")
        table.add_row("Number Type", p.get("number_type") or "-")
        table.add_row("Location / Region", p.get("location") or "Unknown")
        table.add_row("Carrier", p.get("carrier") or "Unknown")
        table.add_row("Timezones", ", ".join(p.get("timezones", [])) or "Unknown")

        self.console.print(table)

    def _display_username(self, u: Dict[str, Any]) -> None:
        total = u.get("total_checked", 0)
        found = u.get("found_count", 0)
        table = Table(title=f"Social Footprint for @{u.get('username')} ({found}/{total} Found)", style="green")
        table.add_column("Platform", style="bold")
        table.add_column("Category", style="cyan")
        table.add_column("Status", style="bold")
        table.add_column("URL")

        for p in u.get("profiles", []):
            cat = p.get("category", "General")
            if p.get("exists"):
                table.add_row(p["platform"], cat, "[bold green]FOUND[/bold green]", p["url"])
            else:
                table.add_row(p["platform"], cat, "[dim]Not Found[/dim]", p["url"])

        self.console.print(table)

    def _display_file(self, f: Dict[str, Any]) -> None:
        table = Table(title=f"File Metadata: {f.get('file_name')}", style="yellow")
        table.add_column("Property", style="bold")
        table.add_column("Value")

        table.add_row("File Size", f"{f.get('file_size_bytes')} bytes")
        table.add_row("MIME Type", f.get("mime_type") or "Unknown")
        table.add_row("MD5", f.get("md5"))
        table.add_row("SHA1", f.get("sha1"))
        table.add_row("SHA256", f.get("sha256"))

        self.console.print(table)

        # Leaked Secrets
        secrets = f.get("secrets_detected", [])
        if secrets:
            sec_table = Table(title=f"[red bold]LEAKED SECRETS DETECTED IN FILE ({len(secrets)})[/]", style="red")
            sec_table.add_column("Secret Type", style="bold red")
            sec_table.add_column("Line Number", style="bold")
            sec_table.add_column("Masked Preview")
            for s in secrets:
                sec_table.add_row(s["type"], str(s["line"]), s["snippet"])
            self.console.print(sec_table)

        # Office metadata
        office = f.get("office_metadata", {})
        if office:
            off_table = Table(title="Office Document Metadata", style="cyan")
            off_table.add_column("Property", style="bold")
            off_table.add_column("Value")
            for k, v in office.items():
                off_table.add_row(k, str(v))
            self.console.print(off_table)

        gps = f.get("gps")
        if gps:
            gps_table = Table(title="Extracted Geolocation (GPS Coordinates)", style="bold red")
            gps_table.add_column("Property", style="bold")
            gps_table.add_column("Value")
            gps_table.add_row("Latitude", str(gps.get("latitude")))
            gps_table.add_row("Longitude", str(gps.get("longitude")))
            if gps.get("altitude"):
                gps_table.add_row("Altitude", f"{gps.get('altitude')} m")
            gps_table.add_row("Google Maps", gps.get("maps_url"))
            gps_table.add_row("OpenStreetMap", gps.get("osm_url"))
            self.console.print(gps_table)

        exif = f.get("exif_data")
        if exif:
            exif_table = Table(title="EXIF Metadata", style="cyan")
            exif_table.add_column("Tag", style="bold")
            exif_table.add_column("Value")
            for k, v in exif.items():
                exif_table.add_row(k, str(v))
            self.console.print(exif_table)

    def _display_mac(self, m: Dict[str, Any]) -> None:
        table = Table(title=f"MAC Address Intelligence: {m.get('raw_mac')}", style="blue")
        table.add_column("Attribute", style="bold")
        table.add_column("Value")
        table.add_column("Details")

        table.add_row("Normalized (Colon)", m.get("normalized") or "N/A", "Standard IEEE 802 format")
        table.add_row("Hyphen Notation", m.get("hyphen_format") or "N/A", "Windows / EUI format")
        table.add_row("Cisco Notation", m.get("cisco_format") or "N/A", "Switch / Router format")
        table.add_row("Vendor / OUI", f"[bold cyan]{m.get('vendor')}[/]", f"OUI: {m.get('oui')}")
        table.add_row("Transmission Type", m.get("transmission_type") or "N/A", "Individual vs Group address")
        table.add_row("Administration", m.get("administration_type") or "N/A", "Privacy / Randomization check")

        self.console.print(table)

    def _display_crypto(self, c: Dict[str, Any]) -> None:
        title = "Cryptocurrency Address" if c.get("category") == "cryptocurrency" else "Cryptographic Hash"
        table = Table(title=f"{title} Reconnaissance: {c.get('target')}", style="magenta")
        table.add_column("Field", style="bold")
        table.add_column("Value")

        table.add_row("Category", c.get("category", "").title())
        table.add_row("Primary Identified Type", f"[bold green]{c.get('primary_type')}[/]")
        table.add_row("Format Valid", "[green]Yes[/green]" if c.get("is_valid_format") else "[red]No[/red]")

        for k, v in c.get("details", {}).items():
            table.add_row(k.replace("_", " ").title(), str(v))

        for exp in c.get("explorer_urls", []):
            table.add_row(f"Explorer ({exp['name']})", exp["url"])

        for note in c.get("security_notes", []):
            table.add_row("[yellow]Security Note[/]", note)

        self.console.print(table)

    def _display_plain(self, result: ScanResult) -> None:
        """Fallback plain text output when Rich is not used."""
        print(f"\n=== OSINT SCAN REPORT: {result.target} ({result.target_type.value.upper()}) ===")
        print(f"Timestamp: {result.timestamp} | Duration: {result.duration_seconds:.2f}s\n")
        print(json.dumps(result.to_dict(), indent=2))


class ReportExporter:
    """Exports scan results to JSON, Markdown, or interactive HTML formats."""

    @staticmethod
    def to_json(result: ScanResult, indent: int = 2) -> str:
        return json.dumps(result.to_dict(), indent=indent)

    @staticmethod
    def to_markdown(result: ScanResult) -> str:
        lines = [
            f"# OSINT Reconnaissance Report: `{result.target}`",
            "",
            f"- **Target Type:** `{result.target_type.value.upper()}`",
            f"- **Timestamp (UTC):** {result.timestamp}",
            f"- **Duration:** {result.duration_seconds:.2f} seconds",
            "",
            "---",
            "",
        ]

        if result.security_posture:
            sp = result.security_posture
            lines.append("## Automated Security Posture & Risk Rating")
            lines.append(f"- **Score:** `{sp.score}/100` ({sp.rating})")
            lines.append(
                f"- **Findings Breakdown:** {sp.critical_count} Critical, "
                f"{sp.high_count} High, {sp.medium_count} Medium, {sp.low_count} Low"
            )
            lines.append("")
            if sp.findings:
                lines.append("### Findings & Remediation")
                lines.append("| Severity | Finding | Remediation |")
                lines.append("| --- | --- | --- |")
                for f in sp.findings:
                    lines.append(f"| **{f.severity.value}** | {f.title} | {f.remediation} |")
                lines.append("")

        data = result.data

        if "domain" in data:
            d = data["domain"]
            lines.append("## Domain & DNS Intelligence")
            lines.append(f"- **Domain:** `{d.get('domain')}`")
            lines.append(f"- **SPF Record:** `{d.get('spf_record') or 'None'}` ({d.get('spf_status') or 'None'})")
            dmarc_desc = f"`{d.get('dmarc_policy') or 'None'}` (`{d.get('dmarc_record') or 'None'}`)"
            lines.append(f"- **DMARC Policy:** {dmarc_desc}")
            lines.append(f"- **DNSSEC:** {d.get('dnssec_enabled')}")

            reg = d.get("registrar_info", {})
            if reg and reg.get("registrar"):
                lines.append(f"- **Registrar:** `{reg.get('registrar')}` (Created: {reg.get('created_date')})")

            lines.append("")
            lines.append("### DNS Records")
            lines.append("| Type | Values |")
            lines.append("| --- | --- |")
            for r_type, vals in d.get("dns_records", {}).items():
                lines.append(f"| `{r_type}` | {', '.join(vals)} |")
            lines.append("")

            subs = d.get("subdomains_found", [])
            if subs:
                lines.append(f"### Discovered Subdomains ({len(subs)})")
                lines.append("| Subdomain | IP Addresses |")
                lines.append("| --- | --- |")
                for s in subs:
                    lines.append(f"| `{s['subdomain']}` | {', '.join(s.get('ips', []))} |")
                lines.append("")

        if "web" in data:
            w = data["web"]
            lines.append("## Web Attack Surface & Technology Stack")
            lines.append(f"- **URL:** `{w.get('target_url')}` (HTTP {w.get('status_code')})")
            if w.get("title"):
                lines.append(f"- **Page Title:** {w.get('title')}")

            techs = w.get("technologies", [])
            if techs:
                lines.append("")
                lines.append("### Detected Technologies")
                lines.append("| Technology | Category | Evidence |")
                lines.append("| --- | --- | --- |")
                for t in techs:
                    lines.append(f"| `{t['name']}` | {t['category']} | {t['evidence']} |")
                lines.append("")

            robots = w.get("robots_txt")
            if robots and robots.get("present"):
                sensitive = robots.get("sensitive_paths_detected", [])
                lines.append(f"- **robots.txt:** Disallows {len(robots.get('disallowed_paths', []))} paths")
                if sensitive:
                    lines.append(f"  - *Sensitive paths:* `{', '.join(sensitive)}`")

        if "ssl" in data:
            s = data["ssl"]
            lines.append("## SSL/TLS Certificate Intelligence")
            if s.get("error"):
                lines.append(f"> **Error:** {s.get('error')}")
            else:
                lines.append(f"- **Host:** `{s.get('host')}:{s.get('port')}`")
                lines.append(f"- **Expired:** {s.get('is_expired')} ({s.get('days_until_expiration')} days remaining)")
                lines.append(f"- **Valid From:** {s.get('not_before')}")
                lines.append(f"- **Valid To:** {s.get('not_after')}")
                lines.append(f"- **TLS Version:** {s.get('tls_version')}")
                lines.append(f"- **SANs:** {', '.join(s.get('subject_alt_names', []))}")
            lines.append("")

        if "network" in data:
            net = data["network"]
            lines.append("## IP & Network Reconnaissance")
            lines.append(f"- **IP:** `{net.get('ip')}` (IPv{net.get('version')})")
            lines.append(f"- **Scope:** Private={net.get('is_private')}, Loopback={net.get('is_loopback')}")
            if net.get("cloud_provider"):
                lines.append(f"- **Cloud Provider:** `{net.get('cloud_provider')}`")
            lines.append(f"- **Reverse DNS:** `{net.get('hostname') or 'None'}`")
            lines.append("")
            open_ports = net.get("open_ports", [])
            if open_ports:
                lines.append(f"### Open Ports ({len(open_ports)})")
                lines.append("| Port | Service | Banner |")
                lines.append("| --- | --- | --- |")
                for p in open_ports:
                    lines.append(f"| `{p['port']}` | {p['service']} | {p.get('banner') or '-'} |")
                lines.append("")

        if "mac" in data:
            m = data["mac"]
            lines.append(f"## MAC Address Intelligence: `{m.get('raw_mac')}`")
            lines.append(f"- **Normalized:** `{m.get('normalized')}`")
            lines.append(f"- **Vendor / OUI:** `{m.get('vendor')}` ({m.get('oui')})")
            lines.append(f"- **Transmission:** `{m.get('transmission_type')}`")
            lines.append(f"- **Administration:** `{m.get('administration_type')}`")
            lines.append("")

        if "crypto" in data:
            c = data["crypto"]
            lines.append(f"## Crypto & Hash Intelligence: `{c.get('target')}`")
            lines.append(f"- **Type:** `{c.get('primary_type')}`")
            lines.append(f"- **Category:** `{c.get('category')}`")
            for exp in c.get("explorer_urls", []):
                lines.append(f"- **Explorer [{exp['name']}]:** {exp['url']}")
            lines.append("")

        if "email" in data:
            em = data["email"]
            lines.append("## Email Intelligence")
            lines.append(f"- **Email:** `{em.get('email')}`")
            lines.append(f"- **Format Valid:** {em.get('is_valid_format')}")
            lines.append(f"- **Disposable Email:** {em.get('is_disposable')}")
            if em.get("is_role_based"):
                lines.append(f"- **Role-Based Account:** Yes ({em.get('role_category')})")
            lines.append(f"- **Provider:** {em.get('identified_provider') or 'Unknown'}")
            lines.append(f"- **Gravatar:** {em.get('has_gravatar')}")
            lines.append("")

        if "phone" in data:
            ph = data["phone"]
            lines.append("## Phone Number Intelligence")
            lines.append(f"- **Raw Number:** `{ph.get('raw_number')}`")
            lines.append(f"- **Valid:** {ph.get('is_valid')}")
            lines.append(f"- **E.164 Format:** `{ph.get('e164_format')}`")
            lines.append(f"- **Carrier:** {ph.get('carrier') or 'Unknown'}")
            lines.append(f"- **Location:** {ph.get('location') or 'Unknown'}")
            lines.append(f"- **Timezones:** {', '.join(ph.get('timezones', []))}")
            lines.append("")

        if "username" in data:
            usr = data["username"]
            lines.append(f"## Social Footprint: `@{usr.get('username')}`")
            lines.append(f"- **Found:** {usr.get('found_count')} / {usr.get('total_checked')}")
            lines.append("")
            lines.append("| Platform | Category | Status | Profile URL |")
            lines.append("| --- | --- | --- | --- |")
            for p in usr.get("profiles", []):
                st = "**FOUND**" if p.get("exists") else "Not Found"
                lines.append(f"| {p['platform']} | {p.get('category', 'General')} | {st} | [{p['url']}]({p['url']}) |")
            lines.append("")

        if "file" in data:
            f = data["file"]
            lines.append(f"## File Metadata: `{f.get('file_name')}`")
            lines.append(f"- **Size:** {f.get('file_size_bytes')} bytes")
            lines.append(f"- **MIME Type:** `{f.get('mime_type')}`")
            lines.append(f"- **SHA256:** `{f.get('sha256')}`")

            secrets = f.get("secrets_detected", [])
            if secrets:
                lines.append("")
                lines.append(f"### ⚠️ Leaked Credentials Detected ({len(secrets)})")
                lines.append("| Type | Line | Snippet |")
                lines.append("| --- | --- | --- |")
                for s in secrets:
                    lines.append(f"| `{s['type']}` | {s['line']} | `{s['snippet']}` |")
                lines.append("")

            gps = f.get("gps")
            if gps:
                lines.append("### GPS Coordinates")
                lines.append(f"- **Latitude:** {gps.get('latitude')}")
                lines.append(f"- **Longitude:** {gps.get('longitude')}")
                lines.append(f"- [View on Google Maps]({gps.get('maps_url')})")
            lines.append("")

        return "\n".join(lines)

    @staticmethod
    def to_html(result: ScanResult) -> str:
        """Generates a modern, standalone interactive HTML dashboard report."""
        target_esc = html.escape(result.target)
        type_esc = html.escape(result.target_type.value.upper())

        sp_score = result.security_posture.score if result.security_posture else 100
        sp_rating = result.security_posture.rating if result.security_posture else "EXCELLENT"
        score_color = "#10b981" if sp_score >= 90 else ("#f59e0b" if sp_score >= 75 else "#ef4444")

        findings_html = ""
        if result.security_posture and result.security_posture.findings:
            findings_rows = []
            for f in result.security_posture.findings:
                sev = f.severity.value
                bg = "#ef4444" if sev in ("CRITICAL", "HIGH") else ("#f59e0b" if sev == "MEDIUM" else "#3b82f6")
                findings_rows.append(
                    f"<tr><td><span class='badge' style='background:{bg};'>{html.escape(sev)}</span></td>"
                    f"<td><strong>{html.escape(f.title)}</strong><br><small>{html.escape(f.description)}</small></td>"
                    f"<td><span style='color:#10b981;'>{html.escape(f.remediation)}</span></td></tr>"
                )
            findings_html = (
                "<div class='card'><h2>🛡️ Security & Risk Findings</h2>"
                "<table><thead><tr><th>Severity</th><th>Finding & Impact</th><th>Remediation Advice</th></tr></thead>"
                f"<tbody>{''.join(findings_rows)}</tbody></table></div>"
            )

        # Build modular cards
        cards_html: List[str] = []
        data = result.data

        # Domain
        if "domain" in data:
            d = data["domain"]
            records_rows = "".join(
                f"<tr><td><code>{html.escape(k)}</code></td><td>{html.escape(', '.join(v))}</td></tr>"
                for k, v in d.get("dns_records", {}).items()
            )
            subs = d.get("subdomains_found", [])
            subs_html = ""
            if subs:
                sub_rows = "".join(
                    f"<tr><td>{html.escape(s['subdomain'])}</td>"
                    f"<td>{html.escape(', '.join(s.get('ips', [])))}</td></tr>"
                    for s in subs
                )
                subs_html = f"<h3>Subdomains ({len(subs)})</h3><table><tbody>{sub_rows}</tbody></table>"

            cards_html.append(
                f"<div class='card'><h2>🌐 Domain & DNS Reconnaissance</h2>"
                f"<p><strong>Domain:</strong> <code>{html.escape(d.get('domain', ''))}</code> | "
                f"<strong>SPF:</strong> {html.escape(d.get('spf_status') or 'None')} | "
                f"<strong>DMARC:</strong> {html.escape(d.get('dmarc_policy') or 'None')}</p>"
                f"<table><thead><tr><th>Type</th><th>Values</th></tr></thead><tbody>{records_rows}</tbody></table>"
                f"{subs_html}</div>"
            )

        # Web
        if "web" in data:
            w = data["web"]
            techs = "".join(
                f"<span class='tag'>{html.escape(t['name'])} ({html.escape(t['category'])})</span>"
                for t in w.get("technologies", [])
            )
            cards_html.append(
                f"<div class='card'><h2>💻 Web Attack Surface</h2>"
                f"<p><strong>URL:</strong> <code>{html.escape(w.get('target_url', ''))}</code> | "
                f"<strong>Title:</strong> {html.escape(w.get('title') or 'N/A')}</p>"
                f"<div style='margin:10px 0;'><strong>Technologies:</strong> {techs or 'None detected'}</div>"
                f"</div>"
            )

        # IP Network
        if "network" in data:
            net = data["network"]
            ports_rows = "".join(
                f"<tr><td><code>{p['port']}</code></td><td>{html.escape(p['service'])}</td>"
                f"<td>{html.escape(p.get('banner') or '-')}</td></tr>"
                for p in net.get("open_ports", [])
            )
            empty_ports = "<tr><td colspan=3>No open ports discovered</td></tr>"
            cards_html.append(
                f"<div class='card'><h2>🖥️ IP & Port Reconnaissance</h2>"
                f"<p><strong>IP:</strong> <code>{html.escape(net.get('ip', ''))}</code> | "
                f"<strong>Reverse DNS:</strong> {html.escape(net.get('hostname') or 'None')} | "
                f"<strong>Cloud:</strong> {html.escape(net.get('cloud_provider') or 'Custom / Unknown')}</p>"
                f"<table><thead><tr><th>Port</th><th>Service</th><th>Banner</th></tr></thead>"
                f"<tbody>{ports_rows or empty_ports}</tbody></table>"
                f"</div>"
            )

        # Email
        if "email" in data:
            em = data["email"]
            if em.get("is_disposable"):
                disp = "<span class='badge' style='background:#ef4444;'>DISPOSABLE</span>"
            else:
                disp = "<span class='badge' style='background:#10b981;'>LEGITIMATE</span>"
            cards_html.append(
                f"<div class='card'><h2>📧 Email Intelligence</h2>"
                f"<p><strong>Email:</strong> <code>{html.escape(em.get('email', ''))}</code> | {disp}</p>"
                f"<p><strong>Provider:</strong> {html.escape(em.get('identified_provider') or 'Unknown')} | "
                f"<strong>Gravatar:</strong> {'Yes' if em.get('has_gravatar') else 'No'}</p></div>"
            )

        # Phone
        if "phone" in data:
            ph = data["phone"]
            e164_display = html.escape(ph.get('e164_format') or ph.get('raw_number', ''))
            cards_html.append(
                f"<div class='card'><h2>📱 Phone Intelligence</h2>"
                f"<p><strong>E.164:</strong> <code>{e164_display}</code> | "
                f"<strong>Carrier:</strong> {html.escape(ph.get('carrier') or 'Unknown')} | "
                f"<strong>Location:</strong> {html.escape(ph.get('location') or 'Unknown')}</p></div>"
            )

        # Username
        if "username" in data:
            usr = data["username"]
            profiles_rows = "".join(
                f"<tr><td>{html.escape(p['platform'])}</td>"
                f"<td><span class='badge' style='background:{'#10b981' if p['exists'] else '#6b7280'};'>"
                f"{'FOUND' if p['exists'] else 'NOT FOUND'}</span></td>"
                f"<td><a href='{html.escape(p['url'])}' target='_blank'>{html.escape(p['url'])}</a></td></tr>"
                for p in usr.get("profiles", [])
            )
            cards_html.append(
                f"<div class='card'><h2>👤 Social Footprint: @{html.escape(usr.get('username', ''))}</h2>"
                f"<p>Found <strong>{usr.get('found_count')}</strong> of {usr.get('total_checked')} tested</p>"
                f"<table><thead><tr><th>Platform</th><th>Status</th><th>Profile Link</th></tr></thead>"
                f"<tbody>{profiles_rows}</tbody></table></div>"
            )

        # File
        if "file" in data:
            f = data["file"]
            secrets_rows = "".join(
                f"<tr><td><span class='badge' style='background:#ef4444;'>{html.escape(s['type'])}</span></td>"
                f"<td>Line {s['line']}</td><td><code>{html.escape(s['snippet'])}</code></td></tr>"
                for s in f.get("secrets_detected", [])
            )
            sec_table = (
                f"<h3>⚠️ Secrets Detected</h3><table><tbody>{secrets_rows}</tbody></table>"
                if secrets_rows else ""
            )
            mime_disp = html.escape(f.get('mime_type') or 'N/A')
            cards_html.append(
                f"<div class='card'><h2>📁 File Metadata: {html.escape(f.get('file_name', ''))}</h2>"
                f"<p><strong>Size:</strong> {f.get('file_size_bytes')} bytes | <strong>MIME:</strong> {mime_disp}</p>"
                f"<p><strong>SHA256:</strong> <code>{html.escape(f.get('sha256', ''))}</code></p>"
                f"{sec_table}</div>"
            )

        # MAC
        if "mac" in data:
            m = data["mac"]
            vendor_disp = html.escape(m.get('vendor', 'Unknown'))
            cards_html.append(
                f"<div class='card'><h2>🏷️ MAC Address Intelligence</h2>"
                f"<p><strong>Vendor:</strong> <span class='badge' style='background:#3b82f6;'>{vendor_disp}</span> | "
                f"<strong>Normalized:</strong> <code>{html.escape(m.get('normalized', ''))}</code></p>"
                f"<p><strong>Administration:</strong> {html.escape(m.get('administration_type', ''))} | "
                f"<strong>Transmission:</strong> {html.escape(m.get('transmission_type', ''))}</p></div>"
            )

        # Crypto
        if "crypto" in data:
            c = data["crypto"]
            type_disp = html.escape(c.get('primary_type', ''))
            cards_html.append(
                f"<div class='card'><h2>🪙 Crypto & Hash Intelligence</h2>"
                f"<p><strong>Type:</strong> <span class='badge' style='background:#8b5cf6;'>{type_disp}</span></p>"
                f"<p><strong>Target:</strong> <code>{html.escape(c.get('target', ''))}</code></p></div>"
            )

        all_cards = "\n".join(cards_html)

        html_template = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>OSINT Report: {target_esc}</title>
<style>
  :root {{
    --bg: #0f172a;
    --card: #1e293b;
    --text: #f8fafc;
    --text-dim: #94a3b8;
    --border: #334155;
    --accent: #38bdf8;
  }}
  body {{
    margin: 0;
    padding: 24px;
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    line-height: 1.5;
  }}
  .container {{ max-width: 1100px; margin: 0 auto; }}
  header {{
    background: var(--card);
    padding: 24px;
    border-radius: 12px;
    border: 1px solid var(--border);
    margin-bottom: 24px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 16px;
  }}
  h1 {{ margin: 0; font-size: 24px; color: var(--accent); }}
  .score-box {{
    background: #090d16;
    padding: 12px 20px;
    border-radius: 8px;
    border: 1px solid var(--border);
    text-align: right;
  }}
  .score-num {{ font-size: 28px; font-weight: bold; color: {score_color}; }}
  .card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 20px;
    margin-bottom: 20px;
  }}
  h2 {{ margin-top: 0; font-size: 18px; color: #e2e8f0; border-bottom: 1px solid var(--border); padding-bottom: 8px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 14px; }}
  th, td {{ padding: 8px 12px; text-align: left; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--text-dim); text-transform: uppercase; font-size: 12px; }}
  code {{ background: #090d16; padding: 2px 6px; border-radius: 4px; font-family: monospace; color: #38bdf8; }}
  .badge {{
    display: inline-block;
    padding: 2px 8px;
    border-radius: 9999px;
    font-size: 11px;
    font-weight: bold;
    color: white;
  }}
  .tag {{
    display: inline-block;
    background: #334155;
    padding: 4px 10px;
    border-radius: 6px;
    margin: 4px;
    font-size: 12px;
  }}
  a {{ color: var(--accent); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
</style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1>🔍 OSINT Reconnaissance Report</h1>
      <p style="margin:4px 0 0 0; color:var(--text-dim);">
        Target: <strong>{target_esc}</strong> | Type: <strong>{type_esc}</strong> | Scanned at {result.timestamp}
      </p>
    </div>
    <div class="score-box">
      <div style="font-size:12px; color:var(--text-dim); text-transform:uppercase;">Security Score</div>
      <div class="score-num">{sp_score}/100</div>
      <div style="font-size:12px; color:{score_color}; font-weight:bold;">{sp_rating}</div>
    </div>
  </header>

  {findings_html}
  {all_cards}

  <footer style="text-align:center; color:var(--text-dim); font-size:12px; margin-top:40px;">
    Generated by OSINT Toolkit &bull; Duration: {result.duration_seconds:.2f}s
  </footer>
</div>
</body>
</html>"""
        return html_template

    @classmethod
    def save_report(cls, result: ScanResult, file_path: str, format: str = "json") -> None:
        """Saves scan report to disk."""
        fmt = format.lower()
        if fmt == "html" or file_path.endswith(".html"):
            content = cls.to_html(result)
        elif fmt == "markdown" or file_path.endswith(".md"):
            content = cls.to_markdown(result)
        else:
            content = cls.to_json(result)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
