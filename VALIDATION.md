# Validation record

Verified locally on Linux with Python 3.12 and Node 22-compatible tooling:

- Fresh isolated Python dependency installs for the six Python project environments.
- Dependency consistency and Python source parsing for each Python project.
- Animal frontend dependency installation, production build and seven UI tests.
- Six local web endpoints: archiver (401 without admin login), arcade, link resolver,
  animal API, animal frontend and demo API (200).
- Root regression tests for path boundaries, patch ambiguity, test reporting,
  credential storage, disabled services, process lifecycle, encrypted migration,
  SQLite WAL snapshots, archive traversal rejection and migration menu behavior.
- Archiver rewrite/API/auth tests, forwarder tests, link resolution tests,
  OSINT classifier/animal backend tests and portable arcade tests.
- Media Docker image builds from the clean source copy. Dependency consistency,
  core imports, qBittorrent and SABnzbd readiness pass in an isolated container.
- Actual workspace encrypted backup restored in a different directory; credentials
  and essential project files match. Saved workspace paths are rebased on restore.
- Clean tracked-source scan excludes known saved secrets, credentials, sessions,
  runtime databases and legacy Git histories.

Limitations: no second copy of a live polling bot was started. Telegram `getMe`
accepted the existing VibeCoder/media tokens and rejected the old archiver,
forwarder, link-bot and OSINT tokens. Rejected interfaces are disabled in the
local migration state. Fresh tokens are required to exercise those integrations.
Drive/MEGA/provider transfers, coding-engine account access, real gameplay and
cross-Codespace boot have not been verified end to end. The animal frontend is
still a local demo and is not connected to the animal API.

The CI template can rerun the selected checks once enabled with workflow permission. A passing build
or process check is not evidence that every external account is configured.
