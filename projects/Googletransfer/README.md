# 📨 Telegram Message Forwarder Bot

An autonomous Telegram Message Forwarder and Broadcaster with **In-Bot UI Login**, **"Send as Myself Only"** mode for private/anti-bot groups, duration-based interval broadcasting, and 24/7 keep-alive supervision.

---

## 🤖 Using the Telegram Forwarder Bot (@Testwala1Bot)

### 1. In-Bot UI Login (Send as Myself in Anti-Bot Groups)
You can log in either **directly in the Telegram bot chat UI** or via terminal:

* **Option A: In-Bot Chat UI Login (Easiest)**:
  Open [@Testwala1Bot](https://t.me/Testwala1Bot) on Telegram and send:
  ```text
  /login
  ```
  The bot will ask for your phone number and verification code directly in the chat. Once entered, your user account is authenticated and the mode automatically switches to **Send as Myself Only**!

* **Option B: Terminal CLI Login**:
  ```bash
  python login.py
  ```
  Follow the prompts to enter phone number, code, and optional 2FA password.

* **Result**: All forwards and broadcasts will now be sent **directly from YOUR personal user account**, completely bypassing all anti-bot restrictions and private group bans!

---

### 2. Launching the Telegram Bot Controller (24/7 Keep-Alive)
Run with the built-in auto-restart supervisor and HTTP uptime health server:
```bash
bash run_bot.sh
# Or directly:
python keep_alive.py
```
* **Keep-Alive Features**:
  * Auto-restarts the bot process if it encounters network drops or exceptions.
  * Runs a background HTTP server on port 8080 (`/` and `/healthz`) for UptimeRobot, cron jobs, or container keep-alive.
  * Auto-detects your user account: if logged in, messages to targets are dispatched via **your user account**!

---

### 3. Telegram Bot Commands

Open [@Testwala1Bot](https://t.me/Testwala1Bot) on Telegram and use the commands:

| Command | Description |
| :--- | :--- |
| `/start` | View welcome instructions and all command shortcuts |
| `/login` | Interactive login directly inside the Telegram chat |
| `/cancel` | Cancel an in-progress login |
| `/logout` | Log out your personal account |
| `/sender [myself\|bot\|auto]` | Toggle sender identity (`/sender myself` forces sending as yourself only) |
| `/mygroups` | List all groups your account is in with their numeric IDs |
| `/addtarget <chat_id>` | Add a group or channel ID to target list (e.g., `-1001234567890`) |
| `/removetarget <chat_id>` | Remove group from target list |
| `/targets` | View all configured target group IDs |
| `/source <channel_id>` | Set source channel to forward from |
| `/interval <minutes>` | Set sending frequency in minutes (e.g. `/interval 10`) |
| `/mode [forward\|copy]` | Toggle between official Forward or clean Copy |
| `/forward` (or `/fprward`) | Start the wizard: send/forward the message, then enter the interval in minutes |
| Send `0` or `now` for the interval | Send the selected message once immediately |
| Send a positive interval such as `5` | Start forwarding immediately, then repeat every 5 minutes |
| `/forward_last` | Forward the latest message from the source channel right now |
| `/startforwarder` | Start automated periodic forwarding loop |
| `/stop` or `/stopforwarder` | Stop automated forwarding loop |
| `/status` | View current forwarding status, active sender identity, interval, and targets |
| `/loginhelp` | Detailed guide for groups where bots are prohibited |

---

## 📁 Repository Structure

* [`telegram_forwarder.py`](file:///workspaces/playground/projects/Googletransfer/telegram_forwarder.py): Core message forwarding and interval execution engine.
* [`bot_controller.py`](file:///workspaces/playground/projects/Googletransfer/bot_controller.py): Telegram Bot command interface with in-chat UI login and group management.
* [`forwarder_config.py`](file:///workspaces/playground/projects/Googletransfer/forwarder_config.py): Configuration parser, chat ID normalizer, and settings persistence.
* [`keep_alive.py`](file:///workspaces/playground/projects/Googletransfer/keep_alive.py): 24/7 process supervisor with auto-restart and HTTP uptime health check server.
* [`login.py`](file:///workspaces/playground/projects/Googletransfer/login.py): Standalone terminal login utility.
* [`test_telegram_forwarder.py`](file:///workspaces/playground/projects/Googletransfer/test_telegram_forwarder.py): Unit test suite for message forwarder and bot controller.

---

## 🧪 Running Unit Tests

```bash
pytest -v
```
