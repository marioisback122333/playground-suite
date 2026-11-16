# Playground Suite: setup and Codespace migration

[![Create Codespace](https://github.com/codespaces/badge.svg)](https://codespaces.new/marioisback122333/playground-suite)

Stop the old Codespace in GitHub, then click **Create Codespace** above. Dependencies
install and configured services start automatically. Open apps from the **Ports**
panel; no terminal commands are needed. Saved credentials are imported from the
repository-scoped `PLAYGROUND_SUITE_BOOTSTRAP` Codespaces secret. Expired bot
interfaces stay disabled. This transfers committed code and saved configuration;
media files, Telegram sessions, and runtime databases still use the encrypted
migration archive. Changes made later must be committed and pushed using the
Source Control interface before opening another Codespace.


Requires Linux, Python 3.12+, Node 22+, Docker Compose v2 and OpenSSL. The supplied
Codespace configuration installs these tools. Ports are private by default.

## One setup command

```bash
./setup.sh setup --start
```

This prompts for each service's credentials, keeps the saved value when you press
Enter, installs Python dependencies into separate virtual environments, builds the
React frontend and media image, then starts services. Missing required credentials
are reported and that service is skipped. A rejected Telegram token is an error;
replace it with `./setup.sh configure SERVICE`. Rejected interfaces are recorded
as disabled in `.suite/disabled.json`; entering a replacement token re-enables them. Bot tokens must be different for
each polling bot. Rejected tokens must be replaced before those Telegram services
can start; web services can be started independently. Stop the old Codespace before reusing its tokens in a new one.

Credentials are stored in `.suite/credentials.json` with mode 600 and are never
included in Git. On the first run in an existing workspace, the tool imports local
`.env` files, the media bot's Python constants, and forwarder configuration without
executing the old Python config. `--non-interactive` keeps saved/imported values.
To replace a value, run `configure SERVICE`; input is hidden. The tool can also
read per-service environment overrides such as `VIBECODER_VIBE_BOT_TOKEN` or
`FORWARDER_TELEGRAM_API_ID`.

The archiver dashboard uses username `admin`; its generated `ADMIN_PASSWORD` is
in the private credentials file. Archived sites remain shareable; keep their port
private unless you intend to share them. No public tunnel is created automatically.

```bash
./setup.sh list
./setup.sh check                  # dependency, Python syntax, frontend build checks
./setup.sh status
./setup.sh start archiver links-web
./setup.sh stop archiver links-web
```

Logs live in `.suite/SERVICE.log`. Process status and syntax checks do not prove
Telegram, Drive, MEGA, or other account integrations work. Optional CLI coding
engines (Aider/Copilot/Antigravity) need separate installation and account login;
the installer does not claim they are available. OSINT CLI: use
`projects/Osint/.venv/bin/python projects/Osint/cli.py --help`.

| Service | Local port | Purpose |
|---|---:|---|
| vibecoder | — | Coding control bot |
| archiver | 8101 | Website archive dashboard/API |
| archiver-bot | — | Archive Telegram interface |
| forwarder | — | Telegram message forwarding |
| links-web | 8103 | Link resolver web/API |
| links-bot | — | Link resolver Telegram interface |
| osint-bot | — | OSINT Telegram interface and CLI dependencies |
| media | 8096 | Mirror/leech bot and Jellyfin |

## Move to another Codespace

1. Stop suite services (`./setup.sh stop`) and stop any legacy watchdogs/bots before
   migration. The new tool manages only processes it started. Pending downloads
   and transcodes should be allowed to finish or stopped first. Do not run the
   same bot token in two Codespaces.
2. Create an encrypted backup and remember its passphrase:

   ```bash
   ./setup.sh backup /tmp/playground-migration.enc
   # Optional: also include saved media (needs substantially more disk space).
   ./setup.sh backup /tmp/playground-with-media.enc --include-media
   ```

3. Download the `.enc` file to your computer, create a Codespace from this private
   repository, then upload it to the new Codespace.
4. Restore before starting services:

   ```bash
   ./setup.sh restore /tmp/playground-migration.enc --overwrite
   ./setup.sh setup --non-interactive
   ./setup.sh check
   ./setup.sh start
   ```

`--overwrite` replaces existing files; use it only in the new or stopped workspace.
The backup includes local source, credentials, session files, service configuration,
queue state, and a consistent SQLite snapshot of each database. Default backups
exclude saved media; `--include-media` includes `storage/jellyfin` and
`storage/permanent`. Both modes exclude active downloads, caches, dependencies,
Git histories, old backups, PID files and logs. Docker named volumes, external
account storage, and credentials outside the workspace are not backed up.

Restoration also rebases saved project and queue paths to the new workspace root.

The archive uses AES-256-CBC, PBKDF2 and a separate HMAC-SHA256 integrity check.
Wrong passphrases or tampering are rejected before extraction, and archive paths
cannot escape the destination. Keep backups outside Git. SQLite snapshots are
consistent individually; stopping services is necessary for cross-service state
consistency. The backup is not a replacement for verifying provider account access.

## Existing credentials and security

Some old credentials may have expired. The startup preflight checks a configured
Telegram token using `getMe` and stops on rejection without printing the token.
It does not verify every optional provider account. Rotate any credentials that
were previously committed: the new source-only repository does not erase secrets
from the original repository's history.

The media stack uses host networking to preserve its localhost service integrations.
Stop the previous media stack first. Jellyfin is bound to loopback. The new Compose
project does not replace the old running containers automatically. Media runtime
state stays on disk/container volumes as configured; back up before rebuilding.

Legacy scripts are retained in the original workspace. In the clean repository,
`install.sh`, `setup_codespace.sh`, and `transport.sh` delegate to the suite command.

## Publish the prepared repository

If the Codespace integration token cannot create repositories, run
`./publish_repo.sh` from the clean source repository. It opens GitHub device login
when needed, uses that explicit account to create a private `playground-suite`
repository, and pushes the committed source. It refuses to replace an existing
remote or publish uncommitted changes. The original workspace has a Git history
containing credentials; publish the prepared clean repository instead.

CI configuration is supplied at `ci/suite.yml`. Activating GitHub Actions requires
placing it in `.github/workflows/` with an account/token that has workflow permission.

## Recover from a downloaded ZIP (no terminal commands)

Download **Code → Download ZIP** and keep it somewhere outside the Codespace.
The ZIP contains source code and `.devcontainer` configuration, but no saved secrets,
media, sessions, or databases. Save the encrypted `.enc` backup and its passphrase
separately as well; repository secrets are lost if the repository is deleted.

To use the ZIP on a computer, install Docker and VS Code with the Dev Containers
extension, extract the ZIP, open its folder, and select **Reopen in Container**.
Dependencies install and services start automatically. To recreate a GitHub
Codespace, upload the extracted source (including `.devcontainer`) to a new private
repository, then choose **Code → Codespaces → Create codespace**.

If the original repository's Codespaces secret is unavailable, web apps can still
start. To recover your saved configuration, use **Terminal → Run Task → Suite:
Restore backup and start** in a fresh workspace. Choose the encrypted backup path
and enter its passphrase when prompted. This overwrites matching files, so use it
on the fresh destination before editing or running bots. You do not need to type
commands. The archive excludes media unless it was created with `--include-media`.

On subsequent Codespace starts, services are started again. Startup records failed
services in `.suite/startup-report.json`; expired bot interfaces stay disabled.
The `.suite/legacy-media.json` compatibility file is local to the old workspace
and is excluded from new migration backups.

## Owner-only operations manager

Open the VibeCoder bot, send `/manager`, or choose **Suite Manager** on its dashboard.
The manager has service cards with process uptime, confirmed start/stop actions,
credential replacement, recent redacted log downloads (last 64 KB), and a SQLite
access/action audit. Only the configured owner's private chat is accepted. The
audit records requests through this manager, including denied access; it is not
an all-app visitor tracker or a tamper-proof security log. Host administrators can
still access local state. It does not offer arbitrary shell commands.

Choose **Credentials → field**, then send the new value as text or a small UTF-8
text file within two minutes. Saving requires successful deletion of the original
Telegram message. `/cancel` discards pending input. Telegram deletion cannot erase
notifications, screenshots or previously copied content. Values are not displayed
or written into the manager audit. Tokens are verified and duplicate bot tokens
are rejected. Restart the target service to apply changes. Owner ID changes and
restarting the control bot itself require local tasks. Local credential updates
are included in encrypted backups; they do not automatically update the GitHub
Codespaces bootstrap secret.

For a separate control bot, run `setup.sh configure manager` locally to supply a
unique BotFather token and owner ID. Otherwise the built-in VibeCoder manager is
ready without a second token. A separately configured manager is included in
Codespace automatic startup. Manager logs and audits are in `.suite/` and excluded
from Git. Redaction is best-effort; review exported logs before sharing.

Selected projects: VibeCoder (with manager), Mirror-Leech, Jellyfin, Websitecloner, Bypass Link Bot, Googletransfer and OSINT. The independent demo, arcade and animal matching projects were removed.

Websitecloner now opens toolbar-free previews by default. Runtime resources using original root paths (such as MathJax bundles) are routed into the referring snapshot. The original content is not stripped of formatting syntax. Existing captures can benefit when viewed through the running archiver; a ZIP still needs every runtime asset downloaded before it can work fully offline. Browser applications requiring live APIs or login cannot be guaranteed identical offline.

Temporary Cloudflare access can be started manually with
`python tools/temporary_web.py start` and stopped with
`python tools/temporary_web.py stop` (requires `cloudflared`). The password-gated
links last at most one hour and are not enabled automatically. The gateway
preserves the public browser origin so dynamic snapshot resources such as
MathJax resolve correctly. Username is `admin`; the password is kept in the
private `.suite/temporary-web-password.txt` file.

Mirror-leech resource tuning, restart behavior and audit limitations are documented in [MIRROR_LEECH_OPERATIONS.md](MIRROR_LEECH_OPERATIONS.md).

### Paste a link to choose an action

In an authorized mirror-leech bot chat, paste an HTTP(S) URL, `www` link or magnet
link without a command. Clickable text links and URLs in captions are supported.
The bot displays up to five unique link cards per message. Each card offers
provider-specific actions plus mirroring to the configured default destination.
Examples include Drive preview/clone/count, video/audio downloads, torrent file
selection, gallery download, Telegram upload and Jellyfin storage. These are
supported choices, not a guarantee that every URL/provider is downloadable;
accounts, credentials, subscription limits and provider restrictions still apply.

Pasting does not start a transfer. Only the original sender can use the card in
its original chat; menus expire after 15 minutes and transfer choices are consumed
once. Commands retain their existing behavior. `/tip <url>` or replying `/tip` to
a link is available as an explicit alternative.

Generic pasted web links also offer **Download video from page**. This invokes the existing yt-dlp extractor and format selection instead of treating an HTML page as a direct file. Supported public HTML5 video extraction was verified using a CC0 sample; authentication, DRM and unsupported provider layouts remain limitations.
