# Fındıq

Fındıq (فندق) is a Persian and English voice assistant. You can try it with just a laptop, microphone and speaker. The laptop recognizes speech, generates a reply with Ollama and reads it aloud. With local speech synthesis, this path can run offline once the dependencies and models are installed. Gemini is an optional online language model, and ElevenLabs is an optional online speech provider.

The same Python application can host a robot over the local network. The ESP32-S3 firmware in this repository currently provides bench diagnostics for the display, touch inputs, microphone and amplifier. A complete conversation through the assembled robot is a release milestone. [Hardware assembly guide](docs/hardware/README.md) · [Task plan](docs/TASKS.md)

## Features

- **Bilingual speech.** Silero detects speech boundaries. Whisper Tiny identifies the language on each turn. Confident Persian speech goes to Shenava Rizeh, while Faster Whisper handles English and uncertain detections.
- **Spoken replies.** Local speech uses Tiny-Ava Parisa for Persian and mixed-script text, and Piper Amy for English. Select ElevenLabs for cloud speech synthesis in Persian and English.
- **Current date and time.** Ask for today's date or the current time; Fındıq answers locally from the host clock in the `Asia/Tehran` time zone, using the Jalali calendar in Persian.
- **Flexible wake phrases.** Start with Fındıq's name, or use a greeting such as “hey”, “hi”, “hello”, “how are you”, “what's up”, “good morning”, “are you there?”, “wake up”, “سلام” or “درود”. A greeting by itself opens the listening window; add a request after it to send both in one utterance. After playback ends, you have 30 seconds to start a follow-up. Conversation context stays in memory for the session; older turns are summarized automatically when the estimated context budget is reached.
- **Personal memory.** Explicitly save supported profile facts or short notes by voice. Fındıq stores them in a local SQLite file, answers recall requests without sending them to the language model, and can ask before saving a supported fact mentioned in conversation.
- **Robot host.** FastAPI accepts one compatible robot at a time. Local Python controls read device telemetry, adjust volume and request a restart.

## Prerequisites

