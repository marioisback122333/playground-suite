"""
Comprehensive unit and integration tests for Animal Tinder.
Covers models, seeds, repository, matching engine, personality dialogue, FastAPI endpoints, and CLI.
"""

import pytest
from starlette.testclient import TestClient

from animal_tinder.models import (
    AnimalProfile,
    LookingFor,
    Species,
    SwipeType,
    UserPreferences,
)
from animal_tinder.seeds import get_default_profiles
from animal_tinder.repository import ProfileRepository
from animal_tinder.engine import MatchingEngine
from animal_tinder.personality import generate_animal_reply, generate_icebreaker
from animal_tinder.web import app
from animal_tinder.cli import main as tinder_cli_main


def test_models_and_seeds():
    profiles = get_default_profiles()
    assert len(profiles) >= 10
    
    luna = next(p for p in profiles if p.name == "Luna")
    assert luna.species == Species.DOG.value
    assert luna.display_age() == "2 yr"
    assert luna.energy_level == 5
    assert len(luna.badges) > 0

    young_pet = AnimalProfile(name="Kitten", age=0.5, bio="Tiny fluff")
    assert young_pet.display_age() == "6 mo"


def test_repository_filtering_and_state():
    repo = ProfileRepository()
    
    # List all
    all_p = repo.list_profiles()
    assert len(all_p) >= 10

    # Filter by species
    dogs = repo.list_profiles(species="Dog")
    assert all(p.species.lower() == "dog" for p in dogs)
    assert len(dogs) >= 2

    # Filter by rescue status
    rescues = repo.list_profiles(only_rescue=True)
    assert all(p.is_rescue for p in rescues)
    assert len(rescues) >= 3

    # Filter by max distance
    nearby = repo.list_profiles(max_distance=2.0)
    assert all(p.distance_km <= 2.0 for p in nearby)
    assert len(nearby) >= 1


def test_matching_engine_pass_and_rewind():
    repo = ProfileRepository()
    engine = MatchingEngine(repository=repo)
    profiles = repo.list_profiles()
    first_pet = profiles[0]

    # Test PASS
    record, match = engine.swipe(first_pet.id, SwipeType.PASS)
    assert record.action == SwipeType.PASS
    assert not record.is_match
    assert match is None
    assert first_pet.id in repo.get_swiped_profile_ids()

    # Test Rewind
    rewound = engine.rewind()
    assert rewound is not None
    assert rewound.animal_id == first_pet.id
    assert first_pet.id not in repo.get_swiped_profile_ids()


def test_matching_engine_super_like_guaranteed_match():
    repo = ProfileRepository()
    # Seed rng so that random() is <= 0.98
    engine = MatchingEngine(repository=repo, random_seed=42)
    profiles = repo.list_profiles()
    target = profiles[0]

    record, match = engine.swipe(target.id, SwipeType.SUPER_LIKE)
    assert record.action == SwipeType.SUPER_LIKE
    assert record.is_match
    assert match is not None
    assert match.is_super_like
    assert match.compatibility_score >= 60
    assert len(match.messages) == 1
    assert match.messages[0].sender == target.name


def test_dialogue_and_chat_messaging():
    repo = ProfileRepository()
    engine = MatchingEngine(repository=repo, random_seed=123)
    profiles = repo.list_profiles()
    cat = next(p for p in profiles if p.species == Species.CAT.value)

    # Force a match
    record, match = engine.swipe(cat.id, SwipeType.SUPER_LIKE)
    assert match is not None

    # Test Chat interaction
    user_msg, reply = engine.send_chat_message(match.id, "Do you want some treats or fish?")
    assert user_msg.content == "Do you want some treats or fish?"
    assert user_msg.is_user
    assert reply.sender == cat.name
    assert not reply.is_user
    assert len(reply.content) > 5

    # Check that messages are persisted in match
    updated_match = repo.get_match(match.id)
    assert len(updated_match.messages) == 3  # icebreaker + user + reply


def test_personality_icebreaker_and_keywords():
    profiles = get_default_profiles()
    for pet in profiles:
        icebreaker = generate_icebreaker(pet)
        assert isinstance(icebreaker, str)
        assert len(icebreaker) > 5

    dog = next(p for p in profiles if p.species == "Dog")
    cat = next(p for p in profiles if p.species == "Cat")
    capy = next(p for p in profiles if p.species == "Capybara")

    dog_treat_reply = generate_animal_reply(dog, "I have bacon treats for you!")
    assert "treat" in dog_treat_reply.lower() or "bacon" in dog_treat_reply.lower() or "drools" in dog_treat_reply.lower()

    dog_walk_reply = generate_animal_reply(dog, "Do you want to go for a walk in the park?")
    assert "park" in dog_walk_reply.lower() or "toy" in dog_walk_reply.lower() or "walk" in dog_walk_reply.lower() or "throw" in dog_walk_reply.lower()

    capy_nap_reply = generate_animal_reply(capy, "Let's take a nap and cuddle.")
    assert "water" in capy_nap_reply.lower() or "fur" in capy_nap_reply.lower() or "warm" in capy_nap_reply.lower() or "enlightenment" in capy_nap_reply.lower()


def test_api_endpoints():
    client = TestClient(app)

    # Test HTML UI root
    res_root = client.get("/")
    assert res_root.status_code == 200
    assert "Animal Tinder" in res_root.text

    # Reset deck for clean test
    client.post("/api/reset")

    # Get profiles
    res_profiles = client.get("/api/profiles")
    assert res_profiles.status_code == 200
    data_profiles = res_profiles.json()
    assert len(data_profiles) >= 10

    # Get next cards
    res_next = client.get("/api/profiles/next?limit=5")
    assert res_next.status_code == 200
    cards = res_next.json()
    assert len(cards) == 5
    card_id = cards[0]["id"]

    # Swipe super-like
    res_swipe = client.post("/api/swipe", json={"animal_id": card_id, "action": "super"})
    assert res_swipe.status_code == 200
    swipe_data = res_swipe.json()
    assert swipe_data["swipe"]["action"] == "super"
    assert swipe_data["is_match"] is True
    match_id = swipe_data["match"]["id"]

    # Send chat message to matched animal
    res_msg = client.post(f"/api/matches/{match_id}/messages", json={"message": "Hello sweet friend!"})
    assert res_msg.status_code == 200
    msg_data = res_msg.json()
    assert msg_data["user_message"]["content"] == "Hello sweet friend!"
    assert len(msg_data["animal_reply"]["content"]) > 0

    # Check stats
    res_stats = client.get("/api/stats")
    assert res_stats.status_code == 200
    stats = res_stats.json()
    assert stats["total_swipes"] >= 1
    assert stats["super_likes"] >= 1


def test_cli_subcommands(capsys):
    # Test 'list' command
    code = tinder_cli_main(["list"])
    assert code == 0

    # Test 'stats' command
    code = tinder_cli_main(["stats"])
    assert code == 0
