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

### USB voice and display integration

Upload the full `esp32-s3-uno` firmware. Close Serial Monitor before starting the host so it can own the USB port. The host sends English state labels to the face display while receiving microphone PCM. Add `--robot-speaker` to play replies through the connected MAX98357A; without it, replies play on the laptop.

```powershell
python -m platformio run -d firmware -e esp32-s3-uno -t upload --upload-port COM6
.\.venv\Scripts\python.exe -m backend.main --serial-input COM6 --robot-speaker --always-listen
```

The default profile uses local speech models and Ollama. Prepare the required models and start Ollama first. Remove `--always-listen` to require the wake phrase. To use the configured cloud voice agent, add `--profile elevenlabs-realtime` instead of `--always-listen`. This streams microphone audio to ElevenLabs and requires its API key. Press `Ctrl+C` to stop. Change `COM6` if the board uses another port.

The board receives 16 kHz mono PCM in `v` packets with a two-byte little-endian length and at most 640 payload bytes. Single-byte commands select face states, and `z` clears queued speaker audio on interruption. Microphone PCM remains an unframed stream while monitoring is active. Touch events are not forwarded in this mode. Mouth movement is timed during the speaking state and does not follow individual phonemes.

The standard pipeline suppresses microphone input during playback. Realtime uses the output signal as an echo-cancellation reference and supports barge-in. Echo performance depends on volume and the physical assembly. Start at low amplifier gain and check for feedback.

For smoother replies when speaker feedback interrupts Realtime, add `--no-barge-in`. This sends silence to the service during playback and for 250 ms afterward. Wait for the reply to finish before speaking again.

For a raw microphone-to-laptop-speaker check, use `--serial-monitor COM6`.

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

With the full firmware running and the host voice session stopped, send `t` over serial at 921600 baud to play a two-second 440 Hz tone on both I²S channels. Startup reports `Speaker I2S ready` after driver and pin initialization. This confirms software initialization only. Audible output also requires a powered amplifier and a connected speaker.

Send `u` to play the same tone and count observed GPIO level transitions on BCLK, LRCLK and data. Nonzero counts show activity at the ESP32 pins. They do not verify signal timing, wiring at the amplifier or speaker output. Run this command with USB microphone streaming stopped so its text report does not enter the PCM stream.
