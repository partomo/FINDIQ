# ADR 0004: Add ElevenLabs Realtime as an optional laptop voice mode

## Status

Accepted. The personal-memory and model-selection decisions are amended by [ADR 0006](0006-realtime-personal-memory-tool.md). The robot LAN extension is defined by [ADR 0008](0008-realtime-over-robot-lan.md).

## Context

The existing laptop pipeline keeps its speech recognition, language model, and speech synthesis independently replaceable. ElevenLabs offers Realtime models that combine those capabilities and turn-taking behind an OpenAI-compatible websocket. This provides a separate low-latency voice path but sends live microphone audio to a cloud service and uses ElevenLabs' own response model.

## Decision

Keep the existing pipeline as the default and add an explicit `--voice-mode elevenlabs-realtime` option for laptop use. Reuse Pipecat's OpenAI Realtime transport implementation with ElevenLabs' websocket endpoint. Mint a short-lived session credential on the host using `ELEVENLABS_API_KEY`; do not place the API key in websocket headers or logs. Use the configured ElevenLabs voice ID. The original Mini default is superseded by the Max default in ADR 0006, which enables personal-memory tool calls.

The ElevenLabs HTTP request, session payload, credential response validation, and provider error mapping belong to a voice-agent infrastructure adapter. The CLI loads environment configuration and wires that adapter with the Realtime websocket service.

Realtime mode does not use the local wake phrase gate or host-local date/time assistant. Its microphone stream is sent to ElevenLabs while the host is listening. Acoustic echo cancellation and spoken barge-in are defined in [ADR 0007](0007-realtime-acoustic-echo-cancellation.md). Personal-memory access is added through the tool described in ADR 0006. Keep the existing pipeline available for users who need local wake behavior or want offline operation.

## Consequences

- Voice mode is selected independently from the existing TTS and LLM flags; the default pipeline behavior is unchanged.
- Realtime mode requires an internet connection and an account with access to the selected Realtime model. Usage follows ElevenLabs account pricing and limits.
- The short-lived websocket credential is kept in process memory and expires after ten minutes; the configured Realtime conversation limit is also ten minutes.
- Robot LAN use is an opt-in host mode defined in ADR 0008. Personal memory remains disabled for that network worker, and the laptop remains responsible for credentials, Realtime session setup, and audio output.
