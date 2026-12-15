"""Play local touchscreen voices or generate ElevenLabs sound effects."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import queue
import tempfile
import threading
import time
import wave
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from backend.modules.voice_agent.infrastructure.touch_gestures import TouchReaction

RATE = 24_000
MODEL = "eleven_text_to_sound_v3"
CACHE_DIRECTORY = Path(__file__).resolve().parents[4] / ".local" / "touch-sounds"


@dataclass(frozen=True)
class SoundPrompt:
    text: str
    seconds: float


PROMPTS = {
    TouchReaction.TAP: SoundPrompt(
        "A tiny friendly cartoon robot creature reacts to a gentle tap with one brief, curious, "
        "high-pitched voiced 'huh?' chirp. Warm playful character voice, close and dry recording. "
        "Only the isolated vocal reaction, no music, no background, no mechanical impact.", 0.6,
    ),
    TouchReaction.DOUBLE_TAP: SoundPrompt(
        "A small expressive cartoon robot creature gets startled and lets out one quick, playful "
        "'Ow! Ouch!' vocal yelp. Rising then falling pitch, slightly plaintive and comical, "
        "like a surprised character in an animated film. Clearly voiced human-like exclamation, "
        "gentle and nonviolent. Close dry recording, no music, no impacts, no background.", 1.0,
    ),
    TouchReaction.PET: SoundPrompt(
        "A cute little cartoon robot creature being gently stroked, making a soft contented "
        "'mmm, mmm' humming coo. Warm, soothing, relaxed, affectionate, with a slow gentle "
        "pitch undulation and a quiet breath at the end. Isolated close vocal sound, "
        "no words, no music, no background noise.", 1.8,
    ),
    TouchReaction.HOLD: SoundPrompt(
        "A small friendly cartoon robot creature feels a finger resting on it and makes one "
        "soft sustained curious 'hmm' vocal sound, gently rising then settling. Calm, warm, "
        "slightly playful character voice. Isolated dry close recording, no music, no background.", 1.2,
    ),
}


class ElevenLabsTouchSounds:
    """Prefer local voice files and cache generated ElevenLabs recordings."""

    def __init__(self, cache_directory: Path = CACHE_DIRECTORY) -> None:
        self._directory = cache_directory

    def get(self, reaction: TouchReaction) -> bytes:
        local_voice = self._directory / f"local-{reaction.value}.wav"
        if local_voice.is_file():
            with wave.open(str(local_voice), "rb") as wav:
                if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getcomptype()) != (1, 2, RATE, "NONE"):
                    raise RuntimeError(f"Local touch sound must be mono PCM16 at {RATE} Hz: {local_voice}")
                return wav.readframes(wav.getnframes())
        prompt = PROMPTS[reaction]
        payload = {
            "text": prompt.text, "duration_seconds": prompt.seconds,
            "prompt_influence": 0.65, "model_id": MODEL, "loop": False,
        }
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
        path = self._directory / f"{reaction.value}-{digest}.pcm"
        if path.is_file():
            cached = path.read_bytes()
            if cached and len(cached) % 2 == 0:
                return cached
        key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
        if not key:
            raise RuntimeError("Set ELEVENLABS_API_KEY to generate touch sounds.")
        request = Request(
            "https://api.elevenlabs.io/v1/sound-generation?output_format=pcm_24000",
            data=json.dumps(payload).encode(),
            headers={"xi-api-key": key, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=90) as response:
                pcm = response.read()
        except HTTPError as error:
            try:
                detail = json.loads(error.read()).get("detail", {})
                message = detail.get("message", "") if isinstance(detail, dict) else str(detail)
            except (ValueError, AttributeError):
                message = ""
            message = message.replace(key, "[redacted]")[:300]
            raise RuntimeError(f"ElevenLabs sound generation failed (HTTP {error.code}): {message}") from error
        if not pcm or len(pcm) % 2:
            raise RuntimeError("ElevenLabs returned invalid PCM audio.")
        self._directory.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self._directory, delete=False) as temporary:
            temporary.write(pcm)
            temporary_path = Path(temporary.name)
        try:
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)
        return pcm


class TouchSoundPlayer:
    """Generate and play off the microphone reader, dropping stale reactions."""

    def __init__(self, output_device: int | None = None) -> None:
        self._device = output_device
        self._sounds = ElevenLabsTouchSounds()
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
        retry_after = 0.0
        try:
            while (reaction := self._queue.get()) is not None:
                if time.monotonic() < retry_after:
                    continue
                try:
                    pcm = self._sounds.get(reaction)
                    if audio is None:
                        audio = pyaudio.PyAudio()
                    if stream is None:
                        stream = audio.open(format=pyaudio.paInt16, channels=1, rate=RATE, output=True,
                                            output_device_index=self._device)
                    stream.write(pcm, exception_on_underflow=False)
                except (OSError, RuntimeError) as error:
                    logging.getLogger(__name__).warning("Touch sound failed: %s", error)
                    retry_after = time.monotonic() + 60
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
