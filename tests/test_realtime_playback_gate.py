"""Verify Realtime microphone muting around speaker playback."""

import unittest
from unittest.mock import AsyncMock, patch

from pipecat.frames.frames import BotStartedSpeakingFrame, BotStoppedSpeakingFrame, InputAudioRawFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from backend.modules.voice_agent.infrastructure.realtime_echo_cancellation import RealtimePlaybackAudioGate


class RealtimePlaybackGateTests(unittest.IsolatedAsyncioTestCase):
    async def test_mutes_playback_and_tail_then_restores_microphone(self):
        gate = RealtimePlaybackAudioGate()
        with (
            patch.object(FrameProcessor, "process_frame", new_callable=AsyncMock),
            patch.object(gate, "push_frame", new_callable=AsyncMock),
            patch("backend.modules.voice_agent.infrastructure.realtime_echo_cancellation.time.monotonic") as clock,
        ):
            clock.return_value = 10.0
            await gate.process_frame(BotStartedSpeakingFrame(), FrameDirection.UPSTREAM)
            during = InputAudioRawFrame(b"\x01\x02", 16000, 1)
            await gate.process_frame(during, FrameDirection.DOWNSTREAM)
            self.assertEqual(during.audio, b"\x00\x00")
            await gate.process_frame(BotStoppedSpeakingFrame(), FrameDirection.UPSTREAM)
            tail = InputAudioRawFrame(b"\x01\x02", 16000, 1)
            await gate.process_frame(tail, FrameDirection.DOWNSTREAM)
            self.assertEqual(tail.audio, b"\x00\x00")
            clock.return_value = 10.3
            after = InputAudioRawFrame(b"\x01\x02", 16000, 1)
            await gate.process_frame(after, FrameDirection.DOWNSTREAM)
            self.assertEqual(after.audio, b"\x01\x02")
