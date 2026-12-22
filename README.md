<p align="center">
  <img src="docs/images/findiq-banner.svg" width="800" alt="Fındıq robot face logo. Conversational AI, embedded systems and robotics.">
</p>

<a name="fındıq"></a>
<h1 align="center">Fındıq</h1>

<p align="center">A local-first voice assistant and an open-source companion robot prototype.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-238636" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Pipecat-7454BA" alt="Pipecat">
  <img src="https://img.shields.io/badge/ESP32--S3-4B5563" alt="ESP32-S3">
  <img src="https://img.shields.io/badge/FastAPI-00897B" alt="FastAPI">
  <img src="https://img.shields.io/badge/Python-3.11-3776AB" alt="Python 3.11">
  <img src="https://img.shields.io/badge/status-prototype-C46119" alt="Status: Prototype">
</p>

<p align="center">
  <a href="#overview">Overview</a> ·
  <a href="#demo">Demo</a> ·
  <a href="#features">Features</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#roadmap">Roadmap</a>
</p>

## Overview

Fındıq (فندق) runs today as a laptop voice agent. It can hold a conversation offline after model setup, or use cloud providers for language generation and speech. The ESP32-S3 prototype adds a microphone, an expressive display and touch controls to the same host.

## Demo

<img src="docs/hardware/images/robot-face-preview.png" width="640" alt="Fındıq firmware display in the idle, listening, processing, speaking, microphone off and error states">

Six frames rendered from the ESP32-S3 firmware at the display's native resolution. [Try a spoken conversation on a laptop](#quick-start) or see the [hardware wiring overview](docs/hardware/README.md#connection-overview).

## Table of Contents

