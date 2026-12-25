"""Genie chat over SSE: the reply arrives as a stream of small JSON events."""

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials

from app.agent.genie import ChatUser, take_turn
from app.agent.llm import LLM, get_llm
from app.agent.prompt import build_system_prompt
from app.api.deps import SessionDep, UserDep, bearer
from app.api.rate_limit import RateLimit
from app.schemas import ChatIn

router = APIRouter(prefix="/api", tags=["genie"])

# asyncio keeps only weak references to tasks, so we hold them until they finish.
running_turns: set[asyncio.Task] = set()


@router.post("/chat", dependencies=[Depends(RateLimit(30))])
def send_message(
    data: ChatIn,
    user: UserDep,
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)],
    llm: Annotated[LLM, Depends(get_llm)],
) -> StreamingResponse:
    """Events: conversation, text, tool_call, tool_result, error, done."""
    chat_user = ChatUser(user.id, credentials.credentials, build_system_prompt(user.profile))
    session.close()  # a reply can take a while, so give the database connection back now
    return StreamingResponse(
        _stream_turn(llm, chat_user, str(data.conversation_id), data.message),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def _stream_turn(
    llm: LLM, user: ChatUser, conversation_id: str, message: str
) -> AsyncIterator[str]:
    events: asyncio.Queue[dict | None] = asyncio.Queue()

    # A separate task, so the turn finishes and is saved even if the browser tab closes.
    task = asyncio.create_task(take_turn(llm, user, conversation_id, message, events.put_nowait))
    running_turns.add(task)
    task.add_done_callback(running_turns.discard)
    task.add_done_callback(lambda _: events.put_nowait(None))

    yield _sse({"type": "conversation", "id": conversation_id})
    while (event := await events.get()) is not None:
        yield _sse(event)


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
