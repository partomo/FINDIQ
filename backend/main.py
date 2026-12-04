"""Run Fındıq with the microphone and speaker of the local computer."""

import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


DEFAULT_OLLAMA_MODEL = "gemma3:4b"
DEFAULT_GEMINI_MODEL = "gemini-3.1-flash-lite"
GEMINI_KEY_FILE = Path(__file__).resolve().parents[1] / ".local" / "gemini-api-key"


def voice_id(value: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9_-]+", value) is None:
        raise argparse.ArgumentTypeError("Use a Piper voice identifier, such as en_US-amy-medium.")
    return value


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true", help="Download local STT and TTS assets.")
    mode.add_argument("--list-devices", action="store_true", help="List local audio devices.")
    mode.add_argument("--robot", action="store_true", help="Serve the robot WebSocket endpoint.")
    parser.add_argument("--robot-bind", default="127.0.0.1", help="Robot host listen address.")
    parser.add_argument("--robot-port", type=int, default=8765, help="Robot host listen port.")
    parser.add_argument("--input-device", type=int, help="Input device index from --list-devices.")
    parser.add_argument("--output-device", type=int, help="Output device index from --list-devices.")
    parser.add_argument("--stt-model", default="small", choices=("tiny", "base", "small", "medium"))
    parser.add_argument("--stt-device", default="auto", choices=("auto", "cpu", "cuda"), help="Whisper compute device.")
    parser.add_argument("--llm-provider", default="ollama", choices=("ollama", "gemini"))
    parser.add_argument("--llm-model", help="Override the selected provider's default model.")
    parser.add_argument("--voice", default="en_US-amy-medium", type=voice_id)
    parser.add_argument("--ollama-port", default=11434, type=int, help="Port on 127.0.0.1.")
    parser.add_argument("--always-listen", action="store_true", help="Skip the wake phrase for testing.")
    parser.add_argument("--verbose", action="store_true", help="Show local pipeline debug logs.")
    parser.add_argument("--measure", action="store_true", help="Print timing events for serial speech trials.")
    return parser.parse_args()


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


def voice_worker_factory(args: argparse.Namespace):
    ollama_url = f"http://127.0.0.1:{args.ollama_port}"
    gemini_api_key = None
    if args.llm_provider == "gemini":
        llm_model = args.llm_model or DEFAULT_GEMINI_MODEL
        gemini_api_key = load_gemini_api_key()
    else:
        llm_model = args.llm_model or DEFAULT_OLLAMA_MODEL
        check_ollama(ollama_url, llm_model)

    from backend.modules.voice_agent.infrastructure.local_voice import (
        assemble_voice_worker, build_llm_service, build_stt, build_tts,
    )

    def build_worker(transport, coordinator):
        return assemble_voice_worker(
            transport,
            build_stt(args.stt_model, args.stt_device),
            build_llm_service(llm_model, ollama_url=ollama_url, gemini_api_key=gemini_api_key),
            build_tts(args.voice, lambda: coordinator.language),
            coordinator,
            measure=args.measure,
        )

    return build_worker


async def run_voice(args: argparse.Namespace) -> None:
    from pipecat.transports.local.audio import LocalAudioTransport, LocalAudioTransportParams
    from pipecat.workers.runner import WorkerRunner

    from backend.modules.voice_agent.application.turns import TurnCoordinator

    build_worker = voice_worker_factory(args)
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
        if args.always_listen:
            print("Fındıq is ready. Speak Persian or English. Ctrl+C to stop.", flush=True)
        else:
            print("Fındıq is ready. Say Fandoq in Persian or Fandog in English. Ctrl+C to stop.", flush=True)

    runner = WorkerRunner()
    await runner.add_workers(worker)
    await runner.run()


def main() -> int:
    args = parse_arguments()
    try:
        if args.list_devices:
            list_audio_devices()
            return 0

        from loguru import logger

        logger.remove()
        logger.add(sys.stderr, level="DEBUG" if args.verbose else "WARNING")
        if args.prepare:
            from backend.modules.voice_agent.infrastructure.local_voice import prepare_speech_models

            prepare_speech_models(args.stt_model, args.voice)
            print("Local speech models are ready.")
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
