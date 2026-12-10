# ADR 0005: Use the INMP441 digital microphone

## Status

Accepted

## Context

The host and robot audio path uses 16 kHz mono signed 16-bit PCM. The previous firmware captured an analog MAX9814 signal through the ESP32-S3 ADC. The available microphone is an INMP441 digital I²S module, so the analog capture path cannot read the selected hardware.

## Decision

Replace the selected MAX9814 with the INMP441. The ESP32-S3 is the I²S master receiver, captures the microphone's left channel at 16 kHz using 32-bit I²S slots, and converts samples to signed 16-bit PCM at the firmware boundary. Use GPIO4 for BCLK, GPIO5 for WS, GPIO6 for data, and tie L/R to ground. Power the microphone from 3.3 V.

The USB serial monitor forwards this PCM to the host speaker for bench validation. It remains a diagnostic mode and does not replace the network robot conversation transport.

## Consequences

- The analog ADC configuration and MAX9814 wiring are removed from the selected firmware and hardware documentation.
- GPIO6 is shared with the optional touchscreen interrupt assignment. The touch signal must be remapped or disconnected while the INMP441 is connected unless the board wiring provides a verified alternative.
- The MAX98357A speaker output path remains a separate I²S interface on GPIO14, GPIO17, and GPIO18.
- The audio capture hardware path now depends on I²S configuration and slot alignment rather than ADC bias and attenuation.
