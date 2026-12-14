# Tarot MCP

A [FastMCP](https://gofastmcp.com) server and client for tarot card info and meanings, backed by the free [tarotapi.dev](https://tarotapi.dev/) API (Rider-Waite deck, meanings from A.E. Waite's *Pictorial Key to the Tarot*).

## Setup

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Server (`server.py`)

| Kind | Name | What it does |
|---|---|---|
| tool | `get_card(name)` | Full card: upright/reversed meanings + imagery. Accepts names ("queen of cups", "death") or ids ("ar13") |
| tool | `search_cards(query, field)` | Keyword search in `any` meaning, `upright`, `reversed`, `description`, or `name` |
| tool | `list_cards(suit?, arcana?, court?)` | Browse/filter the deck |
| tool | `draw_cards(spread, count, allow_reversed)` | Random reading: `single`, `three-card`, `situation-action-outcome`, `celtic-cross`, `custom` |
| tool | `list_spreads()` | Spreads and their positions |
| resource | `tarot://cards` | Whole deck as JSON |
| resource | `tarot://cards/{card_id}` | One card by id |
| prompt | `tarot_reading(question, spread)` | Asks the model to draw and interpret a reading |

Run it: `python server.py` (stdio) or `python server.py --http --port 8000` (endpoint `http://127.0.0.1:8000/mcp`).

## Client (`client.py`)

Launches the server over stdio automatically, or use `--url` for an HTTP server.

```powershell
.venv\Scripts\python client.py demo                     # exercise everything
.venv\Scripts\python client.py card the tower
.venv\Scripts\python client.py search love --field upright
.venv\Scripts\python client.py list --suit cups
.venv\Scripts\python client.py draw --spread celtic-cross
.venv\Scripts\python client.py resource tarot://cards/ar00
.venv\Scripts\python client.py --url http://127.0.0.1:8000/mcp card death
```

## Use with Claude Code / Claude Desktop

```powershell
claude mcp add tarot -- C:\projects\claude\tarot-mcp\.venv\Scripts\python.exe C:\projects\claude\tarot-mcp\server.py
```

Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "tarot": {
      "command": "C:\projects\claude\tarot-mcp\.venv\Scripts\python.exe",
      "args": ["C:\projects\claude\tarot-mcp\server.py"]
    }
  }
}
```
