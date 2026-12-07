"""Run Fındıq with the microphone and speaker of the local computer."""

import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_OLLAMA_MODEL = "gemma3:4b"
DEFAULT_GEMINI_MODEL = "gemini-3.1-flash-lite"
DEFAULT_ELEVENLABS_MODEL = "eleven_v4_turbo"
DEFAULT_ELEVENLABS_REALTIME_MODEL = "eleven_realtime_v1_mini"
DEFAULT_ELEVENLABS_VOICE_ID = "qPeipVnkS6aoQaI46B3h"
VOICE_PROFILES = {
    "gemini": {
        "voice_mode": "pipeline",
        "llm_provider": "gemini",
        "tts_provider": "local",
    },
    "elevenlabs-realtime": {
        "voice_mode": "elevenlabs-realtime",
        "llm_provider": "ollama",
        "tts_provider": "local",
    },
    "gemini-elevenlabs": {
        "voice_mode": "pipeline",
        "llm_provider": "gemini",
        "tts_provider": "elevenlabs",
    },
}
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
GEMINI_KEY_FILE = Path(__file__).resolve().parents[1] / ".local" / "gemini-api-key"
DEFAULT_MEMORY_PATH = Path(__file__).resolve().parents[1] / ".local" / "personal-memory.sqlite3"


def voice_id(value: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9_-]+", value) is None:
        raise argparse.ArgumentTypeError("Use a Piper voice identifier, such as en_US-amy-medium.")
    return value


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--prepare",
        action="store_true",
        help="Download speech assets required by the selected voice mode.",
    )
    mode.add_argument("--list-devices", action="store_true", help="List local audio devices.")
    mode.add_argument("--robot", action="store_true", help="Serve the robot WebSocket endpoint.")
    parser.add_argument(
        "--profile",
        choices=tuple(VOICE_PROFILES),
        help=(
            "Select a voice setup: gemini (local STT, Gemini, local TTS), "
            "elevenlabs-realtime (all-in-one cloud voice), or "
            "gemini-elevenlabs (local STT, Gemini, ElevenLabs TTS)."
        ),
    )
    parser.add_argument("--robot-bind", default="127.0.0.1", help="Robot host listen address.")
    parser.add_argument("--robot-port", type=int, default=8765, help="Robot host listen port.")
    parser.add_argument("--input-device", type=int, help="Input device index from --list-devices.")
    parser.add_argument("--output-device", type=int, help="Output device index from --list-devices.")
    parser.add_argument("--stt-model", default="small", choices=("tiny", "base", "small", "medium"))
    parser.add_argument("--stt-device", default="auto", choices=("auto", "cpu", "cuda"), help="Whisper compute device.")
    parser.add_argument(
        "--voice-mode",
        choices=("pipeline", "elevenlabs-realtime"),
        help="Choose the local pipeline or ElevenLabs' cloud voice agent (streams microphone audio).",
    )
    parser.add_argument(
        "--realtime-input-language",
        default="auto",
        choices=("auto", "fa", "en"),
        help="Hint the ElevenLabs Realtime input transcription language (default: auto).",
    )
    parser.add_argument("--llm-provider", choices=("ollama", "gemini"))
    parser.add_argument("--llm-model", help="Override the selected provider's default model.")
    parser.add_argument(
        "--tts-provider",
        choices=("local", "elevenlabs"),
        help="Speech synthesis provider (default: local Piper and Tiny-Ava).",
    )
    parser.add_argument(
        "--voice",
        default="en_US-amy-medium",
        type=voice_id,
        help="Piper voice identifier for local TTS.",
    )
    parser.add_argument("--ollama-port", default=11434, type=int, help="Port on 127.0.0.1.")
    parser.add_argument("--always-listen", action="store_true", help="Skip the wake phrase for testing.")
    parser.add_argument("--verbose", action="store_true", help="Show local pipeline debug logs.")
    parser.add_argument("--measure", action="store_true", help="Print timing events for serial speech trials.")
    parser.add_argument(
        "--context-budget",
        type=positive_integer,
        help="Estimated conversation-context budget (default: 2400 for Ollama, 6000 for Gemini).",
    )
    parser.add_argument(
        "--memory-path",
        type=Path,
        help="Local SQLite file for owner-approved personal memory (default: .local/personal-memory.sqlite3).",
    )
    args = parser.parse_args()
    defaults = {"voice_mode": "pipeline", "llm_provider": "ollama", "tts_provider": "local"}
    if args.profile:
        selected = VOICE_PROFILES[args.profile]
        for setting, expected in selected.items():
            supplied = getattr(args, setting)
            if supplied is not None and supplied != expected:
                parser.error(
                    f"--profile {args.profile} selects {setting.replace('_', '-')}={expected}; "
                    f"remove the conflicting --{setting.replace('_', '-')} option."
                )
            setattr(args, setting, expected)
    else:
        for setting, default in defaults.items():
            if getattr(args, setting) is None:
                setattr(args, setting, default)
    if args.realtime_input_language != "auto" and args.voice_mode != "elevenlabs-realtime":
        parser.error("--realtime-input-language applies only to ElevenLabs Realtime mode.")
    return args


