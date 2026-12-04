"""Local Pipecat pipeline for the Fındıq prototype."""

import ctypes
import os
import time
from pathlib import Path
from unicodedata import category

from loguru import logger
from faster_whisper.utils import download_model
from huggingface_hub import snapshot_download
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    Frame,
    InputAudioRawFrame,
    LLMMessagesAppendFrame,
    TTSSpeakFrame,
    TranscriptionFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.services.ollama.llm import OLLamaLLMService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.transcriptions.language import Language
from pipecat.transports.base_transport import BaseTransport
from pipecat.turns.user_turn_strategies import ExternalUserTurnStrategies
from pipecat.utils.text.transforms import strip_markdown
from piper.download_voices import download_voice

from backend.modules.voice_agent.application.wake_phrase import command_after_wake_phrase
from backend.modules.voice_agent.infrastructure.turn_timing import TurnTimingObserver
from backend.modules.voice_agent.infrastructure.bilingual_stt import BilingualSTT
from backend.modules.voice_agent.infrastructure.bilingual_tts import BilingualTTS, LATIN_LETTER, PERSIAN_LETTER


MODEL_DIR = Path(__file__).resolve().parents[4] / ".local" / "models"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
SAMPLE_RATE_IN = 16_000
SAMPLE_RATE_OUT = 24_000
FOLLOW_UP_SECONDS = 30
# "Yes, I'm listening." in Persian.
PERSIAN_ACKNOWLEDGEMENT = "\u0628\u0644\u0647\u060c \u06af\u0648\u0634 \u0645\u06cc\u200c\u062f\u0645."
WHISPER_FILES = ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")
PIPER_SUFFIXES = (".onnx", ".onnx.json")
SHENAVA_FILES = ("model.onnx", "tokens.txt")
GOOYA_FILES = (
    "gooya_config.json", "acoustic.safetensors", "vocoder.safetensors",
    "frontend/config.json", "frontend/generation_config.json", "frontend/model.safetensors",
    "frontend/tokenizer_config.json", "frontend/special_tokens_map.json",
    "frontend/added_tokens.json", "frontend/overlay.json",
)
GOOYA_INSTALL_FILES = (
    "gooya_tts/__init__.py", "gooya_tts/runtime.py", "gooya_tts/hifigan.py",
    "gooya_tts/networks.py", "gooya_tts/normalize.py", "gooya_tts/words.py",
    "pyproject.toml", "requirements.txt", "LICENSE", "NOTICE",
    "licenses/HiFi-GAN-MIT.txt", "licenses/Negara-Apache-2.0.txt",
)
TINY_AVA_FILES = ("onnx/tiny-ava-v2.onnx", "onnx/tiny-ava-v2.json")
LOCAL_MODELS = (
    ("shenava", "Reza2kn/Shenava-Rizeh-v1.0-sherpa-onnx", "57173ab4b3f6a646e1664e02f8bbec5a9386cabc", SHENAVA_FILES),
    ("gooya-release", "Reza2kn/Gooya-RizehPizeh-v2-exp", "f68f12fab6d609c6c0579865b3cc10ffbcd771a5",
     GOOYA_FILES + GOOYA_INSTALL_FILES),
    ("tiny-ava", "mehdi-hf/tiny-ava", "3640815e1b1b428421b48f4a4b760e678f27dd39", TINY_AVA_FILES),
)

SYSTEM_PROMPT = (
    "You are Fındıq, a small, friendly robot. Reply in the language of the latest user request "
    "(Persian or English), unless the user asks for a different language. Write Persian in "
    "Persian script. You may keep English terms in English in Persian replies when appropriate. "
    "Keep replies concise, warm, and slightly playful. "
    "Do not use Markdown or emoji in ordinary replies. If a request is unclear, ask one short "
    "clarifying question. You are currently a conversational companion; do not claim to perform "
    "actions outside this conversation."
)


