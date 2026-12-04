# Backend Instructions

The backend is organized as a modular monolith. Keep each capability cohesive and give it clear ownership. Current code is a local Pipecat voice worker. The FastAPI host and physical-device transport are planned integration points, not assumptions about the current runtime.

## Module Boundaries

- `domain` contains framework-independent concepts, invariants, and state transitions when a capability has meaningful domain rules.
- `application` coordinates use cases and depends on domain contracts and ports.
- `infrastructure` adapts Pipecat, local audio, speech models, language-model providers, storage, and hardware transports to application ports.
- `presentation` contains FastAPI routes, WebSocket handlers, CLI parsing, and external request/response mapping when those entry points are introduced.
- Keep the dependency direction inward. Domain code must not import FastAPI, Pipecat, provider SDKs, database clients, or device libraries.
- Do not create empty layers or generic abstractions in advance. Use the smallest structure that protects a real rule or boundary.

## Runtime Design

- Keep one deployable application until operational needs justify a separate process or service.
- Model conversation and device lifecycle transitions explicitly when behavior depends on state. Reject or safely ignore events that are invalid for the current state.
- Use explicit ports for replaceable model, audio, storage, and device capabilities. Keep vendor-specific settings inside their adapters.
- Keep query and command paths together for simple data. Split them only when their models or performance needs diverge.
- Emit events for meaningful transitions and asynchronous pipeline coordination. Start with in-process delivery. Add durable delivery only when restart-safe processing is required.
- Treat the current laptop prototype and the future ESP32 host connection as separate runtime adapters around shared application behavior.

## Python Changes

- Use type hints and descriptive English names. Keep functions and classes small enough to express one responsibility clearly.
- Parse and validate external input at the boundary. Do not pass framework request objects or provider response objects into domain behavior.
- Keep configuration at the composition boundary and avoid hidden global mutable state.
- Add or update tests for changed behavior when the task requests verification or when a regression risk requires it.
