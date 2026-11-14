#!/bin/bash
# ==============================================================================
# Auto-start and management script for mirror-leech-telegram-bot
# Runs the bot inside Docker when the Codespace starts or when SSH connects.
# ==============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BOT_DIR="$SCRIPT_DIR"
WORKSPACE_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SCRIPTS_DIR="$WORKSPACE_ROOT/scripts"
LOG_FILE="/tmp/mltb-autostart.log"
LOCK_FILE="/tmp/mltb-autostart.lock"
CONTAINER_NAME="mirror-leech-bot"

mkdir -p /tmp
touch "$LOG_FILE"

if [ -n "$CODESPACE_NAME" ]; then
    echo "https://${CODESPACE_NAME}-8096.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-app.github.dev}" > "$BOT_DIR/jellyfin_url.txt"
fi

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" >> "$LOG_FILE"
}

is_running() {
    local name="$1"
    docker ps --filter "name=^/${name}$" --filter "status=running" --format "{{.ID}}" 2>/dev/null | grep -q .
}

is_existing() {
    local name="$1"
    docker ps -a --filter "name=^/${name}$" --format "{{.ID}}" 2>/dev/null | grep -q .
}

wait_for_docker() {
    local max_wait=40
    local waited=0
    while ! docker info &>/dev/null; do
        if [ "$waited" -ge "$max_wait" ]; then
            log "ERROR: Docker daemon failed to become ready after ${max_wait}s"
            echo "❌ Docker daemon not ready after ${max_wait}s. Please check Docker service." >&2
            return 1
        fi
        sleep 2
        waited=$((waited + 2))
    done
    return 0
}

start_storage_watchdog() {
    if ! pgrep -f "[w]atchdog.sh" >/dev/null; then
        if [ -f "$SCRIPTS_DIR/watchdog.sh" ]; then
            setsid -f "$SCRIPTS_DIR/watchdog.sh" >/dev/null 2>&1
            log "Storage watchdog started in background."
        fi
    fi
}

start_services() {
    start_storage_watchdog
    cd "$BOT_DIR" || {
        log "ERROR: Cannot cd into ${BOT_DIR}"
        echo "❌ Directory not found: ${BOT_DIR}" >&2
        return 1
    }

    local bot_ok=0
    local jellyfin_ok=0

    if is_running "mirror-leech-bot"; then
        bot_ok=1
    fi
    if is_running "jellyfin"; then
        jellyfin_ok=1
    fi

    if [ "$bot_ok" -eq 1 ] && [ "$jellyfin_ok" -eq 1 ]; then
        log "All services (mirror-leech-bot, jellyfin) are already running."
        echo "✅ mirror-leech-bot is running."
        echo "✅ jellyfin is running."
        return 0
    fi

    log "Starting services with docker compose up -d..."
    echo "🚀 Starting mirror-leech-bot & jellyfin..."
    docker compose up -d >> "$LOG_FILE" 2>&1

    sleep 3
    if is_running "mirror-leech-bot" && is_running "jellyfin"; then
        log "Services started successfully!"
        echo "✅ mirror-leech-telegram-bot is running!"
        echo "✅ jellyfin media server is running!"
        # Ensure public visibility for port 8096 in background
        if [ -n "$CODESPACE_NAME" ]; then
            gh codespace ports visibility 8096:public -c "$CODESPACE_NAME" >/dev/null 2>&1 &
        fi
        return 0
    else
        log "WARNING: One or more containers failed to start. Logs:"
        docker compose ps >> "$LOG_FILE" 2>&1
        echo "⚠️  Check service status with 'mltb-status' or 'docker compose ps'" >&2
        return 1
    fi
}

stop_services() {
    log "Stopping all services..."
    echo "🛑 Stopping mirror-leech-bot and jellyfin..."
    cd "$BOT_DIR" || exit 1
    docker compose stop >> "$LOG_FILE" 2>&1
    echo "Done."
}

restart_services() {
    log "Restarting all services..."
    echo "🔄 Restarting mirror-leech-bot and jellyfin..."
    cd "$BOT_DIR" || exit 1
    docker compose restart >> "$LOG_FILE" 2>&1
    sleep 2
    if is_running "mirror-leech-bot" && is_running "jellyfin"; then
        echo "✅ Services restarted successfully!"
    else
        echo "⚠️  Some services failed to restart. Check: docker compose ps" >&2
    fi
}

rebuild_services() {
    log "Rebuilding and starting all services..."
    echo "🔨 Rebuilding and starting services (this may take a minute)..."
    cd "$BOT_DIR" || exit 1
    docker compose down >> "$LOG_FILE" 2>&1
    docker compose up --build -d >> "$LOG_FILE" 2>&1
    sleep 3
    if is_running "mirror-leech-bot" && is_running "jellyfin"; then
        echo "✅ Services rebuilt and started successfully!"
    else
        echo "❌ Rebuild/start failed. Check: docker compose logs" >&2
    fi
}

show_status() {
    echo "=================================================="
    echo "           WORKSPACE SERVICES STATUS              "
    echo "=================================================="
    if is_running "mirror-leech-bot"; then
        echo -e "🤖 mirror-leech-bot: \033[1;32mRUNNING\033[0m"
    elif is_existing "mirror-leech-bot"; then
        echo -e "🤖 mirror-leech-bot: \033[1;33mSTOPPED\033[0m"
    else
        echo -e "🤖 mirror-leech-bot: \033[1;31mNOT FOUND\033[0m"
    fi

    if is_running "jellyfin"; then
        echo -e "🎬 jellyfin server:   \033[1;32mRUNNING\033[0m (Port 8096)"
        if [ -n "$CODESPACE_NAME" ]; then
            echo -e "🌐 Jellyfin URL:     \033[1;36mhttps://${CODESPACE_NAME}-8096.app.github.dev\033[0m"
        else
            echo -e "🌐 Jellyfin URL:     \033[1;36mhttp://localhost:8096\033[0m"
        fi
    elif is_existing "jellyfin"; then
        echo -e "🎬 jellyfin server:   \033[1;33mSTOPPED\033[0m"
    else
        echo -e "🎬 jellyfin server:   \033[1;31mNOT FOUND\033[0m"
    fi
    echo "=================================================="
}

# --- Parse arguments ---
ACTION="start"
case "$1" in
    stop)
        ACTION="stop"
        ;;
    restart)
        ACTION="restart"
        ;;
    rebuild|--rebuild)
        ACTION="rebuild"
        ;;
    status|--status)
        ACTION="status"
        ;;
    start|"")
        ACTION="start"
        ;;
    *)
        echo "Usage: $0 [start|stop|restart|rebuild|status]"
        exit 1
        ;;
esac

# For status check, no need for lock or docker wait if docker is down
if [ "$ACTION" = "status" ]; then
    show_status
    exit $?
fi

# Acquire file lock to prevent concurrent starts
exec 200>"$LOCK_FILE"
if ! flock -n 200; then
    log "Another instance of autostart.sh is currently running. Waiting..."
    flock -w 60 200 || {
        log "ERROR: Timed out waiting for lock."
        exit 1
    }
fi

wait_for_docker || exit 1

case "$ACTION" in
    start)
        start_services
        ;;
    stop)
        stop_services
        ;;
    restart)
        restart_services
        ;;
    rebuild)
        rebuild_services
        ;;
esac

