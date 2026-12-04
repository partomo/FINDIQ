"""Report pipeline timings for one-at-a-time laptop speech trials."""

import json

from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    LLMTextFrame,
    TTSAudioRawFrame,
    TranscriptionFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.observers.base_observer import BaseObserver, FramePushed
from pipecat.processors.frame_processor import FrameDirection


class TurnTimingObserver(BaseObserver):
    def __init__(self) -> None:
        super().__init__(observe_every_push=False)
        self.trial = 0
        self.vad_end_ns = 0
        self.silence_ms = 0.0
        self.reported: set[str] = set()

    async def on_push_frame(self, data: FramePushed) -> None:
        if data.direction != FrameDirection.DOWNSTREAM:
            return
        frame = data.frame
        if isinstance(frame, VADUserStoppedSpeakingFrame):
            self.trial += 1
            self.vad_end_ns = data.timestamp
            self.silence_ms = frame.stop_secs * 1000
            self.reported.clear()
            event = "vad_end"
        elif isinstance(frame, TranscriptionFrame):
            event = "transcript"
        elif isinstance(frame, LLMTextFrame) and frame.text.strip():
            event = "model_text"
        elif isinstance(frame, TTSAudioRawFrame) and frame.audio:
            event = "synthesized_audio"
        elif isinstance(frame, BotStartedSpeakingFrame):
            event = "playback"
        else:
            return
        if not self.trial or event in self.reported:
            return
        self.reported.add(event)
        elapsed_ms = (data.timestamp - self.vad_end_ns) / 1_000_000
        print(json.dumps({
            "segment": self.trial, "event": event, "after_vad_ms": round(elapsed_ms, 1),
            "after_speech_ms": round(elapsed_ms + self.silence_ms, 1),
        }), flush=True)
