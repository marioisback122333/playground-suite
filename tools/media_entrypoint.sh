#!/usr/bin/env bash
set -euo pipefail
cd /app
rm -f /tmp/suite-bot-ready
mkdir -p qBittorrent/config sabnzbd
if [ ! -s qBittorrent/config/qBittorrent.conf ]; then
    cat > qBittorrent/config/qBittorrent.conf <<'CONFIG'
[Preferences]
WebUI\Address=127.0.0.1
WebUI\Port=8090
WebUI\LocalHostAuth=false
WebUI\CSRFProtection=false
WebUI\HostHeaderValidation=false
[BitTorrent]
Session\DefaultSavePath=/storage/downloads
CONFIG
fi
if [ ! -s sabnzbd/SABnzbd.ini ]; then
    cat > sabnzbd/SABnzbd.ini <<'CONFIG'
[misc]
host = 127.0.0.1
port = 8070
api_key = mltb
nzb_key = mltb
download_dir = /storage/tmp
complete_dir = /storage/downloads
CONFIG
fi
exec bash start.sh
