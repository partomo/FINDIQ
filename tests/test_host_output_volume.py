import struct
import unittest
from unittest.mock import AsyncMock

from pipecat.frames.frames import OutputAudioRawFrame
from pipecat.processors.frame_processor import FrameDirection

from backend.modules.voice_agent.infrastructure.host_output_volume import HostOutputVolume


class HostOutputVolumeTests(unittest.IsolatedAsyncioTestCase):
    async def test_volume_scales_laptop_pcm(self):
        volume = HostOutputVolume()
        volume.push_frame = AsyncMock()
        volume.set_level(0.5)
        frame = OutputAudioRawFrame(struct.pack("<4h", -32768, -100, 100, 32767), 16000, 1)
        await volume.process_frame(frame, FrameDirection.DOWNSTREAM)
        self.assertEqual(struct.unpack("<4h", frame.audio), (-16384, -50, 50, 16383))
        volume.set_level(0)
        await volume.process_frame(frame, FrameDirection.DOWNSTREAM)
        self.assertEqual(frame.audio, bytes(8))

    def test_invalid_levels_are_rejected(self):
        volume = HostOutputVolume()
        for value in (-1, 1.1, float("nan")):
            with self.assertRaises(ValueError):
                volume.set_level(value)
