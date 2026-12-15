"""Translate the RDP 1.0 audio protocol at the robot WebSocket boundary."""

import json
import asyncio

from fastapi import WebSocket, WebSocketDisconnect
from pipecat.frames.frames import (
    CancelFrame, Frame, InputAudioRawFrame, InputTransportMessageFrame, InterruptionFrame,
    LLMFullResponseEndFrame, LLMFullResponseStartFrame, OutputAudioRawFrame,
    OutputTransportMessageFrame, TTSSpeakFrame, TTSStoppedFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.serializers.base_serializer import FrameSerializer
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from pipecat.transports.local.audio import LocalAudioTransport, LocalAudioTransportParams

from backend.modules.voice_agent.application.turns import Acknowledge, CancelTurn, TurnCoordinator
from backend.modules.voice_agent.infrastructure.face_state import FaceStateObserver


WIRE_RATE = 16_000
MAX_MIC_BYTES = 2048


def parse_envelope(text: str) -> dict:
    envelope = json.loads(text)
    if not isinstance(envelope, dict) or envelope.get("v") != "1.0":
        raise ValueError("Expected an RDP 1.0 envelope")
    if envelope.get("kind") == "event":
        if isinstance(envelope.get("topic"), str) and envelope["topic"] and isinstance(envelope.get("data"), dict):
            return envelope
    elif envelope.get("kind") == "res" and isinstance(envelope.get("id"), str) and envelope["id"]:
        if envelope.get("status") == "ok" and isinstance(envelope.get("result"), dict) and envelope.get("error") is None:
            return envelope
        error = envelope.get("error")
        if (envelope.get("status") == "error" and envelope.get("result") is None and isinstance(error, dict)
                and type(error.get("code")) is int and isinstance(error.get("message"), str)):
            return envelope
    raise ValueError("Invalid robot event or response")


class RobotSerializer(FrameSerializer):
    def __init__(self, socket: WebSocket):
        super().__init__()
        self.socket = socket
        self._sequence = 0
        self._pending: dict[str, tuple[str, asyncio.Future]] = {}

    def request(self, method: str, **params: object) -> str:
        self._sequence += 1
        request_id = str(self._sequence)
        self._pending[request_id] = (method, asyncio.get_running_loop().create_future())
        return json.dumps({"v": "1.0", "kind": "req", "id": request_id, "method": method, "params": params})

    async def call(self, method: str, **params: object) -> dict:
        message = json.loads(self.request(method, **params))
        request_id = message["id"]
        future = self._pending[request_id][1]
        try:
            await self.socket.send_text(json.dumps(message))
            return await asyncio.wait_for(future, timeout=5)
        finally:
            self._pending.pop(request_id, None)

    async def deserialize(self, data: str | bytes) -> Frame | None:
        try:
            if isinstance(data, bytes):
                if not data or len(data) % 2 or len(data) > MAX_MIC_BYTES:
                    raise ValueError("Invalid PCM16 microphone packet")
                return InputAudioRawFrame(data, WIRE_RATE, 1)
            envelope = parse_envelope(data)
            if envelope["kind"] == "res":
                pending = self._pending.get(envelope["id"])
                if pending is None:
                    raise ValueError("Unknown request ID")
                method, future = pending
                if envelope["status"] == "error":
                    future.set_exception(RuntimeError(f"Robot rejected {method}: {envelope['error']['message']}"))
                elif not future.done():
                    future.set_result(envelope["result"])
                return None
            return InputTransportMessageFrame(envelope)
        except (ValueError, RecursionError):
            await self.socket.close(code=1002, reason="Invalid RDP frame")
            raise

    async def serialize(self, frame: Frame) -> str | bytes | None:
        if isinstance(frame, OutputAudioRawFrame):
            if frame.sample_rate != WIRE_RATE or frame.num_channels != 1:
                raise ValueError("Expected resampled mono audio")
            return frame.audio
        if len(self._pending) >= 32:
            await self.socket.close(code=1002, reason="Missing RDP responses")
            return None
        if isinstance(frame, (InterruptionFrame, CancelFrame)):
            return self.request("audio.abort")
        if isinstance(frame, OutputTransportMessageFrame) and frame.message == "audio.eos":
            return self.request("audio.eos")
        return None


class RobotControls(FrameProcessor):
    def __init__(self, coordinator: TurnCoordinator):
        super().__init__()
        self.coordinator = coordinator

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, InputTransportMessageFrame):
            message = frame.message
            data = message["data"]
            if (direction == FrameDirection.DOWNSTREAM and message["topic"] == "sensor.trigger"
                    and data.get("sensor") == "touch" and data.get("type") == "tap"):
                decision = self.coordinator.tap()
                if isinstance(decision, CancelTurn):
                    await self.broadcast_interruption()
                elif isinstance(decision, Acknowledge):
                    await self.push_frame(TTSSpeakFrame(decision.text, append_to_context=False))
            return
        await self.push_frame(frame, direction)


class RobotPlayback(FrameProcessor):
    """Queue EOS behind the last audio of a model response or standalone cue."""

    def __init__(self) -> None:
        super().__init__()
        self._response = False
        self._has_audio = False

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if direction == FrameDirection.DOWNSTREAM:
            if isinstance(frame, InterruptionFrame):
                self._response = self._has_audio = False
            elif isinstance(frame, LLMFullResponseStartFrame):
                self._response = True
            elif isinstance(frame, OutputAudioRawFrame):
                self._has_audio = True
            elif isinstance(frame, LLMFullResponseEndFrame):
                self._response = False
        await self.push_frame(frame, direction)
        if (direction == FrameDirection.DOWNSTREAM and self._has_audio
                and isinstance(frame, (LLMFullResponseEndFrame, TTSStoppedFrame))):
            self._has_audio = False
            await self.push_frame(OutputTransportMessageFrame("audio.eos"))


class RobotTransport(FastAPIWebsocketTransport):
    def __init__(
        self, socket: WebSocket, serializer: RobotSerializer, coordinator: TurnCoordinator,
        *, output_device_index: int | None = None,
    ):
        super().__init__(socket, FastAPIWebsocketParams(
            serializer=serializer, audio_in_enabled=True, audio_out_enabled=False,
            audio_in_sample_rate=WIRE_RATE,
        ))
        self._robot_input = Pipeline([super().input(), RobotControls(coordinator)])
        async def send_face_state(state: str) -> bool:
            message = {"v": "1.0", "kind": "event", "topic": "display.state", "data": {"state": state}}
            try:
                await socket.send_text(json.dumps(message))
            except (OSError, RuntimeError, WebSocketDisconnect):
                return False
            return True

        self.display_observer = FaceStateObserver(send_face_state, coordinator, realtime=False)
        self._local_audio = LocalAudioTransport(LocalAudioTransportParams(
            audio_in_enabled=False, audio_out_enabled=True, output_device_index=output_device_index,
        ))
        self._robot_output = self._local_audio.output()

    def input(self) -> Pipeline:
        return self._robot_input

    def output(self) -> FrameProcessor:
        return self._robot_output
