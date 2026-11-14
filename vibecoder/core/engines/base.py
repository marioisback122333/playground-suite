"""
Base Engine interface and data classes for VibeCoder AI engines.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from vibecoder.core.test_runner import TestReport

class EngineResult:
    """Standardized result returned by all coding engines."""
    def __init__(
        self,
        success: bool,
        engine: str,
        prompt: str,
        output: str = "",
        modified_files: Optional[List[str]] = None,
        diff_stat: str = "",
        test_report: Optional[TestReport] = None,
        duration: float = 0.0,
        error: str = "",
        executed_commands: Optional[List[str]] = None,
        reflection_report: Optional[Any] = None,
        lessons_applied: Optional[List[Any]] = None,
        tokens_saved: int = 0
    ):
        self.success = success
        self.engine = engine
        self.prompt = prompt
        self.output = output
        self.modified_files = modified_files or []
        self.diff_stat = diff_stat
        self.test_report = test_report
        self.duration = duration
        self.error = error
        self.executed_commands = executed_commands or []
        self.reflection_report = reflection_report
        self.lessons_applied = lessons_applied or []
        self.tokens_saved = tokens_saved

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "engine": self.engine,
            "prompt": self.prompt,
            "output": self.output[:4000],
            "modified_files": self.modified_files,
            "diff_stat": self.diff_stat,
            "test_report": self.test_report.to_dict() if self.test_report else None,
            "duration": round(self.duration, 2),
            "error": self.error,
            "executed_commands": self.executed_commands,
            "reflection_report": self.reflection_report.to_dict() if hasattr(self.reflection_report, "to_dict") else None,
            "lessons_applied": [l.to_dict() if hasattr(l, "to_dict") else str(l) for l in self.lessons_applied],
            "tokens_saved": self.tokens_saved
        }

class BaseEngine(ABC):
    """Abstract interface for autonomous coding engines."""

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        pass

    @abstractmethod
    async def run(self, prompt: str, project_dir: str, **kwargs) -> EngineResult:
        pass

    def reset_conversation(self, project_dir: Optional[str] = None):
        """Optional hook to clear state / reset conversation."""
        pass

    def abort(self):
        """Optional hook to abort ongoing execution immediately."""
        pass
