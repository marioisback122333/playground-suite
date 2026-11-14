"""
HTML Message formatting and UI presentation for VibeCoder Telegram Bot.
Safe escaping prevents Telegram Markdown/HTML parse errors.
"""

import html
from typing import Dict, Any, Optional, List
from vibecoder.core.engines.base import EngineResult
from vibecoder.core.test_runner import TestReport
from vibecoder.config import CODESPACE_NAME

def escape(text: Any) -> str:
    """Safely escape text for Telegram HTML mode."""
    if text is None:
        return ""
    return html.escape(str(text))

def test_status_label(report: TestReport) -> str:
    return {
        "unverified": "⚪ Unverified",
        "syntax_only": "🟡 Syntax checked only",
        "passed": "✅ Passed",
        "failed": "❌ Failed",
    }[report.status]

def format_dashboard(project: Dict[str, Any], engine_name: str, git_st: Dict[str, Any]) -> str:
    p_name = escape(project.get("name", "None"))
    branch = escape(git_st.get("branch", "none"))
    st_summary = escape(git_st.get("summary", "Clean"))
    eng_esc = escape(engine_name)
    cs_name = escape(CODESPACE_NAME)

    status_icon = "🟢" if git_st.get("clean", True) else "🟡"
    files_count = project.get("files_count", 0)

    msg = (
        "✨ <b>𝗩𝗜𝗕𝗘 𝗖𝗢𝗗𝗘𝗥 • 𝗔𝘂𝘁𝗼𝗻𝗼𝗺𝗼𝘂𝘀 𝗦𝘁𝘂𝗱𝗶𝗼</b>\n"
        "─────────────────────────────\n"
        f"📂 <b>Active Project:</b> <code>{p_name}</code>\n"
        f"🌿 <b>Git Branch:</b> <code>{branch}</code> {status_icon}\n"
        f"📊 <b>Worktree:</b> {st_summary}\n"
        f"📁 <b>Files:</b> {files_count} files in project\n"
        f"🤖 <b>AI Engine:</b> <b>{eng_esc}</b>\n"
        f"🛰 <b>Codespace:</b> <code>{cs_name}</code> 🟢\n"
        "─────────────────────────────\n"
        "💡 <i>Send any message or prompt to vibe code autonomously!</i>\n"
        "<i>Tap buttons below to switch projects, engines, or git actions.</i>"
    )
    return msg

def format_vibe_result(res: EngineResult) -> str:
    status_icon = "✅" if res.success else "❌"
    title = "𝗩𝗶𝗯𝗲 𝗖𝗼𝗱𝗶𝗻𝗴 𝗖𝗼𝗺𝗽𝗹𝗲𝘁𝗲!" if res.success else "𝗩𝗶𝗯𝗲 𝗖𝗼𝗱𝗶𝗻𝗴 𝗙𝗮𝗶𝗹𝗲𝗱"
    eng_esc = escape(res.engine)
    dur = round(res.duration, 1)

    parts = [
        f"{status_icon} <b>{title}</b>\n"
        "─────────────────────────────\n"
        f"🤖 <b>Model:</b> <code>{eng_esc}</code>\n"
        f"⏱ <b>Duration:</b> <code>{dur}s</code>\n"
    ]

    if res.output:
        summary_out = res.output.strip()
        if len(summary_out) > 600:
            summary_out = summary_out[:600] + "..."
        parts.append(f"📋 <b>What Was Accomplished:</b>\n<i>{escape(summary_out)}</i>\n")

    if res.modified_files:
        files_str = "\n".join(f"• <code>{escape(f)}</code>" for f in res.modified_files[:8])
        if len(res.modified_files) > 8:
            files_str += f"\n<i>...and {len(res.modified_files) - 8} more</i>"
        parts.append(f"📝 <b>Modified Files ({len(res.modified_files)}):</b>\n{files_str}\n")
    else:
        parts.append("📝 <b>Modified Files:</b> No file changes detected.\n")

    if res.diff_stat:
        parts.append(f"📊 <b>Git Changes:</b>\n<pre>{escape(res.diff_stat[:350])}</pre>\n")

    if res.test_report:
        t_icon = test_status_label(res.test_report)
        parts.append(
            f"🧪 <b>Automated Tests ({escape(res.test_report.runner)}):</b> {t_icon}\n"
            f"<i>{escape(res.test_report.summary)}</i>\n"
        )

    if res.executed_commands:
        cmds_str = "\n".join(res.executed_commands[-5:])
        parts.append(f"💻 <b>Executed Commands:</b>\n<pre>{escape(cmds_str)}</pre>\n")

    if getattr(res, "tokens_saved", 0) > 0:
        parts.append(f"⚡ <b>Token Compaction:</b> Saved ~{res.tokens_saved:,} tokens\n")

    if getattr(res, "lessons_applied", None):
        rules_str = "\n".join(f"• <i>[{escape(getattr(l, 'category', 'rule'))}]</i> {escape(getattr(l, 'rule', str(l))[:65])}..." for l in res.lessons_applied[:3])
        parts.append(f"🧠 <b>Memory Rules Applied:</b>\n{rules_str}\n")

    if getattr(res, "reflection_report", None) and getattr(res.reflection_report, "new_lessons_learned", None):
        new_rules_str = "\n".join(f"• <b>New Rule:</b> {escape(l.rule[:70])}..." for l in res.reflection_report.new_lessons_learned[:2])
        parts.append(f"💡 <b>Self-Learned Reflection:</b>\n{new_rules_str}\n")

    if res.error:
        parts.append(f"⚠️ <b>Failure Diagnosis:</b>\n<pre>{escape(res.error[:800])}</pre>\n")
        parts.append("💡 <i>Tip: Tap /engines to switch engines or inspect with /test.</i>\n")
    elif not res.success and not res.modified_files:
        parts.append("⚠️ <b>Notice:</b> The AI engine completed reasoning but did not make code edits.\n")
        parts.append("💡 <i>Tip: Tap /engines to switch engines or be more explicit in your request.</i>\n")

    parts.append("─────────────────────────────\n👇 <i>What would you like to do next?</i>")
    return "\n".join(parts)

