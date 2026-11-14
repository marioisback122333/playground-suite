"""
Dynamic Experience Memory & Self-Learned Rule Repository.
Persists lessons extracted from code generation, test runs, and reflections.
Injects relevant guidelines dynamically into prompt contexts to prevent repeating past mistakes.
"""

import json
import os
import re
import time
import hashlib
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import List, Dict, Any, Optional

GLOBAL_MEMORY_DIR = Path.home() / ".vibecoder" / "memory"

DEFAULT_SEED_RULES = [
    {
        "rule": "Make surgical, minimal edits to target lines; never rewrite entire files from scratch when modifying existing functionality.",
        "category": "patching",
        "triggers": ["edit", "modify", "update", "patch", "change", "refactor"],
        "confidence": 0.95,
        "source": "system_seed"
    },
    {
        "rule": "Always verify Python code syntax using AST parsing or lint checks before declaring a task finished.",
        "category": "testing",
        "triggers": ["python", "syntax", "ast", "pytest", "test", "verification"],
        "confidence": 0.95,
        "source": "system_seed"
    },
    {
        "rule": "In async pytest functions, always decorate test functions with @pytest.mark.asyncio and import pytest.",
        "category": "testing",
        "triggers": ["async", "pytest", "asyncio", "await", "coroutine", "test"],
        "confidence": 0.90,
        "source": "system_seed"
    },
    {
        "rule": "Preserve all existing imports, docstrings, and non-targeted functions when adding new features or fixing bugs.",
        "category": "architecture",
        "triggers": ["import", "module", "function", "feature", "bug", "clean"],
        "confidence": 0.92,
        "source": "system_seed"
    },
    {
        "rule": "In FastAPI or Pydantic v2 schemas, inherit from BaseModel, use Field for constraints, and avoid deprecated v1 syntax.",
        "category": "framework",
        "triggers": ["fastapi", "pydantic", "schema", "endpoint", "api", "rest"],
        "confidence": 0.90,
        "source": "system_seed"
    },
    {
        "rule": "Avoid running blocking I/O calls directly inside the asyncio event loop; use asyncio.to_thread or non-blocking clients.",
        "category": "syntax",
        "triggers": ["async", "asyncio", "blocking", "thread", "subprocess", "socket"],
        "confidence": 0.90,
        "source": "system_seed"
    },
    {
        "rule": "When encountering test failures, diagnose the root cause from the innermost traceback frame before attempting code modifications.",
        "category": "efficiency",
        "triggers": ["fail", "error", "traceback", "fix", "repair", "debug"],
        "confidence": 0.95,
        "source": "system_seed"
    }
]