[Status](#project-status) · [Features](#features) · [Architecture](#architecture) · [Tech Stack](#tech-stack) · [Hardware](#hardware) · [Voice Modes](#voice-processing-modes) · [Quick Start](#quick-start) · [Project Structure](#project-structure) · [Documentation](#documentation) · [Testing](#testing) · [Roadmap](#roadmap) · [Contributing](#contributing) · [Acknowledgements](#acknowledgements) · [License](#license)

## Project Status

| Component | Status |
| --- | --- |
| Laptop voice agent | Persian and English pipeline, local and cloud providers, and personal memory implemented. [Offline listening trials](docs/TASKS.md#t02--select-the-default-persian-voice-and-verify-offline-conversation) remain open. |
| ESP32-S3 firmware | Display, touch, persistent microphone mute, Wi-Fi setup, USB and LAN microphone input, and telemetry implemented for integration testing. |
| Physical robot | Full-device acceptance and enclosure checks are pending. USB and LAN voice sessions currently play replies through the laptop. |

<a name="usage-example"></a>
<a name="personal-memory"></a>

## Features

- **Voice and AI.** Automatic per-turn language selection, a wake phrase and spoken follow-ups in the standard pipeline. Realtime adds barge-in and Iranian Azerbaijani (South Azerbaijani), with accent and dialect quality still to be evaluated.
- **Memory and context.** The standard pipeline summarizes older turns. The laptop can persist approved facts and notes in SQLite. [Voice and memory examples](docs/USAGE.md)

## Architecture

```mermaid
flowchart LR
    laptopMic["Laptop microphone"] --> host["Python host"]
    robot["ESP32-S3 robot"] <-->|USB serial or Wi-Fi| host
    host <--> engines["Local models or cloud providers"]
    host --> speaker["Laptop audio output"]
    host --> memory["SQLite personal memory · laptop mode"]
```

[Voice pipeline and device transport diagrams](docs/ARCHITECTURE.md#runtime-diagrams)

## Tech Stack

| Role | Technology |
| --- | --- |
| Host and transport | Python 3.11, Pipecat, FastAPI, WebSocket, USB serial |
| Speech and dialogue | Silero VAD, Faster Whisper, Shenava Rizeh, Ollama with Gemma, Google Gemini |
| Voice output and Realtime | Piper, Tiny-Ava, ElevenLabs |
| Storage and firmware | SQLite, ESP32-S3, Arduino, PlatformIO |

<a name="physical-robot-integration"></a>
<a name="connection-and-testing"></a>
<a name="planned-features"></a>
<a name="voice-interaction"></a>
<a name="network-setup"></a>
<a name="interaction-recovery"></a>

## Hardware

| Part | Role |
| --- | --- |
| ESP32-S3 UNO | Microcontroller |
| INMP441 | Digital I²S microphone |
| MAX98357A | I²S speaker amplifier |
| 2.8-inch SPI TFT | Color display and touchscreen |
| TTP223 | Capacitive touch sensor |

[Wiring and assembly](docs/hardware/README.md) · [Host connection, Wi-Fi setup and controls](docs/hardware/host-integration.md)

<a name="configuration"></a>
<a name="api-keys"></a>
<a name="run-with-gemini"></a>
<a name="run-with-elevenlabs-speech"></a>
<a name="run-with-elevenlabs-realtime"></a>

## Voice Processing Modes

| Mode | Speech recognition | Language model | Speech synthesis | Runtime internet and API keys |
| --- | --- | --- | --- | --- |
| Local (default) | Local | Ollama | Local | Offline after setup, no key |
| `gemini` | Local | Gemini | Local | Internet, Gemini key |
| `gemini-elevenlabs` | Local | Gemini | ElevenLabs | Internet, both keys |
| `elevenlabs-realtime` | ElevenLabs | ElevenLabs | ElevenLabs | Internet, ElevenLabs key |

[Setup commands, data sent to providers and per-mode feature support](docs/CONFIGURATION.md)

<a name="prerequisites"></a>
<a name="installation-and-first-run"></a>

## Quick Start

Run Fındıq with ElevenLabs Realtime on Windows using a laptop microphone or an ESP32-S3 robot. Both options play replies through the laptop speakers or headphones and stream microphone audio to ElevenLabs. You need Git, Python 3.11, internet access and an ElevenLabs account with Realtime API access.

```powershell
git clone https://github.com/partomo/FINDIQ.git
cd FINDIQ
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

[Create an ElevenLabs API key](https://elevenlabs.io/docs/help-center/technical/how-do-i-authorize-myself-using-an-api-key), then open the local `.env` file and set `ELEVENLABS_API_KEY` to the key. The command above creates `.env` from [`.env.example`](.env.example) if needed. Git ignores `.env`. API usage consumes account credits, so check your [plan and pricing](https://elevenlabs.io/pricing).

### Laptop microphone

Run this command to use the laptop microphone and speaker:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --profile elevenlabs-realtime
```

Wait for “ElevenLabs Realtime is ready”, then ask a question in Persian, English or Iranian Azerbaijani (South Azerbaijani). Press `Ctrl+C` to exit.

### ESP32-S3 over Wi-Fi

Wire the robot and upload the full ESP32-S3 firmware using the [hardware guide](docs/hardware/README.md). Connect the laptop to a trusted local network. The ESP32-S3 uses 2.4 GHz Wi-Fi; the laptop can use either band if both devices can reach each other on the same local network.

1. On first boot, the display shows a temporary setup Wi-Fi name and password. To reopen setup later, tap **SETUP** on the calibrated face screen or hold the TTP223 sensor.
2. Connect a phone or another device to the displayed setup Wi-Fi and open the address shown on the display. Enter the 2.4 GHz Wi-Fi name and password, the laptop's local IPv4 address and port `8765`. Run `ipconfig` on the laptop to find its IPv4 address. Select **Connect and save**.
3. Start the laptop host with the command below. The robot sends microphone audio over Wi-Fi and the laptop plays its replies. Saving settings confirms the Wi-Fi connection; the host must also be running for a conversation.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --robot --robot-bind 0.0.0.0 --profile elevenlabs-realtime
```

Press `Ctrl+C` to stop the host. See [Wi-Fi setup and host controls](docs/hardware/host-integration.md) for connection details.

If audio uses the wrong device, run `.\.venv\Scripts\python.exe -m backend.main --list-devices` and add `--input-device INDEX` or `--output-device INDEX` to the laptop command. For ESP32 sessions, use `--output-device INDEX` to select the laptop speaker. For API key, audio and connection troubleshooting, see [Realtime settings](docs/CONFIGURATION.md#elevenlabs-realtime).

## Project Structure

| Path | Responsibility |
| --- | --- |
| [`backend/`](backend/) | Voice agent, personal memory and robot host |
| [`firmware/`](firmware/) | ESP32-S3 display, audio, touch and network code |
| [`docs/`](docs/) | Setup, architecture and hardware guides |
| [`scripts/`](scripts/) | Voice measurements and touch-sound utilities |
| [`tests/`](tests/) | Deterministic host and transport tests |

<a name="project-references"></a>

## Documentation

[Installation](docs/INSTALLATION.md) · [Configuration](docs/CONFIGURATION.md) · [Usage](docs/USAGE.md) · [Architecture](docs/ARCHITECTURE.md) · [Hardware](docs/hardware/README.md) · [Product requirements](docs/PRD.md) · [Glossary](GLOSSARY.md)

<a name="local-testing-and-measurements"></a>

## Testing

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
```

[Real-speech trials, latency measurements and device acceptance](docs/TESTING.md)

<a name="first-milestone"></a>
<a name="longer-term-runtime-options"></a>

## Roadmap

Complete real-speech and offline laptop trials, validate the assembled robot end to end, and repeat critical checks in the enclosure. Evaluate additional host runtimes after the first physical release. [Milestones and acceptance criteria](docs/TASKS.md)

## Contributing

Use [GitHub Issues](https://github.com/partomo/FINDIQ/issues) to track work. See the [repository instructions](AGENTS.md) for development and documentation conventions.

## Acknowledgements

Voice assets include [Shenava Rizeh](https://huggingface.co/Reza2kn/Shenava-Rizeh-v1.0-sherpa-onnx), [Piper Amy](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/amy/medium) and [Tiny-Ava by Mehdi Allahyari / OncillaAI](https://huggingface.co/mehdi-hf/tiny-ava). [Saba AI](https://github.com/mthri/saba-ai/tree/23ad89e712f3c533008fea263471289db25e5c61) is a behavior and protocol reference under [CC BY-NC-SA 4.0](https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/LICENSE).

## License

Fındıq is released under the [MIT License](LICENSE). Dependencies, downloaded models and [bundled face engine code](firmware/src/face_engine/) retain their own license notices.
