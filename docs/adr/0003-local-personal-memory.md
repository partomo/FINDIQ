# ADR 0003: Keep personal memory in a laptop-local SQLite store

## Status

Accepted. The Realtime provider-sharing exception is defined in [ADR 0006](0006-realtime-personal-memory-tool.md).

## Context

The laptop assistant needs a small set of personal facts and owner-written notes that survive a host restart. Conversation context and its rolling summary are transient, and the robot connection does not identify or authorize an owner. Sending saved personal values with ordinary conversation prompts would also expose them to the selected language-model provider.

## Decision

Add a `personal_memory` capability that owns one SQLite database on the laptop. Store only validated supported profile fields and notes explicitly saved by the owner or accepted through a separate one-turn confirmation. Handle recognized save, recall, replacement, forget, and note operations with local application logic and the selected speech-synthesis provider. In the standard pipeline, do not send memory operations or stored values to the language-model provider. Realtime's explicit tool result may be sent to ElevenLabs when the owner requests a memory operation, as defined in ADR 0006. Do not expose this capability through the unauthenticated robot connection. When cloud TTS is selected, the rendered reply text, which may contain a recalled value, is sent to that TTS provider.

Conversation context and its rolling summary stay in RAM and reset when the host restarts. The SQLite database is not a transcript archive or a secrets vault. Its path is configurable so the owner can select the file location.

## Consequences

The feature persists across host runs without introducing a database service or adding user data to conversation prompts. SQLite writes and schema changes belong to `personal_memory`. A lost or deleted database loses saved facts and notes. Local file access is controlled by the operating system; this decision does not add encryption or protect against another person who can read the laptop account's files. Reusing the feature for robot clients requires an authenticated user and an explicit authorization design first.
