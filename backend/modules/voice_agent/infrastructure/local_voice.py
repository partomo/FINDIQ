"""Local Pipecat pipeline for the Fındıq prototype."""

import ctypes
import os
from collections.abc import Callable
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
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMMessagesAppendFrame,
    TTSAudioRawFrame,
    TTSSpeakFrame,
    TranscriptionFrame,
    VADUserStartedSpeakingFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.observers.base_observer import BaseObserver
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.services.ollama.llm import OLLamaLLMService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.openai.realtime import events as realtime_events
from pipecat.services.openai.realtime.llm import OpenAIRealtimeLLMService
from pipecat.transcriptions.language import Language
from pipecat.transports.base_transport import BaseTransport
from pipecat.turns.user_turn_strategies import ExternalUserTurnStrategies
from pipecat.utils.text.transforms import strip_markdown
from piper.download_voices import download_voice

from backend.modules.voice_agent.application.current_datetime import CurrentDateTimeAssistant
from backend.modules.voice_agent.application.turns import Acknowledge, SpeechStart, SubmitRequest, TurnCoordinator
from backend.modules.voice_agent.infrastructure.audio_cues import ready_beep
from backend.modules.voice_agent.infrastructure.context_compaction import ConversationContextCompactor
from backend.modules.voice_agent.infrastructure.bilingual_stt import BilingualSTT
from backend.modules.voice_agent.infrastructure.bilingual_tts import BilingualTTS
from backend.modules.voice_agent.infrastructure.elevenlabs_realtime import (
    MAX_RESPONSE_OUTPUT_TOKENS,
    REALTIME_MEMORY_SYSTEM_PROMPT,
    REALTIME_SYSTEM_PROMPT,
    SHORT_SPOKEN_REPLY,
)
from backend.modules.voice_agent.infrastructure.realtime_personal_memory import (
    RealtimeMemoryQuestionTracker,
    RealtimeMemorySpeechGate,
    RealtimeMemorySpeechState,
    build_realtime_personal_memory_tool,
)
from backend.modules.voice_agent.infrastructure.realtime_echo_cancellation import (
    EchoReferenceBuffer,
    RealtimeEchoCanceller,
    RealtimeEchoReferenceTap,
    RealtimePlaybackAudioGate,
)
from backend.modules.voice_agent.infrastructure.turn_timing import TurnTimingObserver
from backend.modules.personal_memory.application.assistant import PersonalMemoryAssistant


MODEL_DIR = Path(__file__).resolve().parents[4] / ".local" / "models"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
SAMPLE_RATE_IN = 16_000
SAMPLE_RATE_OUT = 24_000
_CUDA_DLL_DIRECTORY_HANDLES: list[object] = []
WHISPER_FILES = ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")
PIPER_SUFFIXES = (".onnx", ".onnx.json")
SHENAVA_FILES = ("model.onnx", "tokens.txt")
TINY_AVA_FILES = ("onnx/tiny-ava-v2.onnx", "onnx/tiny-ava-v2.json")
LOCAL_MODELS = (
    ("shenava", "Reza2kn/Shenava-Rizeh-v1.0-sherpa-onnx", "57173ab4b3f6a646e1664e02f8bbec5a9386cabc", SHENAVA_FILES),
    ("tiny-ava", "mehdi-hf/tiny-ava", "3640815e1b1b428421b48f4a4b760e678f27dd39", TINY_AVA_FILES),
)

SYSTEM_PROMPT = (
    "You are Fındıq, a small, friendly robot. Reply in the language of the latest user request "
    "(Persian or English), unless the user asks for a different language. Write Persian in "
    "Persian script. You may keep English terms in English in Persian replies when appropriate. "
    + SHORT_SPOKEN_REPLY + "Keep replies warm and slightly playful. "
    "Do not use Markdown or emoji in ordinary replies. If a request is unclear, ask one short "
    "clarifying question. You are currently a conversational companion; do not claim to perform "
    "actions outside this conversation."
)
def prepare_speech_models(stt_model: str, voice: str, *, prepare_local_tts: bool = True) -> None:
    """Fetch STT assets and, when selected, the local TTS assets."""
    for model in dict.fromkeys(("tiny", stt_model)):
        whisper_path = MODEL_DIR / "whisper" / model
        if not all((whisper_path / name).is_file() for name in WHISPER_FILES):
            whisper_path.mkdir(parents=True, exist_ok=True)
            download_model(model, output_dir=str(whisper_path))

    for folder, repository, revision, files in LOCAL_MODELS:
        if folder == "tiny-ava" and not prepare_local_tts:
            continue
        path = MODEL_DIR / folder
        if not all((path / name).is_file() for name in files):
            snapshot_download(repository, revision=revision, local_dir=path, allow_patterns=files)

    if prepare_local_tts:
        piper_cache = MODEL_DIR / "piper"
        if not all((piper_cache / f"{voice}{suffix}").is_file() for suffix in PIPER_SUFFIXES):
            piper_cache.mkdir(parents=True, exist_ok=True)
            download_voice(voice, piper_cache)


