"""
Interactive Rich Terminal CLI for Animal Tinder.
Allows terminal users to swipe, view profiles, inspect matches, and chat with animals.
"""

from __future__ import annotations

import argparse
import sys
from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.prompt import Prompt

from .engine import MatchingEngine
from .models import AnimalProfile, Match, SwipeType
from .repository import ProfileRepository

console = Console()


def format_stars(score: int, max_stars: int = 5, filled_char: str = "★", empty_char: str = "☆") -> str:
    return filled_char * score + empty_char * (max_stars - score)


def display_card(animal: AnimalProfile, remaining_count: int) -> None:
    """Renders a visually striking Tinder card in the terminal."""
    species_emojis = {
        "dog": "🐶", "cat": "🐱", "capybara": "🦫", "otter": "🦦",
        "rabbit": "🐰", "parrot": "🦜", "hedgehog": "🦔", "raccoon": "🦝",
        "ferret": "🧣", "duck": "🦆",
    }
    emoji = species_emojis.get(animal.species.lower(), "🐾")

    title_text = f"[bold hot_pink]{emoji} {animal.name}[/bold hot_pink], [bold white]{animal.display_age()}[/bold white]"
    if animal.gender:
        title_text += f" [cyan]({animal.gender})[/cyan]"

    badges_str = "  ".join(f"[black on bright_yellow] {b} [/black on bright_yellow]" for b in animal.badges)
    if animal.is_rescue:
        badges_str = f"[bold white on dark_green] 🏡 ADOPTABLE [/bold white on dark_green]  " + badges_str

    quirks_str = "\n".join(f"  • [italic yellow]{q}[/italic yellow]" for q in animal.quirks)
    fav_treats = ", ".join(animal.favorite_treats) if animal.favorite_treats else "Anything tasty"
    fav_toys = ", ".join(animal.favorite_toys) if animal.favorite_toys else "Cardboard boxes"

    card_content = f"""
[bold cyan]Breed:[/bold cyan] {animal.breed} ({animal.species})
[bold cyan]Location:[/bold cyan] 📍 {animal.location} ({animal.distance_km} km away)
[bold cyan]Looking For:[/bold cyan] [bold bright_magenta]{animal.looking_for}[/bold bright_magenta]

[bold white]{animal.bio}[/bold white]

[bold underline]Personality & Traits:[/bold underline]
  ⚡ Energy:     [bold yellow]{format_stars(animal.energy_level)}[/bold yellow] ({animal.energy_level}/5)
  🤗 Cuddle:     [bold pink1]{format_stars(animal.cuddle_factor)}[/bold pink1] ({animal.cuddle_factor}/5)
  🍖 Treats:     [bold orange1]{format_stars(animal.treat_motivation)}[/bold orange1] ({animal.treat_motivation}/5)
  📢 Volume:     [bold light_sky_blue1]{format_stars(animal.vocal_score)}[/bold light_sky_blue1] ({animal.vocal_score}/5)

[bold underline]Quirks:[/bold underline]
{quirks_str}

[dim]🍖 Loves: {fav_treats} | 🎾 Toys: {fav_toys}[/dim]
"""
    if animal.avatar_ascii.strip():
        ascii_box = Panel(
            Text(animal.avatar_ascii, style="bold cyan"),
            title="🐾 Avatar",
            border_style="dim cyan",
            expand=False,
        )
        console.print(ascii_box)

    main_panel = Panel(
        card_content.strip(),
        title=title_text,
        subtitle=f"[dim]Deck remaining: {remaining_count}[/dim]",
        border_style="bright_magenta",
        padding=(1, 2),
    )
    console.print(main_panel)
    if badges_str:
        console.print(badges_str)
    console.print()


def show_match_banner(animal: AnimalProfile, match: Match) -> None:
    banner = f"""
[bold bright_yellow]🐾  IT'S A MATCH!  🐾[/bold bright_yellow]

[bold white]You and [hot_pink]{animal.name}[/hot_pink] ({animal.breed}) liked each other![/bold white]
[bold bright_cyan]Compatibility Score: {match.compatibility_score}%[/bold bright_cyan]

[italic bright_green]"{match.icebreaker}"[/italic bright_green]
"""
    console.print(Panel(banner.strip(), border_style="bold hot_pink", padding=(1, 2)))


