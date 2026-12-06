"""Bound the in-memory conversation context before sending a user turn."""

import asyncio
from collections.abc import Iterable

from loguru import logger
from pipecat.processors.aggregators.llm_context import LLMContext, LLMContextMessage
from pipecat.services.llm_service import LLMService


SUMMARY_PROMPT = """Summarize the older part of a conversation for the same assistant.
Keep durable user preferences, facts, decisions, unresolved questions, and references
that may matter later. Do not invent details. Write a compact factual summary only."""
SUMMARY_TIMEOUT_SECONDS = 12
SUMMARY_TOKEN_FRACTION = 0.2
RECENT_TURNS_TO_KEEP = 3
SUMMARY_PREFIX = "Earlier conversation summary: "


class ConversationContextCompactor:
    """Compact older turns while preserving the newest complete turns and current input."""

    def __init__(self, context: LLMContext, llm: LLMService, budget_units: int) -> None:
        if budget_units <= 0:
            raise ValueError("Context budget must be positive.")
        self._context = context
        self._llm = llm
        self._budget_units = budget_units

    async def prepare_request(self, current_question: str) -> bool:
        """Return False only when the current question alone exceeds the budget."""
        question_cost = self._estimate_text(current_question)
        if question_cost > self._budget_units:
            return False

        messages = list(self._context.messages)
        if self._estimate_messages(messages) + question_cost <= self._budget_units:
            return True

        recent_start = max(0, len(messages) - RECENT_TURNS_TO_KEEP * 2)
        older_messages = messages[:recent_start]
        recent_messages = messages[recent_start:]

        while (
            recent_messages
            and self._estimate_messages(recent_messages) + question_cost > self._budget_units
        ):
            recent_messages = recent_messages[2:]

        available_units = self._budget_units - question_cost - self._estimate_messages(recent_messages)
        if not older_messages:
            self._context.set_messages(recent_messages)
            return True

        summary_units = min(
            max(0, available_units - self._estimate_text(SUMMARY_PREFIX)),
            max(0, int(self._budget_units * SUMMARY_TOKEN_FRACTION)),
        )
        summary = await self._summarize(older_messages, summary_units) if summary_units else None
        if (
            summary is None
            or self._estimate_text(f"{SUMMARY_PREFIX}{summary}") > available_units
        ):
            excerpt_units = max(0, available_units - self._estimate_text(SUMMARY_PREFIX))
            summary = self._bounded_excerpt(older_messages, excerpt_units)
            logger.warning("No usable conversation summary; retaining a bounded history excerpt.")

        compacted: list[LLMContextMessage] = []
        if summary:
            compacted.append({"role": "user", "content": f"{SUMMARY_PREFIX}{summary}"})
        compacted.extend(recent_messages)
        self._context.set_messages(compacted)
        return True

    async def _summarize(self, messages: list[LLMContextMessage], max_units: int) -> str | None:
        transcript = self._format_messages(messages)
        if not transcript:
            return None

        summary_context = LLMContext(
            messages=[{"role": "user", "content": f"Older conversation:\n{transcript}"}]
        )
        try:
            result = await asyncio.wait_for(
                self._llm.run_inference(
                    summary_context,
                    max_tokens=max(1, max_units),
                    system_instruction=SUMMARY_PROMPT,
                ),
                timeout=SUMMARY_TIMEOUT_SECONDS,
            )
        except Exception as error:
            logger.warning("Conversation summary failed: {}", error)
            return None
        return result.strip() if result and result.strip() else None

    @classmethod
    def _bounded_excerpt(cls, messages: list[LLMContextMessage], max_units: int) -> str:
        excerpt_limit = max_units * 4
        if excerpt_limit <= 0:
            return ""
        transcript = cls._format_messages(messages)
        return transcript[-excerpt_limit:]

    @classmethod
    def _format_messages(cls, messages: Iterable[LLMContextMessage]) -> str:
        parts: list[str] = []
        for message in messages:
            role = str(message.get("role", "unknown"))
            content = message.get("content", "")
            if isinstance(content, str):
                text = content
            elif isinstance(content, list):
                text = " ".join(
                    str(item.get("text", ""))
                    for item in content
                    if isinstance(item, dict) and item.get("type") == "text"
                )
            else:
                text = ""
            if text:
                parts.append(f"{role}: {text}")
        return "\n".join(parts)

    @classmethod
    def _estimate_messages(cls, messages: Iterable[LLMContextMessage]) -> int:
        return sum(cls._estimate_text(cls._format_messages([message])) for message in messages)

    @staticmethod
    def _estimate_text(text: str) -> int:
        return (len(text) + 3) // 4 + 10
