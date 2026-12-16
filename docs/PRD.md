# Fındıq Product Requirements

## Problem Statement

People want a friendly Persian and English voice assistant that runs locally on a laptop and can later operate through an assembled, touch-enabled robot. The current repository contains a working laptop voice pipeline and early robot host and firmware components. It does not yet deliver the complete physical robot experience. Real-speech quality and latency, verified electrical connections, network onboarding, board-to-host audio, and full-device acceptance remain work to complete.

Users need to know what works today, how to try the laptop assistant, how the robot is intended to behave, and what must be verified before the first physical release can be called complete.

## Solution

Fındıq provides a bilingual voice-assistant experience on a laptop, using local speech recognition, a configurable language model, and spoken replies. Its first physical release pairs that host with an ESP32-S3 robot over the local network. The robot provides microphone and speaker hardware, a color touchscreen, a dedicated touch sensor, animated expressions, Wi-Fi setup, and simple host controls.

Conversation behavior belongs to the host. The host recognizes the wake phrase, manages turns and the 30-second follow-up window, transcribes speech, obtains a reply, and synthesizes speech. The robot captures and plays audio, displays feedback, and sends touch actions. The physical release is complete when the assembled device passes the documented audio, interaction, reconnection, and offline conversation checks.

The longer-term product may run on an Android phone or another host. Those options remain evaluations after the first physical release. The web page in scope is for device network setup, not a general web chat application.

## User Stories

