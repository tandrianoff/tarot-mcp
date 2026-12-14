"""Tarot MCP server built with FastMCP, backed by https://tarotapi.dev/.

Run directly (stdio transport):   python server.py
Run over HTTP:                     python server.py --http [--port 8000]
"""

from __future__ import annotations

import random
import sys
from typing import Annotated, Literal

import httpx
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import Field

API_BASE = "https://tarotapi.dev/api/v1"

Suit = Literal["wands", "cups", "swords", "pentacles"]
Court = Literal["pages", "knights", "queens", "kings"]

# Common spreads: name -> position labels
SPREADS: dict[str, list[str]] = {
    "single": ["Guidance"],
    "three-card": ["Past", "Present", "Future"],
    "situation-action-outcome": ["Situation", "Action", "Outcome"],
    "celtic-cross": [
        "Present", "Challenge", "Foundation", "Recent past", "Crown / potential",
        "Near future", "Self", "Environment", "Hopes and fears", "Outcome",
    ],
}

mcp = FastMCP(
    name="Tarot",
    instructions=(
        "Tarot card reference and reading tools backed by tarotapi.dev (Rider-Waite "
        "meanings from A.E. Waite's Pictorial Key to the Tarot). Use get_card for one "
        "card by name, search_cards to find cards by keyword, list_cards to browse by "
        "suit/arcana/court rank, and draw_cards to perform a reading with a spread."
    ),
)


async def _get(path: str, params: dict | None = None) -> dict:
    try:
        async with httpx.AsyncClient(base_url=API_BASE, timeout=15) as client:
            resp = await client.get(path, params=params)
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPStatusError as e:
        raise ToolError(f"tarotapi.dev returned HTTP {e.response.status_code} for {path}") from e
    except httpx.HTTPError as e:
        raise ToolError(f"Could not reach tarotapi.dev: {e}") from e


def _summary(card: dict) -> dict:
    """Compact card view (no long imagery description)."""
    return {
        "name": card["name"],
        "id": card["name_short"],
        "arcana": card["type"],
        "suit": card.get("suit"),
        "meaning_upright": card["meaning_up"],
        "meaning_reversed": card["meaning_rev"],
    }


def _full(card: dict) -> dict:
    return {**_summary(card), "value": card["value"], "number": card["value_int"],
            "description": card["desc"]}


async def _find_card(name: str) -> dict:
    """Resolve a card by short id (e.g. 'ar00', 'cuki') or by (partial) name."""
    q = name.strip()
    if len(q) == 4 and q.isalnum():
        try:
            return (await _get(f"/cards/{q.lower()}"))["card"]
        except ToolError:
            pass  # not a short id; fall through to name search
    cards = (await _get("/cards/search", {"name": q}))["cards"]
    if not cards:
        raise ToolError(f"No tarot card matches '{name}'. Try search_cards or list_cards.")
    exact = [c for c in cards if c["name"].lower() == q.lower()]
    return exact[0] if exact else cards[0]


# ---------------------------------------------------------------- tools

@mcp.tool
async def get_card(
    name: Annotated[str, Field(description="Card name like 'The Fool', 'Queen of Cups', 'death', or a short id like 'ar13'")],
) -> dict:
    """Get full details for one tarot card: upright & reversed meanings and the card's imagery."""
    return _full(await _find_card(name))


@mcp.tool
async def search_cards(
    query: Annotated[str, Field(description="Keyword to look for, e.g. 'love', 'betrayal', 'journey'")],
    field: Annotated[
        Literal["any", "upright", "reversed", "description", "name"],
        Field(description="Where to search: any meaning, only upright, only reversed, imagery description, or card name"),
    ] = "any",
) -> dict:
    """Search tarot cards by keyword across meanings, descriptions, or names."""
    param = {"any": "q", "upright": "meaning", "reversed": "meaning_rev",
             "description": "desc", "name": "name"}[field]
    data = await _get("/cards/search", {param: query})
    return {"matches": data["nhits"], "cards": [_summary(c) for c in data["cards"]]}


@mcp.tool
async def list_cards(
    suit: Annotated[Suit | None, Field(description="Only cards of this minor-arcana suit")] = None,
    arcana: Annotated[Literal["major", "minor"] | None, Field(description="Only major or minor arcana")] = None,
    court: Annotated[Court | None, Field(description="Only this court rank across all suits")] = None,
) -> dict:
    """List tarot cards (names and ids), optionally filtered by suit, arcana, or court rank."""
    if suit:
        data = await _get(f"/cards/suits/{suit}")
    elif court:
        data = await _get(f"/cards/courts/{court}")
    else:
        data = await _get("/cards")
    cards = data["cards"]
    if arcana:
        cards = [c for c in cards if c["type"] == arcana]
    if suit and court:
        rank = court.rstrip("s")
        cards = [c for c in cards if c["value"] == rank]
    cards.sort(key=lambda c: (c["type"] != "major", c.get("suit") or "", c["value_int"]))
    return {"count": len(cards), "cards": [{"name": c["name"], "id": c["name_short"]} for c in cards]}


@mcp.tool
async def draw_cards(
    spread: Annotated[
        Literal["single", "three-card", "situation-action-outcome", "celtic-cross", "custom"],
        Field(description="Spread layout; 'custom' draws `count` unlabeled cards"),
    ] = "three-card",
    count: Annotated[int, Field(ge=1, le=78, description="Number of cards for a custom spread")] = 3,
    allow_reversed: Annotated[bool, Field(description="Whether cards may come up reversed")] = True,
) -> dict:
    """Draw random cards for a tarot reading. Each card has a position and is upright or reversed."""
    positions = SPREADS.get(spread) or [f"Card {i + 1}" for i in range(count)]
    data = await _get("/cards/random", {"n": len(positions)})
    reading = []
    for pos, card in zip(positions, data["cards"]):
        reversed_ = allow_reversed and random.random() < 0.5
        reading.append({
            "position": pos,
            "card": card["name"],
            "id": card["name_short"],
            "orientation": "reversed" if reversed_ else "upright",
            "meaning": card["meaning_rev"] if reversed_ else card["meaning_up"],
        })
    return {"spread": spread, "cards": reading}


@mcp.tool
def list_spreads() -> dict:
    """List the available reading spreads and their position labels."""
    return SPREADS


# ---------------------------------------------------------------- resources

@mcp.resource("tarot://cards", mime_type="application/json")
async def all_cards() -> list[dict]:
    """The full 78-card deck with meanings."""
    return [_summary(c) for c in (await _get("/cards"))["cards"]]


@mcp.resource("tarot://cards/{card_id}", mime_type="application/json")
async def card_resource(card_id: str) -> dict:
    """One card by its short id (e.g. ar00 = The Fool, cuki = King of Cups)."""
    return _full((await _get(f"/cards/{card_id.lower()}"))["card"])


# ---------------------------------------------------------------- prompts

@mcp.prompt
def tarot_reading(question: str, spread: str = "three-card") -> str:
    """Ask the assistant to perform and interpret a tarot reading for a question."""
    return (
        f"I'd like a tarot reading. My question: \"{question}\"\n\n"
        f"Use the draw_cards tool with the '{spread}' spread. Then, for each card, explain "
        "its traditional meaning in its position and orientation (use get_card for deeper "
        "imagery if helpful), and finish with a short synthesis tying the cards to my question."
    )


if __name__ == "__main__":
    if "--http" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8000
        mcp.run(transport="http", host="127.0.0.1", port=port, show_banner=False)
    else:
        mcp.run(show_banner=False)