def _register_cuda_dll_directories() -> None:
    """Expose installed CUDA runtime DLL folders to Python on Windows."""
    if os.name != "nt":
        return

    directories: set[Path] = set()
    for variable in ("CUDA_PATH", "CUDA_PATH_V12_8"):
        cuda_root = os.environ.get(variable)
        if cuda_root:
            directories.add(Path(cuda_root) / "bin")

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        runtime_root = Path(local_app_data) / "Programs" / "NVIDIA"
        directories.update(
            (
                runtime_root / "CUDA12-runtime" / "nvidia" / "cublas" / "bin",
                runtime_root / "CUDA12-runtime" / "nvidia" / "cudnn" / "bin",
                runtime_root / "CUDA12-runtime" / "nvidia" / "cuda_nvrtc" / "bin",
                runtime_root / "CUDA12-runtime-extra" / "nvidia" / "cuda_runtime" / "bin",
            )
        )

    for directory in directories:
        if directory.is_dir():
            try:
                _CUDA_DLL_DIRECTORY_HANDLES.append(os.add_dll_directory(str(directory)))
            except OSError as error:
                logger.debug("Unable to register CUDA DLL directory {}: {}", directory, error)


def select_stt_backend(preference: str) -> tuple[str, str]:
    """Use a supported NVIDIA backend when available, otherwise CPU int8."""
    if preference == "cpu":
        return "cpu", "int8"

    try:
        _register_cuda_dll_directories()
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

    def __init__(
        self,
        coordinator: TurnCoordinator,
        compactor: ConversationContextCompactor,
        personal_memory: PersonalMemoryAssistant | None = None,
        current_datetime: CurrentDateTimeAssistant | None = None,
    ):
        super().__init__()
        self.coordinator = coordinator
        self.compactor = compactor
        self.personal_memory = personal_memory
        self.current_datetime = current_datetime or CurrentDateTimeAssistant()
        self._speech_start: SpeechStart | None = None

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if direction == FrameDirection.DOWNSTREAM and isinstance(frame, VADUserStartedSpeakingFrame):
            self._speech_start = self.coordinator.speech_started()

        if direction == FrameDirection.DOWNSTREAM and isinstance(frame, TranscriptionFrame):
            decision = self.coordinator.transcript(frame.text, frame.language, started=self._speech_start)
            self._speech_start = None
            if isinstance(decision, Acknowledge):
                await self.push_frame(TTSSpeakFrame(decision.text, append_to_context=False))
            elif isinstance(decision, SubmitRequest):
                if self.personal_memory:
                    reply = self.personal_memory.handle(decision.text, self.coordinator.language)
                    if reply:
                        await self.push_frame(TTSSpeakFrame(reply.text, append_to_context=False))
                        return
                reply = self.current_datetime.handle(decision.text, self.coordinator.language)
                if reply:
                    await self.push_frame(TTSSpeakFrame(reply, append_to_context=False))
                    return
                if not await self.compactor.prepare_request(decision.text):
                    if self.coordinator.prepare_retry_prompt(decision.turn_id):
                        prompt = (
                            "این درخواست خیلی طولانی است. لطفاً کوتاه‌تر بگو."
                            if self.coordinator.language == "fa"
                            else "That request is too long. Please try a shorter one."
                        )
                        await self.push_frame(TTSSpeakFrame(prompt, append_to_context=False))
                    return
                await self.push_frame(
                    LLMMessagesAppendFrame(messages=[{"role": "user", "content": decision.text}], run_llm=True)
                )
            return
        await self.push_frame(frame, direction)


