"""
FastAPI Web Application and REST API for Animal Tinder.
Provides a modern, interactive Tinder-style swipe UI and JSON API endpoints.
"""

from __future__ import annotations

import os
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from .engine import MatchingEngine
from .models import (
    AnimalProfile,
    ChatMessage,
    Match,
    SwipeStats,
    SwipeType,
    UserPreferences,
)
from .repository import ProfileRepository

app = FastAPI(
    title="🐾 Animal Tinder API",
    description="Paws & Matches - The Furry Connection: Dating, Playdates, and Forever Homes",
    version="1.0.0",
)

# Global singleton repository and matching engine
_STORAGE_FILE = os.environ.get("ANIMAL_TINDER_STORAGE", os.path.join(os.path.expanduser("~"), ".animal_tinder_data.json"))
repository = ProfileRepository(storage_path=_STORAGE_FILE)
engine = MatchingEngine(repository=repository)


class SwipeRequest(BaseModel):
    animal_id: str
    action: SwipeType
    user_id: str = "current_user"


class ChatSendRequest(BaseModel):
    message: str


# --- REST API Endpoints ---

@app.get("/api/profiles", response_model=List[AnimalProfile])
def get_profiles(
    species: Optional[str] = None,
    only_rescue: bool = False,
    max_distance: Optional[float] = None,
):
    """List all animal profiles matching optional filters."""
    return repository.list_profiles(species=species, only_rescue=only_rescue, max_distance=max_distance)


@app.get("/api/profiles/next", response_model=List[AnimalProfile])
def get_next_cards(
    limit: int = Query(default=10, ge=1, le=50),
    species: Optional[str] = None,
    only_rescue: bool = False,
    user_id: str = "current_user",
):
    """Retrieve the next unswiped animal cards for the current user."""
    return repository.get_unswiped_profiles(
        user_id=user_id,
        limit=limit,
        species=species,
        only_rescue=only_rescue,
    )


@app.get("/api/profiles/{animal_id}", response_model=AnimalProfile)
def get_profile_by_id(animal_id: str):
    profile = repository.get_profile(animal_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Animal profile not found")
    return profile


@app.post("/api/profiles", response_model=AnimalProfile)
def create_profile(profile: AnimalProfile):
    """Create and add a new animal profile to the deck."""
    return repository.add_profile(profile)


@app.post("/api/swipe")
def swipe_card(req: SwipeRequest):
    """Perform a swipe action: like, pass, or super."""
    try:
        record, match = engine.swipe(
            animal_id=req.animal_id,
            action=req.action,
            user_id=req.user_id,
        )
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))

    animal = repository.get_profile(req.animal_id)
    return {
        "swipe": record.model_dump(),
        "is_match": record.is_match,
        "match": match.model_dump() if match else None,
        "animal": animal.model_dump() if animal else None,
    }


@app.post("/api/rewind")
def rewind_swipe(user_id: str = "current_user"):
    """Rewind the last swipe action."""
    last_swipe = engine.rewind(user_id=user_id)
    if not last_swipe:
        return {"success": False, "message": "No swipes to rewind"}
    animal = repository.get_profile(last_swipe.animal_id)
    return {
        "success": True,
        "rewound_swipe": last_swipe.model_dump(),
        "animal": animal.model_dump() if animal else None,
    }


@app.get("/api/matches", response_model=List[Match])
def get_matches(user_id: str = "current_user"):
    """List all matches for the current user."""
    return repository.list_matches(user_id=user_id)


@app.get("/api/matches/{match_id}")
def get_match_details(match_id: str):
    """Get full details of a specific match including animal profile and messages."""
    match = repository.get_match(match_id)
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    animal = repository.get_profile(match.animal_id)
    return {
        "match": match.model_dump(),
        "animal": animal.model_dump() if animal else None,
    }


@app.post("/api/matches/{match_id}/messages")
def send_match_message(match_id: str, req: ChatSendRequest):
    """Send a message to a matched animal and receive their in-character reply."""
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    try:
        user_msg, animal_reply = engine.send_chat_message(
            match_id=match_id,
            user_text=req.message,
        )
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))

    return {
        "user_message": user_msg.model_dump(),
        "animal_reply": animal_reply.model_dump(),
    }


@app.get("/api/stats", response_model=SwipeStats)
def get_stats(user_id: str = "current_user"):
    """Get swiping statistics for the user."""
    return repository.get_stats(user_id=user_id)


