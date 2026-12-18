# Fındıq Architecture

## Product Boundary

Fındıq is a local-first companion robot project with a laptop voice agent and an ESP32-S3 prototype. The host owns speech processing and conversation rules. The board handles microphone capture, display, touch and device connectivity. The board amplifier has bench diagnostics, and current voice sessions play replies through the laptop. Saba AI is a behavioral and protocol reference.

## Runtime diagrams

### Standard voice pipeline

```mermaid
flowchart TD
    input["Microphone PCM"] --> vad["Silero speech activity detection"]
    vad --> language["Whisper Tiny language detection"]
    language -->|Confident Persian| shenava["Shenava Rizeh"]
    language -->|English or uncertain| whisper["Faster Whisper"]
    shenava --> turn["Turn coordinator"]
    whisper --> turn
    turn -->|Conversation request| llm["Ollama or Gemini"]
    turn -->|Local reply| tts["Piper, Tiny-Ava or ElevenLabs"]
    llm --> tts
    tts --> output["Laptop audio output"]
```

This pipeline supports wake phrases, local date and time answers, and laptop personal-memory commands. The separate [Realtime profile](CONFIGURATION.md#elevenlabs-realtime) streams microphone audio to a provider that manages the complete spoken turn.

### Robot device transport

```mermaid
flowchart LR
    mic["INMP441"] -->|I2S capture| esp["ESP32-S3 UNO"]
    esp -->|SPI| tft["2.8-inch TFT"]
    touch["Touchscreen and TTP223"] --> esp
    esp <-->|USB serial| usb["Host serial adapter"]
    esp <-->|Wi-Fi · RDP 1.0 WebSocket| lan["FastAPI robot host"]
    usb <--> voice["Host voice agent"]
    lan <--> voice
    voice --> output["Laptop audio output"]
    esp -. Bench test tone .-> amp["MAX98357A and speaker"]
```

USB and LAN integration are under [physical acceptance testing](TESTING.md#verify-the-physical-robot). See [host connection and controls](hardware/host-integration.md) for run commands.

## Current Runtime

The current prototype is a Python command-line application. Its default voice mode runs a Pipecat pipeline over local microphone and speaker devices. The `--serial-input PORT` option uses live INMP441 PCM from the ESP32-S3 over USB serial and sends conversation states to the display. Replies play through the selected laptop output for USB and LAN sessions. Robot speaker playback is disabled for this version. Voice prompts request one brief spoken sentence by default, with a maximum of two when needed; more detail is provided when explicitly requested or required for accuracy. Speech recognition and the default Ollama language model run locally. Gemini is an explicit online language-model option. Speech synthesis defaults to local Piper and Tiny-Ava, with ElevenLabs available as an explicit cloud option. The CLI also offers named profiles for local STT + Gemini + local TTS, ElevenLabs Realtime end to end, and local STT + Gemini + ElevenLabs TTS; direct provider flags remain available for other combinations. ElevenLabs Realtime streams microphone audio to the provider and uses its end-to-end speech recognition, turn-taking, language model, and synthesis. Its system prompt explicitly covers spoken Persian, English, and Iranian Azerbaijani (South Azerbaijani), and input-language detection remains automatic by default so users can switch languages between turns. Azerbaijani accent and dialect quality should be validated by listening. Realtime uses the v1 Max model by default in laptop mode, which can call a tool backed by the laptop personal-memory capability; the robot LAN worker does not expose that tool. Realtime replies default to one brief sentence and use a finite 1024-token output budget, the minimum accepted by v1 Max. WebRTC acoustic echo cancellation uses the selected laptop speaker signal as a reference and cleans the INMP441 stream before it reaches server-side turn detection. Semantic turn detection uses high eagerness and interrupts active replies by default. The optional `--no-barge-in` mode sends silence during playback and for a 250 ms acoustic tail, and disables remote interruption at session creation. Verbose mode reports received microphone audio duration and any input transcript returned by the API. Realtime can use the laptop microphone, the USB device microphone, or the robot RDP 1.0 microphone transport. For robot LAN sessions, the laptop host creates a new short-lived client secret for each connection and plays replies through the selected laptop output. Realtime does not provide the local wake phrase or host-local date/time handling. The `--serial-monitor PORT` diagnostic remains available to play microphone audio through the host speaker without entering the conversation pipeline. The current pipeline and its adapters live under `backend/modules/voice_agent/`.

The `--robot` command exposes a FastAPI WebSocket host and RDP 1.0 audio transport. The firmware connects to the saved host over the LAN when Wi-Fi is available and USB voice input is inactive. USB serial provides microphone input and display-state commands for the host conversation pipeline. The LAN session also plays replies through the laptop output. The USB voice stream multiplexes PCM and debounced touchscreen samples using length-prefixed packets. The host recognizes taps, double taps, rubbing, and holds and plays short reactions on the selected host output. Local voice WAV files take precedence; otherwise ElevenLabs Sound Effects generates PCM cached locally by prompt and settings. The legacy microphone monitor retains its raw PCM stream. The host reports runtime errors to the display and sends a one-second heartbeat. The firmware shows `ERROR` for at least three seconds and enters `SLEEPING` on host shutdown or after five seconds without a heartbeat. Keep the current runnable prototype usable while completing the physical-device integration boundaries.

The CLI assembles the local audio transport, bilingual speech adapters, selected language model, and a fresh turn coordinator for each worker. The coordinator accepts plain transcripts, language codes, and playback notifications. It returns an acknowledgement or a user request. The Pipecat adapter translates those decisions into pipeline frames and keeps the model's message history in the worker's in-memory context. Personal-memory commands and current date/time questions are answered locally; date/time uses the host clock in the Tehran time zone. Before other user requests reach the model, the adapter checks an estimated context budget. It uses the selected provider and model to summarize older turns, keeps the latest three completed turns when they fit, and leaves the current request unchanged. If summarization fails, it keeps a bounded excerpt and the recent turns that fit. A request too large on its own is rejected with a spoken prompt to retry more briefly.

The coordinator tracks idle, listening, processing, and speaking. It uses speech onset to decide whether a follow-up began within the 30-second window. Playback completion opens a new window. A laptop service error returns the coordinator to idle. The robot interaction uses the same coordinator with a spoken “Beepo!” cue. A listening tap extends the deadline. A tap during a response returns the turn ID to cancel and opens listening. Adapters retain the originating ID on delayed events so cancelled work cannot complete a newer turn. A connected robot receives error feedback and a ready beep when its microphone is enabled.

## Planned Device Runtime

The device publishes periodic RDP telemetry with free heap, Wi-Fi signal, microphone level and dropped packets. The host exposes loopback-only status and restart controls. Volume applies to the laptop playback stream for the connected robot session.

The screen state label and a TTP223 tap send the same start action to the host. USB and LAN adapters feed the shared interaction handler. A tap during a response cancels playback and reopens listening. The device handles muted and disconnected feedback locally.

The device owns microphone mute. It persists the setting in NVS and stops the I2S input driver while muted. A three-point touchscreen calibration maps raw coordinates to the microphone control. Playback already underway continues on the laptop.

The host sends RDP `display.state` events for LAN face updates. A shared voice activity observer translates state changes for USB and LAN adapters. Recoverable robot service errors can play a short cue through the selected laptop output.

The firmware offers a temporary password-protected setup access point on first boot, when the calibrated screen SETUP button is tapped, or when the TTP223 is held. A browser submits Wi-Fi credentials and the laptop address and port. The device tests Wi-Fi association before replacing its versioned Preferences record in NVS. A failed attempt leaves the previous record intact and the setup page available. The HTTP routes accept requests on the setup interface only. The saved host address is used by the firmware WebSocket client. The host enables microphone streaming after the RDP handshake. The client retries a lost connection and yields to USB voice input or network setup. USB voice sessions continue to use laptop audio output by default.

In the first physical release, the connected board streams microphone audio over the local network while idle with the microphone enabled so the host can detect the wake phrase. The host owns wake phrase detection and the listening window. The device controls microphone capture and reports touches to the host.

## Architectural Shape

Use a **modular monolith** for the host application. The repository currently has a `voice_agent` capability. Add modules such as `conversations`, `personal_memory`, and `robot_device` when their behavior and ownership are concrete. A module owns its application rules and data. Other modules use its public application interface rather than reaching into its internals.

Apply **DDD** to the language of spoken turns, wake behavior, conversation lifecycle, and device interaction. Put invariants in domain behavior where they exist. Keep the project glossary in `GLOSSARY.md` current as terms are decided.

Apply **Clean Architecture** at boundaries where it protects behavior. Domain and application code stay independent from FastAPI, Pipecat, model providers, audio libraries, persistence, and hardware. Infrastructure implements ports declared by the inner layers. The application entry point wires concrete implementations.

Use **SOLID** and **separation of concerns** to keep responsibilities explicit. A turn coordinator decides what should happen. STT, LLM, TTS, storage, local audio, and device adapters implement how external work happens. Avoid interfaces and layers that do not protect an actual change boundary.

Use **CQRS selectively**. Keep reads and writes together for straightforward data. Separate read models only when interaction needs, performance, or independently evolving projections justify the added model.

Use **event-driven coordination** for speech frames, device events, and meaningful conversation transitions. Start with in-process events and deterministic ordering for a conversation. Add a broker or durable event log only when delivery across process restarts or independent scaling requires it.

Represent conversation and device lifecycles as explicit state transitions when the next valid action depends on the current state. Test these transitions independently of framework, model, and hardware integrations.

Route the touchscreen control and TTP223 tap through the same interaction handler. The device adapters translate their inputs into the same action, and the handler decides how it affects the current conversation state.

## Dependency Direction

```text
Presentation and entry points
        ↓
Application use cases and ports
        ↓
Domain rules and state

Infrastructure adapters implement inner-layer ports
```

FastAPI routes and CLI commands translate external input and invoke application use cases. Pipecat and model SDKs remain infrastructure details. Hardware communication is an adapter behind a device-facing application port. Domain behavior must not import external frameworks or infrastructure libraries.

## Data and Persistence

Conversation context and its rolling summary remain in host process memory. Follow-up turns can use that context during the run, and restarting the host starts with an empty context. Compaction does not create a transcript archive.

The `personal_memory` capability owns one local SQLite database containing only validated supported facts and short notes the owner chose to save. Its path defaults to `.local/personal-memory.sqlite3` and can be overridden at startup. In the standard pipeline, memory operations are recognized from the laptop transcript and answered with local templates, bypassing the language-model provider. Realtime exposes the same application behavior as one explicit tool; the tool validates writes and returns only a reply or save proposal for a recognized memory interaction to the Realtime model for native speech output. Do not include stored values in ordinary model prompts. Realtime already sends microphone audio to ElevenLabs, and memory tool results also go to the provider for the recognized interaction. The database remains local storage, not a secrets vault. Keep this capability off the unauthenticated robot network path; the first-release device connection has no user identity or authorization boundary.

Each module owns writes to its data. Cross-module behavior goes through an application interface or an event. The host remains a single-process modular monolith with one database for the `personal_memory` capability; do not create a database per module.

## Implementation Sequence

1. Keep the local Pipecat pipeline reliable and make its provider and audio boundaries explicit.
2. Introduce application-level conversation state and tests for wake, follow-up, interruption, and return to idle as those behaviors are implemented.
3. Keep explicitly approved personal memory in its laptop-owned SQLite capability, separate from transient conversation context.
4. Add a FastAPI host boundary for the ESP32 connection and keep the wire protocol in a transport adapter.
5. Add board audio, display, touch, and telemetry adapters behind the robot-device module.
6. Add durable conversation events or separate processes only after an operational need is demonstrated.

## Documentation Maintenance

`AGENTS.md` contains workflow rules. This file records the current architecture and its boundaries. `GLOSSARY.md` is the project glossary. `docs/adr/` records significant decisions with durable trade-offs. Update the source of truth when implementation or an accepted decision changes. Keep `README.md` focused on product overview and the current way to run the project.
