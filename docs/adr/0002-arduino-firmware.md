# ADR 0002: Use Arduino through PlatformIO for the first robot firmware

## Status

Accepted

## Context

The robot uses an ESP32-S3 UNO. The repository has no firmware project yet. Initial work needs display, touch, audio, Wi-Fi, and WebSocket drivers while retaining host-testable behavior in the Python application.

## Decision

Use the Arduino framework managed by PlatformIO for the first firmware. Keep device drivers and board entry points in `firmware/`. Keep turn rules and voice services in the Python host.

## Consequences

PlatformIO provides a reproducible board environment and library versions. Hardware-facing code can be flashed and bench-checked when the board is available. Pin assignments remain subject to the documented bench verification.
