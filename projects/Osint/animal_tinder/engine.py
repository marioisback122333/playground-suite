"""
Matching engine and swipe logic for Animal Tinder.
Calculates compatibility, resolves matches, and manages interactive dialogue.
"""

from __future__ import annotations

import random
from typing import Optional, Tuple
from .models import (
    AnimalProfile,
    ChatMessage,
    Match,
    SwipeRecord,
    SwipeType,
)
from .personality import generate_animal_reply, generate_icebreaker
from .repository import ProfileRepository


class MatchingEngine:
    def __init__(self, repository: Optional[ProfileRepository] = None, random_seed: Optional[int] = None):
        self.repo = repository or ProfileRepository()
        self.rng = random.Random(random_seed) if random_seed is not None else random

    def calculate_compatibility(self, animal: AnimalProfile) -> int:
        """
        Calculates a compatibility percentage (60 - 99%) based on traits and energy level.
        """
        base = 75
        # High cuddle factor gives bonus
        base += animal.cuddle_factor * 2
        # Moderate to high energy
        if 2 <= animal.energy_level <= 4:
            base += 6
        # Proximity bonus
        if animal.distance_km < 3.0:
            base += 5
        elif animal.distance_km > 10.0:
            base -= 5

        # Add minor natural variance
        variance = self.rng.randint(-4, 6)
        score = max(55, min(99, base + variance))
        return score

    def swipe(
        self,
        animal_id: str,
        action: SwipeType,
        user_id: str = "current_user",
    ) -> Tuple[SwipeRecord, Optional[Match]]:
        """
        Executes a swipe action (like, pass, super_like) on an animal profile.
        Returns a tuple of (SwipeRecord, Optional[Match]).
        """
        animal = self.repo.get_profile(animal_id)
        if not animal:
            raise ValueError(f"Animal with ID '{animal_id}' not found.")

        # If already matched, return existing match
        existing_match = self.repo.get_match_by_animal(animal_id, user_id=user_id)
        if existing_match and action in (SwipeType.LIKE, SwipeType.SUPER_LIKE):
            record = SwipeRecord(
                animal_id=animal_id,
                user_id=user_id,
                action=action,
                is_match=True,
                match_id=existing_match.id,
            )
            self.repo.record_swipe(record)
            return record, existing_match

        if action == SwipeType.PASS:
            record = SwipeRecord(
                animal_id=animal_id,
                user_id=user_id,
                action=action,
                is_match=False,
            )
            self.repo.record_swipe(record)
            return record, None

        # Check if match occurs
        is_super = (action == SwipeType.SUPER_LIKE)
        match_chance = 0.98 if is_super else animal.match_probability
        matched = (self.rng.random() <= match_chance)

        if not matched:
            record = SwipeRecord(
                animal_id=animal_id,
                user_id=user_id,
                action=action,
                is_match=False,
            )
            self.repo.record_swipe(record)
            return record, None

        # A Match was made!
        compatibility = self.calculate_compatibility(animal)
        if is_super:
            compatibility = min(99, compatibility + 8)

        icebreaker_text = generate_icebreaker(animal)
        match = Match(
            animal_id=animal_id,
            user_id=user_id,
            compatibility_score=compatibility,
            is_super_like=is_super,
            icebreaker=icebreaker_text,
            messages=[
                ChatMessage(
                    sender=animal.name,
                    is_user=False,
                    content=icebreaker_text,
                )
            ],
        )
        self.repo.add_match(match)

        record = SwipeRecord(
            animal_id=animal_id,
            user_id=user_id,
            action=action,
            is_match=True,
            match_id=match.id,
        )
        self.repo.record_swipe(record)
        return record, match

    def rewind(self, user_id: str = "current_user") -> Optional[SwipeRecord]:
        """Rewinds the last swipe."""
        return self.repo.rewind_last_swipe(user_id=user_id)

    def send_chat_message(
        self,
        match_id: str,
        user_text: str,
    ) -> Tuple[ChatMessage, ChatMessage]:
        """
        Sends a user message in a match, generates the animal's in-character response,
        and records both in the chat history.
        """
        match = self.repo.get_match(match_id)
        if not match:
            raise ValueError(f"Match with ID '{match_id}' not found.")

        animal = self.repo.get_profile(match.animal_id)
        if not animal:
            raise ValueError(f"Animal profile '{match.animal_id}' not found.")

        # User message
        user_msg = ChatMessage(
            sender="You",
            is_user=True,
            content=user_text.strip(),
        )
        self.repo.add_chat_message(match_id, user_msg)

        # Animal response
        animal_reply_text = generate_animal_reply(animal, user_text, match.messages)
        animal_msg = ChatMessage(
            sender=animal.name,
            is_user=False,
            content=animal_reply_text,
        )
        self.repo.add_chat_message(match_id, animal_msg)

        return user_msg, animal_msg