class PlaybackEvents(FrameProcessor):
    """Observe the ordered response after the output transport drains its queue."""

    def __init__(self, coordinator: TurnCoordinator):
        super().__init__()
        self.coordinator = coordinator
        self._response: int | None = None
        self._playing: int | None = None
        self._received_audio = False

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if direction == FrameDirection.DOWNSTREAM:
            if isinstance(frame, LLMFullResponseStartFrame):
                self._response = self.coordinator.turn_id
                self._received_audio = False
            elif isinstance(frame, (BotStartedSpeakingFrame, TTSAudioRawFrame)):
                turn_id = self._response if self._response is not None else self.coordinator.turn_id
                if isinstance(frame, BotStartedSpeakingFrame):
                    self._playing = turn_id
                self._received_audio = True
                self.coordinator.playback_started(turn_id)
            elif isinstance(frame, BotStoppedSpeakingFrame) and self._playing is not None:
                if self._response is None:
                    self.coordinator.playback_finished(self._playing)
                self._playing = None
            elif isinstance(frame, LLMFullResponseEndFrame) and self._response is not None:
                if not self._received_audio:
                    self.coordinator.service_failed(self._response)
                elif self._playing is None:
                    self.coordinator.playback_finished(self._response)
                self._response = None
        await self.push_frame(frame, direction)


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


def build_elevenlabs_realtime_service(
    client_secret: str,
    *,
    voice: str,
    model: str,
    input_language: str = "auto",
    personal_memory: PersonalMemoryAssistant | None = None,
    allow_barge_in: bool = True,
) -> OpenAIRealtimeLLMService:
    """Build ElevenLabs Realtime through its OpenAI-compatible websocket API."""
    instructions = REALTIME_MEMORY_SYSTEM_PROMPT if personal_memory else REALTIME_SYSTEM_PROMPT
    tools = [build_realtime_personal_memory_tool(personal_memory)] if personal_memory else None
    session = realtime_events.SessionProperties(
        type="realtime",
        model=model,
        instructions=instructions,
        output_modalities=["audio"],
        tools=tools,
        audio=realtime_events.AudioConfiguration(
            input=realtime_events.AudioInput(
                format=realtime_events.PCMAudioFormat(),
                transcription=realtime_events.InputAudioTranscription(
                    language=None if input_language == "auto" else input_language,
                ),
                turn_detection=realtime_events.SemanticTurnDetection(
                    eagerness="high",
                    create_response=True,
                    interrupt_response=allow_barge_in,
                ),
            ),
            output=realtime_events.AudioOutput(
                format=realtime_events.PCMAudioFormat(),
                voice=voice,
            ),
        ),
        max_output_tokens=MAX_RESPONSE_OUTPUT_TOKENS,
    )
    return OpenAIRealtimeLLMService(
        api_key=client_secret,
        base_url="wss://api.elevenlabs.io/v1/convai/realtime",
        settings=OpenAIRealtimeLLMService.Settings(
            model=model,
            system_instruction=instructions,
            session_properties=session,
        ),
    )


def require_assets(folder: Path, filenames: tuple[str, ...]) -> None:
    for filename in filenames:
        if not (folder / filename).is_file():
            raise FileNotFoundError(f"Missing speech asset {folder / filename}. Run --prepare first.")


def build_stt(stt_model: str, stt_device: str) -> BilingualSTT:
    whisper_path = MODEL_DIR / "whisper" / stt_model
    detector_path = MODEL_DIR / "whisper" / "tiny"
    shenava_path = MODEL_DIR / "shenava"
    require_assets(whisper_path, WHISPER_FILES)
    require_assets(detector_path, WHISPER_FILES)
    require_assets(shenava_path, SHENAVA_FILES)
    selected_device, compute_type = select_stt_backend(stt_device)
    logger.info("Loading Whisper '{}' on {} ({})", stt_model, selected_device, compute_type)
    return BilingualSTT(whisper_path, detector_path, shenava_path, selected_device, compute_type)


def build_tts(
    voice: str,
    session_language: Callable[[], str],
    *,
    provider: str = "local",
    elevenlabs_settings: tuple[str, str, str] | None = None,
) -> FrameProcessor:
    if provider == "elevenlabs":
        if elevenlabs_settings is None:
            raise RuntimeError("ElevenLabs settings are required for cloud speech synthesis.")
        from pipecat.services.elevenlabs.dialogue.tts import ElevenLabsDialogueTTSService

        api_key, voice_id, model = elevenlabs_settings
        return ElevenLabsDialogueTTSService(
            api_key=api_key,
            sample_rate=SAMPLE_RATE_OUT,
            settings=ElevenLabsDialogueTTSService.Settings(
                voice=voice_id,
                model=model,
                apply_text_normalization="auto",
            ),
            text_transforms=[("*", strip_markdown), ("*", strip_spoken_symbols)],
        )
    if provider != "local":
        raise ValueError(f"Unsupported TTS provider: {provider}")

    piper_cache = MODEL_DIR / "piper"
    tiny_ava_path = MODEL_DIR / "tiny-ava"
    require_assets(piper_cache, tuple(f"{voice}{suffix}" for suffix in PIPER_SUFFIXES))
    require_assets(tiny_ava_path, TINY_AVA_FILES)
    return BilingualTTS(
        tiny_ava_path=tiny_ava_path / "onnx",
        session_language=lambda: Language(session_language()),
        download_dir=piper_cache,
        settings=BilingualTTS.Settings(
            voice=voice, language=Language.EN_US, length_scale=0.93, noise_scale=0.4, noise_w_scale=0.45,
        ),
        text_transforms=[("*", strip_markdown), ("*", strip_spoken_symbols)],
    )


