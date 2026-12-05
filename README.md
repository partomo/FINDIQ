# Fındıq

## Development Guidance

The project architecture and module boundaries are documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Domain terms are listed in [GLOSSARY.md](GLOSSARY.md). Repository-wide agent instructions are in [AGENTS.md](AGENTS.md), with additional guidance for [backend](backend/AGENTS.md) and [tests](tests/AGENTS.md). Significant architectural decisions are recorded in [docs/adr](docs/adr/).

Fındıq is a desktop voice assistant. The laptop prototype chooses between Persian and English on each turn. It transcribes speech and plays responses locally, with Ollama or the Gemini API generating the response text. Saba AI is the reference for the physical robot's features and behavior.

## Saba AI reference

- The reference revision is commit `23ad89e712f3c533008fea263471289db25e5c61` on `main`. [Saba AI source at the reference revision][saba-source]
- The reference firmware is in `firmware/esp32/esp32.ino`. The Python server handles connections in `server/core/server.py`, audio streaming in `server/core/streamer.py`, and model settings in `server/config.py`. [Firmware][saba-firmware] · [Python server][saba-server] · [Protocol][saba-protocol] · [Hardware][saba-hardware]
- The Saba Python host uses Sherpa-ONNX for its wake word, Silero for voice activity detection, Shenava for transcription, Ollama with `gemma4:e2b` by default, Persian Pocket-TTS, and SQLite. An Android host can also run the board on the local network and use external APIs for some processing. [Saba architecture and settings][saba-source]
- The reference revision is licensed under `CC BY-NC-SA 4.0`. Saba AI is used as a behavioral reference. Check the applicable license before incorporating any of its code, audio, or assets. [Saba AI license][saba-license]

## Planned features

The laptop prototype comes first. The electronics and drivers will use the parts selected for Fındıq. [Saba features][saba-features] · [Command and event protocol][saba-protocol]

| Area | Planned behavior |
| --- | --- |
| Voice assistant | Wake word, speech start and end detection, multi-turn conversation, local processing, and an optional API provider. |
| Touch | A tap on the TTP223 or the on-screen control starts a conversation from idle or cancels processing or playback and returns the robot to idle. While listening, a tap extends the listening window. [Saba touch handling][saba-touch] |
| Face and display | Two-dimensional eye movement, blinking, and expressions for common states. Fixed device messages are in English for the first physical release. The display is also planned to support right-to-left Persian text. Drawing and resolution will match the Fındıq display. |
| Device audio | Microphone input, speaker output, volume, beeps, microphone control, and immediate playback cancellation. In half-duplex mode, speaker output must stay out of the conversation input. |
| Connectivity and diagnostics | Configure Wi-Fi and the host address from a phone using the robot's temporary setup network. Report signal strength, free memory, buffer state, and audio level. Support restarting the device from the host. |
| Host tools | Keep conversation context in memory for the first release. Provide Python controls and test tools. The planned Android host can control gaze and expressions, send text, and provide walkie-talkie and microphone monitoring controls. |

## Laptop prototype

```text
Microphone → Silero VAD → Whisper Tiny language detection → Shenava or Whisper
           → Session context and language model → Gooya, Piper, or Tiny-Ava → Speaker
```

