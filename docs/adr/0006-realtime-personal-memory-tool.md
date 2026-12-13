# ADR 0006: Expose laptop personal memory to Realtime through a tool

## Status

Accepted

## Context

ADR 0003 keeps validated personal facts and short notes in the laptop-owned SQLite store and avoids sending them in ordinary language-model prompts. ADR 0004 introduced ElevenLabs Realtime as a separate speech-to-speech path that did not use personal memory. The owner now wants to save and recall the same memory by voice in Realtime while keeping ElevenLabs' native spoken responses.

ElevenLabs Realtime v1 Max supports tool calls for lookups and actions. Realtime v1 Mini is optimized for fast conversation and is not the selected model for reliable memory tool use.

## Decision

Expose the existing `PersonalMemoryAssistant` as one Realtime tool. The assistant remains the authority for supported fields, validation, explicit writes, pending confirmation, recall and deletion. The tool passes recognized user requests to this application capability and returns its bounded reply to the Realtime model, which speaks that reply using its native audio output. The Realtime prompt requires a silent tool lookup before answering questions about the user's own saved facts or notes, including casual questions such as “What is my name?” and “اسم من چیه؟”. It explicitly excludes general questions, word meanings, definitions, translations and unrelated facts, and says not to mention memory for these. For fact recall, the host suppresses generated audio until the tool result arrives and returns only the stored value to the model for speech. The model must not narrate or repeat it. Do not put stored values into ordinary system prompts or unrelated turns.

Keep all persistent data in the existing local SQLite database and use the existing configurable `--memory-path`. Personal memory remains laptop-only and unavailable through the unauthenticated robot connection. Use `eleven_realtime_v1_max` by default and reject a non-Max Realtime model while personal memory is enabled.

## Consequences

- Personal memory commands work in both the standard laptop pipeline and Realtime, with the same domain validation and confirmation rules.
- Realtime continues to use ElevenLabs for speech recognition, response generation and synthesis; no separate TTS path is introduced.
- Microphone audio already goes to ElevenLabs during Realtime. For a recognized memory interaction, the tool result containing only the relevant reply or save proposal is also returned to the hosted Realtime model so it can speak it. Users must treat these values as shared with the configured cloud provider for that turn.
- Realtime v1 Max has higher token rates than Mini. The model can be changed through `ELEVENLABS_REALTIME_MODEL`, but Realtime personal memory requires Max.
- The SQLite database remains local storage, not a secrets vault or transcript archive.