def positive_integer(value: str) -> int:
    """Parse a positive integer argument."""
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Use a positive integer.") from error
    if parsed <= 0:
        raise argparse.ArgumentTypeError("Use a positive integer.")
    return parsed


def load_local_env() -> None:
    """Load simple KEY=VALUE entries from the ignored project .env file."""
    try:
        lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return

    for line in lines:
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        key, separator, value = entry.partition("=")
        key = key.strip()
        if not separator or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key) is None:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ.setdefault(key, value)


def list_audio_devices() -> None:
    import pyaudio

    audio = pyaudio.PyAudio()
    try:
        for index in range(audio.get_device_count()):
            device = audio.get_device_info_by_index(index)
            directions = []
            if device["maxInputChannels"]:
                directions.append("in")
            if device["maxOutputChannels"]:
                directions.append("out")
            print(f"{index}: {device['name']} ({', '.join(directions)})")
    finally:
        audio.terminate()


def check_ollama(base_url: str, model: str) -> None:
    try:
        with urlopen(f"{base_url}/api/tags", timeout=5) as response:
            result = json.load(response)
    except (URLError, OSError, ValueError) as error:
        raise RuntimeError(f"Ollama is unavailable at {base_url}. Start ollama serve first.") from error

    installed = {entry["name"] for entry in result["models"]}
    if model not in installed and f"{model}:latest" not in installed:
        raise RuntimeError(f"Ollama model {model} is missing. Run: ollama pull {model}")


def load_gemini_api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key

    try:
        key = GEMINI_KEY_FILE.read_text(encoding="utf-8-sig").strip()
    except FileNotFoundError:
        key = ""
    if not key:
        raise RuntimeError("Set GEMINI_API_KEY or put the key in .local/gemini-api-key.")
    return key


