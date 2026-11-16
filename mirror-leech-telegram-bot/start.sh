#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
source mltbenv/bin/activate
# Existing credentials are mounted explicitly by Compose; do not overwrite them.
if [ -s rclone.conf ]; then
    mkdir -p /root/.config/rclone
    install -m 600 rclone.conf /root/.config/rclone/rclone.conf
fi
mkdir -p /storage/downloads /storage/jellyfin /storage/permanent /storage/tmp
if [ -d downloads ] && [ ! -L downloads ]; then
    # Never recursively remove an existing directory during bootstrap.
    rmdir downloads 2>/dev/null || { echo 'downloads contains files; migrate it to /storage/downloads first' >&2; exit 1; }
fi
ln -sfn /storage/downloads downloads
# Updates are explicit image rebuilds so startup cannot silently replace tested code.
exec python3 -m bot
