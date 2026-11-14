"""
VibeCoder Self-Improvement & Meta-Learning Subsystem.
Inspired by Claude Code, SWE-agent self-repair loops, and dynamic reflection memory.
"""

from vibecoder.core.self_improvement.memory import experience_memory, ExperienceMemory, Lesson
from vibecoder.core.self_improvement.reflector import self_reflector, SelfReflector, ReflectionReport
from vibecoder.core.self_improvement.patcher import surgical_patcher, SurgicalPatcher
from vibecoder.core.self_improvement.compactor import context_compactor, ContextCompactor
from vibecoder.core.self_improvement.evolver import self_evolver, SelfEvolver

__all__ = [
    "experience_memory",
    "ExperienceMemory",
    "Lesson",
    "self_reflector",
    "SelfReflector",
    "ReflectionReport",
    "surgical_patcher",
    "SurgicalPatcher",
    "context_compactor",
    "ContextCompactor",
    "self_evolver",
    "SelfEvolver",
]