def format_diff_view(diff_text: str, project_name: str) -> str:
    escaped_diff = escape(diff_text[:3500])
    return (
        f"📝 <b>Git Diff • {escape(project_name)}</b>\n"
        "─────────────────────────────\n"
        f"<pre>{escaped_diff}</pre>"
    )

def format_test_report_view(report: TestReport, project_name: str) -> str:
    t_icon = test_status_label(report)
    return (
        f"🧪 <b>Test Execution Report • {escape(project_name)}</b>\n"
        "─────────────────────────────\n"
        f"Runner: <code>{escape(report.runner)}</code>\n"
        f"Status: <b>{t_icon}</b> ({round(report.duration, 2)}s)\n"
        f"Summary: <i>{escape(report.summary)}</i>\n\n"
        "<b>Output Details:</b>\n"
        f"<pre>{escape(report.output[:3000])}</pre>"
    )

def format_backup_info(backup_path: str, size: str) -> str:
    return (
        "📦 <b>Codespace Transport & Backup</b>\n"
        "─────────────────────────────\n"
        f"Current Archive: <code>{escape(backup_path)}</code>\n"
        f"Archive Size: <b>{escape(size)}</b>\n\n"
        "💡 <i>If your Codespace runs out of hours or credits, you can transport this complete workspace to any new Codespace in seconds!</i>"
    )

def format_auth_status(status: Dict[str, Any]) -> str:
    g = status.get("gemini", {})
    c = status.get("copilot", {})
    o = status.get("openrouter", {})

    return (
        "🔐 <b>AI Engines & Authentication Status</b>\n"
        "─────────────────────────────\n"
        f"🧠 <b>Google Antigravity (Gemini 3.8):</b> {g.get('status', 'Unknown')}\n"
        f"<i>{escape(g.get('details', ''))}</i>\n\n"
        f"🐙 <b>GitHub Copilot (Student / Auto):</b> {c.get('status', 'Unknown')}\n"
        f"<i>{escape(c.get('details', ''))}</i>\n\n"
        f"⚡ <b>OpenRouter (Aider):</b> {o.get('status', 'Unknown')}\n"
        f"<i>{escape(o.get('details', ''))}</i>\n"
        "─────────────────────────────\n"
        "💡 <i>If any token expires or credits are exhausted, tap below to re-authenticate or log in directly through Telegram!</i>"
    )

