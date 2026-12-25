"""Server-Sent Events: one long HTTP response that keeps sending small JSON messages."""

import json
from collections.abc import AsyncIterator

from fastapi.responses import StreamingResponse


def format_event(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


def stream_events(events: AsyncIterator[str]) -> StreamingResponse:
    return StreamingResponse(
        events,
        media_type="text/event-stream",
        # Tell proxies to pass each event on at once instead of collecting them.
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
