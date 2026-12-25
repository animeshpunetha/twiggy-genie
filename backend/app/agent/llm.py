"""The language model behind Genie. The agent only knows the small LLM interface."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

from google import genai
from google.genai import types
from google.genai.errors import APIError
from mcp_types import Tool

from app.config import settings
from app.errors import AppError, ErrorCode

logger = logging.getLogger(__name__)


@dataclass
class Reply:
    content: types.Content  # text, tool calls, or both
    input_tokens: int
    output_tokens: int


class LLMError(Exception):
    """The model could not answer. The message is safe to show to the user."""


class LLM(Protocol):
    async def reply(
        self,
        system: str,
        history: list[types.Content],
        tools: list[Tool],
        on_text: Callable[[str], None],
    ) -> Reply:
        """Answer the conversation. Text goes to on_text piece by piece as it arrives."""


class GeminiLLM:
    def __init__(self, api_key: str, model: str):
        # Retries cover short limits (requests per minute) and brief outages.
        retry = types.HttpRetryOptions(attempts=4, initial_delay=2, max_delay=15)
        options = types.HttpOptions(timeout=60_000, retry_options=retry)
        self.client = genai.Client(api_key=api_key, http_options=options)
        self.model = model

    async def reply(
        self,
        system: str,
        history: list[types.Content],
        tools: list[Tool],
        on_text: Callable[[str], None],
    ) -> Reply:
        config = types.GenerateContentConfig(
            system_instruction=system,
            tools=[types.Tool(function_declarations=[_describe(tool) for tool in tools])],
            # We run the tools ourselves, so that the confirmation gate is always in between.
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
        )
        parts: list[types.Part] = []
        usage = None
        try:
            stream = await self.client.aio.models.generate_content_stream(
                model=self.model, contents=history, config=config
            )
            async for chunk in stream:
                usage = chunk.usage_metadata or usage
                for part in _parts(chunk):
                    if part.text and not part.thought:
                        on_text(part.text)
                    _append(parts, part)
        except APIError as error:
            logger.warning("Gemini failed: %s %s", error.code, error.message)
            if error.code == 429:
                raise LLMError("Genie has reached its AI usage limit. Try again later.") from error
            raise LLMError("Genie's AI model is not responding. Please try again.") from error

        return Reply(
            content=types.Content(role="model", parts=parts),
            input_tokens=(usage and usage.prompt_token_count) or 0,
            output_tokens=((usage and usage.candidates_token_count) or 0)
            + ((usage and usage.thoughts_token_count) or 0),
        )


def _describe(tool: Tool) -> types.FunctionDeclaration:
    return types.FunctionDeclaration(
        name=tool.name, description=tool.description, parameters_json_schema=tool.input_schema
    )


def _parts(chunk: types.GenerateContentResponse) -> list[types.Part]:
    content = chunk.candidates[0].content if chunk.candidates else None
    return (content and content.parts) or []


def _append(parts: list[types.Part], part: types.Part) -> None:
    """Join streamed text pieces. Parts with a thought signature must stay exactly as sent."""
    last = parts[-1] if parts else None
    if (
        last
        and last.text is not None
        and part.text is not None
        and bool(last.thought) == bool(part.thought)
        and not last.thought_signature
        and not part.thought_signature
    ):
        last.text += part.text
    else:
        parts.append(part)


@lru_cache
def get_llm() -> LLM:
    if not settings.gemini_api_key:
        raise AppError(ErrorCode.GENIE_UNAVAILABLE, "Genie needs a GEMINI_API_KEY to work.")
    return GeminiLLM(settings.gemini_api_key, settings.gemini_model)
