"""Conversation decisions shared by host input and playback adapters."""

import re
import time
from collections.abc import Callable
from dataclasses import dataclass

from backend.modules.voice_agent.application.wake_phrase import command_after_wake_phrase


PERSIAN_LETTER = re.compile(r"[\u0620-\u063f\u0641-\u064a\u066e-\u06d3\u06fa-\u06fc]")
LATIN_LETTER = re.compile(r"[a-z]", re.IGNORECASE)
FOLLOW_UP_SECONDS = 30
# "Yes, I'm listening." in Persian.
PERSIAN_ACKNOWLEDGEMENT = "\u0628\u0644\u0647\u060c \u06af\u0648\u0634 \u0645\u06cc\u200c\u062f\u0645."


@dataclass(frozen=True)
class Acknowledge:
    text: str


@dataclass(frozen=True)
class SubmitRequest:
    text: str


class TurnCoordinator:
    def __init__(self, *, always_listen: bool = False, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._always_listen = always_listen
        self._listen_until = 0.0
        self._speaking = False
        self.language = "en"

    def playback_started(self) -> None:
        self._speaking = True

    def playback_finished(self) -> None:
        self._speaking = False
        self._listen_until = self._clock() + FOLLOW_UP_SECONDS

    def transcript(self, text: str, language: str | None) -> Acknowledge | SubmitRequest | None:
        text = text.strip()
        if self._speaking or not text:
            return None
        command = command_after_wake_phrase(text)
        now = self._clock()
        expired = now >= self._listen_until
        if command is None:
            if expired and not self._always_listen:
                return None
            command = text

        if expired:
            self.language = "en"
        language_text = command or text
        persian = bool(PERSIAN_LETTER.search(language_text))
        latin = bool(LATIN_LETTER.search(language_text))
        if persian != latin:
            self.language = "fa" if persian else "en"
        elif language in ("fa", "en"):
            self.language = language

        self._listen_until = now + FOLLOW_UP_SECONDS
        if command:
            return SubmitRequest(command)
        return Acknowledge(PERSIAN_ACKNOWLEDGEMENT if self.language == "fa" else "Yes, I'm listening.")
