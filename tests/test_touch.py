import unittest

from backend.modules.voice_agent.infrastructure.serial_touch_protocol import StreamDecoder, TouchSample
from backend.modules.voice_agent.infrastructure.touch_gestures import TouchGestures, TouchReaction
from backend.modules.voice_agent.infrastructure.touch_sound import reaction_audio


def sample(pressed=True, x=1000, y=1000):
    return TouchSample(pressed, x, y)


class TouchTests(unittest.TestCase):
    def test_fragmented_audio_and_touch_packets(self):
        decoder = StreamDecoder()
        wire = b"M\x04\x00abcdT\x05\x00\x01\xe8\x03\xe8\x03"
        result = []
        for byte in wire:
            result.extend(decoder.feed(bytes([byte])))
        self.assertEqual(result, [b"abcd", sample()])

    def test_invalid_packet_is_rejected(self):
        with self.assertRaises(ValueError):
            StreamDecoder().feed(b"M\x03\x00abc")

    def test_two_taps_react_once(self):
        gestures = TouchGestures()
        for time, pressed in [(0, True), (0.1, False), (0.25, True)]:
            self.assertEqual(gestures.update(sample(pressed), time), [])
        self.assertEqual(gestures.update(sample(False), 0.35), [TouchReaction.DOUBLE_TAP])
        self.assertEqual(gestures.tick(1), [])

    def test_single_tap_waits_for_double_tap(self):
        gestures = TouchGestures()
        gestures.update(sample(), 0)
        gestures.update(sample(False), 0.1)
        self.assertEqual(gestures.tick(0.4), [])
        self.assertEqual(gestures.tick(0.6), [TouchReaction.TAP])

    def test_rubbing_and_holding_are_distinct(self):
        gestures = TouchGestures()
        gestures.update(sample(), 0)
        self.assertEqual(gestures.update(sample(x=1400), 0.2), [])
        self.assertEqual(gestures.update(sample(x=1000), 0.4), [TouchReaction.PET])
        self.assertEqual(gestures.update(sample(False), 0.5), [])
        gestures.update(sample(), 1)
        self.assertEqual(gestures.update(sample(), 2.3), [TouchReaction.HOLD])
        self.assertEqual(gestures.update(sample(False), 2.4), [])

    def test_reactions_produce_bounded_pcm(self):
        for reaction in TouchReaction:
            audio = reaction_audio(reaction)
            self.assertGreater(len(audio), 1000)
            self.assertEqual(len(audio) % 2, 0)
