"""Run Fındıq with the microphone and speaker of the local computer."""

import argparse
import asyncio
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


DEFAULT_OLLAMA_MODEL = "gemma3:4b"
DEFAULT_GEMINI_MODEL = "gemini-3.1-flash-lite"
DEFAULT_ELEVENLABS_MODEL = "eleven_v4_turbo"
DEFAULT_ELEVENLABS_REALTIME_MODEL = "eleven_realtime_v1_max"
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
    mode.add_argument("--prepare-touch-sounds", action="store_true", help="Generate and cache ElevenLabs touch sounds.")
    mode.add_argument("--touch-test", metavar="PORT", help="Test robot touch reactions through the host speaker.")
    mode.add_argument("--robot", action="store_true", help="Serve the robot WebSocket endpoint.")
    mode.add_argument(
        "--serial-monitor",
        metavar="PORT",
        help="Play live INMP441 audio from a USB serial port through the host speaker.",
    )
    mode.add_argument(
        "--serial-input",
        metavar="PORT",
        help="Use live INMP441 audio from a USB serial port as voice-agent input.",
    )
    parser.add_argument("--robot-speaker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--no-barge-in", action="store_true", help="Mute microphone input while Realtime replies play.")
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
    if args.robot_speaker:
        parser.error("Robot speaker playback is disabled for this version. Remove --robot-speaker to use the laptop.")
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
    if args.no_barge_in and args.voice_mode != "elevenlabs-realtime":
        parser.error("--no-barge-in applies only to ElevenLabs Realtime mode.")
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


def load_elevenlabs_realtime_settings(
    input_language: str = "auto",
    *,
    personal_memory_enabled: bool = False,
    allow_barge_in: bool = True,
) -> "ElevenLabsRealtimeSettings":
    """Load settings for ElevenLabs' end-to-end realtime voice agent."""
    from backend.modules.voice_agent.infrastructure.elevenlabs_realtime import (
        ElevenLabsRealtimeSettings,
    )

    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    voice = os.environ.get("ELEVENLABS_VOICE_ID", DEFAULT_ELEVENLABS_VOICE_ID).strip()
    model = os.environ.get("ELEVENLABS_REALTIME_MODEL", DEFAULT_ELEVENLABS_REALTIME_MODEL).strip()
    if not api_key:
        raise RuntimeError("Set ELEVENLABS_API_KEY to use ElevenLabs Realtime.")
    if not voice:
        raise RuntimeError("Set ELEVENLABS_VOICE_ID to use ElevenLabs Realtime.")
    if not model:
        raise RuntimeError("Set ELEVENLABS_REALTIME_MODEL to use ElevenLabs Realtime.")
    if personal_memory_enabled and model != "eleven_realtime_v1_max":
        raise RuntimeError(
            "Realtime personal memory requires ELEVENLABS_REALTIME_MODEL=eleven_realtime_v1_max. "
            "Update the setting in .env or the process environment."
        )
    return ElevenLabsRealtimeSettings(
        api_key=api_key,
        voice_id=voice,
        model=model,
        input_language=input_language,
        personal_memory_enabled=personal_memory_enabled,
        allow_barge_in=allow_barge_in,
    )


def build_personal_memory_assistant(memory_path: Path | None = None) -> "PersonalMemoryAssistant":
    """Create the laptop-owned personal-memory application capability."""
    from backend.modules.personal_memory.application.assistant import PersonalMemoryAssistant
    from backend.modules.personal_memory.infrastructure.sqlite_repository import (
        SQLitePersonalMemoryRepository,
    )

    return PersonalMemoryAssistant(
        SQLitePersonalMemoryRepository(memory_path or DEFAULT_MEMORY_PATH)
    )


