"""Translate display states into USB serial commands."""

from collections.abc import Awaitable, Callable

from backend.modules.voice_agent.application.turns import TurnCoordinator
from backend.modules.voice_agent.infrastructure.face_state import FaceStateObserver

STATE_COMMANDS = {
    "idle": b"i", "listening": b"l", "processing": b"p", "speaking": b"s", "error": b"e",
}


class SerialFaceObserver(FaceStateObserver):
    def __init__(
        self, send: Callable[[bytes], Awaitable[bool]], coordinator: TurnCoordinator, *, realtime: bool,
    ) -> None:
        async def send_state(state: str) -> bool:
            return await send(STATE_COMMANDS[state])

        super().__init__(send_state, coordinator, realtime=realtime)
