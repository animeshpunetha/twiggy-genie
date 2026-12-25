"""Genie's agent loop: ask the LLM, run the tools it wants, repeat until it answers."""

import logging
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx2
from anyio.to_thread import run_sync
from google.genai import types
from mcp.client.client import Client
from mcp.client.streamable_http import streamable_http_client

from app.agent.gate import may_place_order, spending_limit
from app.agent.llm import LLM, LLMError
from app.db.session import SessionLocal
from app.mcp.server import mcp_app
from app.services import chat

logger = logging.getLogger(__name__)

MAX_STEPS = 10  # LLM calls per user message, so a confused model can't loop forever
MAX_TURNS = 10  # user messages the LLM remembers
NO_ANSWER = "Sorry, I couldn't finish that. Could you say it another way?"
NOT_CONFIRMED = (
    "NOT_CONFIRMED: nothing was ordered. Show the user the preview and ask them to reply yes."
)

Emit = Callable[[dict], None]


@dataclass
class ChatUser:
    id: str
    token: str
    system_prompt: str


async def take_turn(
    llm: LLM, user: ChatUser, conversation_id: str, message: str, emit: Emit
) -> None:
    """Handle one user message. Everything the website shows is sent through emit()."""
    earlier = await run_sync(_load_history, user.id, conversation_id)
    turn = [types.Content(role="user", parts=[types.Part(text=message)])]

    def fail(text: str) -> None:
        emit({"type": "error", "message": text})
        turn.append(types.Content(role="model", parts=[types.Part(text=text)]))

    try:
        async with _connect_to_mcp(user.token) as mcp_client:
            try:
                await _run_loop(llm, mcp_client, user, earlier, turn, emit)
            except LLMError as error:
                fail(str(error))
    except Exception:
        logger.exception("Genie turn failed")
        fail(NO_ANSWER)
    # Saved in one go, so a conversation never contains half a turn.
    await run_sync(_save_history, user.id, conversation_id, turn)


async def _run_loop(
    llm: LLM,
    mcp_client: Client,
    user: ChatUser,
    earlier: list[types.Content],
    turn: list[types.Content],
    emit: Emit,
) -> None:
    tools = (await mcp_client.list_tools()).tools
    usage = {"input_tokens": 0, "output_tokens": 0, "llm_calls": 0, "tool_calls": 0}

    for _ in range(MAX_STEPS):
        reply = await llm.reply(
            user.system_prompt,
            earlier + turn,
            tools,
            on_text=lambda text: emit({"type": "text", "text": text}),
        )
        usage["llm_calls"] += 1
        usage["input_tokens"] += reply.input_tokens
        usage["output_tokens"] += reply.output_tokens
        if not reply.content.parts:
            break
        turn.append(reply.content)

        calls = [part.function_call for part in reply.content.parts if part.function_call]
        if not calls:
            emit({"type": "done", **usage})
            return

        usage["tool_calls"] += len(calls)
        results = [await _run_tool(mcp_client, call, earlier, turn, emit) for call in calls]
        turn.append(types.Content(role="user", parts=results))

    emit({"type": "text", "text": NO_ANSWER})
    turn.append(types.Content(role="model", parts=[types.Part(text=NO_ANSWER)]))
    emit({"type": "done", **usage})


async def _run_tool(
    mcp_client: Client,
    call: types.FunctionCall,
    earlier: list[types.Content],
    turn: list[types.Content],
    emit: Emit,
) -> types.Part:
    arguments = call.args or {}
    if call.name == "preview_order" and (limit := spending_limit(earlier + turn)):
        # The LLM may forget the user's limit. A refused preview has no confirmation id, so an
        # order above the limit can't be placed.
        arguments = {**arguments, "max_total": limit}
    emit({"type": "tool_call", "name": call.name, "arguments": arguments})

    message = turn[0].parts[0].text
    if call.name == "place_order" and not may_place_order(
        arguments.get("confirmation_id"), message, earlier
    ):
        response = {"error": NOT_CONFIRMED}
    else:
        result = await mcp_client.call_tool(call.name, arguments)
        if result.is_error:
            response = {"error": result.content[0].text}
        else:
            response = {"result": result.structured_content}

    emit({"type": "tool_result", "name": call.name, **response})
    return types.Part(
        function_response=types.FunctionResponse(id=call.id, name=call.name, response=response)
    )


@asynccontextmanager
async def _connect_to_mcp(token: str):
    """Use our own /mcp as a normal client, with the user's token, but without a network trip."""
    async with (
        httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=mcp_app),
            headers={"Authorization": f"Bearer {token}"},
        ) as http,
        Client(streamable_http_client("http://genie/mcp", http_client=http)) as client,
    ):
        yield client


# --- Chat history -----------------------------------------------------------


def _load_history(user_id: str, conversation_id: str) -> list[types.Content]:
    with SessionLocal() as session:
        saved = chat.load_messages(session, user_id, conversation_id)
    history = [types.Content.model_validate_json(content) for content in saved]
    turn_starts = [i for i, content in enumerate(history) if _is_user_message(content)]
    return history[turn_starts[-MAX_TURNS] :] if len(turn_starts) > MAX_TURNS else history


def _is_user_message(content: types.Content) -> bool:
    """Tool results also have the role "user", but they contain no text."""
    return content.role == "user" and content.parts[0].text is not None


def _save_history(user_id: str, conversation_id: str, turn: list[types.Content]) -> None:
    contents = [content.model_dump_json(exclude_none=True) for content in turn]
    with SessionLocal() as session:
        chat.save_messages(session, user_id, conversation_id, contents)