def format_tunnels_view(tunnels: List[Dict[str, Any]], ports: List[Dict[str, Any]], active_project: str) -> str:
    parts = [
        "🌐 <b>𝗖𝗟𝗢𝗨𝗗𝗙𝗟𝗔𝗥𝗘 𝗛𝗢𝗦𝗧𝗜𝗡𝗚 &amp; 𝗧𝗨𝗡𝗡𝗘𝗟𝗦</b>\n"
        "─────────────────────────────\n"
        f"📂 <b>Active Project:</b> <code>{escape(active_project)}</code>\n"
    ]

    if tunnels:
        parts.append(f"🟢 <b>Active Public Tunnels ({len(tunnels)}):</b>")
        for t in tunnels:
            mins, secs = divmod(t.get("uptime", 0), 60)
            parts.append(
                f"• <b>Port {t['port']}</b> ({escape(t.get('service', 'Service'))})\n"
                f"  🔗 <a href=\"{t['url']}\">{escape(t['url'])}</a>\n"
                f"  ⏱ <i>Uptime: {mins}m {secs}s</i>"
            )
        parts.append("")
    else:
        parts.append("⚪ <b>Active Tunnels:</b> No public tunnels currently running.\n")

    if ports:
        un_tunneled = [p for p in ports if not p.get("is_tunneled")]
        if un_tunneled:
            parts.append(f"🔌 <b>Detected Localhost Servers ({len(un_tunneled)}):</b>")
            for p in un_tunneled[:6]:
                parts.append(f"• <b>Port {p['port']}</b>: <code>{escape(p.get('process', 'service'))}</code>")
            parts.append("")

    parts.append(
        "─────────────────────────────\n"
        "💡 <i>Tap any port below to instantly expose it via a free Cloudflare HTTPS tunnel, or tap 'Auto-Serve Project' to run and host your app!</i>"
    )
    return "\n".join(parts)

def format_bots_view(bots: List[Dict[str, Any]], candidates: List[str], project_name: str) -> str:
    lines = [
        "🤖 <b>Continuous Bot & Service Supervisor</b>",
        "─────────────────────────────",
        f"📂 <b>Active Project:</b> <code>{escape(project_name)}</code>\n"
    ]

    if bots:
        lines.append(f"🟢 <b>Managed Bots Running ({len(bots)}):</b>")
        for b in bots:
            st = b.get("status", "STOPPED")
            if st == "RUNNING":
                badge = "🟢 Running"
            elif st == "RESTARTING":
                badge = "🟡 Restarting"
            elif st == "CRASHED":
                badge = "⚠️ Crashed"
            else:
                badge = "⚪ Stopped"

            uptime_s = b.get("uptime_seconds", 0)
            hours, remainder = divmod(uptime_s, 3600)
            mins, secs = divmod(remainder, 60)
            uptime_str = f"{hours:02d}h {mins:02d}m {secs:02d}s" if hours > 0 else f"{mins:02d}m {secs:02d}s"

            lines.append(
                f"• <b>{escape(b['name'])}</b>\n"
                f"  Status: <b>{badge}</b> | PID: <code>{b.get('pid', 'N/A')}</code>\n"
                f"  ⏱ Uptime: <code>{uptime_str}</code> | 🔄 Restarts: <code>{b.get('restarts', 0)}</code>"
            )
        lines.append("")
    else:
        lines.append("⚪ <b>Managed Bots:</b> No background bots currently running.\n")

    if candidates:
        lines.append(f"🎯 <b>Detected Python Scripts in {escape(project_name)}:</b>")
        for c in candidates[:6]:
            lines.append(f"• <code>{escape(c)}</code>")
        lines.append("")

    lines.append(
        "─────────────────────────────\n"
        "💡 <i>Tap any script below to launch it continuously. The supervisor keeps it running 24/7 with crash self-healing until you explicitly tap Stop!</i>"
    )
    return "\n".join(lines)

def format_bot_logs(bot_name: str, logs: str) -> str:
    escaped_logs = escape(logs[-3500:]) if logs else "<i>No logs recorded yet.</i>"
    return (
        f"📜 <b>Live Bot Logs • {escape(bot_name)}</b>\n"
        "─────────────────────────────\n"
        f"<pre>{escaped_logs}</pre>\n"
        "─────────────────────────────\n"
        "💡 <i>Logs update continuously. Tap Refresh Logs to view latest output.</i>"
    )

