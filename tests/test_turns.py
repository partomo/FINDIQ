import unittest

from backend.modules.voice_agent.application.turns import Acknowledge, SubmitRequest, TurnCoordinator


class TurnCoordinatorTests(unittest.TestCase):
    def test_idle_wake_uses_utterance_language_and_follow_up_can_switch(self):
        turns = TurnCoordinator(clock=lambda: 1.0)
        self.assertIsNone(turns.transcript("background", "en"))
        persian_wake = "\u0641\u0646\u062f\u0642"
        self.assertIsInstance(turns.transcript(persian_wake, "en"), Acknowledge)
        self.assertEqual(turns.language, "fa")
        turns.playback_started()
        self.assertIsNone(turns.transcript("echo", "en"))
        turns.playback_finished()
        self.assertEqual(turns.transcript("hello", "fa"), SubmitRequest("hello"))
        self.assertEqual(turns.language, "en")

    def test_always_listen_accepts_mixed_script_with_detected_language(self):
        turns = TurnCoordinator(always_listen=True)
        mixed = "Python \u0633\u0644\u0627\u0645"
        self.assertEqual(turns.transcript(mixed, "fa"), SubmitRequest(mixed))
        self.assertEqual(turns.language, "fa")