@dataclass
class Lesson:
    id: str
    rule: str
    category: str
    triggers: List[str] = field(default_factory=list)
    confidence: float = 0.80
    source: str = "reflection_auto"
    times_applied: int = 0
    times_succeeded: int = 0
    created_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    last_applied: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Lesson":
        return cls(
            id=data.get("id", hashlib.md5(data.get("rule", "").encode()).hexdigest()[:10]),
            rule=data.get("rule", ""),
            category=data.get("category", "syntax"),
            triggers=data.get("triggers", []),
            confidence=float(data.get("confidence", 0.8)),
            source=data.get("source", "reflection_auto"),
            times_applied=int(data.get("times_applied", 0)),
            times_succeeded=int(data.get("times_succeeded", 0)),
            created_at=data.get("created_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
            last_applied=data.get("last_applied")
        )

class ExperienceMemory:
    """Manages persistent learned lessons and runtime contextual rule retrieval."""

    def __init__(self, memory_dir: Optional[Path] = None):
        self.memory_dir = memory_dir or GLOBAL_MEMORY_DIR
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.global_file = self.memory_dir / "global_lessons.json"
        self._lessons: Dict[str, Lesson] = {}
        self._load_memory()

    def _get_project_memory_file(self, project_dir: Optional[str]) -> Optional[Path]:
        if not project_dir:
            return None
        p = Path(project_dir) / ".vibecoder" / "memory"
        p.mkdir(parents=True, exist_ok=True)
        return p / "lessons.json"

    def _load_memory(self):
        """Loads global memory and seed rules if memory file does not exist."""
        if not self.global_file.exists():
            for item in DEFAULT_SEED_RULES:
                lid = hashlib.md5(item["rule"].encode()).hexdigest()[:10]
                self._lessons[lid] = Lesson(
                    id=lid,
                    rule=item["rule"],
                    category=item["category"],
                    triggers=item["triggers"],
                    confidence=item["confidence"],
                    source=item["source"]
                )
            self._save_file(self.global_file, self._lessons)
        else:
            try:
                with open(self.global_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for item in data.get("lessons", []):
                        lesson = Lesson.from_dict(item)
                        self._lessons[lesson.id] = lesson
            except Exception:
                pass

    def _save_file(self, path: Path, lessons_map: Dict[str, Lesson]):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump({
                    "version": "2.0",
                    "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "lessons": [l.to_dict() for l in lessons_map.values()]
                }, f, indent=2)
        except Exception:
            pass

    def add_lesson(
        self,
        rule: str,
        category: str = "syntax",
        triggers: Optional[List[str]] = None,
        source: str = "reflection_auto",
        confidence: float = 0.85,
        project_dir: Optional[str] = None
    ) -> Lesson:
        """Adds or updates a learned lesson in memory."""
        rule_clean = rule.strip()
        lid = hashlib.md5(rule_clean.encode()).hexdigest()[:10]

        if triggers is None:
            words = [w.lower() for w in re.findall(r"\b[A-Za-z0-9_]{3,}\b", rule_clean)]
            # filter common stopwords
            stopwords = {"the", "and", "when", "with", "this", "that", "from", "into", "always", "avoid", "make"}
            triggers = list(set([w for w in words if w not in stopwords]))[:8]

        lesson = Lesson(
            id=lid,
            rule=rule_clean,
            category=category,
            triggers=triggers,
            confidence=confidence,
            source=source
        )

        self._lessons[lid] = lesson
        self._save_file(self.global_file, self._lessons)

        # If project_dir specified, also save to project memory
        proj_file = self._get_project_memory_file(project_dir)
        if proj_file:
            proj_lessons = self._load_project_lessons(proj_file)
            proj_lessons[lid] = lesson
            self._save_file(proj_file, proj_lessons)

        return lesson

    def _load_project_lessons(self, proj_file: Path) -> Dict[str, Lesson]:
        result = {}
        if proj_file.exists():
            try:
                with open(proj_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for item in data.get("lessons", []):
                        l = Lesson.from_dict(item)
                        result[l.id] = l
            except Exception:
                pass
        return result

    def find_relevant_lessons(
        self,
        prompt: str,
        project_dir: Optional[str] = None,
        limit: int = 4,
        min_confidence: float = 0.4
    ) -> List[Lesson]:
        """
        Retrieves top relevant learned rules based on keyword overlap,
        category relevance, and historical confidence.
        """
        # Combine global and project lessons
        all_lessons = dict(self._lessons)
        proj_file = self._get_project_memory_file(project_dir)
        if proj_file and proj_file.exists():
            proj_lessons = self._load_project_lessons(proj_file)
            all_lessons.update(proj_lessons)

        prompt_lower = prompt.lower()
        prompt_words = set(re.findall(r"\b[a-z0-9_]{3,}\b", prompt_lower))

        scored_lessons = []
        for lesson in all_lessons.values():
            if lesson.confidence < min_confidence:
                continue

            score = 0.0
            # 1. Trigger matches
            for trig in lesson.triggers:
                if trig.lower() in prompt_words or trig.lower() in prompt_lower:
                    score += 2.0

            # 2. Category match
            if lesson.category.lower() in prompt_lower:
                score += 1.5

            # 3. Confidence weight
            score += lesson.confidence * 1.2

            # 4. Success rate bias
            if lesson.times_applied > 0:
                pass_ratio = lesson.times_succeeded / lesson.times_applied
                score += pass_ratio * 1.5

            if score > 1.2:
                scored_lessons.append((score, lesson))

        scored_lessons.sort(key=lambda x: x[0], reverse=True)
        selected = [item[1] for item in scored_lessons[:limit]]

        # Update last_applied timestamp and count
        now_str = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        for l in selected:
            l.times_applied += 1
            l.last_applied = now_str
        self._save_file(self.global_file, self._lessons)

        return selected

    def record_outcome(self, lesson_ids: List[str], success: bool, project_dir: Optional[str] = None):
        """Reinforces or penalizes lessons based on whether the downstream task/test succeeded."""
        if not lesson_ids:
            return

        for lid in lesson_ids:
            lesson = self._lessons.get(lid)
            if not lesson:
                continue

            if success:
                lesson.times_succeeded += 1
                lesson.confidence = min(1.0, round(lesson.confidence + 0.05, 3))
            else:
                lesson.confidence = max(0.1, round(lesson.confidence - 0.08, 3))

        self._save_file(self.global_file, self._lessons)

        proj_file = self._get_project_memory_file(project_dir)
        if proj_file and proj_file.exists():
            proj_lessons = self._load_project_lessons(proj_file)
            for lid in lesson_ids:
                if lid in proj_lessons:
                    if success:
                        proj_lessons[lid].times_succeeded += 1
                        proj_lessons[lid].confidence = min(1.0, round(proj_lessons[lid].confidence + 0.05, 3))
                    else:
                        proj_lessons[lid].confidence = max(0.1, round(proj_lessons[lid].confidence - 0.08, 3))
            self._save_file(proj_file, proj_lessons)

    def format_guidelines_for_prompt(self, lessons: List[Lesson]) -> str:
        """Formats lessons into a prompt injection block for AI engines."""
        if not lessons:
            return ""

        lines = [
            "\n🧠 VIBECODER DYNAMIC EXPERIENCE GUARDRAILS (Learned from previous runs):"
        ]
        for l in lessons:
            lines.append(f"• [{l.category.upper()}] {l.rule}")
        lines.append("Follow these learned guidelines strictly to avoid repeating past regressions.\n")
        return "\n".join(lines)

    def list_all_lessons(self) -> List[Lesson]:
        return sorted(self._lessons.values(), key=lambda x: (x.confidence, x.times_applied), reverse=True)

    def delete_lesson(self, lesson_id: str) -> bool:
        if lesson_id in self._lessons:
            del self._lessons[lesson_id]
            self._save_file(self.global_file, self._lessons)
            return True
        return False

    def optimize_memory(self) -> Dict[str, Any]:
        """Prunes dead or low-confidence lessons to maintain memory efficiency."""
        initial_count = len(self._lessons)
        pruned = 0
        to_del = []
        for lid, l in self._lessons.items():
            if l.source != "system_seed" and l.confidence < 0.35 and l.times_applied >= 3:
                to_del.append(lid)

        for lid in to_del:
            del self._lessons[lid]
            pruned += 1

        if pruned > 0:
            self._save_file(self.global_file, self._lessons)

        return {
            "initial_count": initial_count,
            "pruned_count": pruned,
            "active_count": len(self._lessons)
        }

    def get_stats(self) -> Dict[str, Any]:
        total = len(self._lessons)
        if total == 0:
            return {
                "total_lessons": 0,
                "categories": {},
                "avg_confidence": 0.0,
                "total_applications": 0,
                "success_rate": "0.0%"
            }

        cats = {}
        total_applied = 0
        total_succeeded = 0
        conf_sum = 0.0

        for l in self._lessons.values():
            cats[l.category] = cats.get(l.category, 0) + 1
            total_applied += l.times_applied
            total_succeeded += l.times_succeeded
            conf_sum += l.confidence

        rate = f"{(total_succeeded / total_applied * 100):.1f}%" if total_applied > 0 else "N/A"
        return {
            "total_lessons": total,
            "categories": cats,
            "avg_confidence": round(conf_sum / total, 2),
            "total_applications": total_applied,
            "total_succeeded": total_succeeded,
            "success_rate": rate
        }

experience_memory = ExperienceMemory()
