"""
Profile and state repository for Animal Tinder.
Supports in-memory operations and persistent JSON state storage.
"""

from __future__ import annotations

import json
import os
from typing import Dict, List, Optional
from .models import (
    AnimalProfile,
    ChatMessage,
    Match,
    SwipeRecord,
    SwipeStats,
    SwipeType,
    UserPreferences,
)
from .seeds import get_default_profiles


class ProfileRepository:
    def __init__(self, storage_path: Optional[str] = None):
        self.storage_path = storage_path
        self._profiles: Dict[str, AnimalProfile] = {}
        self._swipes: List[SwipeRecord] = []
        self._matches: Dict[str, Match] = {}
        self._preferences: UserPreferences = UserPreferences()

        # Initialize with default seed profiles
        for p in get_default_profiles():
            self._profiles[p.id] = p

        if storage_path and os.path.exists(storage_path):
            self.load()

    def add_profile(self, profile: AnimalProfile) -> AnimalProfile:
        self._profiles[profile.id] = profile
        self.save()
        return profile

    def get_profile(self, profile_id: str) -> Optional[AnimalProfile]:
        return self._profiles.get(profile_id)

    def list_profiles(
        self,
        species: Optional[str] = None,
        only_rescue: bool = False,
        max_distance: Optional[float] = None,
    ) -> List[AnimalProfile]:
        results = list(self._profiles.values())
        if species and species.lower() != "all":
            results = [p for p in results if p.species.lower() == species.lower()]
        if only_rescue:
            results = [p for p in results if p.is_rescue]
        if max_distance is not None:
            results = [p for p in results if p.distance_km <= max_distance]
        return results

    def get_swiped_profile_ids(self, user_id: str = "current_user") -> set[str]:
        return {sw.animal_id for sw in self._swipes if sw.user_id == user_id}

    def get_unswiped_profiles(
        self,
        user_id: str = "current_user",
        limit: int = 10,
        species: Optional[str] = None,
        only_rescue: bool = False,
        max_distance: Optional[float] = None,
    ) -> List[AnimalProfile]:
        swiped_ids = self.get_swiped_profile_ids(user_id)
        candidates = self.list_profiles(species=species, only_rescue=only_rescue, max_distance=max_distance)
        unswiped = [p for p in candidates if p.id not in swiped_ids]
        return unswiped[:limit]

    def record_swipe(self, swipe: SwipeRecord) -> None:
        self._swipes.append(swipe)
        self.save()

    def rewind_last_swipe(self, user_id: str = "current_user") -> Optional[SwipeRecord]:
        """Rewinds the last swipe action for the user, removing any associated match."""
        user_swipes = [sw for sw in self._swipes if sw.user_id == user_id]
        if not user_swipes:
            return None
        last_swipe = user_swipes[-1]
        self._swipes.remove(last_swipe)

        # If a match was created by this swipe, remove it
        if last_swipe.match_id and last_swipe.match_id in self._matches:
            del self._matches[last_swipe.match_id]

        self.save()
        return last_swipe

    def add_match(self, match: Match) -> Match:
        self._matches[match.id] = match
        self.save()
        return match

    def get_match(self, match_id: str) -> Optional[Match]:
        return self._matches.get(match_id)

    def get_match_by_animal(self, animal_id: str, user_id: str = "current_user") -> Optional[Match]:
        for match in self._matches.values():
            if match.animal_id == animal_id and match.user_id == user_id:
                return match
        return None

    def list_matches(self, user_id: str = "current_user") -> List[Match]:
        matches = [m for m in self._matches.values() if m.user_id == user_id]
        matches.sort(key=lambda m: m.matched_at, reverse=True)
        return matches

    def add_chat_message(self, match_id: str, message: ChatMessage) -> Optional[ChatMessage]:
        match = self._matches.get(match_id)
        if not match:
            return None
        match.messages.append(message)
        self.save()
        return message

    def get_stats(self, user_id: str = "current_user") -> SwipeStats:
        user_swipes = [sw for sw in self._swipes if sw.user_id == user_id]
        total = len(user_swipes)
        likes = sum(1 for sw in user_swipes if sw.action == SwipeType.LIKE)
        passes = sum(1 for sw in user_swipes if sw.action == SwipeType.PASS)
        super_likes = sum(1 for sw in user_swipes if sw.action == SwipeType.SUPER_LIKE)
        matches = len(self.list_matches(user_id))
        rate = round((matches / total * 100), 1) if total > 0 else 0.0

        return SwipeStats(
            total_swipes=total,
            likes=likes,
            passes=passes,
            super_likes=super_likes,
            matches_count=matches,
            match_rate=rate,
        )

    def reset_swipes(self, user_id: str = "current_user") -> None:
        self._swipes = [sw for sw in self._swipes if sw.user_id != user_id]
        self._matches = {k: v for k, v in self._matches.items() if v.user_id != user_id}
        self.save()

    def get_preferences(self) -> UserPreferences:
        return self._preferences

    def update_preferences(self, prefs: UserPreferences) -> None:
        self._preferences = prefs
        self.save()

    def save(self) -> None:
        if not self.storage_path:
            return
        try:
            data = {
                "profiles": [p.model_dump() for p in self._profiles.values()],
                "swipes": [sw.model_dump() for sw in self._swipes],
                "matches": [m.model_dump() for m in self._matches.values()],
                "preferences": self._preferences.model_dump(),
            }
            os.makedirs(os.path.dirname(os.path.abspath(self.storage_path)), exist_ok=True)
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def load(self) -> None:
        if not self.storage_path or not os.path.exists(self.storage_path):
            return
        try:
            with open(self.storage_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if "profiles" in data:
                self._profiles = {p["id"]: AnimalProfile(**p) for p in data["profiles"]}
            if "swipes" in data:
                self._swipes = [SwipeRecord(**sw) for sw in data["swipes"]]
            if "matches" in data:
                self._matches = {m["id"]: Match(**m) for m in data["matches"]}
            if "preferences" in data:
                self._preferences = UserPreferences(**data["preferences"])
        except Exception:
            pass
