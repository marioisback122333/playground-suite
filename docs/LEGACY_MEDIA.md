# 🚀 Telegram Mirror-Leech Bot & Jellyfin Streaming Server

### Storage manager configuration

Set `JELLYFIN_API_KEY` in the environment of the process running
`scripts/storage_manager.py` or `scripts/watchdog.sh` to enable automatic library
refresh after cleanup. `JELLYFIN_URL` defaults to `http://localhost:8096`.
The scripts do not load `.env` automatically. If the key is absent, cleanup still
runs and library refresh is skipped. Keys are sent in an authentication header,
not in the request URL. Never commit real keys; rotate any key previously stored
in source control, since removing it from the current file does not erase history.

Complete, self-contained, enterprise-grade cloud mirror/leech system featuring:
- **Telegram Mirror-Leech Bot**: Multi-protocol downloader & uploader (Torrents, MEGA, Google Drive, Direct HTTP/HTTPS, yt-dlp, JDownloader).
- **Jellyfin Media Server**: High-performance streaming media server with zero-config public access via Cloudflare Tunnel and forwarded port 8096.
- **Smart Storage Watchdog**: Automated storage manager running in the background to prevent disk filling, auto-delete temporary files, and restart containers if needed.
- **Smart Preview & Selective Downloader**: Visual file & folder browser for MEGA and Google Drive with interactive buttons to download specific files or folders.
- **Unified Keyword Search**: Instant account-wide and folder-wide keyword search across Google Drive (`/filesearch`) and MEGA (`/megasearch`).

---

## 🆘 Disaster Recovery & New Codespace Setup

If your GitHub Codespace expires, is deleted, or gets banned, this repository contains **everything** needed to restore the entire stack in under 2 minutes.

### Option A: Launch Directly in GitHub Codespaces (One-Click)
1. Go to this private repository on GitHub:
   ```
   https://github.com/mysterioussoul-level/mirror-leech-telegram-bot-backup
   (or https://github.com/mysterioussoul-level/playground)
   ```
2. Click the green **Code** button -> **Codespaces** tab -> **Create codespace on main**.
3. GitHub Codespaces will launch and automatically execute `.devcontainer/devcontainer.json` which runs `setup_codespace.sh`.
4. Your Telegram bot, Jellyfin server, and Cloudflare tunnel will be online automatically!

---

### Option B: Download as ZIP & Restore Anywhere
1. On GitHub, click **Code** -> **Download ZIP**.
2. Unpack the ZIP file into any folder or fresh Linux server / Codespace:
   ```bash
   unzip playground-main.zip -d my-workspace
   cd my-workspace/playground-main
   ```
3. Run the bootstrap script:
   ```bash
   bash setup_codespace.sh
   ```
4. The script will:
   - Verify Docker and host dependencies.
   - Install `cloudflared` for the public Jellyfin tunnel.
   - Set up all storage directories (`storage/downloads`, `storage/jellyfin`, `storage/permanent`, `storage/tmp`) with proper permissions.
   - Link configs and credentials (`config.py`, `rclone.conf`, `token.pickle`, `credentials.json`).
   - Launch Docker Compose containers in the background.
   - Start the Watchdog daemon.
   - Print the live status, Jellyfin streaming URL, and bot status.

---

### 🔑 Multi-Codespace & Fork Setup (Conflict-Free Token Architecture)
If you fork this repository or run multiple Codespaces simultaneously:
1. Each Codespace must use a different `BOT_TOKEN` to avoid Telegram `409 Conflict: terminated by other getUpdates request` collisions.
2. To change the token at any time without git conflicts when syncing upstream updates:
   ```bash
   ./set_token.sh <NEW_BOT_TOKEN> [OWNER_ID]
   ```
   Or run `./set_token.sh` interactively.
3. The script saves your credentials into untracked `storage/bot_token.txt` and `.env`.
4. When new features or bugfixes are pulled with `git pull upstream main`, `config.py` is safely updated without overwriting your unique token!

---

## 📋 Available Telegram Commands Reference

### 🔍 Preview & File Selection
| Command | Description |
| :--- | :--- |
| `/preview <url> [keyword]` | Interactive MEGA or Google Drive file/folder browser with thumbnails and selective download buttons. |
| `/megapreview <url>` | Preview MEGA shared folder or file. |
| `/gdpreview <url>` | Preview Google Drive shared folder or file. |
| `/filesearch <keyword>` | Search Google Drive files by keyword with 1-click Leech, JD Leech, Mirror, or Stream. |
| `/megasearch <keyword>` | Search your connected MEGA account (via rclone) by keyword with 1-click actions. |
| `/megasearch <url> <keyword>` | Search inside a specific shared MEGA folder. |

