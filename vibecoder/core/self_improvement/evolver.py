"""
Self-Evolution & Synthetic Benchmarking Subsystem.
Enables VibeCoder to autonomously test, benchmark, and evolve its own problem-solving
capabilities, prompt heuristics, and surgical patching precision.
"""

import time
import tempfile
import asyncio
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

from vibecoder.core.self_improvement.memory import experience_memory
from vibecoder.core.self_improvement.patcher import surgical_patcher
from vibecoder.core.self_improvement.compactor import context_compactor

@dataclass
class BenchmarkTaskResult:
    task_name: str
    passed: bool
    duration: float
    score: float
    details: str

@dataclass
class EvolutionReport:
    timestamp: str
    total_tasks: int
    passed_tasks: int
    pass_rate: str
    avg_duration: float
    efficiency_score: float
    task_results: List[BenchmarkTaskResult] = field(default_factory=list)
    new_evolution_rules: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "total_tasks": self.total_tasks,
            "passed_tasks": self.passed_tasks,
            "pass_rate": self.pass_rate,
            "avg_duration": round(self.avg_duration, 3),
            "efficiency_score": round(self.efficiency_score, 1),
            "task_results": [
                {
                    "task": t.task_name,
                    "passed": t.passed,
                    "duration": round(t.duration, 3),
                    "score": round(t.score, 1),
                    "details": t.details
                }
                for t in self.task_results
            ],
            "new_evolution_rules": self.new_evolution_rules
        }

