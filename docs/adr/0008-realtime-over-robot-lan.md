# ADR 0008: Run Realtime voice mode through the robot LAN host

## Status

Accepted.

## Context

The ESP32-S3 already streams microphone PCM to the laptop host over the RDP 1.0 WebSocket transport, and the host plays replies through the selected laptop output. ElevenLabs Realtime currently runs only in the laptop voice entry point, so `--robot --profile elevenlabs-realtime` is rejected. The user wants to replace the USB microphone link with Wi-Fi while retaining the tested Realtime voice path and laptop speaker output.

## Decision

Allow the existing Realtime worker to use the robot host's WebSocket input and laptop audio output transports. Keep ElevenLabs credentials, session creation, echo cancellation, and playback orchestration on the laptop. Create a fresh short-lived client secret for each robot connection. Continue to stream device microphone audio to ElevenLabs through the host.

Keep the robot worker's personal-memory tool disabled. Use Realtime activity events to update the robot display. Touch start actions are ignored in this mode because Realtime manages turns continuously and the existing coordinator does not own Realtime turn state. Preserve the existing local pipeline as the default `--robot` behavior. The ESP32 does not connect directly to ElevenLabs.

## Consequences

- The robot uses the configured Wi-Fi network to reach the laptop host; the laptop must also have Internet access for ElevenLabs.
- Replies continue through the laptop speaker, and the API key remains on the laptop.
- Realtime uses cloud speech recognition, turn-taking, response generation, and synthesis. It does not use the local wake phrase or host-local date/time behavior.
- The mode requires a live host session and is subject to ElevenLabs account access, usage limits, and network quality.
- The board and laptop must be on the same reachable LAN. Device setup stores the laptop address and WebSocket port.
- Live Wi-Fi acceptance remains a physical check: complete a turn through the board microphone and confirm the reply plays on the laptop without feedback.
