#!/usr/bin/env bash
set -euo pipefail
# Keep resource use bounded on small hosts; tune without editing source.
CONNECTIONS="${ARIA2_CONNECTIONS:-8}"
CONCURRENT="${ARIA2_CONCURRENT_DOWNLOADS:-4}"
DISK_CACHE="${ARIA2_DISK_CACHE_MB:-32}"
for value in "$CONNECTIONS" "$CONCURRENT" "$DISK_CACHE"; do
    [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo 'Invalid aria2 resource setting' >&2; exit 2; }
done
(( CONNECTIONS <= 16 && CONCURRENT <= 64 && DISK_CACHE <= 1024 )) || {
    echo 'aria2 resource setting exceeds supported safe range' >&2; exit 2;
}
tracker_list=""
if [[ "${ARIA2_FETCH_TRACKERS:-false}" == "true" ]]; then
    tracker_list="$(curl -fsS --connect-timeout 3 --max-time 8 https://ngosang.github.io/trackerslist/trackers_all_http.txt | awk 'NF' | paste -sd, -)" || tracker_list=""
fi
aria2c --allow-overwrite=true --auto-file-renaming=true --bt-enable-lpd=false --bt-detach-seed-only=true \
    --bt-remove-unselected-file=true --bt-tracker="$tracker_list" --bt-max-peers=60 --enable-rpc=true \
    --rpc-listen-all=false --bt-require-crypto=true --bt-min-crypto-level=arc4 \
    --rpc-max-request-size=16M --max-connection-per-server="$CONNECTIONS" --max-concurrent-downloads="$CONCURRENT" --split="$CONNECTIONS" \
    --seed-ratio=0 --check-integrity=true --continue=true --daemon=true --disk-cache="${DISK_CACHE}M" --force-save=true \
    --min-split-size=4M --piece-length=1M --follow-torrent=mem --check-certificate=true --optimize-concurrent-downloads=true \
    --http-accept-gzip=true --max-file-not-found=3 --max-tries=5 --retry-wait=3 \
    --content-disposition-default-utf8=true --quiet=true --summary-interval=0 --max-upload-limit=1K
rm -f qBittorrent/config/lockfile
qbittorrent-nox -d --profile="$(pwd)"
sabnzbdplus -f sabnzbd/SABnzbd.ini -s 127.0.0.1:8070 -b 0 -d -c -l 0 --console
