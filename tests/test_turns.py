import unittest

from backend.modules.voice_agent.application.turns import (
    Acknowledge, CancelTurn, ConversationState, ErrorFeedback, SubmitRequest, TurnCoordinator,
)


class TurnCoordinatorTests(unittest.TestCase):
    def test_idle_wake_uses_utterance_language_and_follow_up_can_switch(self):
        turns = TurnCoordinator(clock=lambda: 1.0)
        self.assertIsNone(turns.transcript("background", "en"))
        persian_wake = "\u0641\u0646\u062f\u0642"
        cue = turns.transcript(persian_wake, "en")
        self.assertIsInstance(cue, Acknowledge)
        self.assertEqual(turns.language, "fa")
        turns.playback_started(cue.turn_id)
        self.assertIsNone(turns.transcript("echo", "en"))
        turns.playback_finished(cue.turn_id)
        self.assertEqual(turns.transcript("hello", "fa"), SubmitRequest("hello", 2))
        self.assertEqual(turns.language, "en")

    def test_always_listen_accepts_mixed_script_with_detected_language(self):
        turns = TurnCoordinator(always_listen=True)
        mixed = "Python \u0633\u0644\u0627\u0645"
        self.assertEqual(turns.transcript(mixed, "fa"), SubmitRequest(mixed, 1))
        self.assertEqual(turns.language, "fa")

    def test_idle_tap_or_wake_alone_acknowledges_and_listening_tap_extends_deadline(self):
        for tap in (True, False):
            with self.subTest(tap=tap):
                now = 100.0
                turns = TurnCoordinator(robot=True, clock=lambda: now)
                cue = turns.tap() if tap else turns.transcript("Fandog", "en")
                self.assertEqual(cue, Acknowledge("Beepo!", 1))
                now += 29
                self.assertIsNone(turns.tap())
                now += 29.99
                self.assertEqual(turns.state, ConversationState.LISTENING)
                now = 159.0
                self.assertEqual(turns.state, ConversationState.IDLE)
                self.assertIsNone(turns.transcript("follow up", "en"))

    def test_processing_and_playback_cancel_reject_late_events_during_next_turn(self):
        for playing in (True, False):
            with self.subTest(playing=playing):
                turns = TurnCoordinator(robot=True)
                first = turns.transcript("Fandog, hello", "en")
                self.assertIsInstance(first, SubmitRequest)
                if playing:
                    turns.playback_started(first.turn_id)
                before_tap = turns.speech_started()
                self.assertEqual(turns.tap(), CancelTurn(first.turn_id))
                self.assertEqual(turns.state, ConversationState.LISTENING)
                self.assertIsNone(turns.transcript("late", "en", started=before_tap))
                second = turns.transcript("new request", "en")
                turns.playback_started(first.turn_id)
                turns.playback_finished(first.turn_id)
                self.assertIsNone(turns.service_failed(first.turn_id))
                self.assertEqual(turns.state, ConversationState.PROCESSING)
                turns.playback_started(second.turn_id)
                self.assertEqual(turns.state, ConversationState.SPEAKING)
                turns.playback_finished(second.turn_id)
                self.assertEqual(turns.state, ConversationState.LISTENING)

    def test_silence_and_follow_up_that_begins_just_inside_the_window(self):
        now = 1.0
        turns = TurnCoordinator(clock=lambda: now)
        request = turns.transcript("Fandog, hello", "en")
        now += 40
        self.assertIsNone(turns.transcript("second request", "en"))
        turns.playback_started(request.turn_id)
        turns.playback_finished(request.turn_id)
        now += 29.99
        start = turns.speech_started()
        self.assertIsNone(turns.transcript("  ", None))
        now += 3
        self.assertEqual(turns.state, ConversationState.IDLE)
        self.assertEqual(turns.transcript("more", "en", started=start), SubmitRequest("more", 2))

    def test_recoverable_error_feedback_depends_on_runtime_and_microphone(self):
        for robot, connected, enabled, feedback, state in (
            (True, True, True, ErrorFeedback("Voice service error", True), ConversationState.LISTENING),
            (True, True, False, ErrorFeedback("Voice service error", False), ConversationState.IDLE),
            (True, False, True, None, ConversationState.IDLE),
            (False, True, True, None, ConversationState.IDLE),
        ):
            with self.subTest(robot=robot, connected=connected, enabled=enabled):
                turns = TurnCoordinator(robot=robot)
                request = turns.transcript("Fandog, hello", "en")
                self.assertEqual(
                    turns.service_failed(request.turn_id, connected=connected, microphone_enabled=enabled),
                    feedback,
                )
                turns.playback_finished(request.turn_id)
                self.assertEqual(turns.state, state)
