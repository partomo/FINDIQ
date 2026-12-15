import struct
import unittest

from backend.modules.voice_agent.infrastructure.audio_cues import ready_beep


class AudioCueTests(unittest.TestCase):
    def test_ready_beep_is_short_and_tapered(self):
        frame = ready_beep(24_000)
        samples = struct.unpack(f"<{len(frame.audio) // 2}h", frame.audio)
        self.assertEqual((frame.sample_rate, frame.num_channels), (24_000, 1))
        self.assertEqual(len(samples), 3360)
        self.assertEqual((samples[0], samples[-1]), (0, 0))
        self.assertGreater(max(samples), 1000)
        self.assertLessEqual(max(abs(sample) for sample in samples), 3500)
