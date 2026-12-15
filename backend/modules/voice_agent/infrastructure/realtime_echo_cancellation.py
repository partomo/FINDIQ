"""Remove laptop speaker echo from live microphone audio before Realtime turn detection."""

import time
from collections import deque
from threading import Lock

import numpy as np
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    Frame,
    InputAudioRawFrame,
    OutputAudioRawFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pywebrtc_audio import AudioProcessor


SAMPLE_RATE = 16_000


class RealtimePlaybackAudioGate(FrameProcessor):
    """Send silence during playback and its short acoustic tail."""

    def __init__(self) -> None:
        super().__init__()
        self._speaking = False
        self._mute_until = 0.0

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, BotStartedSpeakingFrame):
            self._speaking = True
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self._speaking = False
            self._mute_until = time.monotonic() + 0.25
        elif (
            direction == FrameDirection.DOWNSTREAM and isinstance(frame, InputAudioRawFrame)
            and (self._speaking or time.monotonic() < self._mute_until)
        ):
            frame.audio = bytes(len(frame.audio))
        await self.push_frame(frame, direction)


class EchoReferenceBuffer:
    """Share the laptop speaker reference between output and microphone processors."""

    def __init__(self) -> None:
        self._chunks: deque[np.ndarray] = deque()
        self._first_offset = 0
        self._buffered_samples = 0
        self._active = False
        self._lock = Lock()

    def set_active(self, active: bool) -> None:
        with self._lock:
            self._active = active
            if not active:
                self._chunks.clear()
                self._first_offset = 0
                self._buffered_samples = 0

    def append(self, frame: OutputAudioRawFrame) -> None:
        if frame.sample_rate <= 0 or frame.num_channels <= 0:
            return
        samples = np.frombuffer(frame.audio, dtype=np.int16)
        if frame.num_channels > 1:
            samples = samples.reshape(-1, frame.num_channels).astype(np.int32).mean(axis=1).astype(np.int16)
        if frame.sample_rate != SAMPLE_RATE and samples.size:
            output_size = round(samples.size * SAMPLE_RATE / frame.sample_rate)
            source_positions = np.arange(samples.size, dtype=np.float64)
            target_positions = np.arange(output_size, dtype=np.float64) * frame.sample_rate / SAMPLE_RATE
            samples = np.interp(target_positions, source_positions, samples).astype(np.int16)
        if not samples.size:
            return

        with self._lock:
            if not self._active:
                return
            data = samples.copy()
            self._chunks.append(data)
            self._buffered_samples += data.size
            max_samples = SAMPLE_RATE
            while self._buffered_samples > max_samples and self._chunks:
                oldest = self._chunks[0]
                excess = self._buffered_samples - max_samples
                available = oldest.size - self._first_offset
                if excess >= available:
                    self._chunks.popleft()
                    self._buffered_samples -= available
                    self._first_offset = 0
                else:
                    self._first_offset += excess
                    self._buffered_samples -= excess

    def take(self, sample_count: int) -> np.ndarray:
        result = np.zeros(sample_count, dtype=np.int16)
        with self._lock:
            if not self._active:
                return result
            written = 0
            while written < sample_count and self._chunks:
                current = self._chunks[0]
                available = current.size - self._first_offset
                count = min(sample_count - written, available)
                result[written : written + count] = current[self._first_offset : self._first_offset + count]
                written += count
                self._first_offset += count
                self._buffered_samples -= count
                if self._first_offset == current.size:
                    self._chunks.popleft()
                    self._first_offset = 0
        return result


class RealtimeEchoCanceller(FrameProcessor):
    """Clean microphone frames using the corresponding laptop-speaker signal."""

    def __init__(self, reference: EchoReferenceBuffer) -> None:
        super().__init__()
        self._reference = reference
        self._processor = AudioProcessor(
            sample_rate=SAMPLE_RATE,
            echo_cancellation=True,
            noise_suppression=True,
            ns_level=1,
        )

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if (
            direction == FrameDirection.DOWNSTREAM
            and isinstance(frame, InputAudioRawFrame)
            and frame.sample_rate == SAMPLE_RATE
            and frame.num_channels == 1
        ):
            microphone = np.frombuffer(frame.audio, dtype=np.int16)
            speaker = self._reference.take(microphone.size)
            cleaned = self._processor.process(microphone, speaker)
            frame.audio = cleaned.astype(np.int16, copy=False).tobytes()
        await self.push_frame(frame, direction)


class RealtimeEchoReferenceTap(FrameProcessor):
    """Keep the audio sent to the laptop speaker as the AEC far-end reference."""

    def __init__(self, reference: EchoReferenceBuffer) -> None:
        super().__init__()
        self._reference = reference

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, BotStartedSpeakingFrame):
            self._reference.set_active(True)
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self._reference.set_active(False)
        elif direction == FrameDirection.DOWNSTREAM and isinstance(frame, OutputAudioRawFrame):
            self._reference.append(frame)
        await self.push_frame(frame, direction)