class SelfEvolver:
    """Orchestrates autonomous synthetic evaluations and heuristic self-evolution."""

    def __init__(self, memory=None):
        self.memory = memory or experience_memory

    async def run_evolution_benchmark(self, on_progress=None) -> EvolutionReport:
        """Runs the synthetic self-improvement benchmark suite."""
        start_time = time.time()
        results: List[BenchmarkTaskResult] = []

        # Task 1: Surgical Fuzzy Patching Resilience
        if on_progress:
            await on_progress("Evolver", "Benchmarking Surgical Fuzzy Patching (Claude Code Style)...")
        r1 = self._bench_surgical_patching()
        results.append(r1)

        # Task 2: AST Syntax Guard & Rollback
        if on_progress:
            await on_progress("Evolver", "Benchmarking AST Syntax Pre-Commit Validation...")
        r2 = self._bench_syntax_guard()
        results.append(r2)

        # Task 3: Context Compaction & Token Preservation
        if on_progress:
            await on_progress("Evolver", "Benchmarking Context Compaction & Signal-to-Noise Ratio...")
        r3 = self._bench_compaction_efficiency()
        results.append(r3)

        # Task 4: Dynamic Rule Retrieval & Memory Relevance
        if on_progress:
            await on_progress("Evolver", "Benchmarking Dynamic Experience Memory Recall...")
        r4 = self._bench_memory_recall()
        results.append(r4)

        # Task 5: Autonomous Bug Diagnosis Simulation
        if on_progress:
            await on_progress("Evolver", "Benchmarking Error Synthesis & Root Cause Inference...")
        r5 = self._bench_error_synthesis()
        results.append(r5)

        total = len(results)
        passed = sum(1 for r in results if r.passed)
        avg_dur = (time.time() - start_time) / total
        overall_score = sum(r.score for r in results) / total
        pass_rate_str = f"{(passed / total * 100):.1f}%"

        # Auto-synthesize evolution lesson if benchmark performance meets threshold
        new_rules = []
        if overall_score >= 85.0:
            rule_text = (
                f"Autonomous Evolution Checkpoint: Maintain >85% surgical patch accuracy "
                f"with AST pre-validation and sub-frame error compaction."
            )
            lesson = self.memory.add_lesson(
                rule=rule_text,
                category="efficiency",
                triggers=["benchmark", "evolution", "surgical", "patch", "compaction"],
                source="self_evolution",
                confidence=0.96
            )
            new_rules.append(lesson.rule)

        return EvolutionReport(
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            total_tasks=total,
            passed_tasks=passed,
            pass_rate=pass_rate_str,
            avg_duration=avg_dur,
            efficiency_score=overall_score,
            task_results=results,
            new_evolution_rules=new_rules
        )

    def _bench_surgical_patching(self) -> BenchmarkTaskResult:
        """Tests fuzzy block replacement across shifted line numbers and whitespace."""
        t0 = time.time()
        source_code = (
            "def calculate_total(items, tax_rate):\n"
            "    # Subtotal calculation\n"
            "    subtotal = sum(item.price for item in items)\n"
            "    tax = subtotal * tax_rate\n"
            "    return subtotal + tax\n"
        )
        # Target with slightly modified whitespace and line endings
        target_block = (
            "    tax = subtotal * tax_rate  \n"
            "    return subtotal + tax\n"
        )
        replacement_block = (
            "    tax = round(subtotal * tax_rate, 2)\n"
            "    discount = 5.0 if subtotal > 100 else 0.0\n"
            "    return subtotal + tax - discount"
        )

        ok, updated, method = surgical_patcher.replace_block(source_code, target_block, replacement_block, fuzzy=True)
        valid, err = surgical_patcher.validate_syntax("calc.py", updated)
        dur = time.time() - t0

        passed = ok and valid and ("discount = 5.0" in updated)
        score = 100.0 if passed else 0.0
        details = f"Method: {method}, AST Valid: {valid}"
        return BenchmarkTaskResult("Surgical Fuzzy Patching", passed, dur, score, details)

    def _bench_syntax_guard(self) -> BenchmarkTaskResult:
        """Verifies that invalid Python code is immediately rejected before touching disk."""
        t0 = time.time()
        invalid_code = "def broken_func(:\n    return 42\n"
        valid, err = surgical_patcher.validate_syntax("test_err.py", invalid_code)
        dur = time.time() - t0

        passed = (valid is False) and ("SyntaxError" in str(err))
        score = 100.0 if passed else 0.0
        details = f"Correctly caught: {err}"
        return BenchmarkTaskResult("AST Syntax Pre-Commit Guard", passed, dur, score, details)

    def _bench_compaction_efficiency(self) -> BenchmarkTaskResult:
        """Verifies compression ratio on verbose stack traces."""
        t0 = time.time()
        dummy_trace = (
            "Traceback (most recent call last):\n"
            + "".join([f"  File \"/site-packages/_pytest/runner.py\", line {i}, in runtest\n    item.runtest()\n" for i in range(20)])
            + "  File \"/workspaces/app/auth.py\", line 42, in verify_token\n"
            + "    assert token is not None\n"
            + "AssertionError: Expected valid bearer token but got None\n"
        )
        compressed = context_compactor.compress_traceback(dummy_trace, max_lines=10)
        saved = context_compactor.estimate_tokens_saved(dummy_trace, compressed)
        dur = time.time() - t0

        passed = (len(compressed) < len(dummy_trace) * 0.5) and ("AssertionError" in compressed) and ("auth.py" in compressed)
        score = 100.0 if passed else 50.0
        details = f"Saved {saved} tokens (reduction: {round((1 - len(compressed)/len(dummy_trace))*100, 1)}%)"
        return BenchmarkTaskResult("Traceback Compaction", passed, dur, score, details)

    def _bench_memory_recall(self) -> BenchmarkTaskResult:
        """Tests that relevant lessons are recalled with high relevance."""
        t0 = time.time()
        prompt = "Create an async FastAPI endpoint for user authentication with pytest tests"
        lessons = self.memory.find_relevant_lessons(prompt, limit=3)
        dur = time.time() - t0

        categories = [l.category for l in lessons]
        passed = len(lessons) >= 2 and any(c in ["framework", "testing", "syntax"] for c in categories)
        score = 100.0 if passed else 40.0
        details = f"Retrieved {len(lessons)} relevant rules in categories: {', '.join(categories)}"
        return BenchmarkTaskResult("Dynamic Memory Recall", passed, dur, score, details)

    def _bench_error_synthesis(self) -> BenchmarkTaskResult:
        """Tests inference of rules from raw tracebacks."""
        t0 = time.time()
        from vibecoder.core.self_improvement.reflector import self_reflector
        sample_error = "ImportError: cannot import name 'FastAPISecurity' from 'fastapi.security'"
        extracted = self_reflector._synthesize_lesson_from_error("fix import", sample_error, ["api.py"])
        dur = time.time() - t0

        passed = extracted is not None and "FastAPISecurity" in extracted.get("rule", "")
        score = 100.0 if passed else 0.0
        details = f"Synthesized: {extracted.get('rule', 'None')}" if extracted else "Failed synthesis"
        return BenchmarkTaskResult("Root Cause Rule Synthesis", passed, dur, score, details)

self_evolver = SelfEvolver()
