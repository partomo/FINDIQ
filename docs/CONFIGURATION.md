# Configure voice processing

Run commands from the repository root with the Python environment created in the [Quick Start](../README.md#quick-start).

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --help
```

The [mode table](../README.md#voice-processing-modes) lists the speech and language providers, internet access and keys for each setup. The three standard pipeline setups share local speech recognition, the wake phrase, follow-up timing and host-local date and time answers. They support personal memory in laptop mode. Realtime uses provider-managed turn-taking and exposes personal memory only in laptop mode. See [Realtime behavior](#elevenlabs-realtime) for language support and data handling.

For custom pipeline combinations, pass `--voice-mode`, `--llm-provider` and `--tts-provider` directly. Named profiles reject conflicting component options.

## API keys

The [`.env.example`](../.env.example) template lives in the project root and contains blank API key fields. Copy it to `.env` in the same directory and fill in the keys required by your selected providers. The app reads `.env` at startup. Values in the process environment take precedence. Gemini also accepts the legacy `.local/gemini-api-key` file as a fallback. Git ignores both key files.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit the existing `.env` when changing providers.

## Audio and model options

| Setting | Default and options |
| --- | --- |
| Audio devices | The system microphone and output. Run `--list-devices`, then pass the reported indexes to `--input-device` and `--output-device`. |
| Whisper transcription model | `small`. Choose `tiny`, `base`, `small` or `medium` with `--stt-model` for both preparation and startup. |
| Whisper compute device | `auto`. Use `--stt-device cpu` to force CPU. CUDA requires an NVIDIA GPU with CUDA 12 cuBLAS and cuDNN 9 runtime libraries. On Windows, the application registers CUDA DLL directories before initializing Whisper. |
| Local synthesis | Piper `en_US-amy-medium` for English and Tiny-Ava Parisa for Persian and mixed-script text. Pass the same Piper identifier with `--voice` when preparing and starting. Parisa uses a slower rate and a slight pitch increase. |
| Context budget | 2,400 estimated units for Ollama or 6,000 for Gemini. Override with `--context-budget`. Compaction keeps recent complete turns when they fit and preserves the current request verbatim. |
| Personal memory database | `.local/personal-memory.sqlite3`. Use `--memory-path` to choose another file. [Memory commands](USAGE.md#personal-memory) |
| Wake phrase and diagnostics | Use `--always-listen` to bypass the wake phrase on the laptop, `--verbose` for routing or Realtime diagnostics, or `--measure` for [timing trials](TESTING.md#measure-real-speech). |

## Ollama

The default language model is `gemma3:4b` on `127.0.0.1:11434`. Pull a different model and pass its name to `--llm-model` to use it. If the service uses another port, pass it with `--ollama-port`. See [portable Ollama setup](INSTALLATION.md#run-a-portable-ollama-service).

## Gemini

Set `GEMINI_API_KEY`. Gemini receives the transcript and conversation context. The host captures and transcribes audio locally. The default model is `gemini-3.1-flash-lite`. Use `--llm-model` to override it.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --profile gemini --prepare
.\.venv\Scripts\python.exe -X utf8 -m backend.main --profile gemini
```

## ElevenLabs speech synthesis

Set `ELEVENLABS_API_KEY`. The `gemini-elevenlabs` profile also requires `GEMINI_API_KEY`. ElevenLabs receives the text being spoken. The host captures and transcribes audio locally. The default voice is `FINDIQ Mini Robot 1.3` and the default TTS model is `eleven_v4_turbo`. Set `ELEVENLABS_VOICE_ID` or `ELEVENLABS_MODEL` to use another voice or model available to your API plan.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --profile gemini-elevenlabs --prepare
.\.venv\Scripts\python.exe -X utf8 -m backend.main --profile gemini-elevenlabs
```

Without a named profile, `--llm-provider gemini --tts-provider elevenlabs` makes the same selection. You can also pair ElevenLabs synthesis with Ollama by passing only `--tts-provider elevenlabs`. To switch back, use `--tts-provider local` without the cloud TTS profile. Prepare local assets with `--prepare --tts-provider local` if needed.

## ElevenLabs Realtime

Set `ELEVENLABS_API_KEY`. Realtime streams microphone audio to ElevenLabs for speech recognition, turn-taking, response generation and voice synthesis. The host creates a short-lived session credential and keeps the API key on the laptop. The provider also handles date and time questions.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --profile elevenlabs-realtime --verbose
```

- **Languages.** Realtime can reply in Persian, English and Iranian Azerbaijani (South Azerbaijani), with automatic language detection. Add `--realtime-input-language fa` or `--realtime-input-language en` to hint the input language. Check Azerbaijani accent and dialect quality by listening.
- **Model and memory.** `ELEVENLABS_REALTIME_MODEL` defaults to `eleven_realtime_v1_max`. Laptop personal memory requires Max and startup rejects Mini in that mode. Max can send the result of a recognized memory command to the service for speech. Robot LAN sessions omit the memory tool. Spoken replies default to one brief sentence with a 1,024-token response budget.
- **Playback.** WebRTC acoustic echo cancellation uses host playback as its reference. Eager turn detection allows barge-in. Headphones or lower speaker volume can reduce false interruptions from room echo. `--no-barge-in` disables remote interruption and sends silence during playback and a 250 ms tail.
- **Recovery.** After a Realtime WebSocket closure, the host retries in 2, 4 and 8 seconds with a fresh session. Three consecutive failed reconnects stop the run. A session lasting at least 60 seconds resets the retry count.
- **Diagnostics.** Verbose mode reports microphone duration and any transcript returned by the service. Keep logs with private conversations local.

If startup reports `HTTP 401`, replace `ELEVENLABS_API_KEY` with a key that has the required access, then restart. Voice access, including Voice Library voices, and usage limits depend on your ElevenLabs API plan. Check your account limits and rates before long-running trials.
