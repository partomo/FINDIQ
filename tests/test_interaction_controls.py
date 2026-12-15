import unittest
from unittest.mock import AsyncMock

from pipecat.frames.frames import InputTransportMessageFrame, TTSSpeakFrame
from pipecat.processors.frame_processor import FrameDirection

from backend.modules.voice_agent.application.turns import ConversationState, TurnCoordinator
from backend.modules.voice_agent.infrastructure.interaction_controls import RobotControls


class InteractionControlTests(unittest.IsolatedAsyncioTestCase):
    async def test_screen_and_sensor_share_start_and_cancel_behavior(self):
        for source in ("screen", "ttp223"):
            turns = TurnCoordinator(robot=True)
            controls = RobotControls(turns)
            controls.push_frame = AsyncMock()
            controls.broadcast_interruption = AsyncMock()
            tap = InputTransportMessageFrame({
                "topic": "sensor.trigger", "data": {"sensor": "touch", "type": "tap", "source": source},
            })
            await controls.process_frame(tap, FrameDirection.DOWNSTREAM)
            cue = controls.push_frame.await_args.args[0]
            self.assertIsInstance(cue, TTSSpeakFrame)
            self.assertEqual(cue.text, "Beepo!")
            turns.transcript("hello", "en")
            await controls.process_frame(tap, FrameDirection.DOWNSTREAM)
            controls.broadcast_interruption.assert_awaited_once()
            self.assertEqual(turns.state, ConversationState.LISTENING)
