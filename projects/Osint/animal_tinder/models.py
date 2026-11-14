"""
Data models and enumerations for Animal Tinder.
"""

from __future__ import annotations

import time
import uuid
from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class Species(str, Enum):
    DOG = "Dog"
    CAT = "Cat"
    RABBIT = "Rabbit"
    CAPYBARA = "Capybara"
    OTTER = "Otter"
    PARROT = "Parrot"
    HEDGEHOG = "Hedgehog"
    FERRET = "Ferret"
    RACCOON = "Raccoon"
    DUCK = "Duck"
    ALPACA = "Alpaca"
    OTHER = "Other"


class SwipeType(str, Enum):
    LIKE = "like"          # Swipe Right 👉 (Wag / Like)
    PASS = "pass"          # Swipe Left 👈 (Snooze / Pass)
    SUPER_LIKE = "super"   # Swipe Up 👆 (Treat / Super Like)


class LookingFor(str, Enum):
    FOREVER_HOME = "Forever Home / Adoption"
    PLAYDATE = "Playdate & Park Buddy"
    ROMANCE = "Puppy Love / Romance"
    NAP_BUDDY = "Cuddle & Nap Companion"
    CRIME_PARTNER = "Partner in Mischief"


class AnimalProfile(BaseModel):
    id: str = Field(default_factory=lambda: f"pet_{uuid.uuid4().hex[:8]}")
    name: str
    species: str = Species.DOG.value
    breed: str = "Mixed Breed"
    age: float = 2.0  # Age in years
    gender: str = "Male"
    bio: str
    location: str = "Pawsville, CA"
    distance_km: float = 3.5
    energy_level: int = Field(ge=1, le=5, default=3)      # 1=Couch Potato, 5=Hyper Zoomies
    cuddle_factor: int = Field(ge=1, le=5, default=4)     # 1=Touch Me Not, 5=Velcro Pet
    treat_motivation: int = Field(ge=1, le=5, default=5)  # 1=Picky Gourmet, 5=Will Do Taxes For Bacon
    vocal_score: int = Field(ge=1, le=5, default=2)       # 1=Mute Monk, 5=Opera Singer
    quirks: List[str] = Field(default_factory=list)
    favorite_toys: List[str] = Field(default_factory=list)
    favorite_treats: List[str] = Field(default_factory=list)
    badges: List[str] = Field(default_factory=list)
    is_rescue: bool = False
    shelter_name: Optional[str] = None
    looking_for: str = LookingFor.PLAYDATE.value
    avatar_ascii: str = ""
    image_url: str = ""
    match_probability: float = Field(ge=0.0, le=1.0, default=0.75)

    def display_age(self) -> str:
        if self.age < 1.0:
            months = max(1, int(round(self.age * 12)))
            return f"{months} mo"
        if self.age == int(self.age):
            return f"{int(self.age)} yr"
        return f"{self.age:.1f} yr"


class ChatMessage(BaseModel):
    id: str = Field(default_factory=lambda: f"msg_{uuid.uuid4().hex[:8]}")
    sender: str
    is_user: bool = False
    content: str
    timestamp: float = Field(default_factory=time.time)


class Match(BaseModel):
    id: str = Field(default_factory=lambda: f"match_{uuid.uuid4().hex[:8]}")
    animal_id: str
    user_id: str = "current_user"
    matched_at: float = Field(default_factory=time.time)
    compatibility_score: int = 85
    is_super_like: bool = False
    icebreaker: str = "Say hello! 🐾"
    messages: List[ChatMessage] = Field(default_factory=list)


class SwipeRecord(BaseModel):
    id: str = Field(default_factory=lambda: f"sw_{uuid.uuid4().hex[:8]}")
    animal_id: str
    user_id: str = "current_user"
    action: SwipeType
    timestamp: float = Field(default_factory=time.time)
    is_match: bool = False
    match_id: Optional[str] = None


class SwipeStats(BaseModel):
    total_swipes: int = 0
    likes: int = 0
    passes: int = 0
    super_likes: int = 0
    matches_count: int = 0
    match_rate: float = 0.0


class UserPreferences(BaseModel):
    user_id: str = "current_user"
    user_pet_name: str = "Barkley"
    user_pet_species: str = "Dog"
    species_filter: Optional[List[str]] = None  # None = All species
    only_rescue: bool = False
    max_distance_km: float = 50.0
    min_age: float = 0.0
    max_age: float = 20.0
