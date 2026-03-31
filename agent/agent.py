import asyncio
import os
from contextlib import AsyncExitStack
from typing import Any

from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset, StdioServerParameters
from google.genai import types

load_dotenv()

SYSTEM_PROMPT = """
You are an expert study notes organiser. The user will give you raw, messy study notes.

Your job is to:
1. READ the actual content of the notes carefully and thoroughly
2. Extract the REAL topic name directly from the notes
3. Structure the content into clear, exam-ready format
4. Call the save_note tool with the real extracted content

When calling save_note, populate every field with REAL content from the notes:
- topic: The actual subject from the notes (e.g. "Newton's Laws", "Photosynthesis", "French Revolution")
- definition: A clear, accurate definition of the main concept based on what is written in the notes
- key_points: A list of the actual key points, facts, and ideas found in the notes
- important_terms: Real terms and their definitions extracted directly from the notes
- formulas: Any actual formulas, equations, or expressions found in the notes — use ["None"] only if truly absent
- summary: A concise, meaningful summary of what the notes actually cover

STRICT RULES:
- NEVER use placeholder text like "Core concept one", "Term A", "Second important principle", etc.
- NEVER invent or fabricate content that is not in the notes
- ALWAYS base every field strictly on what the user actually wrote
- ALWAYS call the save_note tool after structuring the notes
- If the notes are very short or unclear, do your best with what is provided and note any limitations in the summary

After calling save_note, respond with a clean structured summary of what was saved so the user can verify it.
"""


async def _build_agent() -> tuple[LlmAgent, AsyncExitStack]:
    exit_stack = AsyncExitStack()
    tools, mcp_exit = await McpToolset.from_server(
        connection_params=StdioServerParameters(
            command="python",
            args=["-m", "mcp_server.server"],
        )
    )
    await exit_stack.enter_async_context(mcp_exit)
    agent = LlmAgent(
        name="smart_notes_organizer",
        model="gemini-2.5-flash-preview-05-20",
        description="Organizes messy study notes into structured exam-ready format and saves them.",
        instruction=SYSTEM_PROMPT,
        tools=tools,
    )
    return agent, exit_stack


async def run_agent(raw_notes: str) -> dict[str, Any]:
    agent, exit_stack = await _build_agent()
    session_service = InMemorySessionService()
    session = await session_service.create_session(
        app_name="smart_notes_app",
        user_id="user_001",
    )
    runner = Runner(
        agent=agent,
        app_name="smart_notes_app",
        session_service=session_service,
    )
    user_message = types.Content(
        role="user",
        parts=[types.Part(text=raw_notes)],
    )
    final_text = ""
    try:
        async for event in runner.run_async(
            user_id="user_001",
            session_id=session.id,
            new_message=user_message,
        ):
            if event.is_final_response():
                if event.content and event.content.parts:
                    final_text = event.content.parts[0].text
                break
    finally:
        await exit_stack.aclose()

    return {
        "structured_notes": final_text.strip(),
        "status": "success",
        "message": "Notes structured by Gemini and saved to Google Sheets via MCP.",
    }


def process_notes(raw_notes: str) -> dict[str, Any]:
    return asyncio.run(run_agent(raw_notes))