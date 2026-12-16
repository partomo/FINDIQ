import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace

from fastapi.testclient import TestClient
from pipecat.frames.frames import (
    CancelFrame, InputAudioRawFrame, InterruptionFrame, LLMFullResponseEndFrame,
    LLMFullResponseStartFrame, OutputAudioRawFrame, OutputTransportMessageFrame, TTSStoppedFrame,
    BotStartedSpeakingFrame, UserStartedSpeakingFrame, UserStoppedSpeakingFrame,
    VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame,
)
from starlette.websockets import WebSocketDisconnect
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from backend.robot_host import create_robot_app
from backend.modules.voice_agent.application.turns import TurnCoordinator
from backend.modules.voice_agent.infrastructure.robot_transport import (
    MAX_MIC_BYTES, WIRE_RATE, RobotPlayback, RobotSerializer, RobotTransport, parse_envelope,
)


class RobotTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_lan_replies_use_the_selected_laptop_output(self):
        socket = AsyncMock()
        speaker = FrameProcessor()
        with patch("backend.modules.voice_agent.infrastructure.robot_transport.LocalAudioTransport") as local:
            local.return_value.output.return_value = speaker
            transport = RobotTransport(socket, RobotSerializer(socket), TurnCoordinator(robot=True), output_device_index=3)
            settings = local.call_args.args[0]
            self.assertFalse(settings.audio_in_enabled)
            self.assertTrue(settings.audio_out_enabled)
            self.assertEqual(settings.output_device_index, 3)
            self.assertIsInstance(transport.output(), FrameProcessor)

    async def test_lan_face_updates_follow_voice_activity(self):
        socket = AsyncMock()
        with patch("backend.modules.voice_agent.infrastructure.robot_transport.LocalAudioTransport") as local:
            local.return_value.output.return_value = FrameProcessor()
            transport = RobotTransport(socket, RobotSerializer(socket), TurnCoordinator(robot=True))
            for frame in (UserStartedSpeakingFrame(), UserStoppedSpeakingFrame()):
                await transport.display_observer.on_push_frame(
                    SimpleNamespace(frame=frame, direction=FrameDirection.DOWNSTREAM)
                )
        messages = [json.loads(call.args[0]) for call in socket.send_text.await_args_list]
        self.assertEqual([message["data"]["state"] for message in messages], ["listening", "processing"])
        self.assertTrue(all(message["topic"] == "display.state" for message in messages))

    async def test_realtime_lan_face_updates_follow_provider_activity(self):
        socket = AsyncMock()
        with patch("backend.modules.voice_agent.infrastructure.robot_transport.LocalAudioTransport") as local:
            local.return_value.output.return_value = FrameProcessor()
            transport = RobotTransport(
                socket, RobotSerializer(socket), TurnCoordinator(robot=True), realtime=True,
            )
            for frame in (
                VADUserStartedSpeakingFrame(),
                VADUserStoppedSpeakingFrame(),
                BotStartedSpeakingFrame(),
            ):
                await transport.display_observer.on_push_frame(
                    SimpleNamespace(frame=frame, direction=FrameDirection.DOWNSTREAM)
                )

        messages = [json.loads(call.args[0]) for call in socket.send_text.await_args_list]
        self.assertEqual(
            [message["data"]["state"] for message in messages],
            ["listening", "processing", "speaking"],
        )

    async def test_microphone_pcm_and_command_responses(self):
        socket = AsyncMock()
        serializer = RobotSerializer(socket)
        frame = await serializer.deserialize(bytes(2048))
        self.assertIsInstance(frame, InputAudioRawFrame)
        self.assertEqual((frame.sample_rate, frame.num_channels, len(frame.audio)), (WIRE_RATE, 1, MAX_MIC_BYTES))
        for invalid in (b"", bytes(3), bytes(MAX_MIC_BYTES + 2)):
            with self.assertRaises(ValueError):
                await serializer.deserialize(invalid)
        command = json.loads(serializer.request("audio.eos"))
        self.assertEqual(command["method"], "audio.eos")
        self.assertIsNone(await serializer.deserialize(json.dumps({
            "v": "1.0", "kind": "res", "id": command["id"], "status": "ok",
            "result": {"eos_acknowledged": True}, "error": None,
        })))
        self.assertEqual(await serializer.serialize(OutputAudioRawFrame(bytes(640), WIRE_RATE, 1)), bytes(640))
        with self.assertRaises(ValueError):
            await serializer.serialize(OutputAudioRawFrame(bytes(640), 24000, 1))
        for frame in (InterruptionFrame(), CancelFrame()):
            method = json.loads(await serializer.serialize(frame))["method"]
            self.assertEqual(method, "audio.abort")

    async def test_rdp_envelopes_reject_malformed_events_and_responses(self):
        self.assertEqual(parse_envelope(json.dumps({
            "v": "1.0", "kind": "event", "topic": "system.hello", "data": {"device_id": "test"},
        }))["topic"], "system.hello")
        for text in ("{", "[]", json.dumps({"v": "2.0"}), json.dumps({
            "v": "1.0", "kind": "event", "topic": "", "data": [],
        })):
            with self.assertRaises((ValueError, json.JSONDecodeError)):
                parse_envelope(text)

    async def test_eos_is_queued_once_after_audio(self):
        playback = RobotPlayback()
        playback.push_frame = AsyncMock()
        await playback.process_frame(LLMFullResponseStartFrame(), FrameDirection.DOWNSTREAM)
        await playback.process_frame(OutputAudioRawFrame(bytes(640), WIRE_RATE, 1), FrameDirection.DOWNSTREAM)
        await playback.process_frame(LLMFullResponseEndFrame(), FrameDirection.DOWNSTREAM)
        messages = [call.args[0] for call in playback.push_frame.await_args_list]
        self.assertEqual(len([frame for frame in messages if isinstance(frame, OutputTransportMessageFrame)]), 1)

    def test_websocket_rejects_a_missing_hello(self):
        client = TestClient(create_robot_app(lambda _transport, _coordinator: None), client=("127.0.0.1", 50000))
        for _ in range(2):
            with client.websocket_connect("/ws/robot") as websocket:
                with self.assertRaises(WebSocketDisconnect) as error:
                    websocket.receive_text()
                self.assertEqual(error.exception.code, 1002)

    def test_device_controls_require_an_active_loopback_session(self):
        client = TestClient(create_robot_app(lambda _transport, _coordinator: None), client=("127.0.0.1", 50000))
        self.assertEqual(client.get("/robot/status").status_code, 409)
        self.assertEqual(client.put("/robot/volume?level=0.5").status_code, 409)
        self.assertEqual(client.post("/robot/restart").status_code, 409)
        self.assertEqual(client.put("/robot/volume?level=1.5").status_code, 422)