def assemble_voice_worker(
    transport: BaseTransport,
    stt: FrameProcessor,
    llm: FrameProcessor,
    tts: FrameProcessor,
    coordinator: TurnCoordinator,
    *,
    measure: bool = False,
    context_budget: int | None = None,
    personal_memory: PersonalMemoryAssistant | None = None,
) -> PipelineWorker:
    if context_budget is None:
        context_budget = 2_400 if isinstance(llm, OLLamaLLMService) else 6_000
    conversation_context = LLMContext()
    context = LLMContextAggregatorPair(
        conversation_context,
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
            ConversationGate(
                coordinator,
                ConversationContextCompactor(conversation_context, llm, context_budget),
                personal_memory,
            ),
            context.user(),
            llm,
            tts,
            transport.output(),
            PlaybackEvents(coordinator),
            context.assistant(),
        ]
    )
    display_observer = getattr(transport, "display_observer", None)
    observers = ([TurnTimingObserver()] if measure else []) + (
        [display_observer] if isinstance(display_observer, BaseObserver) else []
    )
    worker = PipelineWorker(
        pipeline,
        observers=observers or None,
        enable_rtvi=False,
        idle_timeout_secs=None,
        params=PipelineParams(
            audio_in_sample_rate=SAMPLE_RATE_IN,
            audio_out_sample_rate=SAMPLE_RATE_OUT,
        ),
    )

    @worker.event_handler("on_pipeline_error")
    async def on_pipeline_error(_worker, _frame):
        feedback = coordinator.service_failed(coordinator.turn_id)
        if feedback and feedback.ready_beep and not getattr(_frame, "fatal", False):
            await _worker.queue_frame(ready_beep(SAMPLE_RATE_OUT))

    return worker


def assemble_elevenlabs_realtime_worker(
    transport: BaseTransport,
    realtime: OpenAIRealtimeLLMService,
    *,
    measure: bool = False,
    verbose: bool = False,
    personal_memory_enabled: bool = False,
    allow_barge_in: bool = True,
) -> PipelineWorker:
    """Build a laptop worker with echo cancellation and speech barge-in for Realtime."""
    echo_reference = EchoReferenceBuffer()
    memory_state = RealtimeMemorySpeechState() if personal_memory_enabled else None
    pipeline_processors: list[FrameProcessor] = [transport.input()]
    pipeline_processors.append(
        RealtimeEchoCanceller(echo_reference) if allow_barge_in else RealtimePlaybackAudioGate()
    )
    if memory_state is not None:
        pipeline_processors.append(RealtimeMemoryQuestionTracker(memory_state))
    pipeline_processors.append(realtime)
    if memory_state is not None:
        pipeline_processors.append(RealtimeMemorySpeechGate(memory_state))
    if allow_barge_in:
        pipeline_processors.append(RealtimeEchoReferenceTap(echo_reference))
    pipeline_processors.append(transport.output())
    pipeline = Pipeline(
        pipeline_processors
    )
    display_observer = getattr(transport, "display_observer", None)
    observers = ([TurnTimingObserver(verbose=verbose)] if measure or verbose else [])
    if isinstance(display_observer, BaseObserver):
        observers.append(display_observer)
    return PipelineWorker(
        pipeline,
        observers=observers or None,
        enable_rtvi=False,
        idle_timeout_secs=None,
        params=PipelineParams(
            audio_in_sample_rate=SAMPLE_RATE_IN,
            audio_out_sample_rate=SAMPLE_RATE_OUT,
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
    context_budget: int | None = None,
    personal_memory: PersonalMemoryAssistant | None = None,
    gemini_api_key: str | None = None,
) -> PipelineWorker:
    """Build the default local worker for programmatic audio transports."""
    coordinator = TurnCoordinator(always_listen=always_listen)
    return assemble_voice_worker(
        transport,
        build_stt(stt_model, stt_device),
        build_llm_service(llm_model, ollama_url=ollama_url, gemini_api_key=gemini_api_key),
        build_tts(voice, lambda: coordinator.language),
        coordinator,
        measure=measure,
        context_budget=context_budget,
        personal_memory=personal_memory,
    )