@app.post("/api/reset")
def reset_deck(user_id: str = "current_user"):
    """Reset all swipes and matches for a fresh deck."""
    repository.reset_swipes(user_id=user_id)
    return {"success": True, "message": "Deck and matches have been reset!"}


# --- Interactive Web UI (HTML / CSS / JS) ---

@app.get("/", response_class=HTMLResponse)
def index_page():
    """Serves the full-featured responsive Animal Tinder web application."""
    return HTMLResponse(content=HTML_CONTENT, status_code=200)


HTML_CONTENT = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>🐾 Animal Tinder - Paws & Matches</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <script src="https://cdn.jsdelivr.net/npm/canvas-confetti@1.6.0/dist/confetti.browser.min.js"></script>
  <style>
    :root {
      --primary: #ff4b72;
      --primary-gradient: linear-gradient(135deg, #ff416c 0%, #ff4b2b 100%);
      --secondary-gradient: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
      --bg-dark: #0f172a;
      --card-bg: #1e293b;
      --card-border: rgba(255, 255, 255, 0.08);
      --text-main: #f8fafc;
      --text-muted: #94a3b8;
      --accent-green: #10b981;
      --accent-blue: #0ea5e9;
      --accent-gold: #f59e0b;
      --shadow-lg: 0 20px 35px -10px rgba(0,0,0,0.5), 0 10px 15px -5px rgba(0,0,0,0.3);
    }

    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      font-family: 'Plus Jakarta Sans', sans-serif;
      -webkit-tap-highlight-color: transparent;
    }

    body {
      background: var(--bg-dark);
      color: var(--text-main);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      overflow-x: hidden;
    }

    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 1rem 1.5rem;
      background: rgba(15, 23, 42, 0.85);
      backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--card-border);
      position: sticky;
      top: 0;
      z-index: 50;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 0.6rem;
      font-weight: 800;
      font-size: 1.4rem;
      background: var(--primary-gradient);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      letter-spacing: -0.5px;
    }

    .brand-icon {
      font-size: 1.6rem;
      -webkit-text-fill-color: initial;
    }

    .header-actions {
      display: flex;
      gap: 0.75rem;
      align-items: center;
    }

    .btn-icon {
      background: rgba(255, 255, 255, 0.07);
      border: 1px solid var(--card-border);
      color: var(--text-main);
      width: 40px;
      height: 40px;
      border-radius: 50%;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      font-size: 1.1rem;
      transition: all 0.2s ease;
      position: relative;
    }

    .btn-icon:hover {
      background: rgba(255, 255, 255, 0.15);
      transform: translateY(-2px);
    }

    .badge-count {
      position: absolute;
      top: -4px;
      right: -4px;
      background: var(--primary);
      color: white;
      font-size: 0.7rem;
      font-weight: 700;
      width: 18px;
      height: 18px;
      border-radius: 50%;
      display: flex;
      align-items: center;
      justify-content: center;
      border: 2px solid var(--bg-dark);
    }

    main {
      flex: 1;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      padding: 1rem;
      position: relative;
      max-width: 500px;
      margin: 0 auto;
      width: 100%;
    }

    .deck-container {
      position: relative;
      width: 100%;
      height: 560px;
      perspective: 1000px;
      display: flex;
      align-items: center;
      justify-content: center;
    }

    .card {
      position: absolute;
      width: 100%;
      height: 100%;
      background: var(--card-bg);
      border-radius: 28px;
      overflow: hidden;
      box-shadow: var(--shadow-lg);
      border: 1px solid var(--card-border);
      display: flex;
      flex-direction: column;
      user-select: none;
      transition: transform 0.35s cubic-bezier(0.175, 0.885, 0.32, 1.275), opacity 0.3s ease;
      cursor: grab;
    }

    .card:active {
      cursor: grabbing;
    }

    .card-photo-wrap {
      height: 58%;
      position: relative;
      background: #334155;
      overflow: hidden;
      display: flex;
      align-items: center;
      justify-content: center;
    }

    .card-photo {
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }

    .card-ascii-fallback {
      font-family: monospace;
      white-space: pre;
      font-size: 0.95rem;
      color: #38bdf8;
      line-height: 1.2;
      text-align: center;
      padding: 1rem;
    }

    .photo-overlay {
      position: absolute;
      bottom: 0;
      left: 0;
      right: 0;
      height: 60%;
      background: linear-gradient(to top, rgba(30, 41, 59, 1) 0%, rgba(30, 41, 59, 0) 100%);
      pointer-events: none;
    }

    .card-badge-top {
      position: absolute;
      top: 1rem;
      left: 1rem;
      background: rgba(15, 23, 42, 0.75);
      backdrop-filter: blur(8px);
      padding: 0.35rem 0.75rem;
      border-radius: 20px;
      font-size: 0.75rem;
      font-weight: 700;
      color: #38bdf8;
      border: 1px solid rgba(56, 189, 248, 0.3);
      display: flex;
      align-items: center;
      gap: 0.4rem;
    }

    .card-rescue-badge {
      position: absolute;
      top: 1rem;
      right: 1rem;
      background: rgba(16, 185, 129, 0.9);
      backdrop-filter: blur(8px);
      padding: 0.35rem 0.75rem;
      border-radius: 20px;
      font-size: 0.75rem;
      font-weight: 700;
      color: white;
      box-shadow: 0 4px 10px rgba(16, 185, 129, 0.4);
    }

    .card-body {
      padding: 1.25rem 1.5rem;
      flex: 1;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      overflow-y: auto;
    }

    .card-header-info {
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      margin-bottom: 0.4rem;
    }

    .card-name {
      font-size: 1.65rem;
      font-weight: 800;
      color: #fff;
    }

    .card-age {
      font-size: 1.25rem;
      font-weight: 600;
      color: var(--text-muted);
      margin-left: 0.4rem;
    }

    .card-subtitle {
      font-size: 0.85rem;
      color: #94a3b8;
      display: flex;
      align-items: center;
      gap: 0.4rem;
      margin-bottom: 0.75rem;
    }

    .card-bio {
      font-size: 0.9rem;
      color: #cbd5e1;
      line-height: 1.45;
      margin-bottom: 0.85rem;
    }

    .trait-bars {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 0.5rem;
      margin-bottom: 0.75rem;
      background: rgba(15, 23, 42, 0.5);
      padding: 0.5rem;
      border-radius: 12px;
      border: 1px solid var(--card-border);
    }

    .trait-item {
      text-align: center;
    }

    .trait-label {
      font-size: 0.68rem;
      color: var(--text-muted);
      text-transform: uppercase;
      font-weight: 700;
      margin-bottom: 0.2rem;
    }

    .trait-val {
      font-size: 0.8rem;
      font-weight: 800;
      color: #38bdf8;
    }

    .card-badges {
      display: flex;
      flex-wrap: wrap;
      gap: 0.35rem;
    }

    .badge-chip {
      background: rgba(255, 255, 255, 0.06);
      border: 1px solid var(--card-border);
      font-size: 0.72rem;
      padding: 0.25rem 0.55rem;
      border-radius: 8px;
      color: #e2e8f0;
      font-weight: 600;
    }

    /* Swipe Stamps */
    .stamp {
      position: absolute;
      top: 2.5rem;
      padding: 0.4rem 1.2rem;
      font-size: 1.8rem;
      font-weight: 900;
      border-radius: 12px;
      text-transform: uppercase;
      letter-spacing: 2px;
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.15s ease;
      z-index: 20;
    }

    .stamp-like {
      right: 2rem;
      color: #22c55e;
      border: 4px solid #22c55e;
      transform: rotate(18deg);
    }

    .stamp-pass {
      left: 2rem;
      color: #ef4444;
      border: 4px solid #ef4444;
      transform: rotate(-18deg);
    }

    .stamp-super {
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%) rotate(0deg);
      color: #38bdf8;
      border: 4px solid #38bdf8;
    }

    /* Action Controls */
    .controls {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 1.2rem;
      margin-top: 1.5rem;
      width: 100%;
    }

    .btn-action {
      border: none;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      border-radius: 50%;
      transition: all 0.2s cubic-bezier(0.175, 0.885, 0.32, 1.275);
      box-shadow: 0 10px 20px rgba(0,0,0,0.3);
    }

    .btn-action:hover {
      transform: scale(1.12);
    }

    .btn-action:active {
      transform: scale(0.92);
    }

    .btn-rewind {
      width: 46px;
      height: 46px;
      background: rgba(255, 255, 255, 0.08);
      color: #f59e0b;
      font-size: 1.1rem;
      border: 1px solid rgba(245, 158, 11, 0.3);
    }

    .btn-pass {
      width: 60px;
      height: 60px;
      background: rgba(239, 68, 68, 0.12);
      color: #ef4444;
      font-size: 1.6rem;
      border: 2px solid rgba(239, 68, 68, 0.4);
    }

    .btn-super {
      width: 50px;
      height: 50px;
      background: rgba(14, 165, 233, 0.12);
      color: #0ea5e9;
      font-size: 1.3rem;
      border: 2px solid rgba(14, 165, 233, 0.4);
    }

    .btn-like {
      width: 65px;
      height: 65px;
      background: var(--primary-gradient);
      color: white;
      font-size: 1.8rem;
      box-shadow: 0 8px 25px rgba(255, 75, 114, 0.5);
    }

    /* Modals & Drawers */
    .modal-overlay {
      position: fixed;
      top: 0;
      left: 0;
      right: 0;
      bottom: 0;
      background: rgba(0, 0, 0, 0.85);
      backdrop-filter: blur(10px);
      display: none;
      align-items: center;
      justify-content: center;
      z-index: 100;
      padding: 1.5rem;
    }

    .modal-content {
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 24px;
      width: 100%;
      max-width: 440px;
      padding: 2rem;
      text-align: center;
      box-shadow: var(--shadow-lg);
      position: relative;
      animation: popIn 0.3s ease;
    }

    @keyframes popIn {
      from { transform: scale(0.85); opacity: 0; }
      to { transform: scale(1); opacity: 1; }
    }

    .match-header {
      font-size: 2.2rem;
      font-weight: 900;
      background: var(--primary-gradient);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      margin-bottom: 0.5rem;
    }

    .match-avatar-circle {
      width: 120px;
      height: 120px;
      border-radius: 50%;
      overflow: hidden;
      margin: 1rem auto;
      border: 4px solid var(--primary);
      box-shadow: 0 0 25px rgba(255, 75, 114, 0.5);
    }

    .match-avatar-circle img {
      width: 100%;
      height: 100%;
      object-fit: cover;
    }

    .match-subtitle {
      font-size: 1.1rem;
      color: #e2e8f0;
      margin-bottom: 1.5rem;
      line-height: 1.4;
    }

    .btn-match-chat {
      background: var(--primary-gradient);
      color: white;
      border: none;
      width: 100%;
      padding: 0.85rem;
      border-radius: 14px;
      font-weight: 700;
      font-size: 1rem;
      cursor: pointer;
      margin-bottom: 0.75rem;
      transition: transform 0.2s;
    }

    .btn-match-chat:hover {
      transform: translateY(-2px);
    }

    .btn-match-keep {
      background: transparent;
      color: var(--text-muted);
      border: 1px solid var(--card-border);
      width: 100%;
      padding: 0.85rem;
      border-radius: 14px;
      font-weight: 600;
      cursor: pointer;
    }

    /* Chat Drawer / View */
    .drawer {
      position: fixed;
      top: 0;
      right: -100%;
      width: 100%;
      max-width: 480px;
      height: 100%;
      background: var(--card-bg);
      border-left: 1px solid var(--card-border);
      z-index: 90;
      transition: right 0.3s cubic-bezier(0.4, 0, 0.2, 1);
      display: flex;
      flex-direction: column;
    }

    .drawer.open {
      right: 0;
    }

    .drawer-header {
      padding: 1.2rem 1.5rem;
      border-bottom: 1px solid var(--card-border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      background: rgba(15, 23, 42, 0.6);
    }

    .chat-messages {
      flex: 1;
      padding: 1.25rem;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
    }

    .chat-bubble {
      max-width: 80%;
      padding: 0.75rem 1rem;
      border-radius: 18px;
      font-size: 0.9rem;
      line-height: 1.45;
    }

    .bubble-user {
      align-self: flex-end;
      background: var(--primary-gradient);
      color: white;
      border-bottom-right-radius: 4px;
    }

    .bubble-animal {
      align-self: flex-start;
      background: #334155;
      color: #f1f5f9;
      border-bottom-left-radius: 4px;
    }

    .chat-input-row {
      padding: 1rem;
      border-top: 1px solid var(--card-border);
      display: flex;
      gap: 0.5rem;
      background: rgba(15, 23, 42, 0.8);
    }

    .chat-input {
      flex: 1;
      background: #0f172a;
      border: 1px solid var(--card-border);
      border-radius: 12px;
      padding: 0.75rem 1rem;
      color: white;
      font-size: 0.95rem;
      outline: none;
    }

    .chat-input:focus {
      border-color: var(--primary);
    }

    .chat-send-btn {
      background: var(--primary-gradient);
      border: none;
      color: white;
      padding: 0 1.2rem;
      border-radius: 12px;
      font-weight: 700;
      cursor: pointer;
    }

    .quick-prompts {
      display: flex;
      gap: 0.4rem;
      padding: 0.5rem 1rem;
      overflow-x: auto;
      border-top: 1px solid var(--card-border);
      background: rgba(15, 23, 42, 0.4);
    }

    .prompt-chip {
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid var(--card-border);
      font-size: 0.75rem;
      padding: 0.35rem 0.65rem;
      border-radius: 12px;
      white-space: nowrap;
      cursor: pointer;
      color: #e2e8f0;
    }

    .prompt-chip:hover {
      background: rgba(255, 255, 255, 0.15);
    }

    /* Matches List View */
    .matches-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 0.75rem;
      padding: 1.25rem;
      overflow-y: auto;
    }

    .match-item {
      background: rgba(15, 23, 42, 0.5);
      border: 1px solid var(--card-border);
      border-radius: 16px;
      padding: 0.75rem;
      text-align: center;
      cursor: pointer;
      transition: all 0.2s;
    }

    .match-item:hover {
      background: rgba(255, 255, 255, 0.08);
      transform: translateY(-2px);
    }

    .match-thumb {
      width: 70px;
      height: 70px;
      border-radius: 50%;
      object-fit: cover;
      margin: 0 auto 0.5rem auto;
      border: 2px solid var(--primary);
    }

    .empty-deck {
      text-align: center;
      padding: 3rem 1.5rem;
    }

    .empty-icon {
      font-size: 4rem;
      margin-bottom: 1rem;
    }

    .btn-reset {
      background: var(--primary-gradient);
      color: white;
      border: none;
      padding: 0.75rem 1.5rem;
      border-radius: 12px;
      font-weight: 700;
      margin-top: 1.5rem;
      cursor: pointer;
    }

    /* Keyboard hints */
    .keyboard-hint {
      margin-top: 1.2rem;
      font-size: 0.75rem;
      color: var(--text-muted);
      display: flex;
      gap: 1rem;
      align-items: center;
    }

    .key-badge {
      background: rgba(255,255,255,0.08);
      border: 1px solid var(--card-border);
      padding: 0.15rem 0.45rem;
      border-radius: 6px;
      font-weight: 700;
      color: #cbd5e1;
    }
  </style>
