#!/usr/bin/env bash
# ==============================================================================
# Telegram Bot Token Switcher & Credential Manager
#
# Allows instantly changing the BOT_TOKEN (and optional OWNER_ID) without
# touching git-tracked files or causing merge conflicts during git pull.
#
# Usage:
#   ./set_token.sh
#   ./set_token.sh <NEW_BOT_TOKEN>
#   ./set_token.sh <NEW_BOT_TOKEN> <OWNER_ID>
# ==============================================================================

set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE_ROOT="$SCRIPT_DIR"
STORAGE_DIR="$WORKSPACE_ROOT/storage"
BOT_DIR="$WORKSPACE_ROOT/mirror-leech-telegram-bot"
TOKEN_FILE="$STORAGE_DIR/bot_token.txt"
ENV_FILE="$WORKSPACE_ROOT/.env"
BOT_ENV_FILE="$BOT_DIR/.env"

COLOR_GREEN="\033[1;32m"
COLOR_CYAN="\033[1;36m"
COLOR_YELLOW="\033[1;33m"
COLOR_RED="\033[1;31m"
COLOR_RESET="\033[0m"

mkdir -p "$STORAGE_DIR"

NEW_TOKEN="${1:-}"
NEW_OWNER_ID="${2:-}"

if [ -z "$NEW_TOKEN" ]; then
    echo -e "${COLOR_CYAN}╔══════════════════════════════════════════════════════════════════════════╗${COLOR_RESET}"
    echo -e "${COLOR_CYAN}║             🔑 TELEGRAM BOT TOKEN CONFIGURATION UTILITY                  ║${COLOR_RESET}"
    echo -e "${COLOR_CYAN}╚══════════════════════════════════════════════════════════════════════════╝${COLOR_RESET}"
    echo ""
    
    CURR_TOKEN=""
    if [ -f "$TOKEN_FILE" ]; then
        CURR_TOKEN=$(cat "$TOKEN_FILE" 2>/dev/null | tr -d '[:space:]' || true)
    fi
    if [ -z "$CURR_TOKEN" ] && [ -f "$BOT_DIR/config.py" ]; then
        CURR_TOKEN=$(grep -E '^\s*BOT_TOKEN\s*=' "$BOT_DIR/config.py" 2>/dev/null | sed -E 's/^\s*BOT_TOKEN\s*=\s*["\x27](.*)["\x27]/\1/' || true)
    fi

    if [ -n "$CURR_TOKEN" ]; then
        MASKED="${CURR_TOKEN:0:8}...${CURR_TOKEN: -5}"
        echo -e "Current Active Token: ${COLOR_YELLOW}${MASKED}${COLOR_RESET}"
    else
        echo -e "Current Active Token: ${COLOR_YELLOW}[None / Unset]${COLOR_RESET}"
    fi
    echo ""

    read -p "Enter new Telegram BOT_TOKEN (from @BotFather): " NEW_TOKEN
    NEW_TOKEN=$(echo "$NEW_TOKEN" | tr -d '[:space:]')

    if [ -z "$NEW_TOKEN" ]; then
        echo -e "${COLOR_YELLOW}[WARNING] No token entered. Operation cancelled.${COLOR_RESET}"
        exit 0
    fi

    read -p "Enter OWNER_ID (press Enter to keep current): " NEW_OWNER_ID
    NEW_OWNER_ID=$(echo "$NEW_OWNER_ID" | tr -d '[:space:]')
fi

# Validate token format (<id>:<hash>)
if [[ ! "$NEW_TOKEN" =~ ^[0-9]+:[a-zA-Z0-9_-]{30,}$ ]]; then
    echo -e "${COLOR_YELLOW}[WARNING] '${NEW_TOKEN}' does not match standard Telegram bot token format (<digits>:<alphanumeric>). Saving anyway...${COLOR_RESET}"
fi

# 1. Save to dedicated storage/bot_token.txt (git-ignored, zero merge conflict)
echo "$NEW_TOKEN" > "$TOKEN_FILE"
chmod 600 "$TOKEN_FILE" 2>/dev/null || true

# 2. Update .env files
update_env_var() {
    local key="$1"
    local val="$2"
    local file="$3"
    touch "$file"
    if grep -q "^${key}=" "$file" 2>/dev/null; then
        sed -i "s|^${key}=.*|${key}=\"${val}\"|" "$file"
    else
        echo "${key}=\"${val}\"" >> "$file"
    fi
}

update_env_var "BOT_TOKEN" "$NEW_TOKEN" "$ENV_FILE"
update_env_var "BOT_TOKEN" "$NEW_TOKEN" "$BOT_ENV_FILE"

if [ -n "$NEW_OWNER_ID" ]; then
    update_env_var "OWNER_ID" "$NEW_OWNER_ID" "$ENV_FILE"
    update_env_var "OWNER_ID" "$NEW_OWNER_ID" "$BOT_ENV_FILE"
fi

echo -e "${COLOR_GREEN}[SUCCESS] Saved BOT_TOKEN to storage/bot_token.txt and .env${COLOR_RESET}"

# 3. Restart bot container if running
CONTAINER="mirror-leech-bot"
if docker ps --format '{{.Names}}' 2>/dev/null | grep -q "^${CONTAINER}$"; then
    echo -e "${COLOR_CYAN}[INFO] Restarting ${CONTAINER} container to apply changes...${COLOR_RESET}"
    docker restart "$CONTAINER" >/dev/null 2>&1 || true
    sleep 3
    if docker ps --format '{{.Names}}' 2>/dev/null | grep -q "^${CONTAINER}$"; then
        echo -e "${COLOR_GREEN}[SUCCESS] ${CONTAINER} restarted successfully with new token!${COLOR_RESET}"
    else
        echo -e "${COLOR_YELLOW}[WARNING] Container is starting up. Check logs with: docker logs -f ${CONTAINER}${COLOR_RESET}"
    fi
else
    echo -e "${COLOR_CYAN}[INFO] Bot container is not currently running. It will use the new token when started.${COLOR_RESET}"
fi

echo ""
echo -e "${COLOR_GREEN}======================================================================${COLOR_RESET}"
echo -e " Token configuration complete!"
echo -e " Your secret token is stored safely in untracked files:"
echo -e "   • storage/bot_token.txt"
echo -e "   • .env"
echo -e " You can now run ${COLOR_CYAN}git pull${COLOR_RESET} anytime without conflicts!"
echo -e "${COLOR_GREEN}======================================================================${COLOR_RESET}"
