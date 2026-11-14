source mltbenv/bin/activate
cp /app/host/token.pickle /app/token.pickle 2>/dev/null || true
cp /app/host/rclone.conf /app/rclone.conf 2>/dev/null || true
mkdir -p /root/.config/rclone 2>/dev/null || true
cp /app/host/rclone.conf /root/.config/rclone/rclone.conf 2>/dev/null || true
mkdir -p /storage/downloads /storage/jellyfin /storage/permanent /storage/tmp 2>/dev/null || true
if [ -d "/storage" ] && [ ! -L "/app/downloads" ]; then
    rm -rf /app/downloads
    ln -sfn /storage/downloads /app/downloads
fi
python3 update.py
python3 -m bot