def load_elevenlabs_settings() -> tuple[str, str, str]:
    """Load credentials and model selection for cloud speech synthesis."""
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID", DEFAULT_ELEVENLABS_VOICE_ID).strip()
    model = os.environ.get("ELEVENLABS_MODEL", DEFAULT_ELEVENLABS_MODEL).strip()
    required = {
        "ELEVENLABS_API_KEY": api_key,
        "ELEVENLABS_MODEL": model,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise RuntimeError(f"Set {', '.join(missing)} to use ElevenLabs speech synthesis.")
    return api_key, voice_id, model


def load_elevenlabs_realtime_settings() -> tuple[str, str, str]:
    """Load settings for ElevenLabs' end-to-end realtime voice agent."""
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    voice = os.environ.get("ELEVENLABS_VOICE_ID", DEFAULT_ELEVENLABS_VOICE_ID).strip()
    model = os.environ.get("ELEVENLABS_REALTIME_MODEL", DEFAULT_ELEVENLABS_REALTIME_MODEL).strip()
    if not api_key:
        raise RuntimeError("Set ELEVENLABS_API_KEY to use ElevenLabs Realtime.")
    if not voice:
        raise RuntimeError("Set ELEVENLABS_VOICE_ID to use ElevenLabs Realtime.")
    if not model:
        raise RuntimeError("Set ELEVENLABS_REALTIME_MODEL to use ElevenLabs Realtime.")
    return api_key, voice, model


def create_elevenlabs_realtime_secret(
    api_key: str, voice: str, model: str, *, input_language: str = "auto",
) -> str:
    """Mint a short-lived credential for the ElevenLabs Realtime websocket."""
    from backend.modules.voice_agent.infrastructure.local_voice import REALTIME_SYSTEM_PROMPT

    payload = {
        "session": {
            "type": "realtime",
            "model": model,
            "instructions": REALTIME_SYSTEM_PROMPT,
            "output_modalities": ["audio"],
            "audio": {
                "input": {
                    "format": {"type": "audio/pcm", "rate": 24000},
                    "transcription": (
                        {"language": input_language} if input_language != "auto" else {}
                    ),
                    "turn_detection": {"type": "semantic_vad", "eagerness": "medium"},
                },
                "output": {"format": {"type": "audio/pcm"}, "voice": voice},
            },
            "max_duration_seconds": 600,
        },
        "expires_after": {"anchor": "created_at", "seconds": 600},
    }
    request = Request(
        "https://api.elevenlabs.io/v1/convai/realtime/client_secrets",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "xi-api-key": api_key},
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            result = json.load(response)
    except HTTPError as error:
        if error.code == 401:
            message = (
                "ElevenLabs rejected ELEVENLABS_API_KEY (HTTP 401). The key is invalid, expired, "
                "disabled, or incomplete. Create a fresh full API key and update it in .env."
            )
        elif error.code == 403:
            message = (
                "ElevenLabs denied access to Realtime (HTTP 403). Check the API key's endpoint "
                "permissions, account access, and any IP allowlist."
            )
        elif error.code == 422:
            message = (
                "ElevenLabs rejected the Realtime session settings (HTTP 422). Check model "
                "availability and voice configuration."
            )
        else:
            message = f"Could not create an ElevenLabs Realtime session (HTTP {error.code})."
        raise RuntimeError(
            f"{message} See ElevenLabs API key settings and Realtime model access."
        ) from error
    except (URLError, OSError, ValueError) as error:
        raise RuntimeError("Could not create an ElevenLabs Realtime session.") from error
    secret = result.get("value") if isinstance(result, dict) else None
    if not isinstance(secret, str) or not secret:
        raise RuntimeError("ElevenLabs Realtime returned an invalid session credential.")
    return secret


def voice_worker_factory(args: argparse.Namespace, *, enable_personal_memory: bool = False):
    if args.voice_mode == "elevenlabs-realtime":
        if args.robot:
            raise RuntimeError("ElevenLabs Realtime is currently available in laptop mode only.")
        if args.llm_provider != "ollama" or args.llm_model or args.tts_provider != "local":
            raise RuntimeError(
                "ElevenLabs Realtime supplies its own language model and speech services; "
                "remove --llm-provider, --llm-model, and --tts-provider overrides."
            )
        _api_key, voice, model = load_elevenlabs_realtime_settings()
        input_language = args.realtime_input_language
        client_secret = create_elevenlabs_realtime_secret(
            _api_key, voice, model, input_language=input_language,
        )
        from backend.modules.voice_agent.infrastructure.local_voice import (
            assemble_elevenlabs_realtime_worker,
            build_elevenlabs_realtime_service,
        )

        def build_realtime_worker(transport, _coordinator):
            return assemble_elevenlabs_realtime_worker(
                transport,
                build_elevenlabs_realtime_service(
                    client_secret, voice=voice, model=model, input_language=input_language,
                ),
                measure=args.measure,
                verbose=args.verbose,
            )

        return build_realtime_worker

    ollama_url = f"http://127.0.0.1:{args.ollama_port}"
    gemini_api_key = None
    if args.llm_provider == "gemini":
        llm_model = args.llm_model or DEFAULT_GEMINI_MODEL
        gemini_api_key = load_gemini_api_key()
    else:
        llm_model = args.llm_model or DEFAULT_OLLAMA_MODEL
        check_ollama(ollama_url, llm_model)

    elevenlabs_settings = load_elevenlabs_settings() if args.tts_provider == "elevenlabs" else None

    from backend.modules.voice_agent.infrastructure.local_voice import (
        assemble_voice_worker, build_llm_service, build_stt, build_tts,
    )
    context_budget = args.context_budget or (6_000 if args.llm_provider == "gemini" else 2_400)
    personal_memory = None
    if enable_personal_memory:
        from backend.modules.personal_memory.application.assistant import PersonalMemoryAssistant
        from backend.modules.personal_memory.infrastructure.sqlite_repository import SQLitePersonalMemoryRepository

        personal_memory = PersonalMemoryAssistant(
            SQLitePersonalMemoryRepository(args.memory_path or DEFAULT_MEMORY_PATH)
        )

    def build_worker(transport, coordinator):
        return assemble_voice_worker(
            transport,
            build_stt(args.stt_model, args.stt_device),
            build_llm_service(llm_model, ollama_url=ollama_url, gemini_api_key=gemini_api_key),
            build_tts(
                args.voice,
                lambda: coordinator.language,
                provider=args.tts_provider,
                elevenlabs_settings=elevenlabs_settings,
            ),
            coordinator,
            measure=args.measure,
            context_budget=context_budget,
            personal_memory=personal_memory,
        )

    return build_worker


async def run_voice(args: argparse.Namespace) -> None:
    from pipecat.transports.local.audio import LocalAudioTransport, LocalAudioTransportParams
    from pipecat.workers.runner import WorkerRunner

    from backend.modules.voice_agent.application.turns import TurnCoordinator

    build_worker = voice_worker_factory(args, enable_personal_memory=True)
    transport = LocalAudioTransport(
        LocalAudioTransportParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            input_device_index=args.input_device,
            output_device_index=args.output_device,
        )
    )
    coordinator = TurnCoordinator(always_listen=args.always_listen)
    worker = build_worker(transport, coordinator)

    @worker.event_handler("on_pipeline_started")
    async def on_pipeline_started(_worker, _frame):
        if args.voice_mode == "elevenlabs-realtime":
            print(
                "ElevenLabs Realtime is ready. Microphone audio is streamed to ElevenLabs; "
                "local wake phrase and personal memory are disabled. Ctrl+C to stop.",
                flush=True,
            )
        elif args.always_listen:
            print("Fındıq is ready. Speak Persian or English. Ctrl+C to stop.", flush=True)
        else:
            print(
                "Fındıq is ready. Say Fandoq, salam or dorood in Persian, "
                "or Fandog or a greeting in English. Ctrl+C to stop.",
                flush=True,
            )

    runner = WorkerRunner()
    await runner.add_workers(worker)
    await runner.run()


def main() -> int:
    load_local_env()
    args = parse_arguments()
    try:
        if args.list_devices:
            list_audio_devices()
            return 0

        from loguru import logger

        logger.remove()
        logger.add(sys.stderr, level="DEBUG" if args.verbose else "WARNING")
        if args.prepare:
            if args.voice_mode == "elevenlabs-realtime":
                print("ElevenLabs Realtime does not require local speech model assets.")
            else:
                from backend.modules.voice_agent.infrastructure.local_voice import prepare_speech_models

                prepare_speech_models(
                    args.stt_model,
                    args.voice,
                    prepare_local_tts=args.tts_provider == "local",
                )
                if args.tts_provider == "local":
                    print("Local speech models are ready.")
                else:
                    print("Local speech-recognition models are ready.")
        elif args.robot:
            import uvicorn

            from backend.robot_host import create_robot_app

            app = create_robot_app(voice_worker_factory(args))
            uvicorn.run(app, host=args.robot_bind, port=args.robot_port, ws_max_size=65536)
        else:
            asyncio.run(run_voice(args))
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        if args.verbose:
            raise
        print(f"Fındıq: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    raise SystemExit(main())
