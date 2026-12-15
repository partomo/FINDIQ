import unittest
import wave
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.modules.voice_agent.infrastructure.serial_touch_protocol import StartTap, StreamDecoder, TouchSample
from backend.modules.voice_agent.infrastructure.touch_gestures import TouchGestures, TouchReaction
from backend.modules.voice_agent.infrastructure.touch_sound import ElevenLabsTouchSounds, MODEL, PROMPTS, SoundPrompt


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

    def test_start_controls_are_decoded_across_serial_reads(self):
        decoder = StreamDecoder()
        self.assertEqual(decoder.feed(b"K\x01"), [])
        self.assertEqual(decoder.feed(b"\x00\x01K\x01\x00\x02"), [StartTap("screen"), StartTap("ttp223")])
        with self.assertRaises(ValueError):
            decoder.feed(b"K\x01\x00\x03")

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

    def test_generated_sound_is_cached_and_prompt_changes_invalidate_it(self):
        with TemporaryDirectory() as directory:
            sounds = ElevenLabsTouchSounds(Path(directory))
            with patch.dict("os.environ", {"ELEVENLABS_API_KEY": "test-key"}), patch(
                "backend.modules.voice_agent.infrastructure.touch_sound.urlopen",
                return_value=BytesIO(b"\x01\x00" * 100),
            ) as request:
                first = sounds.get(TouchReaction.DOUBLE_TAP)
                second = sounds.get(TouchReaction.DOUBLE_TAP)
                self.assertEqual(first, second)
                self.assertEqual(request.call_count, 1)
                sent = request.call_args.args[0]
                self.assertIn("output_format=pcm_24000", sent.full_url)
                self.assertIn(MODEL.encode(), sent.data)
                self.assertIn(b"Ouch!", sent.data)
            with patch.dict("os.environ", {"ELEVENLABS_API_KEY": "test-key"}), patch.dict(
                PROMPTS, {TouchReaction.DOUBLE_TAP: SoundPrompt("A different reaction.", 1.0)}
            ), patch("backend.modules.voice_agent.infrastructure.touch_sound.urlopen",
                     return_value=BytesIO(b"\x02\x00" * 100)) as request:
                self.assertNotEqual(first, sounds.get(TouchReaction.DOUBLE_TAP))
                self.assertEqual(request.call_count, 1)
            with patch.dict("os.environ", {}, clear=True):
                with self.assertRaisesRegex(RuntimeError, "ELEVENLABS_API_KEY"):
                    sounds.get(TouchReaction.PET)

    def test_local_voice_is_used_without_an_api_key(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "local-pet.wav"
            with wave.open(str(path), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(24000)
                wav.writeframes(b"\x01\x00" * 100)
            with patch.dict("os.environ", {}, clear=True), patch(
                "backend.modules.voice_agent.infrastructure.touch_sound.urlopen"
            ) as request:
                self.assertEqual(ElevenLabsTouchSounds(Path(directory)).get(TouchReaction.PET), b"\x01\x00" * 100)
                request.assert_not_called()