1. As a laptop user, I want to install Fındıq and prepare its models, so that I can try a voice conversation with my microphone and speaker.
2. As a Persian-speaking user, I want to speak Persian and hear a Persian response, so that I can use Fındıq naturally in my language.
3. As an English-speaking user, I want to speak English and hear an English response, so that I can use the same assistant in English.
4. As a bilingual user, I want to switch languages between turns, so that I can converse in the language that fits each question.
5. As a bilingual user, I want to choose local speech synthesis or optional ElevenLabs speech synthesis, so that I can trade offline availability for cloud voice quality while continuing to use Persian and English.
5a. As a laptop user, I want an optional ElevenLabs Realtime voice mode, so that one cloud service can handle live speech recognition, turn-taking, response generation, and speech synthesis.
5b. As a laptop user, I want to interrupt an ElevenLabs Realtime reply by speaking, so that I can correct or redirect Fındıq without waiting for it to finish.
6. As a user, I want to say a supported Persian or English pronunciation of Fındıq's wake phrase, so that I can begin a turn by voice.
7. As a user, I want to say the wake phrase and request in one utterance, so that Fındıq can answer without a separate acknowledgement step.
8. As a user, I want to say only the wake phrase and receive a spoken acknowledgement, so that I know the listening window is open.
9. As a user, I want the robot's ready acknowledgement to be the playful spoken cue “Beepo!”, so that the robot has a recognizable voice.
10. As a user, I want to ask a follow-up within 30 seconds after a response finishes, so that I can continue without repeating the wake phrase.
11. As a user, I want a tap during an active listening window to restart its 30-second deadline, so that I can take more time to speak.
12. As a user, I want conversation context to carry across turns in one running session and compact automatically when it grows, so that long sessions remain useful without growing prompts without bound.
13. As a user, I want a new host run to start with empty conversation context, so that an earlier session is not silently restored.
14. As a laptop user, I want to choose audio-device indexes and inspect available devices, so that I can select the intended microphone and speaker.
15. As a user, I want to choose between the local Ollama provider and the optional Gemini provider, so that I can select local processing or an online language model.
16. As a user, I want audio capture and transcription to remain on the host when Gemini is selected, so that only text is sent to the online language provider.
17. As a user, I want the laptop voice pipeline to work offline with local speech synthesis after its local models are prepared, so that I can hold a conversation without an internet connection.
18. As a user, I want wake phrase bypass and diagnostic timing options for testing, so that I can isolate the voice pipeline and measure its response stages.
19. As a robot user, I want to start a turn from the touchscreen or TTP223 sensor, so that I can use whichever control is more convenient.
20. As a robot user, I want both start controls to produce the same conversation action, so that the screen and sensor behave consistently.
21. As a robot user, I want a tap during processing or speech playback to cancel the current response and clear queued audio, so that I can interrupt the assistant.
22. As a robot user, I want the robot to show distinct idle, listening, processing, speaking, microphone-off and error expressions, so that I can understand its state at a glance.
23. As a robot user, I want animated gaze, blinking and state-specific face movement, so that the robot feels responsive while preserving readable state feedback.
24. As a robot user, I want fixed display messages in English in the first physical release, so that setup and error guidance is consistent.
25. As a robot user, I want to switch the microphone off from the touchscreen, so that the device stops capturing and transmitting audio until I turn it back on.
26. As a robot user, I want an in-progress response to finish when I turn the microphone off, so that muting does not abruptly truncate the current answer.
27. As a robot user, I want the microphone-off state to persist after a restart and be visible on the face, so that I can tell capture remains disabled.
28. As a robot user, I want a start attempt while muted to display “Microphone off” and a distinct expression, so that I understand why the robot is not listening.
29. As a robot user, I want an error on a connected host to show a short message and reopen listening when the microphone is enabled, so that I can repeat the request.
30. As a robot user, I want a spoken “Beepo!” cue when the robot is ready and a short ready beep after a recoverable error, so that I can distinguish normal readiness from recovery.
31. As a robot user, I want a disconnected start attempt to show a connection message in English, so that I know the host connection is unavailable.
32. As a robot user, I want the board to discard queued playback on disconnect and retry its host connection, so that it can return to idle without replaying stale audio.
33. As a first-time owner, I want the robot to open a temporary password-protected Wi-Fi setup network when no network is configured, so that I can configure it from a phone.
34. As a first-time owner, I want the display to show English setup instructions and the temporary network password, so that I can join the setup network.
35. As an owner, I want to enter Wi-Fi credentials and the laptop's network address in a browser setup page, so that the robot can join my local network and find its host.
36. As an owner, I want settings saved after Wi-Fi association even when the laptop host is offline, so that the robot can wait for the host without losing configuration.
37. As an owner, I want failed Wi-Fi changes to preserve the previous settings and leave setup available, so that I can correct my entry.
38. As an owner, I want to reopen setup from the display menu or by holding the TTP223, so that I can change network details later.
39. As an owner, I want to enter a changed laptop address in the setup page, so that the robot can reconnect after the host's address changes.
40. As a developer or owner, I want host-side status, volume and restart controls, so that I can inspect and operate a connected robot.
41. As a developer, I want device telemetry for Wi-Fi signal strength, free memory, speaker buffer and audio levels, so that I can diagnose integration problems.
42. As a hardware builder, I want a pin-by-pin wiring guide, module diagrams and a bench bring-up order, so that I can assemble the selected parts safely and repeatably.
43. As a robot owner, I want the completed assembly checked with its enclosure closed, so that screen, touch, Wi-Fi, microphone and speaker continue working in the intended form.
44. As a future user, I want the team to evaluate an Android or home-server host after the first physical release, so that operation without the personal laptop can be based on measured needs.
45. As an owner, I want supported personal facts to be saved only by an explicit command or after a separate confirmation, so that incidental speech is not silently retained.
46. As an owner, I want to recall, replace, and forget supported facts after a restart, so that I can maintain useful personal memory on my laptop.
47. As an owner, I want to save short personal notes and list or remove them by their exact text, so that memory can include details beyond profile fields.
48. As a future user, I want transcript retention and external commands scoped and authorized before they are added, so that future capabilities have clear privacy and safety behavior.
49. As a laptop user, I want Realtime voice mode to save and recall the same explicitly approved personal memory, so that I can ask Fındıq about saved facts by voice across runs.

## Implementation Decisions

