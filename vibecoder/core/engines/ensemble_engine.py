"""
Ensemble / Auto Vibe Engine with Self-Improvement & Meta-Learning.
Autonomous self-healing loop:
Memory Recall -> Plan & Execute -> AST/Syntax Guard -> Test & Verify -> Self-Healing -> Meta-Reflection.
"""

import asyncio
import time
from pathlib import Path
from typing import Optional, List

from vibecoder.config import settings
from vibecoder.core.engines.base import BaseEngine, EngineResult
from vibecoder.core.engines.antigravity_engine import AntigravityEngine
from vibecoder.core.engines.copilot_engine import CopilotEngine
from vibecoder.core.engines.aider_engine import AiderEngine
from vibecoder.core import git_ops, test_runner
from vibecoder.core.credit_optimizer import credit_optimizer
from vibecoder.core.self_improvement.memory import experience_memory
from vibecoder.core.self_improvement.reflector import self_reflector
from vibecoder.core.self_improvement.patcher import surgical_patcher
from vibecoder.core.self_improvement.compactor import context_compactor

class EnsembleEngine(BaseEngine):
    """Ensemble orchestrator with self-healing feedback loop and experience memory."""

    def __init__(self):
        self.antigravity = AntigravityEngine()
        self.copilot = CopilotEngine()
        self.aider = AiderEngine()

    @property
    def name(self) -> str:
        return "ensemble"

    @property
    def description(self) -> str:
        return "Auto Vibe (Plan + Gemini 3.8 + AST Guard + Self-Healing + Reflection)"

    def reset_conversation(self, project_dir: Optional[str] = None):
        self.antigravity.reset_conversation(project_dir)

    def abort(self):
        """Immediately abort all constituent engines."""
        self.antigravity.abort()
        self.copilot.abort()
        self.aider.abort()

    async def run(self, prompt: str, project_dir: str, **kwargs) -> EngineResult:
        start_time = time.time()
        max_iters = kwargs.get("max_iterations") or settings.get("max_iterations", 2)
        timeout = kwargs.get("timeout") or settings.get("timeout_seconds", 300)
        on_progress = kwargs.get("on_progress")

        # Step 0: Recall relevant learned guidelines from Experience Memory
        lessons = experience_memory.find_relevant_lessons(prompt, project_dir=project_dir, limit=4)
        guidelines_block = experience_memory.format_guidelines_for_prompt(lessons)

        classification = credit_optimizer.classify_prompt(prompt)
        is_question = classification["is_question"]

        if is_question:
            vibe_prompt = (
                f"User Question / Analysis Request: {prompt}\n\n"
                f"{guidelines_block}\n"
                "Instructions:\n"
                "1. Inspect workspace files as needed to answer accurately.\n"
                "2. Provide a clear, direct, and concise answer.\n"
                "3. Do not modify project files unless explicitly asked."
            )
        else:
            vibe_prompt = (
                f"User Vibe Request: {prompt}\n\n"
                f"{guidelines_block}\n"
                "Autonomous Claude-Grade Guidelines:\n"
                "1. Inspect the workspace files and existing project patterns first.\n"
                "2. Apply minimal, surgical edits to satisfy the request without disturbing untouched code.\n"
                "3. Ensure all imports, syntax, types, and unit tests (if applicable) are valid.\n"
                "4. Provide a concise summary of changes made."
            )

        current_prompt = vibe_prompt
        iteration = 0
        last_result: Optional[EngineResult] = None
        used_engines = []
        all_executed_commands = []
        error_history: List[str] = []
        total_tokens_saved = 0

        try:
            while iteration < max_iters:
                iteration += 1

                # Step 1: Execute with Gemini 3.8 / Antigravity
                if on_progress:
                    action_label = "Answering query" if is_question else f"Architecting solution (iteration {iteration}/{max_iters})"
                    await on_progress("Gemini 3.8", f"{action_label}...")

                res = await self.antigravity.run(current_prompt, project_dir, timeout=timeout, skip_test=True, **kwargs)
                used_engines.append("Gemini 3.8")
                if res.executed_commands:
                    for c in res.executed_commands:
                        if c not in all_executed_commands:
                            all_executed_commands.append(c)

                # Direct Answer Guard for Questions
                if is_question and res.success and res.output:
                    res.engine = "Gemini 3.8 (Direct)"
                    res.duration = time.time() - start_time
                    credit_optimizer.record_usage("gemini", prompt, res.output, res.duration)
                    # Reflection on question
                    refl = self_reflector.reflect_on_trajectory(
                        prompt=prompt,
                        project_dir=project_dir,
                        success=True,
                        iterations=1,
                        modified_files=[],
                        executed_commands=all_executed_commands,
                        lessons_applied=lessons
                    )
                    res.reflection_report = refl
                    res.lessons_applied = lessons
                    return res

                # Fallback Guard: Only fallback if Antigravity failed or required edits were missing
                should_fallback = (not res.success) or (classification["requires_code_edit"] and not res.modified_files and not res.output)
                if should_fallback:
                    if on_progress:
                        await on_progress("Copilot Fallback", "Antigravity did not modify files; delegating to Copilot CLI...")
                    copilot_res = await self.copilot.run(current_prompt, project_dir, timeout=timeout, skip_test=True, **kwargs)
                    used_engines.append("Copilot")
                    if copilot_res.executed_commands:
                        for c in copilot_res.executed_commands:
                            if c not in all_executed_commands:
                                all_executed_commands.append(c)

                    if copilot_res.success and copilot_res.modified_files:
                        res = copilot_res
                    elif not copilot_res.modified_files and settings.get("OPENROUTER_API_KEY"):
                        if on_progress:
                            await on_progress("Aider Fallback", "Delegating to Aider for precision code edits...")
                        aider_res = await self.aider.run(current_prompt, project_dir, timeout=timeout, skip_test=True, **kwargs)
                        used_engines.append("Aider")
                        if aider_res.executed_commands:
                            for c in aider_res.executed_commands:
                                if c not in all_executed_commands:
                                    all_executed_commands.append(c)
                        if aider_res.success and aider_res.modified_files:
                            res = aider_res

                last_result = res

                # If question or no files modified, skip running test suite
                if is_question or (not res.modified_files and res.success):
                    res.success = True
                    break

                # Step 1.5: Pre-Flight AST Syntax Validation
                syntax_errors = []
                for mf in res.modified_files:
                    target_file = Path(project_dir) / mf
                    if target_file.exists() and target_file.suffix.lower() in (".py", ".json", ".js", ".ts"):
                        try:
                            content = target_file.read_text(encoding="utf-8")
                            is_valid, err_msg = surgical_patcher.validate_syntax(str(target_file), content)
                            if not is_valid:
                                syntax_errors.append(f"{mf}: {err_msg}")
                        except Exception as e:
                            pass

                if syntax_errors:
                    err_joined = "\n".join(syntax_errors)
                    error_history.append(f"Pre-Flight Syntax Error:\n{err_joined}")
                    if iteration < max_iters:
                        if on_progress:
                            await on_progress("AST Guard", f"Caught pre-flight syntax error ({len(syntax_errors)} files); auto-repairing...")
                        current_prompt = (
                            f"Pre-Flight Syntax Validation FAILED on iteration {iteration}.\n"
                            f"Offending syntax errors detected:\n{err_joined}\n\n"
                            "Please fix the syntax errors immediately so code compiles cleanly."
                        )
                        continue

                # Step 2: Automated Test Suite Execution
                if on_progress:
                    await on_progress("Testing", "Executing automated test suite (pytest/npm/syntax check)...")

                test_rep = await asyncio.to_thread(test_runner.run_project_tests, project_dir)
                res.test_report = test_rep

                if test_rep:
                    t_cmd = f"$ {test_rep.runner}"
                    t_res = f"✔ {test_rep.summary[:40]}" if test_rep.passed else f"✘ {test_rep.summary[:40]}"
                    all_executed_commands.append(t_cmd)
                    all_executed_commands.append(t_res)
                    if on_progress:
                        await on_progress("Test Suite", f"{t_cmd} -> {t_res}")

                if test_rep.passed:
                    res.success = True
                    break

                # Step 3: Context-Compacted Self-Healing on Test Failure
                error_history.append(test_rep.output)
                if iteration < max_iters:
                    compressed_err = context_compactor.compress_traceback(test_rep.output, max_lines=25)
                    saved = context_compactor.estimate_tokens_saved(test_rep.output, compressed_err)
                    total_tokens_saved += saved
                    credit_optimizer.record_usage("ensemble", current_prompt, "", 0, tokens_saved=saved)

                    if on_progress:
                        await on_progress("Self-Healing", f"Tests failed ({test_rep.summary[:30]}); formulating targeted fix...")

                    current_prompt = (
                        f"Test/Syntax Verification FAILED on iteration {iteration}.\n"
                        f"Runner: {test_rep.runner} ({test_rep.summary})\n"
                        f"Failure Diagnosis & Compact Traceback:\n{compressed_err}\n\n"
                        "Diagnose the failure from the traceback and fix the code in the project files immediately."
                    )
                else:
                    # Max iterations reached and tests still failing
                    res.success = False
                    res.error = f"Automated tests failed ({test_rep.summary}):\n{test_rep.output[:800]}"
        except asyncio.CancelledError:
            self.abort()
            raise

        duration = time.time() - start_time
        if last_result:
            engine_summary = " + ".join(dict.fromkeys(used_engines)) or "Auto Vibe"
            last_result.engine = f"{engine_summary} ({iteration} iter{'s' if iteration > 1 else ''})"
            last_result.duration = duration
            last_result.executed_commands = all_executed_commands
            last_result.tokens_saved = total_tokens_saved

            # Step 4: Run Meta-Reflection to synthesize learnings into Experience Memory
            reflection = self_reflector.reflect_on_trajectory(
                prompt=prompt,
                project_dir=project_dir,
                success=last_result.success,
                iterations=iteration,
                modified_files=last_result.modified_files,
                executed_commands=all_executed_commands,
                test_report=last_result.test_report,
                lessons_applied=lessons,
                error_history=error_history
            )
            last_result.reflection_report = reflection
            last_result.lessons_applied = lessons

            credit_optimizer.record_usage(
                engine="Ensemble",
                prompt=prompt,
                output=last_result.output,
                duration=duration,
                tokens_saved=total_tokens_saved
            )
            return last_result

        return EngineResult(
            success=False,
            engine="Auto Vibe",
            prompt=prompt,
            duration=duration,
            error="Ensemble execution failed to generate code."
        )
