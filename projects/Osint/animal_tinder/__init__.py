"""
Animal Tinder - Paws & Matches
Dating, Playdates, and Forever Homes for Animals and Animal Lovers.
"""

__version__ = "1.0.0"
__author__ = "Antigravity Animal Tinder Team"

from .models import AnimalProfile, SwipeType, LookingFor, Match, ChatMessage, SwipeStats
from .engine import MatchingEngine
from .repository import ProfileRepository

__all__ = [
    "AnimalProfile",
    "SwipeType",
    "LookingFor",
    "Match",
    "ChatMessage",
    "SwipeStats",
    "MatchingEngine",
    "ProfileRepository",
]
