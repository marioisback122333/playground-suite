"""
Self-Reflector & Meta-Learning Engine.
Analyzes execution trajectories, extracts root causes of failures/fixes,
and synthesizes reusable guidelines for Experience Memory.
"""

import re
import time
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

from vibecoder.core.self_improvement.memory import experience_memory, Lesson
from vibecoder.core.self_improvement.compactor import context_compactor

@dataclass
class ReflectionReport:
    success: bool
    iterations: int
    new_lessons_learned: List[Lesson] = field(default_factory=list)
    lessons_reinforced: List[str] = field(default_factory=list)
    tokens_saved: int = 0
    reflection_summary: str = ""
    timestamp: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "iterations": self.iterations,
            "new_lessons_count": len(self.new_lessons_learned),
            "new_lessons": [l.to_dict() for l in self.new_lessons_learned],
            "lessons_reinforced": self.lessons_reinforced,
            "tokens_saved": self.tokens_saved,
            "reflection_summary": self.reflection_summary,
            "timestamp": self.timestamp
        }

class SelfReflector:
    """Reflects on execution outcomes to continuously evolve VibeCoder's intelligence."""

    def __init__(self, memory=None):
        self.memory = memory or experience_memory

    def reflect_on_trajectory(
        self,
        prompt: str,
        project_dir: str,
        success: bool,
        iterations: int,
        modified_files: List[str],
        executed_commands: List[str],
        test_report: Optional[Any] = None,
        lessons_applied: Optional[List[Lesson]] = None,
        error_history: Optional[List[str]] = None
    ) -> ReflectionReport:
        applied_ids = [l.id for l in (lessons_applied or [])]
        new_lessons = []
        tokens_saved = 0
        summary_lines = []

        # 1. Evaluate reinforcement of existing applied rules
        if applied_ids:
            self.memory.record_outcome(applied_ids, success=success, project_dir=project_dir)
            if success:
                summary_lines.append(f"✓ Reinforced confidence for {len(applied_ids)} applied memory rules.")
            else:
                summary_lines.append(f"⚠ Calibrated down confidence for {len(applied_ids)} applied rules following task failure.")

        # 2. Extract self-healing lessons if agent corrected itself across iterations
        if success and iterations > 1 and error_history:
            for raw_err in error_history:
                extracted = self._synthesize_lesson_from_error(prompt, raw_err, modified_files)
                if extracted:
                    lesson = self.memory.add_lesson(
                        rule=extracted["rule"],
                        category=extracted["category"],
                        triggers=extracted["triggers"],
                        source="reflection_auto",
                        confidence=0.88,
                        project_dir=project_dir
                    )
                    new_lessons.append(lesson)
                    summary_lines.append(f"🧠 Synthesized new rule: {lesson.rule}")

        # 3. Calculate token efficiency gains
        if error_history:
            for err in error_history:
                compressed = context_compactor.compress_traceback(err)
                tokens_saved += context_compactor.estimate_tokens_saved(err, compressed)

        if not summary_lines:
            if success:
                summary_lines.append("✓ Execution succeeded cleanly on primary pass.")
            else:
                summary_lines.append("✘ Task ended without passing all checks. Trajectory logged.")

        return ReflectionReport(
            success=success,
            iterations=iterations,
            new_lessons_learned=new_lessons,
            lessons_reinforced=applied_ids,
            tokens_saved=tokens_saved,
            reflection_summary="\n".join(summary_lines)
        )

    def _synthesize_lesson_from_error(
        self,
        prompt: str,
        raw_error: str,
        modified_files: List[str]
    ) -> Optional[Dict[str, Any]]:
        """Parses error tracebacks to infer actionable coding rules."""
        clean = context_compactor.strip_ansi(raw_error)

        # Pattern 1: ImportError / ModuleNotFoundError
        imp_match = re.search(r"(?:No module named|cannot import name) ['\"]([^'\"]+)['\"]", clean)
        if imp_match:
            missing_sym = imp_match.group(1)
            return {
                "rule": f"Verify module exports and dependencies before importing '{missing_sym}'; check local definitions or requirements.",
                "category": "syntax",
                "triggers": ["import", missing_sym.lower(), "modulenotfounderror", "importerror"]
            }

        # Pattern 2: Pytest Async Fixture / Event Loop Error
        if "pytest.mark.asyncio" in clean or "coroutine was never awaited" in clean or "no running event loop" in clean:
            return {
                "rule": "Always await asynchronous coroutines and annotate async test cases with @pytest.mark.asyncio.",
                "category": "testing",
                "triggers": ["async", "await", "coroutine", "pytest", "asyncio"]
            }

        # Pattern 3: AttributeError / NoneType has no attribute
        attr_match = re.search(r"AttributeError: '([^']+)' object has no attribute '([^']+)'", clean)
        if attr_match:
            obj_type, missing_attr = attr_match.group(1), attr_match.group(2)
            return {
                "rule": f"Ensure '{obj_type}' instances initialize '{missing_attr}' or check for None before accessing attributes.",
                "category": "syntax",
                "triggers": ["attributeerror", missing_attr.lower(), obj_type.lower()]
            }

        # Pattern 4: TypeError with unexpected keyword argument
        kwarg_match = re.search(r"TypeError: .* got an unexpected keyword argument '([^']+)'", clean)
        if kwarg_match:
            kwarg = kwarg_match.group(1)
            return {
                "rule": f"Check function call signatures before passing argument '{kwarg}'; ensure keyword arguments match target declaration.",
                "category": "syntax",
                "triggers": ["typeerror", kwarg.lower(), "argument", "signature"]
            }

        # Pattern 5: FileNotFoundError or Path mismatch
        fnf_match = re.search(r"FileNotFoundError: \[Errno 2\] No such file or directory: '([^']+)'", clean)
        if fnf_match:
            missing_path = fnf_match.group(1)
            return {
                "rule": f"Ensure parent directories and target paths exist before reading or writing '{missing_path}'.",
                "category": "architecture",
                "triggers": ["filenotfounderror", "path", "directory", "file"]
            }

        return None

self_reflector = SelfReflector()
