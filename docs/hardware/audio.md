# Microphone and speaker wiring

[Hardware assembly](README.md) · [Board and power](board-and-power.md)

## INMP441 digital microphone

The firmware reads the INMP441 as a standard I²S master receiver at 16 kHz with 32-bit slots. It converts the left-channel samples to mono signed 16-bit little-endian PCM and reports RMS and peak levels over serial. The microphone supply must be 3.3 V; do not connect it to 5 V.

```mermaid
flowchart LR
    rail["ESP32-S3 3V3"] -->|VDD| microphone["INMP441"]
    ground["Common GND"] ---|GND| microphone
    board["ESP32-S3 UNO"] -->|IO4 · GPIO4| microphone
    board -->|IO5 · GPIO5| microphone
    microphone -->|SD to IO6 · GPIO6| board
```

| INMP441 pin | Connect to |
| --- | --- |
| `VDD` | ESP32-S3 `3V3` |
| `GND` | Common ground |
| `SCK` / `BCLK` | `IO4` (GPIO4) |
| `WS` / `LRCLK` | `IO5` (GPIO5) |
| `SD` | `IO6` (GPIO6) |
| `L/R` | `GND` to select the left channel |

GPIO6 carries INMP441 data. Leave the touchscreen `T_IRQ` pin unconnected; the firmware polls the XPT2046 over SPI so the touchscreen and microphone can operate together.

### USB microphone input to the voice agent

Upload the audio-only firmware and run the host voice pipeline with the board microphone as input. AI replies use the configured speech synthesis provider and play through the selected laptop speaker. By default, the voice agent waits for its wake phrase; pass `--always-listen` for a bench conversation without the wake phrase. Close Arduino Serial Monitor before starting so it releases the board's port.

```powershell
python -m platformio run -e esp32-s3-audio-monitor -t upload --upload-port COM8
.\.venv\Scripts\python.exe -m backend.main --serial-input COM8 --profile gemini
```

Replace `COM8` if Windows assigned a different port. This example selects the configured Gemini language model with local Whisper and Piper speech. Remove `--profile gemini` to use the default local Ollama model. By default, the voice agent waits for its wake phrase; pass `--always-listen` only when intentionally testing without one. Choose another output with `--output-device` after listing devices with `python -m backend.main --list-devices`. Press `Ctrl+C` to stop.

The standard laptop pipeline drops microphone frames while the selected laptop speaker is playing a reply. ElevenLabs Realtime instead applies WebRTC acoustic echo cancellation to the INMP441 stream using the laptop speaker audio as a reference, then leaves the microphone open for barge-in. Speak naturally over a response to interrupt it. Echo cancellation depends on room acoustics, speaker volume, and USB audio timing; use headphones or lower speaker volume if the model reacts to residual speaker echo.

For a raw microphone-to-speaker check that bypasses speech recognition and response generation, use the separate `--serial-monitor COM8` diagnostic mode.

## MAX98357A amplifier and speaker

Confirm the `MAX98357A` marking for standard I²S. Record the speaker model, impedance, and power rating from its label and verify that the speaker suits the chosen amplifier supply and expected output. Saba's reference circuit uses a 4 Ω, 3 W speaker. The MAX98357A datasheet lists 3.2 W into 4 Ω at 5 V and 10% THD+N. Keep playback within the actual speaker's rating. [Analog Devices MAX98357A datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357A-MAX98357B.pdf#page=5) · [Saba speaker circuit](https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/HARDWARE.md#43-audio-amplifier-interface-max98357a-i2s1-tx)

```mermaid
flowchart LR
    board["ESP32-S3 UNO"] -->|IO14 to BCLK| amplifier["MAX98357A breakout"]
    board -->|IO17 to LRCLK| amplifier
    board -->|IO18 to DIN| amplifier
    supply["Verified amplifier supply"] -->|VIN| amplifier
    ground["Common GND"] ---|GND| amplifier
    amplifier ---|SPK+| speaker["Speaker"]
    amplifier ---|SPK−| speaker
```

| Breakout pin | Connect to |
| --- | --- |
| `VIN`, `GND` | The verified regulated amplifier supply and common ground |
| `BCLK` / `BCK` | `IO14` (GPIO14, I²S bit clock) |
| `LRC` / `LRCLK` / `WS` | `IO17` (GPIO17, I²S word select) |
| `DIN` | `IO18` (GPIO18, I²S data out from the UNO) |
| `SPK+`, `SPK-` | The two speaker leads, one per output. The speaker connects across the output pair. |

Check the breakout's `SD` or `MODE` and `GAIN` defaults before changing them. Play a short test tone at low volume and confirm that the selected I²S channel reaches the speaker. If the speaker is silent, check power, shutdown mode, the selected channel, and the three I²S signals. Repeat with the display on and Wi-Fi active, then check in the robot software that playback stays out of the conversation input.
