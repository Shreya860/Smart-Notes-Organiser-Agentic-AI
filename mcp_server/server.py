"""MCP Server — save_note and get_notes tools backed by Google Sheets."""

import asyncio
import json
from datetime import datetime
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent
from mcp_server.sheets import SheetsClient

app = Server("smart-notes-mcp")
_sheets: SheetsClient | None = None

def get_sheets() -> SheetsClient:
    global _sheets
    if _sheets is None:
        _sheets = SheetsClient()
    return _sheets


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="save_note",
            description="Save a structured study note to Google Sheets.",
            inputSchema={
                "type": "object",
                "properties": {
                    "topic":           {"type": "string"},
                    "definition":      {"type": "string"},
                    "key_points":      {"type": "array", "items": {"type": "string"}},
                    "important_terms": {"type": "array", "items": {"type": "string"}},
                    "formulas":        {"type": "array", "items": {"type": "string"}},
                    "summary":         {"type": "string"},
                },
                "required": ["topic","definition","key_points","important_terms","formulas","summary"],
            },
        ),
        Tool(
            name="get_notes",
            description="Retrieve saved notes from Google Sheets. Optional topic_filter.",
            inputSchema={
                "type": "object",
                "properties": {
                    "topic_filter": {"type": "string"}
                },
                "required": [],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    sh = get_sheets()

    if name == "save_note":
        ts  = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        row = [
            ts,
            arguments["topic"],
            arguments["definition"],
            "\n".join(f"• {p}" for p in arguments["key_points"]),
            "\n".join(f"• {t}" for t in arguments["important_terms"]),
            "\n".join(arguments["formulas"]) if arguments["formulas"] != ["None"] else "None",
            arguments["summary"],
        ]
        result = sh.append_row(row)
        return [TextContent(type="text", text=json.dumps({
            "status": "success",
            "message": f"Note on '{arguments['topic']}' saved.",
            "row": result, "timestamp": ts,
        }))]

    if name == "get_notes":
        tf   = arguments.get("topic_filter", "").lower()
        rows = sh.get_all_notes()
        if tf:
            rows = [r for r in rows if tf in r.get("topic", "").lower()]
        return [TextContent(type="text", text=json.dumps({
            "status": "success", "count": len(rows), "notes": rows,
        }))]

    return [TextContent(type="text", text=json.dumps({"status": "error", "message": f"Unknown: {name}"}))]


async def main():
    async with stdio_server() as (r, w):
        await app.run(r, w, app.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())