def prepare_speech_models(stt_model: str, voice: str) -> None:
    """Fetch only the assets needed for the selected local speech models."""
    for model in dict.fromkeys(("tiny", stt_model)):
        whisper_path = MODEL_DIR / "whisper" / model
        if not all((whisper_path / name).is_file() for name in WHISPER_FILES):
            whisper_path.mkdir(parents=True, exist_ok=True)
            download_model(model, output_dir=str(whisper_path))

    for folder, repository, revision, files in LOCAL_MODELS:
        path = MODEL_DIR / folder
        if not all((path / name).is_file() for name in files):
            snapshot_download(repository, revision=revision, local_dir=path, allow_patterns=files)

    piper_cache = MODEL_DIR / "piper"
    if not all((piper_cache / f"{voice}{suffix}").is_file() for suffix in PIPER_SUFFIXES):
        piper_cache.mkdir(parents=True, exist_ok=True)
        download_voice(voice, piper_cache)


def select_stt_backend(preference: str) -> tuple[str, str]:
    """Use a supported NVIDIA backend when available, otherwise CPU int8."""
    if preference == "cpu":
        return "cpu", "int8"

    try:
        import ctranslate2

        cuda_count = ctranslate2.get_cuda_device_count()
        if cuda_count:
            compute_types = ctranslate2.get_supported_compute_types("cuda")
            if os.name == "nt":
                ctypes.CDLL("cublas64_12.dll")
                ctypes.CDLL("cudnn64_9.dll")
            if "int8" in compute_types:
                return "cuda", "int8"
            if "float32" in compute_types:
                return "cuda", "float32"
    except Exception as error:
        if preference == "cuda":
            raise RuntimeError(f"Whisper CUDA is unavailable: {error}") from error
        logger.warning("Whisper CUDA check failed; falling back to CPU int8: {}", error)

    if preference == "cuda":
        raise RuntimeError("Whisper CUDA was requested, but no compatible CUDA device was found.")
    return "cpu", "int8"


async def strip_spoken_symbols(text: str, _text_type: str) -> str:
    """Remove emoji and combining emoji marks before synthesis."""
    return "".join(
        char
        for char in text
        if category(char) != "So"
        and char not in "\u200d\u20e3\ufe0e\ufe0f"
        and not "\U0001f3fb" <= char <= "\U0001f3ff"
    ).strip()


class PlaybackAudioGate(FrameProcessor):
    """Suppress microphone frames during playback to avoid echo-driven turns."""

    def __init__(self):
        super().__init__()
        self._bot_speaking = False

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, BotStartedSpeakingFrame):
            self._bot_speaking = True
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self._bot_speaking = False

        if (
            direction == FrameDirection.DOWNSTREAM
            and isinstance(frame, InputAudioRawFrame)
            and self._bot_speaking
        ):
            return
        await self.push_frame(frame, direction)


class ConversationGate(FrameProcessor):
    """Keep local conversations idle until a wake phrase opens a listening window."""

    def __init__(self, *, always_listen: bool = False):
        super().__init__()
        self._always_listen = always_listen
        self._listen_until = 0.0
        self._bot_speaking = False
        self.language = Language.EN

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)

        if isinstance(frame, BotStartedSpeakingFrame):
            self._bot_speaking = True
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self._bot_speaking = False
            self._listen_until = time.monotonic() + FOLLOW_UP_SECONDS

        if direction == FrameDirection.DOWNSTREAM and isinstance(frame, TranscriptionFrame):
            if self._bot_speaking:
                return
            await self._process_transcript(frame.text.strip(), frame.language)
            return

        await self.push_frame(frame, direction)

    async def _process_transcript(self, text: str, language: Language | None) -> None:
        if not text:
            return

        command = command_after_wake_phrase(text)
        expired = time.monotonic() >= self._listen_until
        if command is None:
            if not self._always_listen and expired:
                return
            command = text

        if expired:
            self.language = Language.EN
        language_text = command or text
        persian = bool(PERSIAN_LETTER.search(language_text))
        latin = bool(LATIN_LETTER.search(language_text))
        if persian != latin:
            self.language = Language.FA if persian else Language.EN
        elif language in (Language.FA, Language.EN):
            self.language = language

        self._listen_until = time.monotonic() + FOLLOW_UP_SECONDS
        if not command:
            acknowledgement = PERSIAN_ACKNOWLEDGEMENT if self.language == Language.FA else "Yes, I'm listening."
            await self.push_frame(TTSSpeakFrame(acknowledgement, append_to_context=False))
            return

        await self.push_frame(
            LLMMessagesAppendFrame(messages=[{"role": "user", "content": command}], run_llm=True)
        )