def run_chat_session(engine: MatchingEngine, match_id: str) -> None:
    match = engine.repo.get_match(match_id)
    if not match:
        console.print(f"[red]Match {match_id} not found![/red]")
        return
    animal = engine.repo.get_profile(match.animal_id)
    if not animal:
        console.print("[red]Animal profile not found![/red]")
        return

    console.print(Panel(
        f"[bold]Chatting with [hot_pink]{animal.name}[/hot_pink] ({animal.species})[/bold]\n"
        f"[dim]Type your message, or type 'exit' / 'back' to return to swiping.[/dim]",
        border_style="bright_blue"
    ))

    # Print past messages
    for msg in match.messages:
        prefix = "[bold green]You[/bold green]" if msg.is_user else f"[bold hot_pink]{animal.name}[/bold hot_pink]"
        console.print(f"{prefix}: {msg.content}")

    while True:
        try:
            user_input = Prompt.ask("\n[bold green]You[/bold green]")
            if not user_input.strip():
                continue
            if user_input.lower().strip() in ("exit", "back", "quit", ":q"):
                break

            user_msg, reply = engine.send_chat_message(match_id, user_input)
            console.print(f"[bold hot_pink]{animal.name}[/bold hot_pink]: {reply.content}")
        except (KeyboardInterrupt, EOFError):
            break


def interactive_swipe_loop(engine: MatchingEngine) -> None:
    console.print(Panel.fit(
        "[bold hot_pink]🐾 Welcome to ANIMAL TINDER! 🐾[/bold hot_pink]\n"
        "[italic]Find playdates, cuddle companions, and forever homes for furry friends.[/italic]",
        border_style="hot_pink",
    ))

    while True:
        unswiped = engine.repo.get_unswiped_profiles(limit=1)
        if not unswiped:
            console.print("\n[bold yellow]🎉 You've seen all animal profiles in your deck![/bold yellow]")
            choice = Prompt.ask(
                "[M]atches, [R]eset deck, or [Q]uit?",
                choices=["m", "r", "q", "M", "R", "Q"],
                default="m",
            ).lower()
            if choice == "r":
                engine.repo.reset_swipes()
                console.print("[green]Deck reset successfully![/green]")
                continue
            elif choice == "m":
                show_matches_menu(engine)
                continue
            else:
                break

        current_animal = unswiped[0]
        remaining = len(engine.repo.get_unswiped_profiles(limit=100))
        display_card(current_animal, remaining)

        action_choice = Prompt.ask(
            "[bold white][[bold green]L[/bold green]]ike  "
            "[[bold red]P[/bold red]]ass  "
            "[[bold cyan]S[/bold cyan]]uper Like  "
            "[[bold yellow]R[/bold yellow]]ewind  "
            "[[bold magenta]M[/bold magenta]]atches  "
            "[[bold blue]Q[/bold blue]]uit[/bold white]",
            default="l",
        ).lower().strip()

        if action_choice in ("q", "quit", "exit"):
            console.print("[cyan]Happy tails! See you next time! 🐾[/cyan]")
            break
        elif action_choice in ("l", "like"):
            record, match = engine.swipe(current_animal.id, SwipeType.LIKE)
            if match:
                show_match_banner(current_animal, match)
                if Prompt.ask("Start chatting now?", choices=["y", "n"], default="y").lower() == "y":
                    run_chat_session(engine, match.id)
            else:
                console.print("[dim]Liked! Moving to next friend...[/dim]\n")
        elif action_choice in ("p", "pass"):
            engine.swipe(current_animal.id, SwipeType.PASS)
            console.print("[dim]Passed.[/dim]\n")
        elif action_choice in ("s", "super"):
            record, match = engine.swipe(current_animal.id, SwipeType.SUPER_LIKE)
            if match:
                show_match_banner(current_animal, match)
                if Prompt.ask("Start chatting now?", choices=["y", "n"], default="y").lower() == "y":
                    run_chat_session(engine, match.id)
            else:
                console.print("[cyan]Super Liked![/cyan]\n")
        elif action_choice in ("r", "rewind"):
            last = engine.rewind()
            if last:
                animal = engine.repo.get_profile(last.animal_id)
                name = animal.name if animal else "profile"
                console.print(f"[yellow]Rewound swipe on {name}![/yellow]\n")
            else:
                console.print("[yellow]No swipes to rewind![/yellow]\n")
        elif action_choice in ("m", "matches"):
            show_matches_menu(engine)


