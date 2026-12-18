# Implementation task plan

The laptop CLI handles bilingual speech, local and cloud providers, follow-up turns and personal memory. The FastAPI device endpoint and ESP32-S3 firmware are available for integration testing. Full real-speech measurements and physical robot acceptance remain outstanding. See [Project Status](../README.md#project-status) for an overview.

## Execution order

Start T01 (measurement) and T03 (host boundaries) independently. T06 can run in parallel when the physical parts are available. T02 closes the laptop milestone. T05 is the protocol checkpoint before host-to-board audio integration. T15 closes the first physical release. T16–T18 are later evaluations. Each task lists its direct prerequisites and observable completion criteria. GitHub Issues tracks execution status.

## Project rules and sources

Follow the [project rules](../AGENTS.md), [backend rules](../backend/AGENTS.md) and [test rules](../tests/AGENTS.md). Use the [glossary](../GLOSSARY.md), [architecture](ARCHITECTURE.md) and [host architecture decision](adr/0001-modular-monolith.md) for boundaries and terminology. Record significant hard-to-reverse choices in an ADR. Keep hardware checks separate from deterministic tests. Commit summary measurements and verified wiring updates. Keep credentials, recordings, local models and machine-specific state out of Git.

## Laptop milestone

### T01 — Measure the laptop voice pipeline on real speech

[GitHub issue #1](https://github.com/partomo/FINDIQ/issues/1)

Establish a repeatable baseline for the existing bilingual CLI and local models.

The local timing summarizer reports stage counts, missing events, median and nearest-rank p95. Human-spoken coverage and cold/warm conditions still need a complete recorded assessment.

**Prerequisites** None. [Specification](TESTING.md#measure-real-speech)

- [ ] Exercise Persian names, numbers, pauses, silence, background noise, both wake pronunciations, false wakes and mixed English words. Record sample counts and transcription, wake and response outcomes.
- [ ] Measure cold and warm STT, first model text, first synthesized audio and end-of-speech to playback. Publish median and p95 with run conditions and an evidence-based target. Keep raw recordings outside Git.

### T02 — Select the default Persian voice and verify offline conversation

[GitHub issue #2](https://github.com/partomo/FINDIQ/issues/2)

Use the baseline to compare voice candidates and close the laptop milestone.

**Prerequisites** T01. [Specification](TESTING.md#verify-the-laptop-milestone)

- [ ] Compare pronunciation of names, numbers and mixed-language speech, naturalness and time to playback. Record the chosen voice and rationale.
- [ ] With prepared models and networking offline, demonstrate a multi-turn Persian conversation, an English follow-up, silence timeout and a fresh host run with empty context.

## Host and transport

### T03 — Separate turn coordination from Pipecat and provider adapters

[GitHub issue #3](https://github.com/partomo/FINDIQ/issues/3)

Reuse the existing worker, wake matcher and bilingual services. Move turn decisions behind an application interface shared by the laptop and robot.

**Prerequisites** None. [Specification](../docs/ARCHITECTURE.md#dependency-direction)

- [ ] Wire local audio, STT, LLM and TTS at the entry point. Exercise the existing CLI with Ollama and the explicitly selected Gemini adapter using deterministic doubles.
- [ ] Preserve the device switches, playback input gate, per-turn language selection and RAM-only context. Application rules run independently of audio hardware, Pipecat and SDKs.

### T04 — Specify and test conversation state transitions

[GitHub issue #4](https://github.com/partomo/FINDIQ/issues/4)

Implement host-owned turn coordination with deterministic tests for time and event ordering.

**Prerequisites** T03. [Specification](ARCHITECTURE.md#current-runtime)

- [ ] Cover wake alone, wake plus request, idle tap, processing/playback cancellation, follow-up expiry and a tap resetting the listening window to 30 seconds. Verify follow-up context and host restart.
- [ ] Test late events after cancellation, silence and failures. For a connected robot with an enabled microphone, a recoverable error reopens listening. Test the laptop service-error path separately.

### T05 — Add the FastAPI robot transport and RDP compatibility checks

[GitHub issue #5](https://github.com/partomo/FINDIQ/issues/5)

Expose the local /ws/robot endpoint as a device adapter in the modular host.

**Prerequisites** T02, T04. [Specification](hardware/host-integration.md#lan-voice-input)

- [ ] Use reference-compatible JSON commands/events and 16 kHz mono signed 16-bit little-endian PCM. Validate frames and resample synthesized output at the transport boundary.
- [ ] Use a simulated peer or the pinned reference firmware to exercise input, playback, audio.eos and audio.abort. Document how to repeat the checks. Review licensing before reusing reference material.

## Bench bring-up

### T06 — Verify the UNO board, power rails and pin assignments on the bench

[GitHub issue #6](https://github.com/partomo/FINDIQ/issues/6)

Establish the electrical baseline before connecting peripherals individually.

**Prerequisites** None. [Specification](../docs/hardware/board-and-power.md)

- [ ] Record board revision, detected flash/PSRAM, outer header orientation and measured 3.3 V rail. Check intended pins against the board, including flash, strap and USB reservations.
- [ ] Verify TFT J1, VCC and LED requirements and the speaker label and amplifier supply. Record measurements, unresolved items and corrections in the hardware guide.

### T07 — Bring up the V1.1 TFT, touchscreen and TTP223

[GitHub issue #7](https://github.com/partomo/FINDIQ/issues/7)

Exercise the display and both touch interfaces on the documented UNO wiring.

**Prerequisites** T06. [Specification](../docs/hardware/display-and-touch.md)

- [ ] Verify color bars, orientation, full 240 × 320 border, separate chip selects and touch at the corners and center. Confirm the touch controller and calibration.
- [ ] Check direct-mode TTP223 polarity, tap, hold and release. Keep SD pads open and check bus release before enabling optional TFT readback on shared MISO.

### T08 — Bring up microphone capture and I2S speaker playback

[GitHub issue #8](https://github.com/partomo/FINDIQ/issues/8)

Build and test the INMP441 I²S input and MAX98357A output paths using the verified pin map.

**Prerequisites** T06. [Specification](../docs/hardware/audio.md)

- [ ] Check the INMP441 I²S levels, clipping, and intelligible 16 kHz mono signed 16-bit little-endian PCM, including with Wi-Fi active.
- [ ] Start the matched speaker at low volume. Verify channel selection, volume adjustment, both output leads and rail stability while playing a test tone.

## Physical robot integration

### T09 — Connect the ESP32 audio stream to the host

[GitHub issue #9](https://github.com/partomo/FINDIQ/issues/9)

Connect the board to the RDP host over the LAN using a configured address and stream a complete turn.

**Prerequisites** T05, T08. [Specification](hardware/host-integration.md#lan-voice-input)

The firmware implements the LAN handshake and microphone stream. The host can run either the local pipeline or ElevenLabs Realtime over this transport; replies play on the laptop. Realtime uses provider turn detection instead of the local wake phrase. The Realtime LAN host integration is tracked in child issue [#41](https://github.com/partomo/FINDIQ/issues/41). Physical Wi-Fi setup, audio quality, echo, and full-turn checks remain outstanding.

- [ ] In the local pipeline mode, with the microphone enabled, send idle audio to the host for wake detection, then stream a request and play the returned response.
- [ ] In Realtime mode, stream a request through provider turn detection, confirm robot face states, and verify barge-in with echo cancellation.
- [ ] In the local pipeline mode, demonstrate half-duplex operation on hardware. Check that response audio does not re-enter conversation input and normal playback drains the queue.

### T10 — Implement first-boot Wi-Fi setup and reconfiguration

[GitHub issue #10](https://github.com/partomo/FINDIQ/issues/10)

Provide the phone-based setup flow and entry points for changing the Wi-Fi network or host address.

**Prerequisites** T07. [Specification](hardware/host-integration.md#network-setup)

The firmware implements the setup access point, browser form, association check, NVS settings and entry via the calibrated touchscreen or TTP223. Physical setup, failure recovery and persistence checks remain outstanding.

- [ ] With no saved settings, start a temporary password-protected network and display English instructions and its password. Accept Wi-Fi credentials and a manually entered host address in the browser.
- [ ] Save after Wi-Fi association even when the host is offline. On failure retain previous settings and allow correction. Reopen setup from the screen menu or a TTP223 hold and verify settings after reboot.

### T11 — Render the robot face, listening cue and display messages

[GitHub issue #11](https://github.com/partomo/FINDIQ/issues/11)

Build the display and cue outputs around the documented conversation states.

**Prerequisites** T07. [Specification](hardware/display-and-touch.md#touchscreen-controller)

The host sends LAN display states and the firmware applies them to the face renderer. Recoverable robot service errors request a short laptop output cue. Physical display, bitmap and cue acceptance checks remain outstanding.

- [ ] Show two-dimensional gaze, blinking and distinct idle, listening, processing, speaking and microphone-off feedback. Check English fixed messages and right-to-left Persian content on the actual TFT.
- [ ] Exercise the reference 128 × 64 bitmap and native layout. Demonstrate the spoken Beepo! cue with the listening expression and a distinct ready beep for error recovery.

### T12 — Integrate both start controls, cancellation and reconnection

[GitHub issue #12](https://github.com/partomo/FINDIQ/issues/12)

Route a TTP223 tap and an on-screen start through the same handler. Exercise both ends of an interrupted turn.

**Prerequisites** T04, T07, T09, T11. [Specification](hardware/host-integration.md#voice-interaction-and-recovery)

The calibrated state label and TTP223 send a shared start action over USB or LAN. Physical interruption, disconnect and reconnection checks remain outstanding.

- [ ] Verify wake alone or idle tap gives Beepo!, wake plus request is processed directly, and a listening tap resets the 30-second window. While processing or playing, either tap cancels and clears queued audio.
- [ ] On disconnect cancel the unfinished turn, stop playback, clear the queue and retry automatically. A disconnected tap shows English status. Reconnect in idle and test connected-error feedback and retry.

### T13 — Implement persistent microphone mute on the robot

[GitHub issue #13](https://github.com/partomo/FINDIQ/issues/13)

Give the touchscreen local control of microphone capture and transmission.

**Prerequisites** T07, T09, T11. [Specification](hardware/display-and-touch.md#touchscreen-controller)

Firmware stores the microphone setting in NVS and stops the I2S capture driver when muted. The on-screen control requires three-point touch calibration. Physical power-cycle and transmission checks remain outstanding.

- [ ] Measure that muting stops capture and outgoing audio, including during idle wake detection. A response already in progress finishes and follow-up listening respects mute.
- [ ] After a power cycle the microphone remains off. A start tap shows Microphone off and a distinct expression. Verify that the microphone control restores capture.

### T14 — Expose device diagnostics and Python host controls

[GitHub issue #14](https://github.com/partomo/FINDIQ/issues/14)

Give the host a way to inspect and exercise the device during integration.

**Prerequisites** T05, T09. [Specification](hardware/host-integration.md#host-controls)

Firmware reports telemetry and handles restart requests. Host controls expose status, laptop playback volume and device restart. Stimulus and restart checks on the physical board remain outstanding.

- [ ] Report Wi-Fi signal strength, free memory, buffer state and audio level. Verify the readings change under a known stimulus.
- [ ] Provide repeatable Python controls for status, volume and device restart. Verify restart and reconnection using a real device and document the commands.

### T15 — Validate and mount the complete first physical robot

[GitHub issue #15](https://github.com/partomo/FINDIQ/issues/15)

Run the full assembly under load, then repeat the critical checks in the enclosure.

**Prerequisites** T02, T10, T12, T13, T14. [Specification](../docs/hardware/README.md#assembly-order)

- [ ] Confirm stable power, Wi-Fi, touch calibration, microphone quality and playback with the screen active. Record offline multi-turn results, wake behavior, latency, mute, cancellation and reconnect with the actual board.
- [ ] Mount the tested assembly, check USB access, touch through the enclosure, speaker and microphone openings and cable strain. Repeat the checks with the enclosure closed and record results and open defects.

## After the first physical release

### T16 — Evaluate direct touchscreen setup and extra touch shortcuts

[GitHub issue #16](https://github.com/partomo/FINDIQ/issues/16)

Decide whether optional device controls are practical after using the phone setup on the assembled robot.

**Prerequisites** T15. [Specification](hardware/host-integration.md#network-setup)

- [ ] Try entering a network name, password and host address at the native resolution and compare usability with phone setup.
- [ ] Document a decision on touchscreen entry and any need for additional TTP223 controls, including available GPIOs. Record separate follow-up work for accepted additions.

### T17 — Choose the next host for operation without the laptop

[GitHub issue #17](https://github.com/partomo/FINDIQ/issues/17)

Compare home-server, Android and remote hosting using physical release measurements.

**Prerequisites** T15. [Product requirements](PRD.md)

- [ ] Compare offline availability, latency, model placement and hardware needs. For remote options evaluate device identity, WSS, reconnection, API key handling and cost.
- [ ] Record a decision or explicit deferral. Scope Android gaze/expression, text, walkie-talkie and microphone monitoring controls if Android is selected.

### T18 — Decide retention and authorization for future features

[GitHub issue #18](https://github.com/partomo/FINDIQ/issues/18)

Resolve the product decisions that precede transcript archives, home control or external commands. The separate laptop-only personal-memory policy is recorded in [ADR 0003](adr/0003-local-personal-memory.md).

**Prerequisites** T15. [Specification](../docs/ARCHITECTURE.md#data-and-persistence)

- [ ] For conversation archives, decide whether to retain audio or transcripts, their lifetime, deletion behavior and module ownership.
- [ ] For home control and external commands, document allowed uses and authorization or explicitly defer each capability. Keep first-release conversation context in host process memory.

## Conversation continuity and personal memory

The following four implementation tickets are tracked as child issues of product requirements issue [#19](https://github.com/partomo/FINDIQ/issues/19). All four are implemented and closed; T21 and T22 depend on T20.

### T19 — Compact long-running conversation context

**GitHub issue** [#20](https://github.com/partomo/FINDIQ/issues/20) (closed). **Prerequisites** None.

- [x] Before each model turn, estimate context size and send it unchanged while below the configured budget.
- [x] Above budget, summarize older turns with the selected provider and model. Keep the latest three completed turns verbatim when they fit and append the current question unchanged.
- [x] Default to 2,400 estimated units for Ollama and 6,000 for Gemini. Allow an owner override.
- [x] On summary failure, use a bounded history excerpt and keep recent turns that fit. Reject an oversized current question with a spoken retry prompt without sending or rewriting it.
- [x] Keep context and summary in RAM only; host restart begins an empty conversation.

### T20 — Add local structured personal memory

**GitHub issue** [#21](https://github.com/partomo/FINDIQ/issues/21) (closed). **Prerequisites** None.

- [x] Store supported profile values (name, birthday, field of study, and pet names) in one host-owned SQLite database. Repeated saves update a key rather than create duplicates.
- [x] Recognize common English and Persian explicit save, recall, replacement, and forget phrasing from speech transcripts.
- [x] Validate values before writing; reject an invalid birthday without changing stored data.
- [x] In the standard pipeline, answer memory operations from local templates without sending them to the language model. Realtime uses an explicit tool backed by the same application and returns only the requested operation's reply to ElevenLabs for speech.
- [x] Persist across host restarts; allow the database location to be configured. Keep the store distinct from RAM conversation context and do not archive transcripts.

### T21 — Confirm proposed personal facts before saving

**GitHub issue** [#22](https://github.com/partomo/FINDIQ/issues/22) (closed). **Blocked by** [T20 / #21](https://github.com/partomo/FINDIQ/issues/21).

- [x] Detect supported English and Persian personal facts in ordinary conversation and ask a spoken save-confirmation question.
- [x] Save only after the next eligible affirmative response within 30 seconds. Keep proposal expiry independent of the listening window.
- [x] Clear a proposal after refusal, expiry, an unrelated turn, or an invalid value; an unrelated “yes” must never approve it.
- [x] In the standard pipeline, keep proposal, confirmation, and stored values out of language-model requests. Realtime receives only the relevant tool result for a recognized memory interaction.

### T22 — Add bounded local personal notes

**GitHub issue** [#23](https://github.com/partomo/FINDIQ/issues/23) (closed). **Blocked by** [T20 / #21](https://github.com/partomo/FINDIQ/issues/21).

- [x] Save explicit notes of up to 120 characters in the local SQLite store.
- [x] List the latest three notes and remove a note by exact matching text.
- [x] Recognize common English and Persian save, list, and delete phrasing.
- [x] Speak local-template responses without sending note text to the language model. Reject over-limit notes without writing them.