### ☁️ MEGA & Google Drive Management
| Command | Description |
| :--- | :--- |
| `/megaset <email> <password>` | Authenticate your MEGA account for direct cloud mirroring (auto-deletes credentials message). |
| `/megastatus` | View connected MEGA account status and storage quota. |
| `/megamirror <link>` | Mirror any link or file directly to your connected MEGA storage. |
| `/drivestatus` | View connected Google Drive account status and storage quota. |
| `/driveset <folder_id>` | Change default Google Drive target upload folder. |
| `/gdmirror <link>` | Mirror any link or file directly to Google Drive. |

### 🎬 Jellyfin Media Streaming
| Command | Description |
| :--- | :--- |
| `/jellyfin` (or `/jf`) | View live Jellyfin streaming link, server status, rescan library, and clean cache. |
| `/jfleech <link>` | Leech file to Telegram AND auto-save into Jellyfin media library. |
| `/jfmirror <link>` | Download directly into Jellyfin media library without Telegram upload. |
| Tag `#jellyfin` | Add `#jellyfin` to any `/leech` or `/mirror` command to save to Jellyfin. |

### 📥 Downloading & Mirroring
| Command | Description |
| :--- | :--- |
| `/leech <link>` | Download and upload to Telegram (MEGA links auto-route to JDownloader). |
| `/mirror <link>` | Download and mirror to Google Drive (default) or specified remote. |
| `/jdleech <link>` | Leech to Telegram using JDownloader. |
| `/jdmirror <link>` | Mirror using JDownloader. |
| `/ytdl <link>` | Download audio/video using yt-dlp. |
| `/ytdlleech <link>` | Leech YouTube or streaming video to Telegram using yt-dlp. |
| `/status` | View status of active downloads, uploads, and queue. |
| `/cancel <gid>` | Cancel a specific running task. |
| `/tip <link>` | Get domain tips, best commands, and download recommendations. |

---

## 🏗️ Architecture Overview

```
playground/
├── .devcontainer/
│   └── devcontainer.json       # Auto-starts setup script and forwards port 8096
├── setup_codespace.sh          # One-click bootstrap script for fresh environments
├── README.md                   # System documentation & recovery guide
├── scripts/
│   ├── watchdog.sh             # Background watchdog daemon (health, tunnel, cleanup)
│   ├── storage_manager.py      # Storage policy engine (cleans temp, enforces thresholds)
│   └── auto_delete.sh          # Cleans files older than 30 minutes in storage/tmp
├── storage/                    # Persistent storage root
│   ├── downloads/              # Active task downloads
│   ├── jellyfin/               # Jellyfin media library
│   ├── permanent/              # Files marked permanent
│   └── tmp/                    # Short-lived temporary files
├── jellyfin/
│   └── config/                 # Jellyfin server database, users, libraries
└── mirror-leech-telegram-bot/  # Bot application repository
    ├── bot/                    # Python bot core & custom modules
    ├── Dockerfile              # Container definition
    ├── docker-compose.yml      # Service orchestration (bot, jellyfin, bgutil)
    ├── config.py               # Bot tokens & API credentials
    ├── token.pickle            # Google Drive OAuth token
    ├── rclone.conf             # Google Drive & MEGA rclone configs
    ├── credentials.json        # Google Drive API secrets
    ├── cookies.txt             # YouTube / yt-dlp cookies
    └── start.sh                # Container entrypoint & credential sync
```

---

## 🔒 Security & Privacy Notice

This repository contains operational configuration files (`config.py`, `token.pickle`, `rclone.conf`, `credentials.json`) designed for **private backup only**.
- Keeping the repository private is better than publishing it, but it is not a complete security boundary: repository collaborators, GitHub account compromise, Codespace access, forks, old commits, logs, and accidental exposure can still reveal credentials.
- Treat every credential committed here as a secret, enable GitHub 2FA, review repository collaborators/tokens, and rotate credentials if the repository is ever shared or exposed.
- If transferring to another account or server, ensure the destination repository is private.

## Personal backup and retention

The watchdog cleans only disposable downloads and temporary files when storage is
full. It never automatically deletes `storage/jellyfin` or `storage/permanent`.

Create a local backup of configuration, service state, Jellyfin metadata, and
permanent media with:

```bash
bash scripts/backup_state.sh
```

Backups are verified with `tar` before being reported as successful, written with
restrictive permissions to `storage/backups` by default, retained for 14 days, and
excluded from Git. For safer recovery, place them on a different disk:

```bash
BACKUP_DIR=/path/to/private/backup bash scripts/backup_state.sh
```

The bot also exposes `/backup` to Owner/Sudo users. Shell and Python execution
commands are disabled by default through `ENABLE_DANGEROUS_COMMANDS = False`;
enable that setting only when you intentionally need `/shell`, `/exec`, or
`/aexec`.

Downloads are automatically refused when free space falls below
`MIN_FREE_SPACE_GB` (5 GB by default). Change this value in your private
configuration if your storage size is different.

The bot records recent task outcomes in `storage/history.jsonl` and exposes
`/history` for a quick view of completed and failed tasks. It stores names,
sizes, timestamps, and truncated errors, not source URLs or credentials.
