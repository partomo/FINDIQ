"""Check the Realtime session settings used for spoken replies and barge-in."""

import io
import json
import unittest
from unittest.mock import patch

from backend.modules.voice_agent.infrastructure.elevenlabs_realtime import (
    MAX_RESPONSE_OUTPUT_TOKENS,
    ElevenLabsRealtimeSettings,
    create_client_secret,
)
from backend.modules.voice_agent.infrastructure import local_voice


class ElevenLabsRealtimeTests(unittest.TestCase):
    def test_client_secret_requests_brief_replies_and_eager_barge_in(self):
        settings = ElevenLabsRealtimeSettings(
            api_key="test-key",
            voice_id="test-voice",
            model="eleven_realtime_v1_max",
            personal_memory_enabled=True,
        )
        response = io.BytesIO(b'{"value":"test-secret"}')

        with patch(
            "backend.modules.voice_agent.infrastructure.elevenlabs_realtime.urlopen",
            return_value=response,
        ) as urlopen:
            self.assertEqual(create_client_secret(settings), "test-secret")

        payload = json.loads(urlopen.call_args.args[0].data)
        session = payload["session"]
        turn_detection = session["audio"]["input"]["turn_detection"]
        self.assertIn("one brief spoken sentence", session["instructions"])
        self.assertIn("Iranian Azerbaijani (South Azerbaijani)", session["instructions"])
        self.assertIn("natural, colloquial Iranian Azerbaijani", session["instructions"])
        self.assertEqual(session["audio"]["input"]["transcription"], {})
        self.assertEqual(session["max_response_output_tokens"], MAX_RESPONSE_OUTPUT_TOKENS)
        self.assertEqual(turn_detection["eagerness"], "high")
        self.assertTrue(turn_detection["interrupt_response"])

    def test_realtime_service_applies_the_same_reply_and_barge_in_settings(self):
        service_settings_type = local_voice.OpenAIRealtimeLLMService.Settings
        with patch.object(local_voice, "OpenAIRealtimeLLMService") as service_factory:
            service_factory.Settings = service_settings_type
            local_voice.build_elevenlabs_realtime_service(
                "test-secret",
                voice="test-voice",
                model="eleven_realtime_v1_max",
            )

        session = service_factory.call_args.kwargs["settings"].session_properties
        turn_detection = session.audio.input.turn_detection
        self.assertEqual(session.max_output_tokens, MAX_RESPONSE_OUTPUT_TOKENS)
        self.assertEqual(turn_detection.eagerness, "high")
        self.assertTrue(turn_detection.interrupt_response)


if __name__ == "__main__":
    unittest.main()