For the laptop walkthrough, use Windows PowerShell, Python 3.11 (the version used by the project environment), a working microphone and a speaker or headphones. Install Ollama for the default local provider. Initial installation requires internet access for Python packages, speech assets and the language model. Whisper can run on CPU. [Ollama for Windows](https://docs.ollama.com/windows)

## Installation and first run

From the repository root, create a virtual environment and prepare the local speech models. `--prepare` downloads the assets into `.local/models/`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 -m backend.main --prepare
```
Start Ollama. If its desktop service is already running, go straight to the next block. Otherwise, run `ollama serve` in a separate terminal and leave it open. Pull the model once, then start the assistant.

```powershell
ollama pull gemma3:4b
.\.venv\Scripts\python.exe -X utf8 -m backend.main
```

Wait for the “Fındıq is ready” message before speaking. On subsequent runs, start Ollama and repeat the final Python command. Press `Ctrl+C` to exit.

If you use the project's portable Ollama layout, start the service from the repository root with the commands below. In the other terminal, use `.\.local\ollama\ollama.exe pull gemma3:4b` in place of `ollama pull gemma3:4b`.

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_MODELS = "$PWD\.local\models\ollama"
$env:OLLAMA_NO_CLOUD = '1'
.\.local\ollama\ollama.exe serve
```

## Usage example

| What you say | What happens |
| --- | --- |
| “فندق، یه لطیفه بگو.” | Fındıq processes the question in the same utterance and speaks its reply. |
| “یکی دیگه بگو.” | Start speaking within 30 seconds of the end of playback. The assistant receives the follow-up with the earlier conversation in context. |
| “Fandog, tell me a joke.” | This starts an English turn, including after the listening window expires. |
| “Hey, tell me a joke.” or “سلام، یه لطیفه بگو.” | A supported greeting also opens an English or Persian turn. |
| “امروز چه تاریخی هست؟” or “الان ساعت چنده؟” | The host clock gives the current Jalali date or Tehran time without asking the language model. |
| “Fandog” on its own | On the laptop, wait for “Yes, I'm listening.” and then ask your question. |

### Personal memory

Use a clear command such as “Remember that my birthday is May 2” to save a supported fact immediately. If you mention a supported fact without a remember command, Fındıq asks before saving it; answer “yes” within 30 seconds. Ask “What is my birthday?” to recall it or say “Forget my birthday” to remove it. Personal memory commands also accept common Persian phrasing.

Save notes with “Save a note: call the dentist”, list the latest three with “List my notes”, and remove one with “Delete note: call the dentist”. Facts and notes persist in the local SQLite file. In the standard pipeline, recognized memory operations bypass the language model. In Realtime, the model checks memory only for the user's saved personal information or explicit memory commands; for general questions such as word meanings or translations, it answers normally without mentioning memory. For a saved-fact lookup, the Realtime pipeline suppresses speech until the memory tool returns, then speaks only the stored value. The store is available in laptop mode only.

## Configuration

Pass options to `backend.main` when you start it. Use `--help` for the full list.

| Setting | Default | How to change it |
| --- | --- | --- |
| Microphone and speaker | System audio devices | Run `--list-devices`, then pass the reported indexes with `--input-device` and `--output-device`. |
| Language model | Ollama, `gemma3:4b`, on `127.0.0.1:11434` | Pull a different Ollama model and pass its name with `--llm-model`. Use `--ollama-port` if your service runs on a different port. |
| Voice setup | Local speech pipeline with Ollama and local TTS | Choose a named setup with `--profile` or keep composing providers with `--voice-mode`, `--llm-provider` and `--tts-provider`. |
| Speech synthesis | Local Piper and Tiny-Ava | In pipeline mode, choose `--tts-provider local` (default) or `--tts-provider elevenlabs`. The language-model provider is configured independently. |
| Whisper transcription model | `small` | Choose `tiny`, `base`, `small` or `medium` with `--stt-model`. Pass the same choice to `--prepare` and to the running assistant. |
| Whisper device | `auto` | `--stt-device cpu` forces CPU. `--stt-device cuda` requires an NVIDIA GPU with CUDA 12 cuBLAS and cuDNN 9 runtime libraries available. On Windows, the application registers the CUDA DLL directories before initializing Whisper. |
| English voice | `en_US-amy-medium` | Pass the same Piper voice identifier with `--voice` during preparation and at startup. |
| Conversation context budget | 2,400 estimated units for Ollama; 6,000 for Gemini | Pass `--context-budget` to override the selected provider's default. Recent complete turns stay verbatim, and the current request is never rewritten. |
| Personal memory database | `.local/personal-memory.sqlite3` | Pass `--memory-path` to choose another local SQLite file. Personal memory is available in laptop mode, including Realtime, and is not exposed through the robot connection. |
| Local Persian voice | Tiny-Ava Parisa | Runs at a calmer rate with a slight pitch increase; downloaded by `--prepare --tts-provider local`. |
| ElevenLabs voice | FINDIQ Mini Robot 1.3 | The generated Persian voice is selected by default. Override it with `ELEVENLABS_VOICE_ID` to use another voice available to your API plan. The default model is `eleven_v4_turbo`; override it with `ELEVENLABS_MODEL`. |
| Wake phrase and diagnostics | Wake phrase enabled | Use `--always-listen` to bypass the wake phrase on the laptop, `--verbose` for routing logs and Realtime input diagnostics, or `--measure` for per-turn timing. |

### API keys

Edit `.env` in the project root and add the keys for the providers you use. If it is missing, copy `.env.example` to `.env` first. `.env` is ignored by Git; do not commit or share it. Values in the process environment take precedence over values in `.env`. The older `.local/gemini-api-key` file remains supported as a Gemini fallback.

```dotenv
GEMINI_API_KEY=your-gemini-api-key
ELEVENLABS_API_KEY=your-elevenlabs-api-key
ELEVENLABS_REALTIME_MODEL=eleven_realtime_v1_max
```

### Run with Gemini

Install the same speech dependencies and assets. Set `GEMINI_API_KEY` in `.env`, the process environment, or the Git-ignored file `.local/gemini-api-key`. The program defaults to `gemini-3.1-flash-lite` for this provider and accepts a different model via `--llm-model`. Gemini receives the transcript and conversation context over the internet. Audio capture and transcription stay on the host. The `gemini` profile selects local STT, Gemini as the LLM, and local TTS.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --profile gemini
```

### Run with ElevenLabs speech

Set `ELEVENLABS_API_KEY` in `.env`. The generated `FINDIQ Mini Robot 1.3` voice is selected by default; set `ELEVENLABS_VOICE_ID` only to override it with another voice available to your API plan. In Free accounts, Voice Library voices are not available through the API. ElevenLabs receives the text being spoken; audio capture and transcription remain on the host. Cloud synthesis requires an internet connection and usage is subject to your account limits. To use it with local STT and Gemini, choose the `gemini-elevenlabs` profile.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --profile gemini-elevenlabs
```

The `gemini-elevenlabs` profile selects local STT, Gemini as the LLM, and ElevenLabs TTS using the configured `FINDIQ Mini Robot 1.3` voice. Existing component flags remain available for other combinations. For example, `--llm-provider gemini --tts-provider elevenlabs` selects the same providers without using a profile. To switch back to local synthesis, use `--tts-provider local`; prepare local speech assets with `--prepare --tts-provider local` if needed.

### Run with ElevenLabs Realtime

If the Realtime WebSocket closes, the host stops the affected worker and retries with a fresh session after 2, 4, and 8 seconds. After three consecutive failed reconnects it exits with an error. A session that runs for at least 60 seconds resets the retry count. Reconnecting starts a new conversation session.

The `elevenlabs-realtime` profile uses ElevenLabs Realtime v1 Max for speech recognition, turn-taking, response generation, speech synthesis, and tool calls. In laptop mode, Max can access the laptop's personal-memory application. It does not use Ollama, Gemini, the local STT/TTS pipeline, the local wake-phrase gate, or host-local date/time answers. Realtime replies in the user's language and supports Persian, English, and Iranian Azerbaijani (South Azerbaijani); input language detection remains automatic by default so users can switch languages between turns. Azerbaijani accent and dialect quality should be checked by listening. Personal-memory operations remain available in Persian and English in laptop mode; the robot LAN mode does not expose the memory tool. Spoken replies default to one brief sentence. The finite response budget is 1024 tokens, the minimum accepted by Realtime v1 Max. The host applies WebRTC acoustic echo cancellation to the live microphone stream using the audio sent to the laptop speaker as its reference. Realtime uses eager turn detection and is configured to interrupt active replies when the user speaks. Echo cancellation quality depends on the speaker volume, room acoustics, and USB or Wi-Fi audio timing; use headphones or lower speaker volume if residual echo triggers a false interruption. In robot LAN mode, the ESP32 sends microphone audio to the laptop host, which streams it to ElevenLabs and plays replies through the selected laptop output. The API key remains on the laptop; the host creates a short-lived session credential for each robot connection.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --profile elevenlabs-realtime --verbose
```

Realtime input language defaults to automatic detection. Use `--realtime-input-language fa` to hint Persian or `--realtime-input-language en` to hint English for input transcription. For a Persian-focused session, run `.\.venv\Scripts\python.exe -X utf8 -m backend.main --profile elevenlabs-realtime --realtime-input-language fa --verbose`. In verbose mode, the console reports microphone audio duration and any transcript text returned by the Realtime API. It logs recognized text, not raw audio samples; treat verbose output as private conversation data.

The three named profiles are:

| Profile | Speech recognition | Language model | Speech synthesis |
| --- | --- | --- | --- |
| `gemini` | Local | Google Gemini | Local Piper and Tiny-Ava |
| `elevenlabs-realtime` | ElevenLabs Realtime | ElevenLabs Realtime | ElevenLabs Realtime |
| `gemini-elevenlabs` | Local | Google Gemini | ElevenLabs (`FINDIQ Mini Robot 1.3`) |

Without `--profile`, the existing default remains local STT, Ollama and local TTS. The direct provider flags remain available for other combinations. A profile cannot be combined with conflicting `--voice-mode`, `--llm-provider` or `--tts-provider` options.

The generated `FINDIQ Mini Robot 1.3` voice is selected by default through `ELEVENLABS_VOICE_ID`. Realtime personal memory requires `eleven_realtime_v1_max`; if `ELEVENLABS_REALTIME_MODEL` is set to Mini, startup stops with a configuration error. Max has higher token rates than Mini, so check your account's remaining free usage and pricing before longer sessions. The application mints a short-lived session credential; the API key remains in `.env` and is not sent over the voice websocket.

If startup reports `HTTP 401`, ElevenLabs has rejected the API key before opening a voice session. Create a fresh full API key in the ElevenLabs Developers settings, confirm it has the required API access, replace `ELEVENLABS_API_KEY` in `.env`, and restart. Do not paste the key into chat or commit it.

## Physical robot integration

The selected board is an ESP32-S3 UNO with a 2.8-inch SPI TFT and touchscreen, a TTP223 touch sensor, an INMP441 digital I²S microphone and a MAX98357A amplifier. The bench firmware prints touch events and microphone levels over serial. Serial commands can display face states or play a test tone. Follow the illustrated guide for the pin assignments, power checks and assembly sequence. [Wiring and assembly](docs/hardware/README.md) · [Firmware configuration](firmware/platformio.ini)

### Connection and testing

To run Fındıq's voice agent with the INMP441 over USB, upload the audio-monitor firmware and start `python -m backend.main --serial-input COM8 --profile gemini`. The normal speech-recognition, AI response and speech-synthesis pipeline will use the board microphone and play replies through the selected laptop speaker. The CLI normally uses local Ollama; select a profile when using a different configured provider. See the [INMP441 wiring and live voice steps](docs/hardware/audio.md#usb-microphone-input-to-the-voice-agent).

The host listens on `127.0.0.1:8765` by default. To accept a compatible network device, start the host on the laptop's LAN interface. The example binds all interfaces. Use the laptop's actual LAN address in the device endpoint, `ws://<laptop-ip>:8765/ws/robot`. Connect the laptop and ESP32 to the same Wi-Fi network or phone hotspot.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --robot --robot-bind 0.0.0.0
```

To keep the ElevenLabs Realtime voice path while using the ESP32 over Wi-Fi, start the host with:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --robot --robot-bind 0.0.0.0 --profile elevenlabs-realtime
```

Replies in this version play through the laptop speaker. Use `--output-device INDEX` to select an output. The device introduces itself with an RDP 1.0 `system.hello` event. Control messages use JSON and audio uses binary 16 kHz mono signed 16-bit little-endian PCM. With a compatible device connected, run the following in a second terminal **on the host**. To exercise the transport without a board, run `.\.venv\Scripts\python.exe -m unittest tests.test_robot_transport`. [RDP reference protocol][saba-protocol]

```powershell
.\.venv\Scripts\python.exe -m backend.robot_controls status
.\.venv\Scripts\python.exe -m backend.robot_controls volume 0.5
.\.venv\Scripts\python.exe -m backend.robot_controls restart
```

Volume controls the laptop output for the connected robot session. Status reports device memory, Wi-Fi signal, microphone level and audio buffer metrics. Restart reboots the connected ESP32.

### Planned features

The following sections specify the first physical release. Wi-Fi setup, LAN microphone streaming and persistent mute have firmware implementations. Physical verification and the complete interaction remain outstanding. [Implementation tasks](docs/TASKS.md)

#### Voice interaction

With its microphone enabled, the idle robot will stream audio to the host for wake detection. A wake phrase alone or a start tap will show the listening face and play “Beepo!”. A wake phrase followed by a question in the same utterance will submit the question directly. A tap while listening will reset the 30-second window. A tap during processing or playback will cancel the current response and reopen listening.

The touchscreen microphone toggle stops capture and transmission while allowing an active response to finish. Mute persists across restarts. If the screen has not been calibrated, touch it and follow the three targets; the `c` serial command can repeat calibration. A touch outside the button while muted shows “Microphone off”. Fixed display messages are in English.

#### Network setup

On first boot without saved settings, the robot starts a temporary password-protected Wi-Fi network and shows its password and connection instructions. Join it from a phone and open the address shown on the display. Enter the Wi-Fi credentials, laptop address and host port (default 8765). A successful Wi-Fi connection saves the settings even if the host is offline. An unsuccessful attempt preserves the previous settings and leaves the setup page available.

Tap `SETUP` at the top right of the calibrated face screen or hold the TTP223 to reopen setup. Hold the TTP223 again to exit setup. Starting a USB voice session also exits setup so the face can show conversation states. If the laptop address changes, enter its new address on the same page. The firmware uses the stored address for its LAN microphone connection. USB voice input takes priority while a USB session is active. Direct entry on the touchscreen and shortcuts on extra TTP223 sensors are later evaluations.

For this version, run the USB voice session without `--robot-speaker` to play replies through the laptop speaker.

#### Interaction recovery

While disconnected, a start tap will show the connection status in English. The board will discard queued playback and retry the host connection. After a recoverable processing error on a connected robot, the display will show a short error and, if the microphone is enabled, a ready beep will signal that the user can repeat the request.

## First milestone

Validate an offline, multi-turn Persian conversation on the laptop, an English follow-up, and a fresh session with empty context. Tiny-Ava Parisa is the configured Persian voice. Use listening trials with names, numbers and mixed-language speech to evaluate pronunciation and time to playback. The physical release adds an end-to-end conversation and recovery checks with the enclosure closed. [Acceptance criteria](docs/TASKS.md)

### Local testing and measurements

Run the deterministic tests from the repository root.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

For a real-speech baseline, start the laptop CLI with `--measure --verbose`. Use one stimulus at a time and wait for playback to finish. For idle wake trials wait at least 30 seconds after the last playback. Cover both wake pronunciations, similar-sounding non-wake phrases, names, numbers, pauses, English words in Persian, background noise and silence. Record expected and observed transcripts, wake outcomes, reply correctness and missed or split utterances. Keep recordings and verbose transcripts local.

Use `after_vad_ms` for recognition latency and `after_speech_ms` for cumulative latency to first model text, synthesized audio and playback. Playback is the output transport's speaking signal. A wake-only acknowledgement has no model-text event. Count every stimulus, including silence. Exclude overlapping or split trials from timing statistics and report missing events separately.

For cold trials, restart the CLI and unload the Ollama model with `ollama stop <model>` before each run. For warm trials leave both running after a full response. Record sample counts, model versions, audio devices and test conditions. Report median and nearest-rank p95 for each stage and condition.

Summarize timing logs locally with `python scripts/summarize_voice_measurements.py --run warm=warm.log --run cold=cold.log --stimuli warm=20 --stimuli cold=10`. Use one CLI run per file. Add `--exclude warm:3` for a split or overlapping segment. The report omits transcripts and lists missing stage events and unobserved stimuli. Record speech and wake outcomes separately.

## Longer-term runtime options

The first physical release uses the laptop as host. A home server, an Android host and a remote service are candidates for later evaluation. Persistent history and external commands also require decisions about retention and authorization. [Roadmap and dependencies](docs/TASKS.md)

## Project references

- [Product requirements](docs/PRD.md) and [implementation plan](docs/TASKS.md).
- [Architecture](docs/ARCHITECTURE.md), [glossary](GLOSSARY.md) and [architecture decisions](docs/adr/).
- [Repository instructions](AGENTS.md), [backend guidance](backend/AGENTS.md) and [test guidance](tests/AGENTS.md).
- Speech models include [Shenava Rizeh](https://huggingface.co/Reza2kn/Shenava-Rizeh-v1.0-sherpa-onnx), [Piper Amy](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/amy/medium) and [Tiny-Ava by Mehdi Allahyari / OncillaAI](https://huggingface.co/mehdi-hf/tiny-ava).
- Saba AI is a behavioral and protocol reference pinned to commit `23ad89e`. Its source is licensed under CC BY-NC-SA 4.0. [Reference source][saba-source] · [Reference license][saba-license]
- Fındıq's code is released under the [MIT License](LICENSE). Dependencies and separately downloaded models have their own licenses.

[saba-source]: https://github.com/mthri/saba-ai/tree/23ad89e712f3c533008fea263471289db25e5c61
[saba-protocol]: https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/PROTOCOL.md
[saba-license]: https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/LICENSE
