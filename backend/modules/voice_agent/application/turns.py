"""Conversation decisions shared by host input and playback adapters."""

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from backend.modules.voice_agent.application.wake_phrase import command_after_wake_phrase


PERSIAN_LETTER = re.compile(r"[\u0620-\u063f\u0641-\u064a\u066e-\u06d3\u06fa-\u06fc]")
LATIN_LETTER = re.compile(r"[a-z]", re.IGNORECASE)
FOLLOW_UP_SECONDS = 30
# "Yes, I'm listening." in Persian.
PERSIAN_ACKNOWLEDGEMENT = "\u0628\u0644\u0647\u060c \u06af\u0648\u0634 \u0645\u06cc\u200c\u062f\u0645."


class ConversationState(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    PROCESSING = "processing"
    SPEAKING = "speaking"


@dataclass(frozen=True)
class Acknowledge:
    text: str
    turn_id: int


@dataclass(frozen=True)
class SubmitRequest:
    text: str
    turn_id: int


@dataclass(frozen=True)
class CancelTurn:
    turn_id: int


@dataclass(frozen=True)
class ErrorFeedback:
    message: str
    ready_beep: bool


@dataclass(frozen=True)
class SpeechStart:
    turn_id: int
    state: ConversationState


class TurnCoordinator:
    def __init__(
        self, *, always_listen: bool = False, robot: bool = False,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._clock = clock
        self._always_listen = always_listen
        self._robot = robot
        self._state = ConversationState.IDLE
        self._listen_until = 0.0
        self._cue_pending = False
        self._cue_playing = False
        self.turn_id = 0
        self.language = "en"

    @property
    def state(self) -> ConversationState:
        if self._state == ConversationState.LISTENING and self._clock() >= self._listen_until:
            self._state = ConversationState.IDLE
        return self._state

    def _listen(self) -> None:
        self._state = ConversationState.LISTENING
        self._listen_until = self._clock() + FOLLOW_UP_SECONDS

    def _acknowledge(self) -> Acknowledge:
        self._listen()
        self._cue_pending = True
        if self._robot:
            return Acknowledge("Beepo!", self.turn_id)
        text = PERSIAN_ACKNOWLEDGEMENT if self.language == "fa" else "Yes, I'm listening."
        return Acknowledge(text, self.turn_id)

    def tap(self) -> Acknowledge | CancelTurn | None:
        state = self.state
        if state == ConversationState.LISTENING:
            self._listen()
            return None
        previous = self.turn_id
        self.turn_id += 1
        self._cue_playing = self._cue_pending = False
        if state in (ConversationState.PROCESSING, ConversationState.SPEAKING):
            self._listen()
            return CancelTurn(previous)
        return self._acknowledge()

    def playback_started(self, turn_id: int) -> None:
        if turn_id != self.turn_id:
            return
        if self._cue_pending:
            self._cue_playing = True
        elif self._state == ConversationState.PROCESSING:
            self._state = ConversationState.SPEAKING

    def playback_finished(self, turn_id: int) -> None:
        if turn_id != self.turn_id or not (self._cue_playing or self._state == ConversationState.SPEAKING):
            return
        self._cue_playing = self._cue_pending = False
        self._listen()

    def prepare_retry_prompt(self, turn_id: int) -> bool:
        """Schedule a spoken input prompt and reopen listening after playback."""
        if turn_id != self.turn_id or self._state != ConversationState.PROCESSING:
            return False
        self.turn_id += 1
        self._cue_pending = True
        self._cue_playing = False
        return True

    def service_failed(
        self, turn_id: int, *, connected: bool = True, microphone_enabled: bool = True,
    ) -> ErrorFeedback | None:
        if turn_id != self.turn_id:
            return None
        self.turn_id += 1
        self._cue_playing = self._cue_pending = False
        self._state = ConversationState.IDLE
        if self._robot and connected:
            if microphone_enabled:
                self._listen()
            return ErrorFeedback("Voice service error", ready_beep=microphone_enabled)
        return None

    def speech_started(self) -> SpeechStart:
        state = ConversationState.SPEAKING if self._cue_playing else self.state
        return SpeechStart(self.turn_id, state)

    def transcript(
        self, text: str, language: str | None, *, started: SpeechStart | None = None,
    ) -> Acknowledge | SubmitRequest | None:
        start = started or self.speech_started()
        text = text.strip()
        if not text or start.turn_id != self.turn_id:
            return None
        if start.state in (ConversationState.SPEAKING, ConversationState.PROCESSING):
            return None
        command = command_after_wake_phrase(text)
        if command == "" and start.state == ConversationState.LISTENING:
            command = text
        if command is None:
            if start.state == ConversationState.IDLE and not self._always_listen:
                return None
            command = text

        if start.state == ConversationState.IDLE:
            self.language = "en"
        language_text = command or text
        persian = bool(PERSIAN_LETTER.search(language_text))
        latin = bool(LATIN_LETTER.search(language_text))
        if persian != latin:
            self.language = "fa" if persian else "en"
        elif language in ("fa", "en"):
            self.language = language

        self.turn_id += 1
        self._cue_pending = self._cue_playing = False
        if command:
            self._state = ConversationState.PROCESSING
            return SubmitRequest(command, self.turn_id)
        return self._acknowledge()
