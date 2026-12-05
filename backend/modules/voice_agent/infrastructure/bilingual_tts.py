"""Synthesize local English, Persian, and mixed-language speech."""

import asyncio
import json
import re
from collections.abc import AsyncIterator, Callable
from pathlib import Path

import numpy as np
import onnxruntime as ort
from loguru import logger
from piper import PiperVoice
from piper.phonemize_espeak import EspeakPhonemizer
from pipecat.frames.frames import ErrorFrame, Frame
from pipecat.services.piper.tts import PiperTTSService
from pipecat.transcriptions.language import Language


from backend.modules.voice_agent.application.turns import LATIN_LETTER, PERSIAN_LETTER


PERSIAN_WORD = r"[\u0600-\u06ff\u200c]+"
SCRIPT_RUNS = re.compile(rf"({PERSIAN_WORD}(?:\s+{PERSIAN_WORD})*)")
PHONE_ALIASES = str.maketrans({
    "ɒ": "ɑ", "ɣ": "q", "ʁ": "q",
    "\N{ARABIC COMMA}": ",", "\N{ARABIC QUESTION MARK}": "?", "\N{ARABIC SEMICOLON}": ";",
})
VOWELS = "aeiouɑɐæəɛɚɜɪɔʊʌᵻ"


class TinyAva:
    """Run the Tiny-Ava v2 ONNX release with Piper's local eSpeak frontend."""

    def __init__(self, path: Path):
        config = json.loads((path / "tiny-ava-v2.json").read_text(encoding="utf-8"))
        self.sample_rate = config["sample_rate"]
        self._max_tokens = config["max_tokens"]
        self._symbols = {symbol: index for index, symbol in enumerate(config["symbols"])}
        phonemes = sorted((s for s in self._symbols if not s.startswith("<")), key=len, reverse=True)
        self._phone_pattern = re.compile(r"ˈ|ˌ|\s|" + "|".join(map(re.escape, phonemes)))
        self._phonemizer = EspeakPhonemizer()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self._session = ort.InferenceSession(
            str(path / "tiny-ava-v2.onnx"), sess_options=options, providers=["CPUExecutionProvider"]
        )

    def _phonemes(self, text: str) -> list[str]:
        phrases = []
        for run in SCRIPT_RUNS.split(text):
            if not run.strip():
                continue
            voice = "fa" if PERSIAN_LETTER.search(run) else "en-us"
            phrases.extend("".join(phones) for phones in self._phonemizer.phonemize(voice, run))
        return self._phone_pattern.findall(" ".join(phrases).translate(PHONE_ALIASES))

    def synthesize(self, text: str) -> np.ndarray:
        phones = ["<bos>"]
        stress = [0]
        pending_stress = 0
        for phone in self._phonemes(text):
            if phone in ("ˈ", "ˌ"):
                pending_stress = 1 if phone == "ˈ" else 2
                continue
            phones.append("<sp>" if phone.isspace() else phone)
            is_vowel = phone[0] in VOWELS
            stress.append(pending_stress if is_vowel else 0)
            if is_vowel or phone.isspace():
                pending_stress = 0
        phones.append("<eos>")
        stress.append(0)
        if len(phones) > self._max_tokens:
            raise ValueError("Mixed-language speech exceeds the Tiny-Ava token limit.")
        [audio] = self._session.run(
            ["audio"],
            {
                "tokens": np.array([[self._symbols[phone] for phone in phones]], dtype=np.int64),
                "stress": np.array([stress], dtype=np.int64),
                "voice": np.array([0], dtype=np.int64),
                "speed": np.array([1.0], dtype=np.float32),
                "pitch_shift": np.array([0.0], dtype=np.float32),
                "pitch_range": np.array([1.0], dtype=np.float32),
            },
        )
        return audio.reshape(-1)


class BilingualTTS(PiperTTSService):
    def __init__(
        self,
        *,
        persian_voice_path: Path,
        tiny_ava_path: Path,
        session_language: Callable[[], Language],
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._persian_voice = PiperVoice.load(persian_voice_path)
        self._tiny_ava = TinyAva(tiny_ava_path)
        self._session_language = session_language

    async def run_tts(self, text: str, context_id: str) -> AsyncIterator[Frame]:
        persian = bool(PERSIAN_LETTER.search(text))
        latin = bool(LATIN_LETTER.search(text))
        if latin and persian:
            engine = self._tiny_ava
        elif persian or (not latin and self._session_language() == Language.FA):
            logger.debug("TTS route: Piper Persian")
            try:
                await self.start_tts_usage_metrics(text)
                chunks = iter(self._persian_voice.synthesize(text))

                def next_audio_chunk() -> bytes | None:
                    try:
                        return next(chunks).audio_int16_bytes
                    except StopIteration:
                        return None

                async def pcm():
                    while (chunk := await asyncio.to_thread(next_audio_chunk)) is not None:
                        yield chunk

                async for frame in self._stream_audio_frames_from_iterator(
                    pcm(),
                    in_sample_rate=self._persian_voice.config.sample_rate,
                    context_id=context_id,
                ):
                    await self.stop_ttfb_metrics()
                    yield frame
            except Exception as error:
                yield ErrorFrame(error=f"Persian Piper synthesis failed: {error}")
            finally:
                await self.stop_ttfb_metrics()
            return
        else:
            logger.debug("TTS route: Piper")
            async for frame in super().run_tts(text, context_id):
                yield frame
            return

        logger.debug("TTS route: {}", type(engine).__name__)
        try:
            audio = await asyncio.to_thread(engine.synthesize, text)
            if audio.size == 0:
                raise ValueError("No audio was generated.")
            await self.start_tts_usage_metrics(text)
            await self.stop_ttfb_metrics()

            async def pcm():
                yield (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2").tobytes()

            async for frame in self._stream_audio_frames_from_iterator(
                pcm(), in_sample_rate=engine.sample_rate, context_id=context_id
            ):
                yield frame
        except Exception as error:
            yield ErrorFrame(error=f"{type(engine).__name__} synthesis failed: {error}")
        finally:
            await self.stop_ttfb_metrics()
