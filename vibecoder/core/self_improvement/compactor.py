"""
Context Compactor & Token Optimizer.
Inspired by Claude Code's conversation compaction and context pruning protocols.
Keeps LLM context dense, eliminates noisy stack frames, and minimizes token latency.
"""

import re
from typing import List, Dict, Any, Optional

ANSI_ESCAPE_REGEX = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")

class ContextCompactor:
    """Provides high-density token compression for traces, diffs, and conversational history."""

    @staticmethod
    def strip_ansi(text: str) -> str:
        """Removes all terminal ANSI escape formatting codes."""
        if not text:
            return ""
        return ANSI_ESCAPE_REGEX.sub("", text)

    def compress_traceback(self, raw_trace: str, max_lines: int = 25) -> str:
        """
        Extracts high-signal traceback lines: user code frames, failing assertions,
        and final exception messages, filtering out internal framework noise.
        """
        clean = self.strip_ansi(raw_trace).strip()
        if not clean:
            return ""

        lines = clean.splitlines()
        if len(lines) <= max_lines:
            return clean

        # Noise patterns to prune (standard library, pytest internal runners)
        ignored_patterns = [
            "/pytest/",
            "/pluggy/",
            "/site-packages/_pytest/",
            "asyncio/base_events.py",
            "asyncio/runners.py",
            "lib/python3.",
            "importlib._bootstrap"
        ]

        signal_lines = []
        is_traceback_active = False

        for line in lines:
            if "Traceback (most recent call last):" in line:
                is_traceback_active = True
                signal_lines.append(line)
                continue

            # Check if this frame is internal framework noise
            if is_traceback_active and any(ign in line for ign in ignored_patterns):
                continue

            # Always capture errors, failures, assertion lines, and file references
            if any(marker in line for marker in ["File ", "Error:", "FAILED ", "assert ", "def test_", "Exception:", "KeyError:", "ValueError:"]):
                signal_lines.append(line)
            elif is_traceback_active and (line.strip().startswith("> ") or line.strip().startswith("E ")):
                signal_lines.append(line)
            elif not is_traceback_active and len(signal_lines) < max_lines:
                signal_lines.append(line)

        # Ensure we always keep the last 5 lines (usually the root cause error)
        tail_lines = lines[-5:]
        for tl in tail_lines:
            if tl not in signal_lines:
                signal_lines.append(tl)

        if len(signal_lines) > max_lines:
            # Keep top 10 and bottom 15
            res = signal_lines[:10] + ["... [pruned intermediate frames for token efficiency] ..."] + signal_lines[-15:]
            return "\n".join(res)

        return "\n".join(signal_lines)

    def prune_terminal_output(self, stdout: str, max_lines: int = 35) -> str:
        """Prunes long terminal outputs (e.g. test suites with 100s of passing lines)."""
        clean = self.strip_ansi(stdout).strip()
        if not clean:
            return ""

        lines = clean.splitlines()
        if len(lines) <= max_lines:
            return clean

        # Keep initial commands/header
        head = lines[:8]
        # Keep tail summary
        tail = lines[-15:]
        # Filter middle for errors or warnings
        middle_signal = [
            l for l in lines[8:-15]
            if any(k in l.lower() for k in ["failed", "error", "warning", "exception", "assert", "fail"])
        ][:12]

        result = head
        result.append(f"... [{len(lines) - len(head) - len(tail) - len(middle_signal)} lines pruned for efficiency] ...")
        result.extend(middle_signal)
        result.extend(tail)
        return "\n".join(result)

    def compress_diff(self, diff_text: str, max_lines: int = 50) -> str:
        """Summarizes lengthy git diffs to preserve prompt context."""
        clean = self.strip_ansi(diff_text).strip()
        lines = clean.splitlines()
        if len(lines) <= max_lines:
            return clean

        # Keep diff headers (diff --git, +++, ---, @@) and select changes
        compressed = []
        for line in lines:
            if line.startswith(("diff --git", "+++", "---", "@@")):
                compressed.append(line)
            elif line.startswith(("+", "-")) and len(compressed) < max_lines - 5:
                compressed.append(line)

        compressed.append(f"\n... [diff truncated: {len(lines)} total lines changed] ...")
        return "\n".join(compressed)

    def estimate_tokens_saved(self, original_text: str, compressed_text: str) -> int:
        """Rough token approximation (4 characters per token)."""
        orig_chars = len(original_text)
        comp_chars = len(compressed_text)
        if orig_chars <= comp_chars:
            return 0
        return (orig_chars - comp_chars) // 4

context_compactor = ContextCompactor()
