import os
import sqlite3
import sys
from pathlib import Path

from dotenv import load_dotenv
from pydantic_ai import Agent
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

ROOT = Path(__file__).resolve().parent
console = Console()


def read(query, params=(), *, db_path=None):
    """Read catalog facts through a read-only connection to the shared product DB."""
    with sqlite3.connect(Path(db_path or ROOT / "data/data.sqlite").resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(query, params)]


def create_agent(person_id, model, *, db_path=None, output_type=str, observer=None, quiet=False, extra_instructions=""):
    """Create immutable tools bound to one validated synthetic profile and database."""
    def read_bound(query, params=()):
        return read(query, params, db_path=db_path)

    if not read_bound("SELECT id FROM people WHERE id = ?", (person_id,)):
        raise ValueError("Person ID not found.")

    def report(name, value):
        if observer:
            observer(name, value)
        return value

    def progress(message):
        if not quiet:
            console.print(message)
    def get_profile() -> dict:
        """Read the selected person's saved travel interests and home city."""
        progress("[dim cyan]🔍 Profile read kar raha hai…[/dim cyan]")
        profile = read_bound("SELECT * FROM people WHERE id = ?", (person_id,))[0]
        progress("[dim green]✓ Profile mil gayi[/dim green]")
        return report("get_profile", profile)

    def get_destinations() -> list[dict]:
        """Read destination ideas. Prices and live availability are not provided."""
        progress("[dim cyan]🌍 Destinations fetch kar raha hai…[/dim cyan]")
        destinations = read_bound("SELECT * FROM destinations")
        progress(f"[dim green]✓ {len(destinations)} destinations mili[/dim green]")
        return report("get_destinations", destinations)

    def get_similar_travelers_trips() -> list[dict]:
        """Find other travelers with shared interests and their positive trips (ratings 4–5)."""
        progress("[dim cyan]👥 Similar-interest travelers ki trips check kar raha hai…[/dim cyan]")
        interests = lambda text: {tag.strip().casefold() for tag in text.split(",") if tag.strip()}
        mine = interests(read_bound("SELECT interests FROM people WHERE id = ?", (person_id,))[0]["interests"])
        trips = read_bound(
            "SELECT h.id AS trip_id, p.id AS traveler_id, p.name AS traveler_name, p.interests, "
            "d.id AS destination_id, d.name AS destination, d.country, d.highlights, "
            "h.rating, h.feedback, h.visited_on FROM travel_history h "
            "JOIN people p ON p.id = h.person_id JOIN destinations d ON d.id = h.destination_id "
            "WHERE p.id != ? AND h.rating >= 4", (person_id,),
        )
        matches = []
        for trip in trips:
            theirs = interests(trip.pop("interests"))
            shared = mine & theirs
            if shared:
                matches.append({**trip, "shared_interests": sorted(shared),
                                "similarity": round(len(shared) / len(mine | theirs), 3)})
        matches.sort(key=lambda trip: (trip["similarity"], trip["rating"], trip["visited_on"]), reverse=True)
        progress(f"[dim green]✓ {len(matches)} relevant positive trips mili[/dim green]")
        return report("get_similar_travelers_trips", matches)

    return Agent(
        model, output_type=output_type, retries=1, defer_model_check=True, tools=[get_profile, get_destinations, get_similar_travelers_trips],
        model_settings={"openai_reasoning_effort": "none"},
        instructions=(
            "Recommend travel ideas using the profile and destination tools. Match the user's language. "
            "For destination recommendations, call get_similar_travelers_trips to check peer evidence. "
            "Prefer stronger interest matches and positive feedback when relevant to the current request. "
            "Explain shared interests and actual peer feedback when it informs a suggestion. "
            "Peers are similar-interest travelers, not necessarily friends. Never invent visits or ratings. "
            "If no peers match, use destination ideas normally. Peer trips are evidence, not a guarantee of fit. "
            "For vague requests, offer personalized ideas first without requiring trip details. "
            "Use volunteered preferences and constraints; ask only relevant missing details when needed. "
            "Current requests override saved preferences. Remember follow-ups, but do not reuse old trip "
            "details for a new trip. Never invent prices, availability or claim a trip fits a budget: "
            "the tools provide only destination descriptions, not inventory or quotes." + extra_instructions
        ),
    )


def main():
    load_dotenv(ROOT / ".env")
    if not os.getenv("MODEL") or not os.getenv("OPENAI_API_KEY"):
        sys.exit("Set MODEL and OPENAI_API_KEY in .env.")
    if len(sys.argv) != 2:
        sys.exit("Run: python main.py <person_id>")
    if not read("SELECT id FROM people WHERE id = ?", (sys.argv[1],)):
        sys.exit("Person ID not found in SQLite.")
    agent, history = create_agent(sys.argv[1], os.environ["MODEL"]), []
    console.print(Panel("[bold cyan]Travel Recommendation Agent[/bold cyan]\nTell me your travel mood! [dim]Type exit to stop.[/dim]", border_style="cyan"))
    while True:
        try:
            message = console.input("\n[bold cyan]You:[/bold cyan] ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if message.lower() in {"exit", "quit"}:
            break
        if message:
            with console.status("[yellow]Agent is preparing your response…[/yellow]", spinner="dots"):
                result = agent.run_sync(message, message_history=history)
            history = result.all_messages()
            console.print(Panel(Markdown(result.output), title="[bold green]Agent[/bold green]", border_style="green"))
    console.print("[dim]Chat ended. Happy travels![/dim]")


if __name__ == "__main__":
    main()