You can switch between Persian and English during a conversation or request a reply in another language. The shared language model produces short replies, and the speech engine is selected for each segment of the response. [Pipecat](https://github.com/pipecat-ai/pipecat)

| Component | Initial choice | What to measure |
| --- | --- | --- |
| Turn detection | Silero VAD detects speech start and end. | Behavior during pauses, silence, and background noise. |
| Speech-to-text | Whisper Tiny detects the language. Shenava Rizeh transcribes Persian. Faster Whisper Small handles English and uncertain detections. [Shenava Rizeh](https://huggingface.co/Reza2kn/Shenava-Rizeh-v1.0-sherpa-onnx) · [Faster Whisper](https://github.com/SYSTRAN/faster-whisper) | Wake-word accuracy, transcription quality, and latency. |
| Language model | Ollama defaults to `gemma3:4b`. [Gemma 3](https://ollama.com/library/gemma3:4b) | Response quality and latency in both languages. |
| Text-to-speech | Gooya RizehPizeh v2 exp for Persian, Piper Amy for English, and Tiny-Ava v2 for mixed-language segments. [Gooya](https://huggingface.co/Reza2kn/Gooya-RizehPizeh-v2-exp) · [Piper Amy](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/amy/medium) · [Tiny-Ava by Mehdi Allahyari / OncillaAI](https://huggingface.co/mehdi-hf/tiny-ava) | Naturalness and pronunciation of English words in Persian text. |
| Conversation memory | Context stays in memory until the program exits. | Check that follow-up turns use earlier context and a fresh run starts with empty context. |

Language detection runs on each turn. Multilingual Whisper transcribes speech when detection confidence is low. Recognition of words from a second language depends on language detection and transcription accuracy on that turn. Tiny-Ava uses the local eSpeak phonemizer for mixed text.

The current default Persian voice is Gooya RizehPizeh v2 exp. It is the dedicated Persian synthesizer in the configured pipeline. Piper Amy remains the English voice, and Tiny-Ava handles mixed-script segments. Human listening comparisons and pronunciation scores are part of the speech baseline and should accompany any later voice change.

### Run locally

The entry point is [backend/main.py](backend/main.py). Initial setup requires internet access to install dependencies and download models. The prototype loads speech models from disk and connects to Ollama on `127.0.0.1` by default. [Ollama for Windows](https://docs.ollama.com/windows)

From the repository root in PowerShell, install the Python dependencies and prepare the speech models.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m backend.main --prepare
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install .\.local\models\gooya-release
```

If you use a portable Ollama binary at `.local\ollama\ollama.exe`, start it in a separate terminal with these settings.

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_MODELS = "$PWD\.local\models\ollama"
$env:OLLAMA_NO_CLOUD = '1'
.\.local\ollama\ollama.exe serve
```

From the repository root in a second terminal, pull the model once and run the prototype. Use `ollama pull gemma3:4b` if you have a standard Ollama installation already running.

```powershell
.\.local\ollama\ollama.exe pull gemma3:4b
.\.venv\Scripts\python.exe -X utf8 -m backend.main
```

Say **Fandoq** in Persian or **Fandog, tell me a joke** in English. You can also say just the wake word and wait for the acknowledgement before asking a question. After a response, you have 30 seconds to ask a follow-up. Press `Ctrl+C` to stop.

Wake-word matching accepts common transcription variants. Persian examples transliterated into Latin script include Fandooq, Fandogh, Fandok, and Faandoog. English examples include `Fan Dog`, `Fandoog`, `Fandough`, and `Fan Doc`.

Use `--list-devices` to find device indexes, then pass `--input-device` and `--output-device` to select the microphone and speaker. Add `--always-listen` to try the models without a wake word. Use `--verbose` to log the selected transcription and synthesis paths. Conversation input is paused during playback. To change the English voice, pass `--voice` both when running `--prepare` and when starting the prototype.

The default `--stt-device auto` uses Whisper with `int8` on the GPU when CUDA and the required runtime libraries are available, and falls back to CPU with `int8` otherwise. Use `--stt-device cpu` or `--stt-device cuda` to select the device explicitly. Whisper and Ollama share the GPU.

### Run with Gemini

After installing dependencies and preparing the speech models, set `GEMINI_API_KEY` or put the key in `.local/gemini-api-key`. Git ignores that file. The environment variable takes precedence.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --llm-provider gemini
```

The default model is `gemini-3.1-flash-lite`. Use `--llm-model` to override it. Gemini requires internet access and receives the transcript and conversation context to generate replies. Microphone capture, transcription, and playback run on the laptop. [Gemini API keys](https://aistudio.google.com/docs/api-key)

### Local testing and measurements

The prototype was tested on Windows 11 Pro with a six-core, twelve-thread Intel i7-8850H, 31.8 GiB of RAM, and a Quadro P2000 with 4 GiB of VRAM. Portable Ollama detected the GPU using CUDA 12.

The registry artifact for `gemma4:e2b` is larger than the available VRAM. Measure runtime memory for the chosen context length and settings, then use `ollama ps` to check model placement. Quality and speed for daily use still need measurement. [Gemma model tag](https://ollama.com/library/gemma4:e2b) · [Ollama FAQ](https://docs.ollama.com/faq)

A Windows audio check opened the microphone and speaker. Whisper, Gemma, and Piper produced Persian audio in a two-turn test with a speech file. A controlled transcription test covered both wake-word forms and follow-up context. Whisper misheard some words in one synthetic audio turn, and transcription time varied across samples. Real-speech wake-word tests, latency measurement, and final voice selection are pending.

- Run the models individually on fixed inputs. Record transcription time, time to the language model's first text, and time to the first synthesized audio.
- Measure cold and warm runs of the full pipeline. Use the interval from the end of user speech to the start of playback, and record the median and 95th percentile over repeated runs.
- Use a fixed Persian test set with short and long questions, pauses, names, numbers, Persian with English words, background noise, and silence. Evaluate transcription, answer accuracy, and voice naturalness separately.
- Check one Persian conversation, consecutive turns in the same session, return to idle after silence or a service error, and the same scenario offline once the models are ready. Set a latency target after listening to the results.

For a real-speech baseline, start the usual CLI with `--measure --verbose`. Use one stimulus at a time and wait for playback to finish. For idle wake trials wait at least 30 seconds after the last playback. Repeat a fixed set of human-spoken prompts covering each wake pronunciation, a name, a number, a mid-sentence pause, and a Persian question containing an English word. Include similar-sounding non-wake phrases, background noise alone, and timed silence. Record the expected words, observed transcript, expected and actual wake, response correctness, and missed or split utterances on a local worksheet. Count every attempted stimulus, including silence with no timing events. Keep recordings and verbose transcripts private.

Each timing line identifies a VAD segment and its first transcript, model text, synthesized audio, or playback event. Use `after_vad_ms` for recognition latency and `after_speech_ms` for cumulative latency to the other events. Speech end is estimated from the VAD silence interval. Playback is the output transport's speaking signal. A wake-only acknowledgement has no model-text event. Correlate segments with your worksheet and exclude overlapping or split trials from timing statistics while counting them in the outcome totals.

For cold trials start a fresh CLI and unload the Ollama model with `ollama stop <model>` before each run. For warm trials leave both running after a full response. Record the trial count, model versions, device selection, microphone distance, noise conditions, and cold/warm definition. For each phase and event publish the number observed, median, and nearest-rank p95 (sorted sample at rank `ceil(0.95 * n)`). Report missing events separately. Set the playback target from these measurements and listener feedback.

## Proposed project structure

```text
FINDIQ/
├── README.md
├── backend/
│   ├── main.py
│   └── modules/
│       ├── voice_agent/
│       │   ├── application/
│       │   └── infrastructure/
│       ├── robots/
│       └── conversations/
├── firmware/
└── tests/
```

A modular Python backend with FastAPI can host the device connection. The voice assistant module owns session logic, wake behavior, and the response format. Model names, the local Ollama address, and TTS options come from settings. Pipecat services are wired together when the application starts. Add adapters for Shenava, custom TTS, or the board protocol where integration needs them. The robot and conversation modules, firmware, and deployment settings will be added as those stages begin.

## Physical robot integration

### Hardware

See the [hardware assembly guide](docs/hardware/README.md) for the parts list, GPIO worksheet, wiring tables, and bench test order.

### Connection and testing

1. **Reference compatibility.** Start the host with `python -m backend.main --robot --robot-bind 0.0.0.0`. Use the host's LAN address as the robot server address and port `8765`. The endpoint accepts one board at `/ws/robot`, requires the RDP 1.0 `system.hello` event, then starts microphone capture. RDP uses text JSON envelopes for events and commands and binary frames for 16 kHz, mono, signed 16-bit little-endian PCM. The adapter checks even byte counts and the reference 2048-byte microphone limit, resamples speech output to the wire rate, sends `audio.eos` after queued audio, and sends `audio.abort` on cancellation. [RDP protocol][saba-protocol] · [Pinned reference firmware](https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/firmware/esp32/esp32.ino) · [Pipecat FastAPI WebSocket](https://docs.pipecat.ai/api-reference/server/services/transport/fastapi-websocket)

For a repeatable simulated-peer check, run `python -m unittest tests.test_robot_transport`. The tests cover the RDP envelope, malformed PCM rejection, resampling boundary, EOS and abort messages, and the hello handshake. Use the pinned reference firmware for the final board compatibility check. The reference project uses CC BY-NC-SA 4.0. Reuse its source only with compatible attribution and license terms. [Reference license](https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/LICENSE)

With the robot host running on the laptop and a device connected, use `python -m backend.robot_controls status` for hardware capabilities and telemetry, `python -m backend.robot_controls volume 0.5` to set volume, and `python -m backend.robot_controls restart` to reboot the device. The HTTP control routes accept loopback requests only. Status reports the robot hello details, capabilities, Wi-Fi RSSI, free heap, speaker buffer, and audio levels from the latest telemetry event.
2. **Fındıq drivers.** Bring up the microphone, display, and audio output for the selected hardware. Use the reference firmware for behavior and protocol tests, then verify compatibility on the actual Fındıq board and parts.
3. **Interruptions and recovery.** Keep the first physical version half-duplex during playback. Both touch controls cancel the active turn and clear queued audio through `audio.abort`. `audio.eos` marks normal completion. When the connection drops, cancel the unfinished turn on the host and stop playback and clear queued audio on the board. The board retries the connection automatically and returns to idle once reconnected, ready for a new turn. Test cancellation on both ends and confirm that reconnecting starts with an empty audio queue. Voice interruption requires microphone input during playback and echo handling. [RDP audio behavior][saba-protocol]
4. **Display and wake behavior.** Tie idle, listening, and speaking states to animations. The physical robot should wake by voice or touch. The reference model is trained for the Saba wake word. Test the Persian pronunciation of Fandoq and the pronunciation of the project name with separate recordings, similar-sounding phrases, and background noise.

### Voice interaction

While the connected robot is idle with its microphone enabled, it sends microphone audio to the host over the local network for wake phrase detection. If the user says the wake phrase on its own or taps a start control from idle, the robot shows its listening expression and says “Beepo!” to acknowledge that it is ready. If the wake phrase and request are spoken together, the host processes the request from that utterance.

With the microphone enabled, the user has 30 seconds after a response finishes playing to start a follow-up without repeating the wake phrase. Tapping either start control while the robot is listening resets the remaining time to 30 seconds. When the listening window expires, the robot returns to idle.

The touchscreen provides a microphone toggle and shows when the microphone is off. Turning it off stops capture and transmission on the robot and lets any response already being prepared or played finish. If the user tries to start a turn while it is off, the robot displays “Microphone off” and shows a distinct expression. The robot retains the off setting after a restart. The user can turn the microphone back on with the microphone toggle. Extra TTP223 sensors are an option for dedicated physical controls if needed.

### Interaction recovery

If the host is disconnected, tapping the touchscreen start control or the TTP223 sensor shows an English connection status message on the display. The robot continues trying to reconnect. If a turn fails while the host is still connected, the robot shows a short English error message. With the microphone enabled, it plays a beep and reopens the listening window so the user can repeat the request.

### Network setup

When the robot powers up without saved Wi-Fi settings, it starts a temporary setup network. The display shows connection instructions in English and gives the temporary network password. Join that network from a phone and open the setup page in the browser. Enter the Wi-Fi network name and password and the laptop's address. Evaluate direct entry on the robot's touchscreen as an optional setup method if it is practical on the selected display.

Reopen the setup network from the touchscreen menu or by holding the TTP223 sensor. If the laptop's address changes, enter the new address on the setup page. The robot saves the settings once it joins the Wi-Fi network. If the laptop is offline, the robot keeps the saved settings and waits for the host connection. If joining Wi-Fi fails, the robot retains any previously saved settings and keeps the setup page available for corrections.

## Longer-term runtime options

| Option | Use case and requirements |
| --- | --- |
| Laptop with local models | Hosts the software prototype and the first physical Fındıq. Keep the laptop on the local network. After models are prepared, conversation processing can run offline. |
| Home server with local models | Keeps the robot running without the personal laptop when another machine can run the models. |
| Cloud language model with local STT and TTS | Sends text to the API and offloads the language model. Conversations require internet access. |
| VPS with a realtime voice API | An option for keeping the robot available when the laptop is off. The VPS hosts the connection and the provider can process audio. A remote connection requires WSS, device identity, reconnection behavior, and a usage budget. [OpenAI Realtime API](https://developers.openai.com/api/docs/guides/realtime) |
| Android host | Connects and controls the robot from a phone. Implement after validating the local pipeline and the robot interface. |

ChatGPT Plus and standard OpenAI API usage are billed separately. If a cloud option is selected, check the model, regional availability, and pricing at that time. Keep the API key on the backend. Long-term memory, home control, and external commands require separate decisions about use and authorization. [ChatGPT Plus](https://help.openai.com/en/articles/6950777-what-is-chatgpt-plus) · [OpenAI API pricing](https://openai.com/api/pricing/)

## Roadmap

The [implementation task plan](docs/TASKS.md) lists dependencies, acceptance criteria, and GitHub issues for the milestones below.

1. Prepare the speech models and record results for STT, LLM, and TTS on a fixed set of Persian samples.
2. Run the Pipecat pipeline with device audio, confirm an offline conversation, and measure time to first audio.
3. Add a FastAPI connection and test RDP with sample frames or the reference firmware.
4. Select the board and parts, connect the display and touch sensor, and test playback, interruptions, and recovery on the device.
5. Complete and test wake behavior, history, audio and facial controls, Wi-Fi setup, telemetry, and Android host tools. Then decide how the robot should run without the personal laptop.

## First milestone

Get a multi-turn Persian conversation working with the laptop microphone and speaker. After verifying offline operation and measuring latency and speech quality, connect the same host to the physical robot over RDP. Finalize the board pinout, built-in speaker, and speech synthesis model during implementation and testing. Evaluate an alternate host and standalone operation after testing the physical version.

Choose the default Persian voice after listening to the candidates. Compare the clarity of names and numbers, and measure time to playback. [Saba voice settings][saba-voice]

## License

Fındıq's code is released under the [MIT License](LICENSE). Dependencies and separately downloaded models have their own licenses.

[saba-source]: https://github.com/mthri/saba-ai/tree/23ad89e712f3c533008fea263471289db25e5c61
[saba-firmware]: https://github.com/mthri/saba-ai/tree/23ad89e712f3c533008fea263471289db25e5c61/firmware/esp32
[saba-server]: https://github.com/mthri/saba-ai/tree/23ad89e712f3c533008fea263471289db25e5c61/server
[saba-protocol]: https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/PROTOCOL.md
[saba-hardware]: https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/HARDWARE.md
[saba-license]: https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/LICENSE
[saba-features]: https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/README.md#-key-features
[saba-touch]: https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/server/ai/assistant.py#L411
[saba-voice]: https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/server/config.py#L197
