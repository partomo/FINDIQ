"""Translate voice activity and conversation state into display states."""

import time
from collections.abc import Awaitable, Callable

from pipecat.frames.frames import (
    BotStartedSpeakingFrame, BotStoppedSpeakingFrame, ErrorFrame, TranscriptionFrame,
    ProposedUserStartedSpeakingFrame, ProposedUserStoppedSpeakingFrame,
    UserStartedSpeakingFrame, UserStoppedSpeakingFrame,
    VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame,
)
from pipecat.observers.base_observer import BaseObserver, FramePushed
from pipecat.processors.frame_processor import FrameDirection

from backend.modules.voice_agent.application.turns import TurnCoordinator

class FaceStateObserver(BaseObserver):
    """Send state changes to a display adapter while audio flows."""

    def __init__(
        self, send: Callable[[str], Awaitable[bool]], coordinator: TurnCoordinator, *, realtime: bool,
    ) -> None:
        super().__init__(observe_every_push=False)
        self._send = send
        self._coordinator = coordinator
        self._realtime = realtime
        self._last: str | None = None
        self._activity: str | None = None
        self._deadline = 0.0
        self._error_until = 0.0
        self._user_speaking = False
        self._next_check = 0.0

    async def on_push_frame(self, data: FramePushed) -> None:
        frame = data.frame
        if isinstance(frame, ErrorFrame):
            self._error_until = time.monotonic() + 3.0
            if self._last != "error" and await self._send("error"):
                self._last = "error"
            return
        if data.direction != FrameDirection.DOWNSTREAM:
            return
        now = time.monotonic()
        event = True
        if isinstance(frame, (VADUserStartedSpeakingFrame, UserStartedSpeakingFrame, ProposedUserStartedSpeakingFrame)):
            self._user_speaking = True
            self._activity, self._deadline = "listening", 0.0
        elif isinstance(frame, (VADUserStoppedSpeakingFrame, UserStoppedSpeakingFrame, ProposedUserStoppedSpeakingFrame)):
            self._user_speaking = False
            self._activity, self._deadline = "processing", now + 15.0
        elif isinstance(frame, TranscriptionFrame) and not self._realtime:
            self._activity, self._deadline = None, 0.0
        elif isinstance(frame, BotStartedSpeakingFrame):
            self._activity, self._deadline = "speaking", 0.0
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self._activity = "listening"
            self._deadline = 0.0 if self._user_speaking else now + 30.0
        else:
            event = False
        if not event and now < self._next_check:
            return
        self._next_check = now + 0.1
        if self._deadline and now >= self._deadline:
            self._activity, self._deadline = None, 0.0
        if self._realtime:
            state = self._activity or "idle"
        else:
            state = self._activity or self._coordinator.state.value
            # The coordinator owns the follow-up window after playback.
            if self._activity == "listening" and not self._user_speaking:
                state = self._coordinator.state.value
        if now < self._error_until:
            state = "error"
        if state != self._last and await self._send(state):
            self._last = state
