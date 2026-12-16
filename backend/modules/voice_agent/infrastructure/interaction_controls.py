"""Route device start taps through the shared conversation coordinator."""

from pipecat.frames.frames import Frame, InputTransportMessageFrame, TTSSpeakFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from backend.modules.voice_agent.application.turns import Acknowledge, CancelTurn, TurnCoordinator


class RobotControls(FrameProcessor):
    def __init__(self, coordinator: TurnCoordinator, *, enabled: bool = True):
        super().__init__()
        self.coordinator = coordinator
        self.enabled = enabled

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, InputTransportMessageFrame):
            if not self.enabled:
                return
            message = frame.message
            data = message["data"]
            if (direction == FrameDirection.DOWNSTREAM and message["topic"] == "sensor.trigger"
                    and data.get("sensor") == "touch" and data.get("type") == "tap"):
                decision = self.coordinator.tap()
                if isinstance(decision, CancelTurn):
                    await self.broadcast_interruption()
                elif isinstance(decision, Acknowledge):
                    await self.push_frame(TTSSpeakFrame(decision.text, append_to_context=False))
            return
        await self.push_frame(frame, direction)
