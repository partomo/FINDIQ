"""Adjust robot conversation playback on the laptop."""

import array
import sys

from pipecat.frames.frames import Frame, OutputAudioRawFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor


class HostOutputVolume(FrameProcessor):
    def __init__(self) -> None:
        super().__init__()
        self.level = 1.0

    def set_level(self, level: float) -> None:
        if not 0 <= level <= 1:
            raise ValueError("Volume must be between 0 and 1.")
        self.level = level

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if direction == FrameDirection.DOWNSTREAM and isinstance(frame, OutputAudioRawFrame) and self.level != 1:
            samples = array.array("h")
            samples.frombytes(frame.audio)
            if sys.byteorder != "little":
                samples.byteswap()
            for index in range(len(samples)):
                samples[index] = int(samples[index] * self.level)
            if sys.byteorder != "little":
                samples.byteswap()
            frame.audio = samples.tobytes()
        await self.push_frame(frame, direction)
