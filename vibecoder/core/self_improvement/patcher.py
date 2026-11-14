"""
Surgical Patcher & Syntax Validator.
Inspired by Claude Code's surgical block-replacement tools and AST-aware verification.
Guarantees minimal code disruption, indentation resilience, and syntax safety.
"""

import ast
import json
import re
import difflib
from pathlib import Path
from typing import Tuple, Optional, Dict, Any

class SurgicalPatcher:
    """Provides precision code replacement with multi-mode fuzzy fallback and syntax validation."""

    @staticmethod
    def validate_syntax(file_path: str, content: str) -> Tuple[bool, Optional[str]]:
        """
        Validates content syntax prior to file persistence.
        Supports Python AST, JSON parsing, and general bracket balance checking.
        """
        p = Path(file_path)
        ext = p.suffix.lower()

        # 1. Python Syntax Validation via AST
        if ext in (".py", ".pyw"):
            try:
                ast.parse(content, filename=file_path)
                return True, None
            except SyntaxError as e:
                return False, f"Python SyntaxError at line {e.lineno}:{e.offset} - {e.msg}"

        # 2. JSON Validation
        elif ext == ".json":
            try:
                json.loads(content)
                return True, None
            except Exception as e:
                return False, f"JSON ParseError: {str(e)}"

        # 3. Structural Bracket Balancing for JavaScript/TypeScript/C/Rust
        elif ext in (".js", ".ts", ".jsx", ".tsx", ".c", ".cpp", ".rs"):
            # Strip string literals and comments to check basic delimiter pairing
            stripped = re.sub(r'(["\'])(?:(?=(\\?))\2.)*?\1', '', content)
            stripped = re.sub(r'//.*', '', stripped)
            stripped = re.sub(r'/\*[\s\S]*?\*/', '', stripped)

            stack = []
            pairs = {')': '(', '}': '{', ']': '['}
            for char in stripped:
                if char in "({[":
                    stack.append(char)
                elif char in ")}]":
                    if not stack or stack[-1] != pairs[char]:
                        return False, f"Unbalanced delimiter '{char}' found in {p.name}"
                    stack.pop()

            if stack:
                return False, f"Unclosed delimiter '{stack[-1]}' found in {p.name}"

        return True, None

    def replace_block(
        self,
        content: str,
        target: str,
        replacement: str,
        fuzzy: bool = True
    ) -> Tuple[bool, str, str]:
        """
        Replaces target block with replacement inside content using tiered matching:
        1. Exact Match
        2. Normalized Whitespace / Line-Ending Match
        3. Fuzzy Sequence Alignment (Claude Code style)
        Returns: (success, updated_content, method_used)
        """
        if not target:
            return False, content, "empty_target"

        # Tier 1: Exact Match
        if target in content:
            # Check single occurrence safety
            occurrences = content.count(target)
            if occurrences == 1:
                return True, content.replace(target, replacement, 1), "exact"
            else:
                return False, content, "ambiguous_exact_match"

        # Tier 2: Normalized Line-Ending & Trailing Whitespace Match
        norm_content = "\n".join(line.rstrip() for line in content.splitlines())
        norm_target = "\n".join(line.rstrip() for line in target.splitlines())

        if norm_target in norm_content:
            if norm_content.count(norm_target) != 1:
                return False, content, "ambiguous_normalized_match"
            # Reconstruct with replacement preserving original line endings
            lines = content.splitlines()
            target_lines = [l.rstrip() for l in target.splitlines()]
            target_len = len(target_lines)

            for i in range(len(lines) - target_len + 1):
                window = [lines[i + j].rstrip() for j in range(target_len)]
                if window == target_lines:
                    new_lines = lines[:i] + replacement.splitlines() + lines[i + target_len:]
                    return True, "\n".join(new_lines), "whitespace_normalized"

        if not fuzzy:
            return False, content, "match_not_found"

        # Tier 3: Fuzzy Sequence Alignment
        target_lines = [l.strip() for l in target.splitlines() if l.strip()]
        if not target_lines:
            return False, content, "empty_target_lines"

        content_lines = content.splitlines()
        best_ratio = 0.0
        best_start = -1
        best_end = -1

        window_size = len(target_lines)
        # Search windows within +/- 3 lines of target size
        for w in range(max(1, window_size - 2), window_size + 4):
            for i in range(len(content_lines) - w + 1):
                candidate = [content_lines[i + j].strip() for j in range(w) if content_lines[i + j].strip()]
                ratio = difflib.SequenceMatcher(None, target_lines, candidate).ratio()
                if ratio > best_ratio:
                    best_ratio = ratio
                    best_start = i
                    best_end = i + w

        # Threshold for high-confidence fuzzy patch
        if best_ratio >= 0.85 and best_start >= 0:
            new_lines = content_lines[:best_start] + replacement.splitlines() + content_lines[best_end:]
            return True, "\n".join(new_lines), f"fuzzy_matched_ratio_{round(best_ratio, 2)}"

        return False, content, f"fuzzy_failed_best_ratio_{round(best_ratio, 2)}"

    def apply_patch_safely(
        self,
        file_path: str,
        target: str,
        replacement: str,
        validate: bool = True
    ) -> Tuple[bool, str]:
        """
        Reads file, applies block replacement, runs AST validation, and safely persists.
        """
        p = Path(file_path)
        if not p.exists():
            return False, f"Target file '{file_path}' does not exist"

        try:
            content = p.read_text(encoding="utf-8")
        except Exception as e:
            return False, f"Could not read file: {str(e)}"

        success, new_content, method = self.replace_block(content, target, replacement)
        if not success:
            return False, f"Failed to locate target block in {p.name} ({method})"

        if validate:
            is_valid, err = self.validate_syntax(file_path, new_content)
            if not is_valid:
                return False, f"Validation rejected patch ({err})"

        try:
            p.write_text(new_content, encoding="utf-8")
            return True, f"Successfully patched {p.name} using {method}"
        except Exception as e:
            return False, f"Could not write file: {str(e)}"

surgical_patcher = SurgicalPatcher()