def format_self_improvement_dashboard(stats: Dict[str, Any], project_name: str) -> str:
    total = stats.get("total_lessons", 0)
    avg_conf = stats.get("avg_confidence", 0.0)
    success_rate = stats.get("success_rate", "N/A")
    total_app = stats.get("total_applications", 0)
    cats = stats.get("categories", {})
    cats_str = ", ".join(f"<b>{k}</b>: {v}" for k, v in cats.items()) if cats else "None"

    return (
        "🧠 <b>𝗩𝗜𝗕𝗘𝗖𝗢𝗗𝗘𝗥 • 𝗦𝗘𝗟𝗙-𝗜𝗠𝗣𝗥𝗢𝗩𝗘𝗠𝗘𝗡𝗧 𝗖𝗘𝗡𝗧𝗘𝗥</b>\n"
        "─────────────────────────────\n"
        f"📂 <b>Active Project:</b> <code>{escape(project_name)}</code>\n"
        f"📚 <b>Total Learned Rules:</b> <code>{total}</code>\n"
        f"🎯 <b>Avg Rule Confidence:</b> <code>{avg_conf * 100:.0f}%</code>\n"
        f"📈 <b>Rule Success Rate:</b> <code>{success_rate}</code>\n"
        f"🔄 <b>Total Memory Applications:</b> <code>{total_app}</code>\n"
        f"🏷 <b>Categories:</b> {cats_str}\n"
        "─────────────────────────────\n"
        "✨ <b>Claude Code & Agentic Architecture Highlights:</b>\n"
        "• <b>Surgical Patcher:</b> Fuzzy block replacement with AST pre-validation\n"
        "• <b>Context Compactor:</b> Sub-frame traceback pruning (saves ~70% tokens)\n"
        "• <b>Self-Reflector:</b> Auto-extracts fix rules from self-healed test runs\n"
        "• <b>Self-Evolver:</b> Autonomous benchmark suite to evaluate & tune heuristics\n"
        "─────────────────────────────\n"
        "💡 <i>Tap 'Run Self-Evolver' to benchmark reasoning, or 'View Learned Rules' to inspect memory.</i>"
    )

def format_rules_view(lessons: List[Any], max_rules: int = 10) -> str:
    lines = [
        "📜 <b>𝗟𝗘𝗔𝗥𝗡𝗘𝗗 𝗠𝗘𝗠𝗢𝗥𝗬 𝗚𝗨𝗜𝗗𝗘𝗟𝗜𝗡𝗘𝗦</b>",
        "─────────────────────────────"
    ]
    if not lessons:
        lines.append("<i>No learned rules stored yet. Run vibe coding to accumulate memory!</i>")
    else:
        for idx, l in enumerate(lessons[:max_rules], start=1):
            rule_text = escape(getattr(l, "rule", str(l)))
            cat = escape(getattr(l, "category", "general").upper())
            conf = int(getattr(l, "confidence", 0.8) * 100)
            src = escape(getattr(l, "source", "auto"))
            lines.append(f"<b>{idx}. [{cat}]</b> ({conf}% conf | {src})\n<i>{rule_text}</i>\n")

        if len(lessons) > max_rules:
            lines.append(f"<i>...and {len(lessons) - max_rules} more rules in memory</i>\n")

    lines.append("─────────────────────────────\n💡 <i>These rules are dynamically injected to guide AI code generation.</i>")
    return "\n".join(lines)

def format_evolution_report(report: Any) -> str:
    lines = [
        "🧬 <b>𝗦𝗘𝗟𝗙-𝗘𝗩𝗢𝗟𝗨𝗧𝗜𝗢𝗡 𝗕𝗘𝗡𝗖𝗛𝗠𝗔𝗥𝗞 𝗥𝗘𝗣𝗢𝗥𝗧</b>",
        "─────────────────────────────",
        f"⏱ <b>Timestamp:</b> <code>{report.timestamp}</code>",
        f"🎯 <b>Pass Rate:</b> <b>{report.pass_rate}</b> ({report.passed_tasks}/{report.total_tasks} passed)",
        f"⚡ <b>Efficiency Score:</b> <b>{report.efficiency_score:.1f} / 100</b>",
        f"⌛ <b>Avg Latency:</b> <code>{report.avg_duration:.3f}s</code>",
        "─────────────────────────────",
        "📋 <b>Benchmark Breakdown:</b>"
    ]
    for tr in report.task_results:
        icon = "✅" if tr.passed else "❌"
        lines.append(f"{icon} <b>{escape(tr.task_name)}</b> ({tr.duration:.3f}s): {escape(tr.details)}")

    if report.new_evolution_rules:
        lines.append("\n🧠 <b>Synthesized Evolution Directives:</b>")
        for nr in report.new_evolution_rules:
            lines.append(f"• <i>{escape(nr)}</i>")

    lines.append("─────────────────────────────\n✨ <i>Self-evolution metrics recorded into experience memory.</i>")
    return "\n".join(lines)


