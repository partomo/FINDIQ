# ADR 0007: Enable spoken barge-in in Realtime with acoustic echo cancellation

## Status

Accepted.

## Context

The Realtime pipeline previously muted microphone input during laptop speaker playback to prevent the ESP32-S3 INMP441 from capturing the assistant's reply and starting a feedback loop. This also prevented the user from interrupting a reply by speaking. Reopening the microphone without echo cancellation can cause the same loop again, particularly because the microphone is physically separate from the laptop.

## Decision

Keep the Realtime microphone stream open during playback. Tap the audio frames sent to the selected laptop speaker and use WebRTC Audio Processing Module acoustic echo cancellation to remove that far-end signal from the INMP441 input before it reaches ElevenLabs turn detection. Configure semantic turn detection to interrupt an active response. Keep the standard local pipeline's existing half-duplex gate unchanged.

Implement the adapter inside `voice_agent` infrastructure so model-independent conversation behavior remains outside the audio-processing dependency. The echo canceller consumes mono 16 kHz microphone PCM and a speaker reference resampled to the same rate. Use `pywebrtc-audio` and keep its API at this infrastructure boundary.

## Consequences

- Realtime users can speak while the assistant is speaking, and ElevenLabs can interrupt the active response.
- Realtime applies additional CPU audio processing locally and requires the `pywebrtc-audio` runtime dependency.
- The AEC needs acoustic and timing convergence. High speaker volume, room reflections, or serial/output buffering can leave residual echo; users may need to lower speaker volume or use headphones.
- Live hardware verification remains necessary because the USB serial microphone and laptop output have independent timing.
- The existing standard pipeline and its playback gate are unchanged.