- The laptop host remains the first runnable product. It uses a Python modular monolith and the current Pipecat voice pipeline, with business behavior independent of audio, model and hardware adapters.
- ElevenLabs Realtime is an opt-in laptop mode. It streams microphone audio to ElevenLabs while active, uses ElevenLabs' response model, supports the laptop personal-memory capability through a tool, and does not provide the local wake phrase or host-local date/time answers. The laptop host applies WebRTC acoustic echo cancellation using the speaker output reference, then forwards the cleaned microphone stream continuously so the remote turn detector can stop a reply when the user speaks. Echo suppression may need lower speaker volume or headphones in difficult rooms. The existing pipeline remains the default.
- The host owns wake phrase recognition and conversation state. The first physical device sends idle microphone audio to the host while the microphone is enabled.
- Supported wake phrases include the project name Fındıq with its Persian and English transcription variants, plus common English greetings (“hey”, “hi”, “hello”, “how are you”, “what's up”, “good morning”, “good afternoon”, “good evening”, “are you there?”, “wake up”) and Persian greetings (“سلام”, “درود”). Wake phrase detection is based on the transcript in the first release.
- A wake-only turn opens a 30-second listening window and receives an acknowledgement. The laptop acknowledgement uses speech in the current conversation language. The physical robot says “Beepo!”.
- A wake phrase and request in one utterance submit the request directly. A tap while listening resets the 30-second deadline. A tap during processing or playback cancels that turn and opens listening.
- Direct current date and time questions are answered from the host clock in the `Asia/Tehran` time zone. Persian answers use the Jalali calendar. These answers do not depend on the language-model provider.
- Conversation state comprises idle, listening, processing and speaking behavior. Delayed events from cancelled turns must not complete a newer turn.
- Conversation context and its rolling summary are held in host memory for one running session. Restarting the host begins an empty conversation. Before a model turn, an estimated context budget triggers compaction; defaults are 2,400 units for Ollama and 6,000 for Gemini, and the selected provider/model creates the summary. Keep the latest three completed turns verbatim when they fit and never rewrite the current question. If summarization fails, use a bounded history excerpt and preserve recent turns that fit. Reject a current question that exceeds the budget by itself and ask the user to retry with a shorter request.
- Personal memory is laptop-only and separate from conversation context. Store only validated name, birthday, field-of-study, and pet-name values plus explicit notes up to 120 characters in one host-owned SQLite file. Explicit save commands write immediately; a supported fact mentioned in ordinary conversation creates a one-turn spoken proposal, saved only after an eligible affirmative within 30 seconds. Refusal, expiry, an unrelated turn, or an invalid value clears the proposal. In the standard pipeline, recognized memory operations use local templates and bypass the language model. Realtime calls the same memory application through a tool and returns only the relevant reply or save proposal to ElevenLabs for spoken output. Restart preserves approved values; no transcript archive is created.
- Persian recognition uses the configured Shenava Rizeh path when language confidence is sufficient. Faster Whisper handles English and uncertain detections. Whisper Tiny is used for language detection. The STT model and CPU or CUDA preference are configurable.
- Local speech synthesis is the default and routes Persian and mixed-script text to Tiny-Ava Parisa, with slower and slightly higher-pitched settings; Piper Amy remains the default English voice. ElevenLabs is an optional cloud provider selected independently from the language model and requires an API key. The account's generated `FINDIQ Mini Robot 1.3` voice is the default cloud voice, with `ELEVENLABS_VOICE_ID` available as an override. Local synthesis remains available for offline use. T02 remains open for pronunciation and conversation assessment of the Persian voice.
- Ollama with `gemma3:4b` is the current default language model. Gemini is an explicitly selected online provider, currently configured with `gemini-3.1-flash-lite`. Provider API keys can be supplied through process environment variables or the Git-ignored project `.env` file; the ignored `.local/gemini-api-key` file remains a Gemini fallback. The cost tier and future model choice are not guaranteed by this PRD.
- Windows 11 is the currently verified laptop environment. Formal support for other operating systems remains undecided until tested.
- The robot host uses FastAPI and a local WebSocket transport compatible with RDP 1.0. It accepts one robot connection, JSON control envelopes and binary 16 kHz mono signed 16-bit little-endian PCM. Device controls are served to the host computer over loopback.
- The selected robot board is an ESP32-S3 UNO. The selected modules are the TJCTM24028 V1.1 2.8-inch 240 × 320 ILI9341 SPI display and touchscreen, one TTP223, an INMP441 digital I²S microphone, and a MAX98357A mono I²S amplifier with a built-in speaker. Verify exact part revisions, supply requirements and pin assignments against the physical parts during bench work.
- The current board firmware contains bench diagnostics for display, touch, microphone and speaker paths and a face renderer with idle, listening, processing, speaking, microphone-off and error states. A USB serial adapter can feed the INMP441 stream into the laptop voice pipeline for bench conversations. The full device protocol, Wi-Fi onboarding, microphone mute and connected robot conversation remain integration work.
- The first robot audio mode is half-duplex. Speaker output must not enter conversation input. Normal completion drains audio and cancellation or disconnection clears queued output.
- The touchscreen microphone control and TTP223 are intended to feed common application actions. Tapping SETUP on the calibrated face screen or holding TTP223 opens network setup. Additional sensors and direct credential entry on the touchscreen remain later evaluations.
- First-boot network setup is a temporary password-protected access point and browser page. It accepts Wi-Fi credentials and a manually entered host address. Network credentials are saved after joining Wi-Fi even if the host is offline. Failed changes preserve prior settings. The AP name, password generation/display policy, setup-page address, host discovery behavior beyond manual entry, and credential-storage mechanism still need implementation decisions.
- The physical display uses state-specific animated expressions and English fixed messages for the first release. Persian display text and its right-to-left rendering require validation on the selected TFT.
- A configured Android host, general web chat interface, home automation, persistent conversation storage and external commands are outside the first physical release. Android host, home server and remote service are candidates for post-release evaluation.
- Add modules only for capabilities with clear ownership. Record significant hard-to-reverse architectural decisions as ADRs. Keep device protocol details at the infrastructure boundary.

## Testing Decisions

- Tests must verify observable behavior at the highest practical boundary and avoid assertions about private implementation details. Use deterministic clocks, fake services and simulated device peers for repeatable software tests.
- **Laptop voice pipeline:** test wake phrase variants, bilingual routing, mixed-script speech selection, conversation context, service errors and CLI configuration. The repository already has wake phrase and laptop worker tests.
- **Conversation behavior:** test wake-only acknowledgement, wake plus request, the 30-second deadline, tap extension, cancellation, stale events, playback completion, errors and a fresh host session. The current turn coordinator and its tests provide prior art.
- **Conversation compaction:** verify that contexts below budget are sent unchanged, long sessions compact without losing the latest three complete turns or current question, summary failure uses a bounded excerpt, oversized current input is rejected cleanly, and the next shorter turn succeeds.
- **Personal memory:** use a temporary SQLite file to check English and Persian commands, explicit writes, confirmation and expiry, field validation, replacement, forgetting, note limits and ordering, restart persistence, standard-pipeline provider bypass, and Realtime tool access. Keep the memory behavior out of the unauthenticated robot path.
- **Robot transport and controls:** test the hello handshake, RDP messages, PCM validation and resampling, playback completion and abort, single-connection behavior, loopback-only host controls, status, volume and restart. Existing simulated robot transport tests provide prior art.
- **Firmware software:** build for the configured ESP32-S3 target and test or simulate face-state rendering, animation updates, touchscreen and TTP223 tap/hold events, microphone-off feedback, and serial diagnostic behavior without requiring a physical board for every code change.
- **Hardware component checks:** separately verify the actual board revision, reserved pins and power rails, display orientation and colors, touchscreen calibration, TTP223 polarity and hold behavior, microphone bias and intelligibility, speaker channel and level, and stable operation with Wi-Fi active. Record measured values and verified wiring in the hardware guide.
- **Integrated hardware acceptance:** on the assembled device, test first boot, setup and reconfiguration, host connection, idle wake, wake plus request, Beepo!, follow-up timing, touch extension, cancellation, half-duplex playback, mute persistence, error recovery, disconnect and reconnect. Repeat critical checks with the enclosure closed and demonstrate offline multi-turn operation after local assets are prepared.
- **Speech quality and latency:** use a fixed, human-spoken test set covering Persian, English, names, numbers, pauses, mixed-language words, similar-sounding non-wake phrases, noise and silence. Report outcomes and sample counts, cold and warm stage timings, median and nearest-rank p95, missing events and the run conditions. Keep recordings and verbose transcripts out of Git.
- **Documentation and setup:** verify the documented Windows PowerShell setup, CLI help, offline path, optional Gemini path, host controls and hardware wiring against actual entry points and tests.

## Out of Scope

- Implementing the Saba AI mobile app, Saba web app, or copying their implementation. Saba AI is a behavioral and protocol reference.
- A general-purpose browser chat product.
- A production Android host in the first physical release.
- Cloud or VPS hosting as a required deployment mode.
- Full transcript or audio archives, cloud-synced memory, home automation or external action execution in the first release. Personal memory is limited to the explicit local facts and notes specified above.
- Full-duplex voice interruption while the robot is speaking. The first physical release is half-duplex.
- Treating unverified electrical ratings, speech-quality claims, latency goals or cross-platform support as accepted facts.

## Further Notes

- The implementation plan and GitHub issues break the first laptop and physical release into ordered tasks with dependencies and acceptance criteria. This PRD records product intent across those tasks.
- Software progress does not require the physical board. Hardware measurements, flashing and on-device acceptance require the relevant physical components.
- The laptop speech pipeline and deterministic test suite already exist. Bench diagnostics, initial face states, display touch polling, TTP223 tap/hold reporting and microphone/audio diagnostic paths also exist in the repository. Their presence does not mean the complete robot experience has passed hardware acceptance.
- A target latency bound and final Persian voice selection depend on the real-speech baseline and listening comparison. Do not invent a numeric target before those results exist.
- The exact electrical requirements of the purchased display and speaker, setup AP credentials policy, and persistent credential storage must be confirmed or decided during the linked implementation work.
- Fındıq code uses the MIT License. Dependencies and separately downloaded speech models have separate license terms. The Saba AI source is licensed CC BY-NC-SA 4.0 and is a reference, not a blanket grant to copy its code or assets.
