"""Play short, locally synthesized reactions through the host speaker."""

import logging
import queue
import threading

import numpy as np

from backend.modules.voice_agent.infrastructure.touch_gestures import TouchReaction

RATE = 16_000


def reaction_audio(reaction: TouchReaction) -> bytes:
    """Synthesize a voiced exclamation, humming, or a soft chirp."""
    duration = {
        TouchReaction.TAP: 0.20,
        TouchReaction.DOUBLE_TAP: 0.62,
        TouchReaction.PET: 0.85,
        TouchReaction.HOLD: 0.45,
    }[reaction]
    t = np.arange(int(RATE * duration), dtype=np.float64) / RATE
    u = t / duration
    rng = np.random.default_rng(42)
    if reaction == TouchReaction.DOUBLE_TAP:
        pitch = 270 - 100 * u + 70 * np.sin(np.pi * u)
        f1, f2, f3 = 650 - 300 * u, 1100 - 350 * u, np.full_like(t, 2600)
    elif reaction == TouchReaction.PET:
        pitch = 155 + 12 * np.sin(2 * np.pi * 3 * t)
        f1, f2, f3 = np.full_like(t, 280), np.full_like(t, 950), np.full_like(t, 2200)
    else:
        pitch = (420 - 130 * u) if reaction == TouchReaction.TAP else (230 + 80 * np.sin(np.pi * u))
        f1, f2, f3 = np.full_like(t, 400), np.full_like(t, 1300), np.full_like(t, 2500)
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    signal = np.zeros_like(t)
    for harmonic in range(1, 45):
        frequency = pitch * harmonic
        weight = (0.12 + 1 / (1 + ((frequency - f1) / 110) ** 2)
                  + 0.65 / (1 + ((frequency - f2) / 170) ** 2)
                  + 0.35 / (1 + ((frequency - f3) / 230) ** 2)) / harmonic
        signal += weight * np.sin(harmonic * phase)
    if reaction == TouchReaction.DOUBLE_TAP:
        # A short fricative tail gives the vowel an "ouch"-like ending.
        tail = np.clip((u - 0.72) / 0.12, 0, 1)
        signal = signal * (1 - tail) + rng.normal(0, 0.35, len(t)) * tail
    envelope = np.minimum(1, np.minimum(t / 0.025, (duration - t) / 0.06))
    signal *= envelope
    peak = np.max(np.abs(signal))
    return (signal / max(peak, 1e-9) * 6500).astype("<i2").tobytes()


class TouchSoundPlayer:
    """Keep playback off the microphone reader and discard stale reactions."""

    def __init__(self, output_device: int | None = None) -> None:
        self._device = output_device
        self._queue: queue.Queue[TouchReaction | None] = queue.Queue(maxsize=1)
        self._thread: threading.Thread | None = None

    def play(self, reaction: TouchReaction) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
        try:
            self._queue.put_nowait(reaction)
        except queue.Full:
            pass

    def _run(self) -> None:
        import pyaudio

        audio = None
        stream = None
        cache: dict[TouchReaction, bytes] = {}
        try:
            audio = pyaudio.PyAudio()
            stream = audio.open(format=pyaudio.paInt16, channels=1, rate=RATE, output=True,
                                output_device_index=self._device)
            while (reaction := self._queue.get()) is not None:
                if reaction not in cache:
                    cache[reaction] = reaction_audio(reaction)
                stream.write(cache[reaction], exception_on_underflow=False)
        except OSError as error:
            logging.getLogger(__name__).warning("Touch sound output failed: %s", error)
        finally:
            if stream is not None:
                stream.close()
            if audio is not None:
                audio.terminate()

    def close(self) -> None:
        if self._thread is None:
            return
        try:
            self._queue.get_nowait()
        except queue.Empty:
            pass
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
        self._thread.join(timeout=2)
        self._thread = None
