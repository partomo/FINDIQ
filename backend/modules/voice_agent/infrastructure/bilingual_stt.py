"""Route each segmented utterance to a local speech recognizer."""

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel
from loguru import logger
from pipecat.frames.frames import Frame, TranscriptionFrame
from pipecat.services.settings import STTSettings
from pipecat.services.stt_service import SegmentedSTTService
from pipecat.transcriptions.language import Language
from pipecat.utils.time import time_now_iso8601
from sherpa_onnx import OfflineRecognizer


SAMPLE_RATE = 16_000
LANGUAGE_CONFIDENCE = 0.70
ENGLISH_PROMPT = (
    "This is conversational English. The project and assistant name is Fındıq. "
    "Transcribe only the words that are spoken."
)


class BilingualSTT(SegmentedSTTService):
    def __init__(
        self, whisper_path: Path, tiny_path: Path, shenava_path: Path, device: str, compute_type: str
    ):
        super().__init__(settings=STTSettings(model=whisper_path.name, language=None))
        self._whisper = WhisperModel(str(whisper_path), device=device, compute_type=compute_type)
        self._detector = self._whisper if whisper_path == tiny_path else WhisperModel(
            str(tiny_path), device="cpu", compute_type="int8"
        )
        self._shenava = OfflineRecognizer.from_nemo_ctc(
            model=str(shenava_path / "model.onnx"),
            tokens=str(shenava_path / "tokens.txt"),
            num_threads=4,
        )

    @property
    def wants_wav_segments(self) -> bool:
        return False

    @property
    def segment_sample_rate(self) -> int:
        return SAMPLE_RATE

    def _transcribe(self, audio: np.ndarray) -> tuple[str, Language | None]:
        speech = np.trim_zeros(audio)
        if not speech.size:
            return "", None
        detected, confidence, _ = self._detector.detect_language(audio=speech)
        if detected == "fa" and confidence >= LANGUAGE_CONFIDENCE:
            stream = self._shenava.create_stream()
            stream.accept_waveform(SAMPLE_RATE, audio)
            self._shenava.decode_stream(stream)
            if text := stream.result.text.strip():
                logger.debug("STT route: Shenava, fa ({:.2f})", confidence)
                return text, Language.FA

        english = detected == "en" and confidence >= LANGUAGE_CONFIDENCE
        logger.debug(
            "STT route: Whisper, {} (detected {}: {:.2f})",
            "en" if english else "multilingual", detected, confidence,
        )
        segments, info = self._whisper.transcribe(
            audio,
            language="en" if english else None,
            multilingual=not english,
            initial_prompt=ENGLISH_PROMPT if english else None,
        )
        text = " ".join(segment.text.strip() for segment in segments if segment.no_speech_prob < 0.4)
        language = {"fa": Language.FA, "en": Language.EN}.get(info.language)
        return text.strip(), language

    async def run_stt(self, audio: bytes) -> AsyncIterator[Frame]:
        samples = np.frombuffer(audio, dtype="<i2").astype(np.float32) / 32768.0
        text, language = await asyncio.to_thread(self._transcribe, samples)
        if text:
            logger.debug("Transcription: [{}]", text)
            yield TranscriptionFrame(text, self._user_id, time_now_iso8601(), language)
