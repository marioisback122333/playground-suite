# Mirror-leech operation on small Linux Docker hosts

The supported deployment is the supplied Docker Compose stack on Linux, including
Codespaces. Source paths are resolved from the checkout; download storage defaults
to `/storage/downloads` inside Docker. `DOWNLOAD_DIR` overrides it for other layouts.
Provider binaries, platform architecture, external APIs, accounts and network
policies still determine which features work. This is not a promise of universal
provider compatibility or a measured increase in network throughput.

## Resource limits

The task queue defaults to 3 total tasks, 1 download and 2 uploads. The total limit
is now enforced even when an individual direction has spare capacity. Download
admission checks advertised file size plus a 2 GB disk reserve. Unknown sizes and
archive expansion still require monitoring. Existing configurations keep their
chosen reserve, including the previous 5 GB default.

aria2 defaults to 4 backend transfers, 8 connections/splits per file, a 32 MB disk
cache, bounded retries and localhost-only RPC. These replace the previous 1,000
backend-transfer limit and avoid unbounded resource use; they do not bypass
provider rate limits. Telegram transmission settings are unchanged.

Compose accepts `ARIA2_CONNECTIONS` (1–16), `ARIA2_CONCURRENT_DOWNLOADS` (1–64),
`ARIA2_DISK_CACHE_MB` (1–1024), and `ARIA2_FETCH_TRACKERS` (default false). The optional
tracker list has a 3-second connection timeout and 8-second total timeout. Magnet
links can still use their own trackers and DHT without that list. Raise limits
only after checking CPU, memory and disk use in your actual workload.

## Restart and credentials

Startup pauses existing backend transfers and preserves partial files by default.
It does not automatically reconstruct every in-flight upload or standalone task;
persistent batch queues handle their supported recovery. `CLEAN_DOWNLOADS_ON_START`
is an explicit opt-in to destructive cleanup. `/cleanup` remains a deliberate
operation. Startup will not silently replace tested code from an upstream repo or
recursively erase a nonempty download directory to create a symlink.

An explicitly configured bot token takes precedence over a legacy token file.
Environment variables retain highest priority. Credentials are mounted separately
from the image. Account directories use owner-only permissions; network requests
changed in this audit now validate TLS. If a provider presents a broken certificate,
fix its certificate/CA configuration rather than disabling verification globally.
Dangerous code/shell commands remain disabled unless the owner explicitly enables
`ENABLE_DANGEROUS_COMMANDS`.

## Validation and remaining limits

Resource-policy tests cover total queue limits, disk budgets, preserving files on
restart and token-file precedence. Existing persistent-queue tests pass when run
in their supported dependency environment. Some legacy tests mutate shared module
mocks and cannot safely be combined in one process without isolation.

The isolated container smoke test starts real backends, transfers a local file
through aria2 RPC, compares its SHA-256 hash and checks the effective limits. No
real Telegram upload, cloud-provider transfer or public torrent is used for this
check. Live container readiness is checked separately after deployment.

The image runs trusted download tools as root, and the media stack uses host
networking for existing localhost integrations. Keep backend ports private. A
future non-root/bridge-network conversion needs integration testing across all
provider tools. Existing direct Jellyfin database administration and provider-
specific workarounds warrant a separate review before multi-user/public hosting.
