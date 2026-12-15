"""Generate offline touchscreen voice previews with the local Piper model."""

import io
import wave
from pathlib import Path

import numpy as np
from piper_tts import PiperVoice
from piper_tts import SynthesisConfig

root = Path(__file__).resolve().parents[1]
voice = PiperVoice.load(root / ".local/models/piper/en_US-amy-medium.onnx")
out = root / ".local/touch-sounds"
out.mkdir(parents=True, exist_ok=True)
items = [
    ("double_tap", "Ow! Ouch!", 0.77, 1.24, 0.85),
    ("pet", "Mmm. Mmm.", 1.28, 1.04, 0.58),
    ("tap", "Huh?", 0.82, 1.25, 0.72),
    ("hold", "Hmm.", 1.18, 1.12, 0.65),
    ("laugh", "Ha ha ha!", 0.83, 1.23, 0.75),
]
for name, text, speed, pitch, volume in items:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        voice.synthesize_wav(text, wav, syn_config=SynthesisConfig(
            length_scale=speed, noise_scale=0.75, noise_w_scale=0.85, volume=0.85))
    buffer.seek(0)
    with wave.open(buffer, "rb") as wav:
        rate = wav.getframerate()
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(float)
    active = np.flatnonzero(np.abs(samples) > 180)
    if not len(active):
        raise RuntimeError(f"No speech generated for {name}")
    samples = samples[max(0, active[0] - rate // 30):min(len(samples), active[-1] + rate // 15)]
    # Resample for a light cartoon pitch shift, then convert to the playback rate.
    count = max(1, round(len(samples) * 24000 / (rate * pitch)))
    audio = np.interp(np.linspace(0, len(samples) - 1, count), np.arange(len(samples)), samples)
    fade = min(round(0.012 * 24000), len(audio) // 2)
    if fade:
        audio[:fade] *= np.linspace(0, 1, fade)
        audio[-fade:] *= np.linspace(1, 0, fade)
    audio *= (28000 * volume) / max(1, np.max(np.abs(audio)))
    with wave.open(str(out / f"local-{name}.wav"), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24000)
        wav.writeframes(audio.astype("<i2").tobytes())
    print(f"{name}: {len(audio)/24000:.2f}s")