def voice_worker_factory(args: argparse.Namespace, *, enable_personal_memory: bool = False):
    personal_memory = (
        build_personal_memory_assistant(args.memory_path) if enable_personal_memory else None
    )
    if args.voice_mode == "elevenlabs-realtime":
        if args.robot:
            raise RuntimeError("ElevenLabs Realtime is currently available in laptop mode only.")
        if args.llm_provider != "ollama" or args.llm_model or args.tts_provider != "local":
            raise RuntimeError(
                "ElevenLabs Realtime supplies its own language model and speech services; "
                "remove --llm-provider, --llm-model, and --tts-provider overrides."
            )
        from backend.modules.voice_agent.infrastructure.elevenlabs_realtime import (
            create_client_secret,
        )
        realtime_settings = load_elevenlabs_realtime_settings(
            args.realtime_input_language,
            personal_memory_enabled=personal_memory is not None,
            allow_barge_in=not args.no_barge_in,
        )
        client_secret = create_client_secret(realtime_settings)
        from backend.modules.voice_agent.infrastructure.local_voice import (
            assemble_elevenlabs_realtime_worker,
            build_elevenlabs_realtime_service,
        )

        def build_realtime_worker(transport, _coordinator):
            return assemble_elevenlabs_realtime_worker(
                transport,
                build_elevenlabs_realtime_service(
                    client_secret,
                    voice=realtime_settings.voice_id,
                    model=realtime_settings.model,
                    input_language=realtime_settings.input_language,
                    personal_memory=personal_memory,
                    allow_barge_in=not args.no_barge_in,
                ),
                measure=args.measure,
                verbose=args.verbose,
                personal_memory_enabled=personal_memory is not None,
                allow_barge_in=not args.no_barge_in,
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


class RealtimeConnectionLost(RuntimeError):
    """The Realtime connection closed and the worker must be recreated."""


def is_realtime_connection_loss(error: str) -> bool:
    """Identify a closed WebSocket reported by the Realtime adapter."""
    return any(message in error.lower() for message in (
        "keepalive ping timeout", "no close frame received", "connectionclosed",
        "connection is closed", "connection closed", "sent 1011 (internal error)",
    ))


async def run_voice(args: argparse.Namespace) -> None:
    from pipecat.workers.runner import WorkerRunner

    from backend.modules.voice_agent.application.turns import TurnCoordinator

    build_worker = voice_worker_factory(args, enable_personal_memory=True)
    if args.serial_input:
        from backend.modules.voice_agent.infrastructure.serial_voice_transport import SerialAudioTransport

        transport = SerialAudioTransport(
            args.serial_input, output_device_index=args.output_device,
        )
    else:
        from pipecat.transports.local.audio import LocalAudioTransport, LocalAudioTransportParams

        transport = LocalAudioTransport(
            LocalAudioTransportParams(
                audio_in_enabled=True,
                audio_out_enabled=True,
                input_device_index=args.input_device,
                output_device_index=args.output_device,
            )
        )
    coordinator = TurnCoordinator(always_listen=args.always_listen, robot=bool(args.serial_input))
    if args.serial_input:
        transport.configure_display(coordinator, realtime=args.voice_mode == "elevenlabs-realtime")
    worker = build_worker(transport, coordinator)

    connection_lost = False

    @worker.event_handler("on_pipeline_error")
    async def on_pipeline_error(_worker, frame):
        nonlocal connection_lost
        if args.voice_mode == "elevenlabs-realtime" and is_realtime_connection_loss(str(frame.error)):
            if connection_lost:
                return
            connection_lost = True
            if args.serial_input:
                await transport.show_error()
            await _worker.cancel(reason="Realtime connection lost")
        elif args.serial_input:
            await transport.show_error()

    @worker.event_handler("on_pipeline_started")
    async def on_pipeline_started(_worker, _frame):
        audio_source = f"INMP441 on {args.serial_input}" if args.serial_input else "the laptop microphone"
        if args.voice_mode == "elevenlabs-realtime":
            print(
                f"ElevenLabs Realtime is ready. Audio from {audio_source} is streamed to ElevenLabs; "
                "local wake phrase and host clock are disabled; personal memory is available. Ctrl+C to stop.",
                flush=True,
            )
        elif args.always_listen:
            print(f"Fındıq is ready. Speak Persian or English into {audio_source}. Ctrl+C to stop.", flush=True)
        else:
            print(
                f"Fındıq is ready. Say Fandoq, salam or dorood in Persian, "
                f"or Fandog or a greeting in English into {audio_source}. Ctrl+C to stop.",
                flush=True,
            )

    runner = WorkerRunner()
    await runner.add_workers(worker)
    await runner.run()
    if connection_lost:
        raise RealtimeConnectionLost("Realtime connection lost")


async def run_voice_with_reconnect(args: argparse.Namespace) -> None:
    """Recreate the Realtime session after a connection loss with bounded retries."""
    failures = 0
    while True:
        started = time.monotonic()
        try:
            await run_voice(args)
            return
        except RealtimeConnectionLost:
            if time.monotonic() - started >= 60:
                failures = 0
            failures += 1
            if failures > 3:
                raise RuntimeError("Realtime connection failed after three reconnect attempts.") from None
            delay = 2 ** failures
            print(f"Realtime connection lost. Reconnecting in {delay}s ({failures}/3).", flush=True)
            await asyncio.sleep(delay)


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

            app = create_robot_app(voice_worker_factory(args), output_device_index=args.output_device)
            uvicorn.run(app, host=args.robot_bind, port=args.robot_port, ws_max_size=65536)
        elif args.prepare_touch_sounds:
            from backend.modules.voice_agent.infrastructure.touch_gestures import TouchReaction
            from backend.modules.voice_agent.infrastructure.touch_sound import ElevenLabsTouchSounds

            sounds = ElevenLabsTouchSounds()
            for reaction in TouchReaction:
                sounds.get(reaction)
                print(f"Touch sound ready: {reaction.value}", flush=True)
        elif args.touch_test:
            from backend.modules.voice_agent.infrastructure.serial_touch_test import run_touch_test

            run_touch_test(args.touch_test, output_device=args.output_device)
        elif args.serial_monitor:
            from backend.modules.voice_agent.infrastructure.serial_audio_monitor import (
                run_serial_audio_monitor,
            )

            run_serial_audio_monitor(args.serial_monitor, output_device_index=args.output_device)
        else:
            asyncio.run(run_voice_with_reconnect(args) if args.voice_mode == "elevenlabs-realtime" else run_voice(args))
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        if args.serial_input:
            from backend.modules.voice_agent.infrastructure.serial_audio_protocol import report_serial_startup_error

            report_serial_startup_error(args.serial_input)
        if args.verbose:
            raise
        print(f"Fındıq: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    raise SystemExit(main())
