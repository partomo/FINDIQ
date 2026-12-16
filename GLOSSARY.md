# Fındıq Context

This glossary defines the product concepts shared by the laptop voice assistant and the planned physical robot.

## Voice Interaction

**Wake phrase**: A spoken phrase that opens a listening window for a new conversation turn.
_Avoid_: Activation keyword, trigger phrase

**Listening window**: The period in which Fındıq accepts speech for a turn. It can open after a wake phrase, a touch, a completed response, or a recoverable error.
_Avoid_: Session timeout, unless referring to the lifetime of the whole conversation

**Turn**: One user utterance and the assistant response generated for it.
_Avoid_: Request, when referring to the complete spoken exchange

**Barge-in**: A user starting a new utterance while Fındıq is speaking, causing the current response to stop and the new turn to be handled.
_Avoid_: Interruption, when referring to a user utterance rather than a pipeline cancellation event

**Conversation summary**: A compact representation of older turns kept in host memory to preserve useful context during a long running session.
_Avoid_: Personal memory, which refers to information the owner explicitly chooses to keep between host runs

**Realtime voice mode**: An optional cloud conversation path that streams laptop or robot microphone audio through the host to an end-to-end voice model, which recognizes speech, manages turns, generates and speaks a reply, and can call explicitly enabled host tools such as personal memory.
_Avoid_: Voice changer, which transforms an existing recording into another voice

**Personal memory**: A supported fact or short note the owner explicitly chooses to keep on the laptop between host runs.
_Avoid_: Conversation context or conversation summary, which exist only for the current host run

**Saved fact**: A validated profile value stored under a supported field such as name, birthday, field of study, or pet names.
_Avoid_: Note, which is a short free-form text saved separately from profile fields

**Personal note**: A short, owner-written text saved in personal memory, with a 120-character limit.
_Avoid_: Conversation transcript, which Fındıq does not archive

## Runtime and Device

**Host**: The computer that runs the voice pipeline and coordinates the robot connection.
_Avoid_: Server, when the runtime may be a laptop, home computer, or Android device

**Robot device**: The ESP32-S3-based physical Fındıq unit and its connected audio, display, and touch hardware.
_Avoid_: Client, when referring to the physical unit

**Audio pipeline**: The ordered processing path that detects speech, transcribes it, obtains a response, synthesizes speech, and plays it.
_Avoid_: AI model, which refers to one model within the pipeline

**Conversation state**: The current interaction phase, such as idle, listening, processing, or speaking.
_Avoid_: Pipeline state, when referring to user-visible interaction behavior
