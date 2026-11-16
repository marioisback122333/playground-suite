"""
Inline Keyboard layouts and interactive UI elements for VibeCoder Telegram Bot.
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from typing import List, Dict, Any

def main_menu_keyboard(has_active_services: bool = False) -> InlineKeyboardMarkup:
    keyboard = []
    if has_active_services:
        keyboard.append([
            InlineKeyboardButton("🛑 STOP RUNNING SERVICES", callback_data="menu_stop_center")
        ])

    keyboard.append([InlineKeyboardButton("🛡 Suite Manager", callback_data="mgr:home")])
    keyboard.extend([
        [
            InlineKeyboardButton("🚀 Vibe Coding", callback_data="vibe_help"),
            InlineKeyboardButton("🤖 Switch Engine", callback_data="menu_engines")
        ],
        [
            InlineKeyboardButton("📂 Projects", callback_data="menu_projects"),
            InlineKeyboardButton("➕ New Project", callback_data="menu_new_project")
        ],
        [
            InlineKeyboardButton("🌐 Host & Tunnels", callback_data="menu_tunnels"),
            InlineKeyboardButton("🤖 Run & Supervise Bots", callback_data="menu_bots")
        ],
        [
            InlineKeyboardButton("📊 Git & Diff", callback_data="menu_git"),
            InlineKeyboardButton("🧪 Run Tests", callback_data="action_run_tests")
        ],
        [
            InlineKeyboardButton("💻 Shell Runner", callback_data="menu_shell"),
            InlineKeyboardButton("📦 Backup & Migrate", callback_data="menu_backup")
        ],
        [
            InlineKeyboardButton("🧠 Self-Improvement", callback_data="menu_memory"),
            InlineKeyboardButton("📊 Credits & Usage", callback_data="menu_usage")
        ],
        [
            InlineKeyboardButton("🔐 Auth & Accounts", callback_data="menu_auth"),
            InlineKeyboardButton("⏹ Stop Controls", callback_data="menu_stop_center")
        ]
    ])
    return InlineKeyboardMarkup(keyboard)

def engine_selection_keyboard(engines: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    keyboard = []
    for eng in engines:
        mark = "✅ " if eng["is_active"] else "   "
        btn_text = f"{mark}{eng['name']} - {eng['description'][:25]}"
        keyboard.append([InlineKeyboardButton(btn_text, callback_data=f"set_engine:{eng['id']}")])

    keyboard.append([
        InlineKeyboardButton("📊 Credits & Usage", callback_data="menu_usage"),
        InlineKeyboardButton("🏠 Main Dashboard", callback_data="menu_dashboard")
    ])
    return InlineKeyboardMarkup(keyboard)

def usage_menu_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("🔄 Refresh Usage", callback_data="menu_usage"),
            InlineKeyboardButton("🤖 Switch Engine", callback_data="menu_engines")
        ],
        [
            InlineKeyboardButton("🧹 Clean Session Memory", callback_data="session_reset"),
            InlineKeyboardButton("🏠 Main Dashboard", callback_data="menu_dashboard")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def project_selection_keyboard(projects: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    keyboard = []
    for idx, p in enumerate(projects[:8]):
        mark = "✅ " if p["is_active"] else "   "
        btn_text = f"{mark}{p['name']} ({p['branch']})"
        keyboard.append([InlineKeyboardButton(btn_text, callback_data=f"select_proj:{idx}")])

    keyboard.append([
        InlineKeyboardButton("➕ New Project", callback_data="menu_new_project"),
        InlineKeyboardButton("🔗 Clone Repo", callback_data="menu_clone_repo")
    ])
    keyboard.append([InlineKeyboardButton("🏠 Back to Dashboard", callback_data="menu_dashboard")])
    return InlineKeyboardMarkup(keyboard)

def template_selection_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("🐍 Python FastAPI", callback_data="new_tmpl:python"),
            InlineKeyboardButton("⚡ CLI Tool", callback_data="new_tmpl:cli")
        ],
        [
            InlineKeyboardButton("📄 Empty Project", callback_data="new_tmpl:blank")
        ],
        [
            InlineKeyboardButton("🏠 Back to Dashboard", callback_data="menu_dashboard")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def vibe_result_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("📝 View Diff", callback_data="git_view_diff"),
            InlineKeyboardButton("✅ Commit Changes", callback_data="git_commit_quick")
        ],
        [
            InlineKeyboardButton("🧪 Run Tests", callback_data="action_run_tests"),
            InlineKeyboardButton("🌐 Host App", callback_data="menu_tunnels")
        ],
        [
            InlineKeyboardButton("🧹 New Session", callback_data="session_reset"),
            InlineKeyboardButton("🏠 Main Dashboard", callback_data="menu_dashboard")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def tunnels_menu_keyboard(tunnels: List[Dict[str, Any]], ports: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    keyboard = []

    # 1. Active tunnels (links to open in browser + stop buttons)
    if tunnels:
        for t in tunnels:
            p = t["port"]
            svc = t.get("service") or f"Port {p}"
            keyboard.append([
                InlineKeyboardButton(f"🌐 Open {p} ({svc[:16]}) ↗", url=t["url"]),
                InlineKeyboardButton(f"⏹ Stop {p}", callback_data=f"tunnel_stop:{p}")
            ])

    # 2. Detected listening dev ports to quick-tunnel (limit to top 4 relevant dev ports)
    un_tunneled = [p for p in ports if not p.get("is_tunneled")]
    if un_tunneled:
        port_buttons = []
        for p in un_tunneled[:4]:
            port_num = p["port"]
            pname = p.get("process") or "App"
            if len(pname) > 16:
                pname = pname[:14] + ".."
            port_buttons.append(InlineKeyboardButton(f"⚡ Host {port_num} ({pname})", callback_data=f"tunnel_start:{port_num}"))
        for i in range(0, len(port_buttons), 2):
            keyboard.append(port_buttons[i:i+2])

    # 3. Action rows
    keyboard.append([
        InlineKeyboardButton("🚀 Auto-Serve Active Project", callback_data="tunnel_serve_project"),
        InlineKeyboardButton("➕ Host Custom Port", callback_data="tunnel_custom_prompt")
    ])
    keyboard.append([
        InlineKeyboardButton("🔄 Refresh Status", callback_data="menu_tunnels"),
        InlineKeyboardButton("🏠 Main Dashboard", callback_data="menu_dashboard")
    ])

    return InlineKeyboardMarkup(keyboard)

def git_menu_keyboard(has_changes: bool = True) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("📝 View Diff", callback_data="git_view_diff"),
            InlineKeyboardButton("✅ Commit All", callback_data="git_commit_quick")
        ],
        [
            InlineKeyboardButton("⬇️ Git Pull (Update)", callback_data="git_pull"),
            InlineKeyboardButton("⬆️ Git Push", callback_data="git_push")
        ],
        [
            InlineKeyboardButton("🐙 GitHub Publish", callback_data="git_publish"),
            InlineKeyboardButton("⏪ Revert to HEAD", callback_data="git_revert_confirm")
        ],
        [
            InlineKeyboardButton("🔄 Refresh Status", callback_data="menu_git"),
            InlineKeyboardButton("🏠 Dashboard", callback_data="menu_dashboard")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def backup_menu_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("🔐 Encrypted Migration Instructions", callback_data="backup_send_doc"),
        ],
        [
            InlineKeyboardButton("🏠 Main Dashboard", callback_data="menu_dashboard")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def confirm_revert_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("⚠️ YES, Revert All Changes", callback_data="git_do_revert"),
            InlineKeyboardButton("❌ Cancel", callback_data="menu_git")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def auth_menu_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("🐙 Login Copilot (Device Code)", callback_data="auth_copilot_device")
        ],
        [
            InlineKeyboardButton("🐙 Enter Copilot Token / PAT", callback_data="auth_copilot_token_prompt"),
            InlineKeyboardButton("🧠 Replace Gemini Auth", callback_data="auth_gemini_prompt")
        ],
        [
            InlineKeyboardButton("⚡ Replace OpenRouter Key", callback_data="auth_openrouter_prompt"),
            InlineKeyboardButton("🔄 Refresh Status", callback_data="menu_auth")
        ],
        [
            InlineKeyboardButton("🏠 Main Dashboard", callback_data="menu_dashboard")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def copilot_device_keyboard(verification_url: str) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("🌐 Open GitHub Authorization Page", url=verification_url)
        ],
        [
            InlineKeyboardButton("🔄 Check Authorization", callback_data="menu_auth"),
            InlineKeyboardButton("❌ Cancel", callback_data="menu_auth")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def bots_menu_keyboard(bots: List[Dict[str, Any]], candidates: List[str]) -> InlineKeyboardMarkup:
    keyboard = []

    # 1. Active running bots
    for b in bots:
        b_id = b["id"]
        b_name = b["name"][:18]
        if b.get("status") == "RUNNING":
            keyboard.append([
                InlineKeyboardButton(f"📜 Logs ({b_name})", callback_data=f"bot_logs:{b_id}"),
                InlineKeyboardButton("⏹ Stop", callback_data=f"bot_stop:{b_id}"),
                InlineKeyboardButton("🔄 Restart", callback_data=f"bot_restart:{b_id}")
            ])
        else:
            keyboard.append([
                InlineKeyboardButton(f"▶️ Start ({b_name})", callback_data=f"bot_restart:{b_id}"),
                InlineKeyboardButton("📜 Logs", callback_data=f"bot_logs:{b_id}")
            ])

    # 2. Runnable candidate scripts in active project
    if candidates:
        cand_buttons = []
        for c in candidates[:6]:
            cand_buttons.append(InlineKeyboardButton(f"▶️ Run {c}", callback_data=f"bot_run:{c}"))
        for i in range(0, len(cand_buttons), 2):
            keyboard.append(cand_buttons[i:i+2])

    # 3. Actions
    keyboard.append([
        InlineKeyboardButton("🔄 Refresh Status", callback_data="menu_bots"),
        InlineKeyboardButton("🏠 Main Dashboard", callback_data="menu_dashboard")
    ])
    return InlineKeyboardMarkup(keyboard)

def bot_logs_keyboard(bot_id: str, is_running: bool = True) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("🔄 Refresh Logs", callback_data=f"bot_logs:{bot_id}"),
            InlineKeyboardButton("⏹ Stop Bot" if is_running else "▶️ Start Bot",
                                 callback_data=f"bot_stop:{bot_id}" if is_running else f"bot_restart:{bot_id}")
        ],
        [
            InlineKeyboardButton("🤖 Bots Dashboard", callback_data="menu_bots"),
            InlineKeyboardButton("🏠 Main Dashboard", callback_data="menu_dashboard")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def bot_running_card_keyboard(bot_id: str) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("📜 View Logs", callback_data=f"bot_logs:{bot_id}"),
            InlineKeyboardButton("⏹ Stop Bot", callback_data=f"bot_stop:{bot_id}"),
            InlineKeyboardButton("🔄 Restart", callback_data=f"bot_restart:{bot_id}")
        ],
        [
            InlineKeyboardButton("🤖 Bots Dashboard", callback_data="menu_bots"),
            InlineKeyboardButton("🏠 Main Dashboard", callback_data="menu_dashboard")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def self_improvement_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("📜 View Learned Rules", callback_data="memory_view_rules"),
            InlineKeyboardButton("🧬 Run Self-Evolver", callback_data="memory_run_evolve")
        ],
        [
            InlineKeyboardButton("➕ Add Custom Rule", callback_data="memory_add_rule"),
            InlineKeyboardButton("🧹 Optimize Memory", callback_data="memory_optimize")
        ],
        [
            InlineKeyboardButton("🏠 Main Dashboard", callback_data="menu_dashboard")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def rules_list_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("🧬 Run Self-Evolver", callback_data="memory_run_evolve"),
            InlineKeyboardButton("➕ Add Rule", callback_data="memory_add_rule")
        ],
        [
            InlineKeyboardButton("🧹 Prune Low Confidence", callback_data="memory_optimize"),
            InlineKeyboardButton("🔙 Back to Memory", callback_data="menu_memory")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)



