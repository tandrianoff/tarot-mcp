"""FastMCP client for the Tarot MCP server.

By default it launches server.py as a subprocess over stdio. Pass --url to talk
to a server already running over HTTP (e.g. http://127.0.0.1:8000/mcp).

Examples:
    python client.py demo
    python client.py card "The Tower"
    python client.py search love --field upright
    python client.py list --suit cups
    python client.py draw --spread celtic-cross
    python client.py tools
    python client.py --url http://127.0.0.1:8000/mcp card death
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import textwrap
from pathlib import Path

from fastmcp import Client
from fastmcp.exceptions import ToolError

SERVER = Path(__file__).with_name("server.py")


def wrap(text: str, indent: str = "    ") -> str:
    return textwrap.fill(text, width=88, initial_indent=indent, subsequent_indent=indent)


def show_card(c: dict) -> None:
    head = f"{c['name']}  [{c['id']}]  — {c['arcana']} arcana" + (f", {c['suit']}" if c.get("suit") else "")
    print(head)
    print("  Upright:");  print(wrap(c["meaning_upright"]))
    print("  Reversed:"); print(wrap(c["meaning_reversed"]))
    if c.get("description"):
        print("  Imagery:"); print(wrap(c["description"]))


async def call(client: Client, tool: str, **args) -> dict:
    result = await client.call_tool(tool, args)
    return result.data if result.data is not None else result.structured_content


async def run(args: argparse.Namespace) -> None:
    async with Client(args.url or SERVER) as client:
        match args.cmd:
            case "tools":
                for t in await client.list_tools():
                    print(f"- {t.name}: {t.description}")
                print("\nResources:")
                for r in await client.list_resources():
                    print(f"- {r.uri}")
                for r in await client.list_resource_templates():
                    print(f"- {r.uri_template}")
                print("\nPrompts:")
                for p in await client.list_prompts():
                    print(f"- {p.name}: {p.description}")

            case "card":
                show_card(await call(client, "get_card", name=" ".join(args.name)))

            case "search":
                data = await call(client, "search_cards", query=args.query, field=args.field)
                print(f"{data['matches']} match(es) for '{args.query}':\n")
                for c in data["cards"]:
                    show_card(c); print()

            case "list":
                filters = {k: v for k, v in
                           {"suit": args.suit, "arcana": args.arcana, "court": args.court}.items() if v}
                data = await call(client, "list_cards", **filters)
                print(f"{data['count']} card(s):")
                for c in data["cards"]:
                    print(f"  {c['id']}  {c['name']}")

            case "draw":
                data = await call(client, "draw_cards", spread=args.spread, count=args.count,
                                  allow_reversed=not args.upright_only)
                print(f"Spread: {data['spread']}\n")
                for i, c in enumerate(data["cards"], 1):
                    flag = " (reversed)" if c["orientation"] == "reversed" else ""
                    print(f"{i}. {c['position']}: {c['card']}{flag}")
                    print(wrap(c["meaning"]))

            case "resource":
                res = await client.read_resource(args.uri)
                print(json.dumps(json.loads(res[0].text), indent=2)[:4000])

            case "demo":
                print("=== Server capabilities ===")
                print("tools:", [t.name for t in await client.list_tools()])
                print("prompts:", [p.name for p in await client.list_prompts()])
                print("\n=== get_card('the fool') ===")
                show_card(await call(client, "get_card", name="the fool"))
                print("\n=== search_cards('victory') ===")
                data = await call(client, "search_cards", query="victory")
                print(", ".join(c["name"] for c in data["cards"]))
                print("\n=== list_cards(court='queens') ===")
                data = await call(client, "list_cards", court="queens")
                print(", ".join(c["name"] for c in data["cards"]))
                print("\n=== resource tarot://cards/ar13 ===")
                res = await client.read_resource("tarot://cards/ar13")
                print(json.loads(res[0].text)["name"])
                print("\n=== prompt tarot_reading ===")
                p = await client.get_prompt("tarot_reading", {"question": "Should I change careers?"})
                print(p.messages[0].content.text)
                print("\n=== draw_cards('three-card') ===")
                data = await call(client, "draw_cards", spread="three-card")
                for c in data["cards"]:
                    flag = " (reversed)" if c["orientation"] == "reversed" else ""
                    print(f"{c['position']}: {c['card']}{flag} — {c['meaning']}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Tarot MCP client")
    ap.add_argument("--url", help="HTTP MCP endpoint instead of launching server.py over stdio")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="exercise every tool, resource and prompt")
    sub.add_parser("tools", help="list tools, resources and prompts")
    p = sub.add_parser("card", help="look up one card"); p.add_argument("name", nargs="+")
    p = sub.add_parser("search", help="keyword search")
    p.add_argument("query")
    p.add_argument("--field", default="any", choices=["any", "upright", "reversed", "description", "name"])
    p = sub.add_parser("list", help="browse cards")
    p.add_argument("--suit", choices=["wands", "cups", "swords", "pentacles"])
    p.add_argument("--arcana", choices=["major", "minor"])
    p.add_argument("--court", choices=["pages", "knights", "queens", "kings"])
    p = sub.add_parser("draw", help="draw a reading")
    p.add_argument("--spread", default="three-card",
                   choices=["single", "three-card", "situation-action-outcome", "celtic-cross", "custom"])
    p.add_argument("--count", type=int, default=3)
    p.add_argument("--upright-only", action="store_true")
    p = sub.add_parser("resource", help="read a resource URI, e.g. tarot://cards/ar00")
    p.add_argument("uri")
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    try:
        asyncio.run(run(ap.parse_args()))
    except ToolError as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