def build_llm_service(
    model: str,
    *,
    ollama_url: str,
    gemini_api_key: str | None = None,
) -> OpenAILLMService | OLLamaLLMService:
    if gemini_api_key is not None:
        return OpenAILLMService(
            api_key=gemini_api_key,
            base_url=GEMINI_BASE_URL,
            settings=OpenAILLMService.Settings(
                model=model,
                system_instruction=SYSTEM_PROMPT,
                max_tokens=512,
                temperature=0.35,
            ),
        )

    return OLLamaLLMService(
        base_url=f"{ollama_url}/v1",
        settings=OLLamaLLMService.Settings(
            model=model,
            system_instruction=SYSTEM_PROMPT,
            max_tokens=192,
            temperature=0.35,
        ),
    )


def build_voice_worker(
    transport: BaseTransport,
    *,
    stt_model: str,
    stt_device: str,
    llm_model: str,
    voice: str,
    ollama_url: str,
    always_listen: bool = False,
    measure: bool = False,
    gemini_api_key: str | None = None,
) -> PipelineWorker:
    whisper_path = MODEL_DIR / "whisper" / stt_model
    detector_path = MODEL_DIR / "whisper" / "tiny"
    piper_cache = MODEL_DIR / "piper"
    shenava_path = MODEL_DIR / "shenava"
    gooya_path = MODEL_DIR / "gooya-release"
    tiny_ava_path = MODEL_DIR / "tiny-ava"
    for folder, filenames in (
        (whisper_path, WHISPER_FILES),
        (detector_path, WHISPER_FILES),
        (piper_cache, tuple(f"{voice}{suffix}" for suffix in PIPER_SUFFIXES)),
        (shenava_path, SHENAVA_FILES),
        (gooya_path, GOOYA_FILES),
        (tiny_ava_path, TINY_AVA_FILES),
    ):
        for filename in filenames:
            if not (folder / filename).is_file():
                raise FileNotFoundError(f"Missing speech asset {folder / filename}. Run --prepare first.")

    selected_device, compute_type = select_stt_backend(stt_device)
    logger.info("Loading Whisper '{}' on {} ({})", stt_model, selected_device, compute_type)
    stt = BilingualSTT(whisper_path, detector_path, shenava_path, selected_device, compute_type)
    llm = build_llm_service(llm_model, ollama_url=ollama_url, gemini_api_key=gemini_api_key)
    conversation = ConversationGate(always_listen=always_listen)
    tts = BilingualTTS(
        gooya_path=gooya_path,
        tiny_ava_path=tiny_ava_path / "onnx",
        session_language=lambda: conversation.language,
        download_dir=piper_cache,
        settings=BilingualTTS.Settings(
            voice=voice,
            language=Language.EN_US,
            length_scale=0.93,
            noise_scale=0.4,
            noise_w_scale=0.45,
        ),
        text_transforms=[("*", strip_markdown), ("*", strip_spoken_symbols)],
    )
    context = LLMContextAggregatorPair(
        LLMContext(),
        user_params=LLMUserAggregatorParams(
            user_turn_strategies=ExternalUserTurnStrategies(enable_interruptions=False),
        ),
    )
    pipeline = Pipeline(
        [
            transport.input(),
            PlaybackAudioGate(),
            VADProcessor(vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.5))),
            stt,
            conversation,
            context.user(),
            llm,
            tts,
            transport.output(),
            context.assistant(),
        ]
    )
    return PipelineWorker(
        pipeline,
        observers=[TurnTimingObserver()] if measure else None,
        enable_rtvi=False,
        idle_timeout_secs=None,
        params=PipelineParams(
            audio_in_sample_rate=SAMPLE_RATE_IN,
            audio_out_sample_rate=SAMPLE_RATE_OUT,
        ),
    )
