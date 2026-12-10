# Microphone and speaker wiring

[Hardware assembly](README.md) · [Board and power](board-and-power.md)

## MAX9814 analog microphone

The firmware diagnostic samples GPIO4 at 16 kHz, estimates and subtracts each DMA block's DC offset, and reports RMS and peak levels over serial. The capture output is centered PCM16 in memory for future WebSocket framing. Send `t` over serial to play a quiet 440 Hz tone through the MAX98357A. Confirm gain, clipping, channel routing, and output level with the physical modules before streaming or increasing tone amplitude.

```mermaid
flowchart LR
    rail["Verified 3.3 V rail"] -->|VDD / VCC| microphone["MAX9814 breakout"]
    ground["Common GND"] ---|GND| microphone
    microphone -->|OUT| adc["UNO IO4 / GPIO4 · ADC1"]
```

| Breakout pin | Connect to |
| --- | --- |
| `VDD` / `VCC` | The 3.3 V rail after confirming the breakout's supply range |
| `GND` | Common ground |
| `OUT` | `IO4` (GPIO4, ADC1_CH3) |

Start with the breakout's factory gain and attack/release settings. Keep the analog lead short and away from the amplifier's speaker leads. With the speaker quiet, check the idle DC bias, then inspect the signal during speech. The ADC input range and attenuation must accommodate the measured peaks without clipping. A breakout built like Adafruit's MAX9814 board has an output centered around 1.25 V and can swing about 2 V peak to peak. Verify the behavior of the breakout in hand. [Analog Devices MAX9814 datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX9814.pdf) · [Adafruit MAX9814 breakout specifications](https://learn.adafruit.com/adafruit-agc-electret-microphone-amplifier-max9814)

For the capture check, inspect ADC samples in quiet and while speaking. Center the captured signal by removing the DC offset and verify that the resulting audio is intelligible. The robot's integration target is 16 kHz mono signed 16-bit little-endian PCM. Repeat the check with Wi-Fi active. [Espressif ADC continuous mode](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/adc_continuous.html)

## INMP441 USB microphone monitor

For a bench monitor with an INMP441, the firmware can stream live PCM over the board's USB serial connection. The host plays the microphone signal through its selected output device. This monitor bypasses speech recognition and response generation; it is intended to confirm microphone capture and the laptop playback path.

| INMP441 pin | Connect to |
| --- | --- |
| `VDD` | ESP32-S3 `3V3` |
| `GND` | Common ground |
| `SCK` / `BCLK` | `IO4` (GPIO4) |
| `WS` / `LRCLK` | `IO5` (GPIO5) |
| `SD` | `IO6` (GPIO6) |
| `L/R` | `GND` for the left channel |

Keep the microphone supply at 3.3 V. With only this microphone connected, GPIO6 is available; it is also assigned to the optional touchscreen interrupt in the current board map. Disconnect or remap that signal before using both peripherals together.

Build and upload this standalone test firmware with PlatformIO, then run the host monitor from the repository root. Replace `COM8` if Windows assigned a different port. Close Arduino Serial Monitor first so it does not hold the port open.

```powershell
python -m platformio run -d firmware/inmp441_monitor -t upload --upload-port COM8
.\.venv\Scripts\python.exe -m backend.main --serial-monitor COM8
```

The host monitor plays 16 kHz mono PCM through the default laptop speaker. Press `Ctrl+C` to stop. If needed, choose another host output using `--output-device` after listing devices with `python -m backend.main --list-devices`.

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
