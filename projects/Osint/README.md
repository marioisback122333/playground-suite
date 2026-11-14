# OSINT Toolkit 🔍

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![Tests](https://img.shields.io/badge/tests-56%20passed-brightgreen.svg)](tests/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A high-performance, modular **Open Source Intelligence (OSINT)** gathering framework and CLI. Designed for penetration testers, security researchers, and cyber analysts, the OSINT Toolkit performs automated reconnaissance across domains, IP addresses, emails, phone numbers, usernames, and files with rich terminal visualization and structured data export (JSON & Markdown).

---

## 🌟 Key Capabilities

### 1. 🎯 Automatic Target Classifier (`osint.classifier`)
Give the toolkit any arbitrary target string—it automatically detects whether it's an **IPv4/IPv6 address**, **Domain**, **Email**, **Phone number**, **Local file**, or **Username** and launches the appropriate intelligence workflow.

### 2. 🌐 Domain & DNS Intelligence (`osint.domain`)
- **DNS Record Queries:** Resolves `A`, `AAAA`, `CNAME`, `MX`, `NS`, `TXT`, and `SOA` records.
- **Email Security Assessment:** Parses SPF mechanisms (`-all`, `~all`, `+all`) and DMARC enforcement policies (`p=reject`, `p=quarantine`, `p=none`).
- **HTTP Security Headers:** Audits HSTS, Content-Security-Policy, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, and detects server/framework banners.
- **Subdomain Enumeration:** Concurrent subdomain discovery with IP mapping.

### 3. 🖥️ IP & Network Reconnaissance (`osint.ip`)
- **Network Scope Identification:** Detects private, loopback, multicast, or global routable addresses.
- **Reverse DNS:** PTR record resolution and host alias discovery.
- **Fast Port Scanner:** Concurrent multi-threaded TCP connect scan across common services with banner grabbing.
- **ASN & WHOIS:** Autonomous System Number, network CIDR, registry, and country lookup.

### 4. 🔒 SSL / TLS Certificate Reconnaissance (`osint.ssl_recon`)
- **Certificate Metadata:** Subject and issuer attributes, validity timeframes, and expiration countdown.
- **SAN Discovery:** Extracts Subject Alternative Names (reveals hidden subdomains and internal service endpoints).
- **Cipher & Protocol:** Handshake TLS version and cipher suite reporting.

### 5. 📧 Email Intelligence (`osint.email_recon`)
- **Format Validation & Decomposition:** Validates RFC syntax and isolates username and host domain.
- **Disposable Email Check:** Cross-references against known disposable / throwaway email providers (e.g. Mailinator, GuerrillaMail, TempMail).
- **Mail Exchanger Routing:** Resolves MX records and identifies enterprise providers (Google Workspace, Microsoft 365, ProtonMail, etc.).
- **Gravatar Recon:** Computes email MD5 hash to discover linked Gravatar profiles and avatars.

### 6. 📱 Phone Intelligence (`osint.phone_recon`)
- **Validation & Normalization:** Formats numbers to E.164, National, International, and RFC3966 standards.
- **Geocoding & Location:** Identifies administrative region, country, and city.
- **Carrier & Line Type:** Identifies telecommunication carrier and line type (Mobile, Fixed Line, VoIP, Toll-Free).
- **Timezone Mapping:** Retrieves all applicable IANA timezones.

### 7. 👤 Username & Social Footprint (`osint.username`)
- Concurrent discovery across developer and social platforms including GitHub, GitLab, Reddit, HackerNews, Dev.to, Medium, Keybase, PyPI, DockerHub, Telegram, and Wikipedia.

### 8. 📁 File Metadata & EXIF Analysis (`osint.metadata`)
- **Cryptographic Fingerprints:** Computes MD5, SHA-1, and SHA-256 checksums.
- **Image EXIF & Geolocation:** Extracts camera make, model, exposure settings, and decodes GPS DMS tags into decimal coordinates with instant Google Maps and OpenStreetMap links.
- **PDF Metadata:** Inspects PDF author, creator, producer, and page counts.

---

## 🚀 Quick Start

### Installation

Clone the repository and install dependencies:

```bash
git clone https://github.com/example/osint.git
cd Osint
pip install -e .
```

### Run Tests

Run the comprehensive pytest suite (56 tests covering all modules and CLI):

```bash
pytest
```

---

## 💻 CLI Usage

The toolkit can be executed directly via `python cli.py` or the `osint` command.

### Automated Target Scan (Auto-Detect)

```bash
# Auto-detects target type and runs complete reconnaissance
python cli.py scan example.com
python cli.py scan 8.8.8.8
python cli.py scan admin@target.org
python cli.py scan +14155552671
python cli.py scan torvalds
python cli.py scan evidence.jpg
```

### Specialized Recon Subcommands

```bash
# Domain Reconnaissance
python cli.py domain github.com

# IP Reconnaissance & Port Scan
python cli.py ip 1.1.1.1

# SSL/TLS Certificate Analysis
python cli.py ssl github.com

# Email Intelligence
python cli.py email user@example.com

# Phone Intelligence
python cli.py phone +16502530000

# Social Footprint Search
python cli.py user linustorvalds

# File & EXIF Inspection
python cli.py file sample_photo.jpg

# Interactive Telegram Bot
python cli.py bot
# Or run with custom token
python cli.py bot --token <YOUR_TELEGRAM_BOT_TOKEN>
# Or standalone runner
python bot.py
```

### 🤖 Telegram Reconnaissance Bot

The OSINT Toolkit includes a fully-featured Telegram bot with:
- **Auto-detection:** Send any IP, domain, email, phone number, username, MAC address, or crypto wallet directly to scan it.
- **Photo & Document Analysis:** Send photos to inspect EXIF metadata, camera settings, and extract GPS coordinates (with native Telegram map pins). Upload documents to scan for leaked secrets and compute cryptographic hashes.
- **Commands:** `/scan`, `/domain`, `/ip`, `/ssl`, `/email`, `/phone`, `/user`, `/crypto`, `/mac`, `/web`, and `/report` (which generates and sends a full `.md` report document).

### Exporting Reports

Save structured reconnaissance reports to **JSON** or **Markdown**:

```bash
# Export as Markdown report
python cli.py domain example.com --output report.md

# Export as JSON
python cli.py ip 8.8.8.8 --format json --output ip_report.json
```

### CLI Flags

| Flag | Description |
| --- | --- |
| `--target, -t` | Target to scan (domain, IP, email, phone, username, file) |
| `--output, -o` | File path to save output report (`.json` or `.md`) |
| `--format, -f` | Output format: `text` (default, Rich terminal UI), `json`, or `markdown` |
| `--timeout` | Network timeout in seconds (default: `3.0`) |
| `--quick` | Quick scan mode (skips heavy port scans and subdomain brute-forcing) |
| `--no-color` | Disables ANSI color output for clean piping |
| `--name` | Backward-compatibility greeting flag |

---

## 🐍 Python API Usage

You can also import and use the toolkit inside your own Python scripts and pipelines:

```python
from osint import OsintScanner, TargetType, ReportExporter

# Initialize scanner
scanner = OsintScanner(timeout=3.0)

# 1. Automatic target scanning
result = scanner.scan("github.com")
print(f"Detected: {result.target_type.value}")
print(f"Duration: {result.duration_seconds}s")

# 2. Convert to JSON or Markdown
json_output = ReportExporter.to_json(result)
markdown_report = ReportExporter.to_markdown(result)

# 3. Targeted modular scans
email_res = scanner.email_recon.scan("user@protonmail.com")
print("Disposable:", email_res.is_disposable)
print("Provider:", email_res.identified_provider)

phone_res = scanner.phone_recon.scan("+16502530000")
print("Carrier:", phone_res.carrier)
print("Location:", phone_res.location)
```

---

## 📁 Project Architecture

```
Osint/
├── osint/                    # Core Python Package
│   ├── __init__.py           # Package exports & version
│   ├── classifier.py         # Target auto-detection (regex, heuristics, IP/domain/phone/file)
│   ├── domain.py             # DNS resolver, SPF/DMARC analysis, HTTP headers, subdomains
│   ├── ip.py                 # IP scope, reverse DNS, port scanner, ASN/WHOIS
│   ├── ssl_recon.py          # TLS handshake, DER parsing, validity, SAN discovery
│   ├── email_recon.py        # Syntax validation, disposable email detection, Gravatar lookup
│   ├── phone_recon.py        # E.164 normalization, carrier, geocoding, timezone
│   ├── username.py           # Multi-platform social & developer presence checker
│   ├── metadata.py           # Hash calculation, EXIF extraction, GPS decimal conversion
│   ├── scanner.py            # Orchestrator coordinating full multi-module scans
│   └── reporter.py           # Rich terminal UI, JSON & Markdown exporters
├── tests/                    # Comprehensive Test Suite
│   ├── test_classifier.py
│   ├── test_domain.py
│   ├── test_ip.py
│   ├── test_ssl.py
│   ├── test_email.py
│   ├── test_phone.py
│   ├── test_username.py
│   ├── test_metadata.py
│   ├── test_scanner.py
│   └── test_reporter.py
├── cli.py                    # Command-line interface with subcommand & flag support
├── test_cli.py               # Integration and legacy backward-compatibility test suite
├── pyproject.toml            # Package specification and pytest configuration
└── README.md                 # Project documentation
```

---

## 🐾 Animal Tinder (Paws & Matches)

Animal Tinder connects furry, feathery, and scaly companions for playdates, cuddle sessions, and forever rescue adoptions!

### ✨ Features
- **Swipe Deck:** Swipe Right (Like ❤️), Swipe Left (Pass ✕), Swipe Up (Super Like ⭐), and Rewind (⏪).
- **12+ Distinct Species Personalities:** Dogs, Cats, Capybaras, Otters, Rabbits, Raccoons, Parrots, Hedgehogs, Ferrets, and Ducks.
- **Dynamic Compatibility & Matching Engine:** Tailored compatibility scoring with high-probability matches on Super Likes.
- **In-Character AI/Persona Chat:** Conversational responses with species-specific quirks, sounds, and behavioral reactions.
- **Shelter & Adoption Integration:** Direct rescue badges and shelter support.
- **Modern Interactive Web UI:** Full FastAPI web application with card gestures, confetti match celebrations, and instant chat.
- **Rich Terminal CLI:** Terminal UI with ASCII art cards, trait progress meters, interactive swiping, and terminal messaging.

### 🚀 Running Animal Tinder

**Launch Interactive Terminal Swiping:**
```bash
python tinder_cli.py swipe
# or via main cli:
python cli.py tinder swipe
```

**Launch Web Application (FastAPI):**
```bash
python app.py
# or
python cli.py tinder web --port 8000
# Then open: http://127.0.0.1:8000
```

**Inspect Catalog and Stats:**
```bash
python tinder_cli.py list
python tinder_cli.py stats
```

