# 🏛️ Wayback Website Cloner & Telegram On-Demand Host

A production-grade, asynchronous website archival and hosting engine inspired by the **Internet Archive Wayback Machine**. It completely clones websites with all offline assets (HTML, CSS, JavaScript, Web Fonts, Images, and Media), rewrites links for complete offline fidelity, injects an interactive Wayback Machine snapshot toolbar, and allows **hosting any archived website on-demand directly from Telegram** by selecting the project.

---

## ✨ Features

- **🏛️ Complete Wayback-Fidelity Cloning Engine**:
  - Recursively crawls pages up to configurable depths.
  - Downloads and rewrites all assets: stylesheets, `@import`, `url()` background images, web fonts (`.woff2`, `.ttf`, etc.), scripts, images (`<img>`, `srcset`, `<picture>`), and favicons.
  - Rewrites all internal links to relative local files for 100% offline browsing.
- **🚀 On-Demand Telegram Hosting**:
  - Host any cloned website on-demand via the Telegram Bot!
  - Selecting a project opens its control card with the exclusive **🚀 Host This Site** action.
  - Instantly toggles live web access with a clickable preview link.
- **📦 Instant Telegram Exports**:
  - Send `/projects`, select any snapshot, and download the full `.zip` or self-contained single-file `.html` directly in Telegram.
- **✨ Retro Wayback Machine Banner**:
  - Pinned top archival banner with capture timestamp, original URL, asset counts, and quick actions (toggle pristine raw mode, export zip, or collapse toolbar).
- **💻 Unified Web Dashboard & REST API**:
  - Modern web dashboard to initiate clones, monitor storage, toggle live hosting, and browse snapshots.
- **⚡ Flexible CLI & Concurrency**:
  - Fast asynchronous fetching via `aiohttp` and `asyncio`.

---

## 📁 Project Architecture

```
Websitecloner/
├── app/
│   ├── cloner/
│   │   ├── engine.py         # Asynchronous website scraper & asset downloader
│   │   ├── rewriter.py       # HTML & CSS link rewriting and URL mapper
│   │   ├── banner.py         # Wayback Machine archival banner toolbar
│   │   └── models.py         # Pydantic data models (Snapshot, Asset records)
│   ├── storage/
│   │   └── manager.py        # Snapshot disk manager, metadata & zip creator
│   ├── host/
│   │   └── controller.py     # On-demand hosting controller
│   ├── bot/
│   │   ├── bot.py            # Telegram Bot handlers & conversation flow
│   │   └── keyboards.py      # Telegram inline interactive keyboards
│   ├── web/
│   │   ├── server.py         # FastAPI web server, REST API & archive viewer
│   │   └── templates/        # Web dashboard HTML template
│   └── config.py             # Global configurations & environment variables
├── data/
│   └── snapshots/            # Archived website storage directory
├── tests/                    # 21 unit & integration tests (100% passing)
├── main.py                   # Unified CLI runner (clone, list, host, bot, server)
├── requirements.txt          # Python dependencies
└── .env.example              # Environment variables template
```

---

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Environment (Optional for Telegram Bot)
Copy `.env.example` to `.env` and add your Telegram Bot token:
```bash
cp .env.example .env
```
Edit `.env`:
```ini
TELEGRAM_BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrSTUvwxYZ
PORT=8000
PUBLIC_BASE_URL=http://localhost:8000
```

### 3. Run Web Server and Telegram Bot
```bash
python main.py all
```
Or run individual services:
- **Web Dashboard & API**: `python main.py server`
- **Telegram Bot**: `python main.py bot`

---

## 🤖 Telegram Bot Usage

1. Open your Telegram bot and send `/start`.
2. **Clone a site**: Send any link (e.g., `https://example.com`).
3. **Select depth**:
   - `⚡ Single Page (Fast, Complete Assets)`
   - `🌐 Standard Archive (Depth 1)`
   - `🕷️ Deep Archive (Depth 2)`
4. **Choose your project**:
   - Send `/projects` or click **📁 My Cloned Projects**.
   - Click on your project from the list.
5. **Host the project**:
   - Under the selected project card, click **🚀 Host This Site**.
   - The bot launches the live host and provides the direct clickable link!
   - You can click **🛑 Stop Hosting** at any time to take it offline.
   - Click **📦 Download ZIP** or **📄 Single HTML** to download the archive directly into your Telegram chat.

---

## 🖥️ Command-Line Interface (CLI)

```bash
# Clone a website
python main.py clone https://example.com --depth 1

# List archived snapshot projects
python main.py list

# Host an archived project
python main.py host <project_id>

# Stop hosting an archived project
python main.py unhost <project_id>

# Export project as a zip file
python main.py export-zip <project_id>

# Export project as a single self-contained HTML file
python main.py export-html <project_id>
```

---

## 🧪 Running Unit Tests

Run the full test suite using `pytest`:
```bash
pytest
```
All 21 unit and integration tests verify link rewriting, asset parsing, snapshot storage, archive routing, and Telegram project-selection hosting workflows.