def show_matches_menu(engine: MatchingEngine) -> None:
    matches = engine.repo.list_matches()
    if not matches:
        console.print("[yellow]No matches yet! Keep swiping to meet animal friends! 🐾[/yellow]\n")
        return

    table = Table(title="🐾 Your Animal Matches", border_style="hot_pink")
    table.add_column("#", style="dim", width=4)
    table.add_column("Name", style="bold hot_pink")
    table.add_column("Species", style="cyan")
    table.add_column("Score", style="green")
    table.add_column("Rescue?", style="yellow")
    table.add_column("Last Message", style="italic")

    for idx, m in enumerate(matches, 1):
        animal = engine.repo.get_profile(m.animal_id)
        name = animal.name if animal else m.animal_id
        species = animal.species if animal else "?"
        rescue = "🏡 Yes" if animal and animal.is_rescue else "No"
        last_msg = m.messages[-1].content[:35] + "..." if m.messages else ""
        table.add_row(str(idx), name, species, f"{m.compatibility_score}%", rescue, last_msg)

    console.print(table)
    choice = Prompt.ask(
        "\nEnter number to chat with match, or [B]ack",
        default="b",
    ).strip()

    if choice.isdigit():
        idx = int(choice) - 1
        if 0 <= idx < len(matches):
            run_chat_session(engine, matches[idx].id)


def print_stats(engine: MatchingEngine) -> None:
    stats = engine.repo.get_stats()
    table = Table(title="🐾 Animal Tinder Stats", border_style="hot_pink")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="bold green")

    table.add_row("Total Swipes", str(stats.total_swipes))
    table.add_row("Likes ❤️", str(stats.likes))
    table.add_row("Passes ✕", str(stats.passes))
    table.add_row("Super Likes ⭐", str(stats.super_likes))
    table.add_row("Total Matches 🐾", str(stats.matches_count))
    table.add_row("Match Rate %", f"{stats.match_rate}%")

    console.print(table)


def main(args: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="animal-tinder",
        description="Animal Tinder: The Furry Connection for Dating, Playdates, and Rescues",
    )
    subparsers = parser.add_subparsers(dest="tinder_cmd", help="Subcommand to execute")

    # swipe subcommand (default)
    subparsers.add_parser("swipe", help="Launch interactive terminal card swiping")

    # matches subcommand
    subparsers.add_parser("matches", help="List and chat with all matched animals")

    # chat subcommand
    chat_parser = subparsers.add_parser("chat", help="Chat with a specific matched animal")
    chat_parser.add_argument("name", nargs="?", help="Name or ID of matched animal")

    # list subcommand
    subparsers.add_parser("list", help="List all animal profiles in catalog")

    # stats subcommand
    subparsers.add_parser("stats", help="Display swiping stats")

    # web subcommand
    web_parser = subparsers.add_parser("web", help="Launch the modern FastAPI web app")
    web_parser.add_argument("--port", "-p", type=int, default=8000, help="Web server port (default: 8000)")
    web_parser.add_argument("--host", default="0.0.0.0", help="Web server host (default: 0.0.0.0)")

    parsed = parser.parse_args(args)
    cmd = parsed.tinder_cmd or "swipe"

    repo = ProfileRepository()
    engine = MatchingEngine(repository=repo)

    if cmd == "swipe":
        interactive_swipe_loop(engine)
    elif cmd == "matches":
        show_matches_menu(engine)
    elif cmd == "stats":
        print_stats(engine)
    elif cmd == "list":
        profiles = repo.list_profiles()
        table = Table(title="🐾 Animal Catalog", border_style="cyan")
        table.add_column("Name", style="bold hot_pink")
        table.add_column("Species", style="cyan")
        table.add_column("Breed", style="white")
        table.add_column("Age", style="yellow")
        table.add_column("Looking For", style="magenta")
        table.add_column("Rescue?", style="green")
        for p in profiles:
            rescue = "🏡 Yes" if p.is_rescue else "No"
            table.add_row(p.name, p.species, p.breed, p.display_age(), p.looking_for, rescue)
        console.print(table)
    elif cmd == "chat":
        matches = repo.list_matches()
        if not matches:
            console.print("[yellow]No matches yet to chat with! Swipe first![/yellow]")
            return 0
        target = parsed.name
        selected_match = None
        if target:
            for m in matches:
                a = repo.get_profile(m.animal_id)
                if a and (a.name.lower() == target.lower() or a.id == target):
                    selected_match = m
                    break
        if not selected_match:
            selected_match = matches[0]
        run_chat_session(engine, selected_match.id)
    elif cmd == "web":
        import uvicorn
        from .web import app
        console.print(f"[bold green]🐾 Starting Animal Tinder Web App on http://{parsed.host}:{parsed.port}...[/bold green]")
        uvicorn.run(app, host=parsed.host, port=parsed.port)

    return 0


if __name__ == "__main__":
    sys.exit(main())
