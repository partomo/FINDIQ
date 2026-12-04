# Fındıq Context

This glossary defines the product concepts shared by the laptop voice assistant and the planned physical robot.

## Voice Interaction

**Wake phrase**: A spoken phrase that opens a listening window for a new conversation turn.
_Avoid_: Activation keyword, trigger phrase

**Listening window**: The period in which Fındıq accepts speech for a turn. It can open after a wake phrase, a touch, a completed response, or a recoverable error.
_Avoid_: Session timeout, unless referring to the lifetime of the whole conversation

**Turn**: One user utterance and the assistant response generated for it.
_Avoid_: Request, when referring to the complete spoken exchange

## Runtime and Device

**Host**: The computer that runs the voice pipeline and coordinates the robot connection.
_Avoid_: Server, when the runtime may be a laptop, home computer, or Android device

**Robot device**: The ESP32-S3-based physical Fındıq unit and its connected audio, display, and touch hardware.
_Avoid_: Client, when referring to the physical unit

**Audio pipeline**: The ordered processing path that detects speech, transcribes it, obtains a response, synthesizes speech, and plays it.
_Avoid_: AI model, which refers to one model within the pipeline

**Conversation state**: The current interaction phase, such as idle, listening, processing, or speaking.
_Avoid_: Pipeline state, when referring to user-visible interaction behavior
