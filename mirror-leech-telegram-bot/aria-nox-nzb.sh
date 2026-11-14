tracker_list=$(curl -Ns https://ngosang.github.io/trackerslist/trackers_all_http.txt | awk '$0' | tr '\n\n' ',')
aria2c --allow-overwrite=true --auto-file-renaming=true --bt-enable-lpd=false --bt-detach-seed-only=true \
       --bt-remove-unselected-file=true --bt-tracker="[$tracker_list]" --bt-max-peers=60 --enable-rpc=true \
       --bt-require-crypto=true --bt-min-crypto-level=arc4 \
       --rpc-max-request-size=1024M --max-connection-per-server=16 --max-concurrent-downloads=1000 --split=16 \
       --seed-ratio=0 --check-integrity=true --continue=true --daemon=true --disk-cache=64M --force-save=true \
       --min-split-size=4M --piece-length=1M --follow-torrent=mem --check-certificate=true --optimize-concurrent-downloads=true \
       --http-accept-gzip=true --max-file-not-found=0 --max-tries=20  --peer-id-prefix=-qB4520- --reuse-uri=true \
       --content-disposition-default-utf8=true --user-agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36" --peer-agent=qBittorrent/4.5.2 --quiet=true \
       --summary-interval=0 --max-upload-limit=1K
rm -f qBittorrent/config/lockfile 2>/dev/null || true
qbittorrent-nox -d --profile="$(pwd)"
sabnzbdplus -f sabnzbd/SABnzbd.ini -s 127.0.0.1:8070 -b 0 -d -c -l 0 --console