"""Check USB face commands and speaker packet boundaries without hardware."""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from pipecat.frames.frames import (
    BotStartedSpeakingFrame, BotStoppedSpeakingFrame, ErrorFrame, OutputAudioRawFrame, ProposedUserStartedSpeakingFrame,
    ProposedUserStoppedSpeakingFrame, UserStartedSpeakingFrame, UserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection

from backend.modules.voice_agent.application.turns import TurnCoordinator
from backend.modules.voice_agent.infrastructure.serial_audio_protocol import playback_packet
from backend.modules.voice_agent.infrastructure.serial_face import SerialFaceObserver
from backend.modules.voice_agent.infrastructure.serial_voice_transport import SerialSpeakerOutput


class SerialFaceTests(unittest.IsolatedAsyncioTestCase):
    async def test_upstream_error_overrides_activity_until_recovery(self):
        send = AsyncMock(return_value=True)
        observer = SerialFaceObserver(send, TurnCoordinator(), realtime=True)
        clock = SimpleNamespace(monotonic=lambda: 10.0)
        with patch("backend.modules.voice_agent.infrastructure.serial_face.time", clock):
            await observer.on_push_frame(SimpleNamespace(frame=ErrorFrame("Service failed"), direction=FrameDirection.UPSTREAM))
            await observer.on_push_frame(SimpleNamespace(frame=UserStartedSpeakingFrame(), direction=FrameDirection.DOWNSTREAM))
            self.assertEqual(send.await_args_list[0].args, (b"e",))
            self.assertEqual(send.await_count, 1)
            clock.monotonic = lambda: 14.0
            await observer.on_push_frame(SimpleNamespace(frame=UserStartedSpeakingFrame(), direction=FrameDirection.DOWNSTREAM))
            self.assertEqual(send.await_args.args, (b"l",))

    async def test_realtime_activity_updates_face_once_per_change(self):
        sent = []

        async def send(command):
            sent.append(command)
            return True

        observer = SerialFaceObserver(send, TurnCoordinator(), realtime=True)
        for frame in (
            UserStartedSpeakingFrame(), UserStoppedSpeakingFrame(),
            BotStartedSpeakingFrame(), BotStoppedSpeakingFrame(),
        ):
            await observer.on_push_frame(SimpleNamespace(frame=frame, direction=FrameDirection.DOWNSTREAM))
        self.assertEqual(sent, [b"l", b"p", b"s", b"l"])

    async def test_failed_write_is_retried(self):
        attempts = []

        async def send(command):
            attempts.append(command)
            return len(attempts) > 1

        observer = SerialFaceObserver(send, TurnCoordinator(), realtime=True)
        frame = SimpleNamespace(frame=UserStartedSpeakingFrame(), direction=FrameDirection.DOWNSTREAM)
        await observer.on_push_frame(frame)
        await observer.on_push_frame(frame)
        self.assertEqual(attempts, [b"l", b"l"])

    async def test_realtime_provider_proposals_drive_face(self):
        sent = []

        async def send(command):
            sent.append(command)
            return True

        observer = SerialFaceObserver(send, TurnCoordinator(), realtime=True)
        for frame in (ProposedUserStartedSpeakingFrame(), ProposedUserStoppedSpeakingFrame()):
            await observer.on_push_frame(SimpleNamespace(frame=frame, direction=FrameDirection.DOWNSTREAM))
        self.assertEqual(sent, [b"l", b"p"])


class SerialPlaybackPacketTests(unittest.TestCase):
    def test_packet_preserves_pcm_and_length(self):
        pcm = b"\x00\x80\xff\x7f"
        self.assertEqual(playback_packet(pcm), b"v\x04\x00" + pcm)

    def test_invalid_packet_sizes_are_rejected(self):
        for pcm in (b"", b"x", bytes(642)):
            with self.assertRaises(ValueError):
                playback_packet(pcm)


class SerialSpeakerTests(unittest.IsolatedAsyncioTestCase):
    async def test_output_splits_audio_into_board_sized_packets(self):
        serial_input = SimpleNamespace(write_host_data=AsyncMock(return_value=True))
        output = SerialSpeakerOutput(serial_input)
        pcm = bytes(960)
        self.assertTrue(await output.write_audio_frame(OutputAudioRawFrame(pcm, 16000, 1)))
        packets = [call.args[0] for call in serial_input.write_host_data.await_args_list]
        self.assertEqual(packets, [playback_packet(pcm[:640]), playback_packet(pcm[640:])])