</head>
<body>

  <header>
    <div class="brand">
      <span class="brand-icon">🐾</span>
      <span>Animal Tinder</span>
    </div>
    <div class="header-actions">
      <button class="btn-icon" id="btn-open-matches" title="View Matches">
        💬
        <span class="badge-count" id="matches-badge">0</span>
      </button>
      <button class="btn-icon" id="btn-open-filter" title="Preferences">
        ⚙️
      </button>
    </div>
  </header>

  <main>
    <div class="deck-container" id="deck">
      <!-- Active Swipe Card will be rendered here -->
    </div>

    <div class="controls">
      <button class="btn-action btn-rewind" id="btn-action-rewind" title="Rewind (Backspace)">⏪</button>
      <button class="btn-action btn-pass" id="btn-action-pass" title="Pass (Left Arrow)">✕</button>
      <button class="btn-action btn-super" id="btn-action-super" title="Super Like (Up Arrow)">⭐</button>
      <button class="btn-action btn-like" id="btn-action-like" title="Like (Right Arrow)">❤️</button>
    </div>

    <div class="keyboard-hint">
      <span><span class="key-badge">←</span> Pass</span>
      <span><span class="key-badge">↑</span> Super Like</span>
      <span><span class="key-badge">→</span> Like</span>
      <span><span class="key-badge">⌫</span> Rewind</span>
    </div>
  </main>

  <!-- Match Celebration Modal -->
  <div class="modal-overlay" id="match-modal">
    <div class="modal-content">
      <div class="match-header">IT'S A MATCH! 🐾</div>
      <div class="match-avatar-circle">
        <img id="match-modal-img" src="" alt="Matched Animal" />
      </div>
      <div class="match-subtitle" id="match-modal-text">
        You and Luna liked each other!
      </div>
      <button class="btn-match-chat" id="btn-modal-chat">Send a Message 💬</button>
      <button class="btn-match-keep" id="btn-modal-keep">Keep Swiping</button>
    </div>
  </div>

  <!-- Matches & Conversations Drawer -->
  <div class="drawer" id="matches-drawer">
    <div class="drawer-header">
      <h3 style="font-weight: 800; display: flex; align-items: center; gap: 0.5rem;">
        🐾 Your Matches (<span id="matches-drawer-count">0</span>)
      </h3>
      <button class="btn-icon" id="btn-close-matches">✕</button>
    </div>
    <div class="matches-grid" id="matches-list">
      <!-- Matches will be populated here -->
    </div>
  </div>

  <!-- Direct Chat Drawer -->
  <div class="drawer" id="chat-drawer">
    <div class="drawer-header">
      <div style="display: flex; align-items: center; gap: 0.75rem;">
        <button class="btn-icon" id="btn-back-to-matches" style="width: 32px; height: 32px;">←</button>
        <img id="chat-header-img" src="" style="width: 38px; height: 38px; border-radius: 50%; object-fit: cover; border: 2px solid var(--primary);" />
        <div>
          <h4 id="chat-header-name" style="font-weight: 800; font-size: 1rem;">Pet Name</h4>
          <span style="font-size: 0.75rem; color: #22c55e;">● Active now</span>
        </div>
      </div>
      <button class="btn-icon" id="btn-close-chat">✕</button>
    </div>
    <div class="chat-messages" id="chat-body">
      <!-- Chat bubbles -->
    </div>
    <div class="quick-prompts">
      <span class="prompt-chip" onclick="sendQuickPrompt('Do you want a treat?! 🍖')">🍖 Want a treat?</span>
      <span class="prompt-chip" onclick="sendQuickPrompt('Let\'s go to the park! 🎾')">🎾 Go to park</span>
      <span class="prompt-chip" onclick="sendQuickPrompt('Can I give you belly rubs? 🤗')">🤗 Belly rubs</span>
      <span class="prompt-chip" onclick="sendQuickPrompt('Tell me a secret about yourself! ✨')">✨ Tell a quirk</span>
    </div>
    <div class="chat-input-row">
      <input type="text" class="chat-input" id="chat-input-field" placeholder="Say something sweet..." />
      <button class="chat-send-btn" id="btn-send-message">Send</button>
    </div>
  </div>

  <script>
    let cardDeck = [];
    let currentMatchId = null;
    let currentAnimal = null;

    async function loadDeck() {
      try {
        const res = await fetch('/api/profiles/next?limit=15');
        cardDeck = await res.json();
        renderTopCard();
      } catch (e) {
        console.error("Failed to load cards", e);
      }
    }

    async function updateMatches() {
      try {
        const res = await fetch('/api/matches');
        const matches = await res.json();
        document.getElementById('matches-badge').innerText = matches.length;
        document.getElementById('matches-drawer-count').innerText = matches.length;
        renderMatchesGrid(matches);
      } catch (e) {
        console.error("Failed to fetch matches", e);
      }
    }

    function renderTopCard() {
      const container = document.getElementById('deck');
      container.innerHTML = '';

      if (cardDeck.length === 0) {
        container.innerHTML = `
          <div class="empty-deck">
            <div class="empty-icon">🐾</div>
            <h2>No More Animals In Your Area!</h2>
            <p style="color: var(--text-muted); margin-top: 0.5rem;">You've seen all the adorable friends in your deck.</p>
            <button class="btn-reset" onclick="resetDeck()">Reset Deck & Swipe Again</button>
          </div>
        `;
        return;
      }

      const p = cardDeck[0];
      const card = document.createElement('div');
      card.className = 'card';
      card.id = 'active-card';

      const photoSrc = p.image_url || '';
      const rescueBadge = p.is_rescue ? `<div class="card-rescue-badge">🏡 Adoptable</div>` : '';
      const badgesHtml = (p.badges || []).map(b => `<span class="badge-chip">${b}</span>`).join('');

      card.innerHTML = `
        <div class="stamp stamp-like" id="stamp-like">LIKE</div>
        <div class="stamp stamp-pass" id="stamp-pass">NOPE</div>
        <div class="stamp stamp-super" id="stamp-super">SUPER LIKE</div>

        <div class="card-photo-wrap">
          ${photoSrc ? `<img src="${photoSrc}" class="card-photo" alt="${p.name}" onerror="this.style.display='none'; document.getElementById('ascii-fallback').style.display='block';" />` : ''}
          <div id="ascii-fallback" class="card-ascii-fallback" style="${photoSrc ? 'display:none;' : 'display:block;'}">${p.avatar_ascii || '(\\ _ /)\\n( • . • )'}</div>
          <div class="photo-overlay"></div>
          <div class="card-badge-top">📍 ${p.distance_km} km away</div>
          ${rescueBadge}
        </div>
        <div class="card-body">
          <div>
            <div class="card-header-info">
              <div>
                <span class="card-name">${p.name}</span>
                <span class="card-age">${p.age} yrs</span>
              </div>
              <span style="font-size: 0.85rem; font-weight: 700; color: #38bdf8;">${p.gender}</span>
            </div>
            <div class="card-subtitle">
              <span>${p.breed}</span> • <span>${p.looking_for}</span>
            </div>
            <p class="card-bio">${p.bio}</p>
          </div>

          <div>
            <div class="trait-bars">
              <div class="trait-item">
                <div class="trait-label">Energy ⚡</div>
                <div class="trait-val">${'★'.repeat(p.energy_level)}${'☆'.repeat(5 - p.energy_level)}</div>
              </div>
              <div class="trait-item">
                <div class="trait-label">Cuddle 🤗</div>
                <div class="trait-val">${'★'.repeat(p.cuddle_factor)}${'☆'.repeat(5 - p.cuddle_factor)}</div>
              </div>
              <div class="trait-item">
                <div class="trait-label">Treats 🍖</div>
                <div class="trait-val">${'★'.repeat(p.treat_motivation)}${'☆'.repeat(5 - p.treat_motivation)}</div>
              </div>
            </div>

            <div class="card-badges">
              ${badgesHtml}
            </div>
          </div>
        </div>
      `;

      container.appendChild(card);
    }

    async function handleSwipe(action) {
      if (cardDeck.length === 0) return;
      const animal = cardDeck[0];
      const card = document.getElementById('active-card');

      // Animate card out
      if (card) {
        if (action === 'like') {
          document.getElementById('stamp-like').style.opacity = '1';
          card.style.transform = 'translateX(150%) rotate(25deg)';
        } else if (action === 'pass') {
          document.getElementById('stamp-pass').style.opacity = '1';
          card.style.transform = 'translateX(-150%) rotate(-25deg)';
        } else if (action === 'super') {
          document.getElementById('stamp-super').style.opacity = '1';
          card.style.transform = 'translateY(-150%) scale(1.1)';
        }
        card.style.opacity = '0';
      }

      setTimeout(async () => {
        cardDeck.shift();
        renderTopCard();

        try {
          const res = await fetch('/api/swipe', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ animal_id: animal.id, action: action })
          });
          const data = await res.json();

          if (data.is_match && data.match) {
            triggerMatchCelebration(animal, data.match);
          }
          updateMatches();
        } catch (e) {
          console.error("Swipe failed", e);
        }
      }, 250);
    }

    async function handleRewind() {
      try {
        const res = await fetch('/api/rewind', { method: 'POST' });
        const data = await res.json();
        if (data.success && data.animal) {
          cardDeck.unshift(data.animal);
          renderTopCard();
          updateMatches();
        } else {
          alert("No previous swipes to rewind!");
        }
      } catch (e) {
        console.error("Rewind failed", e);
      }
    }

    function triggerMatchCelebration(animal, match) {
      confetti({
        particleCount: 100,
        spread: 70,
        origin: { y: 0.6 }
      });

      currentAnimal = animal;
      currentMatchId = match.id;

      document.getElementById('match-modal-img').src = animal.image_url || '';
      document.getElementById('match-modal-text').innerHTML = `
        You and <strong>${animal.name}</strong> (${animal.breed}) liked each other!
        <div style="font-size: 0.9rem; color: #38bdf8; margin-top: 0.5rem;">${match.compatibility_score}% Compatibility Match!</div>
      `;
      document.getElementById('match-modal').style.display = 'flex';
    }

    async function openChat(matchId, animal) {
      currentMatchId = matchId;
      currentAnimal = animal;

      document.getElementById('chat-header-name').innerText = animal.name;
      document.getElementById('chat-header-img').src = animal.image_url || '';
      document.getElementById('chat-drawer').classList.add('open');

      loadChatHistory(matchId);
    }

    async function loadChatHistory(matchId) {
      const chatBody = document.getElementById('chat-body');
      chatBody.innerHTML = '<div style="text-align:center; color: #94a3b8; padding: 1rem;">Loading conversation...</div>';

      try {
        const res = await fetch(`/api/matches/${matchId}`);
        const data = await res.json();
        chatBody.innerHTML = '';

        (data.match.messages || []).forEach(msg => {
          const bubble = document.createElement('div');
          bubble.className = `chat-bubble ${msg.is_user ? 'bubble-user' : 'bubble-animal'}`;
          bubble.innerText = msg.content;
          chatBody.appendChild(bubble);
        });
        chatBody.scrollTop = chatBody.scrollHeight;
      } catch (e) {
        console.error("Failed to load chat", e);
      }
    }

    async function sendMessage() {
      const input = document.getElementById('chat-input-field');
      const text = input.value.trim();
      if (!text || !currentMatchId) return;

      input.value = '';
      const chatBody = document.getElementById('chat-body');

      // Optimistically append user message
      const userBubble = document.createElement('div');
      userBubble.className = 'chat-bubble bubble-user';
      userBubble.innerText = text;
      chatBody.appendChild(userBubble);
      chatBody.scrollTop = chatBody.scrollHeight;

      try {
        const res = await fetch(`/api/matches/${currentMatchId}/messages`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message: text })
        });
        const data = await res.json();

        // Append animal reply with small realistic delay
        setTimeout(() => {
          const replyBubble = document.createElement('div');
          replyBubble.className = 'chat-bubble bubble-animal';
          replyBubble.innerText = data.animal_reply.content;
          chatBody.appendChild(replyBubble);
          chatBody.scrollTop = chatBody.scrollHeight;
        }, 300);

      } catch (e) {
        console.error("Failed to send message", e);
      }
    }

    function sendQuickPrompt(promptText) {
      document.getElementById('chat-input-field').value = promptText;
      sendMessage();
    }

    async function renderMatchesGrid(matches) {
      const list = document.getElementById('matches-list');
      list.innerHTML = '';

      if (matches.length === 0) {
        list.innerHTML = '<p style="grid-column: span 2; text-align: center; color: var(--text-muted); padding: 2rem 0;">No matches yet. Keep swiping! 🐾</p>';
        return;
      }

      for (const m of matches) {
        let animalRes = await fetch(`/api/profiles/${m.animal_id}`);
        let animal = await animalRes.json();

        const item = document.createElement('div');
        item.className = 'match-item';
        item.innerHTML = `
          <img src="${animal.image_url || ''}" class="match-thumb" alt="${animal.name}" onerror="this.src='https://images.unsplash.com/photo-1543466835-00a7907e9de1?w=200';" />
          <h4 style="font-weight: 800; font-size: 0.95rem;">${animal.name}</h4>
          <span style="font-size: 0.75rem; color: #38bdf8;">${m.compatibility_score}% Match</span>
        `;
        item.onclick = () => {
          document.getElementById('matches-drawer').classList.remove('open');
          openChat(m.id, animal);
        };
        list.appendChild(item);
      }
    }

    async function resetDeck() {
      await fetch('/api/reset', { method: 'POST' });
      await loadDeck();
      await updateMatches();
    }

    // Event listeners
    document.getElementById('btn-action-like').onclick = () => handleSwipe('like');
    document.getElementById('btn-action-pass').onclick = () => handleSwipe('pass');
    document.getElementById('btn-action-super').onclick = () => handleSwipe('super');
    document.getElementById('btn-action-rewind').onclick = handleRewind;

    document.getElementById('btn-modal-keep').onclick = () => {
      document.getElementById('match-modal').style.display = 'none';
    };

    document.getElementById('btn-modal-chat').onclick = () => {
      document.getElementById('match-modal').style.display = 'none';
      if (currentMatchId && currentAnimal) {
        openChat(currentMatchId, currentAnimal);
      }
    };

    document.getElementById('btn-open-matches').onclick = () => {
      document.getElementById('matches-drawer').classList.add('open');
    };

    document.getElementById('btn-close-matches').onclick = () => {
      document.getElementById('matches-drawer').classList.remove('open');
    };

    document.getElementById('btn-close-chat').onclick = () => {
      document.getElementById('chat-drawer').classList.remove('open');
    };

    document.getElementById('btn-back-to-matches').onclick = () => {
      document.getElementById('chat-drawer').classList.remove('open');
      document.getElementById('matches-drawer').classList.add('open');
    };

    document.getElementById('btn-send-message').onclick = sendMessage;
    document.getElementById('chat-input-field').addEventListener('keypress', (e) => {
      if (e.key === 'Enter') sendMessage();
    });

    // Keyboard navigation
    window.addEventListener('keydown', (e) => {
      if (['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) return;
      if (e.key === 'ArrowRight') handleSwipe('like');
      if (e.key === 'ArrowLeft') handleSwipe('pass');
      if (e.key === 'ArrowUp') handleSwipe('super');
      if (e.key === 'Backspace') handleRewind();
    });

    // Init
    loadDeck();
    updateMatches();
  </script>
</body>
</html>
"""
