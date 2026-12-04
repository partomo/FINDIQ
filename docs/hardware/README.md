# Hardware assembly

Bring up the first physical Fındıq on the bench before mounting it in an enclosure. The ESP32-S3 UNO connects to the microphone, amplifier, display, and touch inputs. The laptop runs the voice pipeline.

## Parts

| Role | Saba AI reference | Fındıq |
| --- | --- | --- |
| Board | ESP32-S3 SuperMini | ESP32-S3 UNO with an `ESP32-S3-WROOM` module marked `N16R8`. Nominal capacity is 16 MB of flash and 8 MB of PSRAM. |
| Microphone | INMP441 digital microphone over I²S | MAX9814 analog microphone breakout. |
| Display | Monochrome SSD1306 over I²C | 2.8-inch TJCTM24028 color display with an ILI9341 controller, a 240 × 320 resolution, and an SPI interface. |
| Touch | TTP223 | One TTP223 sensor and the touch panel on the TJCTM24028 display. |
| Audio output | MAX98357A I²S amplifier and built-in speaker | MAX98357A mono I²S amplifier and a built-in speaker with a known impedance and power rating. |

Have a USB data cable, a multimeter, and jumper wires on the bench. Use a regulated peripheral supply if the amplifier and backlight exceed the board's available current. Bluetooth speaker playback was considered for the software prototype. [Saba hardware reference](https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/HARDWARE.md)

## Connection overview

```mermaid
flowchart LR
    microphone["MAX9814 microphone"] -->|Analog audio| board["ESP32-S3 UNO"]
    sensor["TTP223 sensor"] -->|Digital touch signal| board
    board -->|SPI display signals| display["ILI9341 display"]
    board <-->|SPI touch signals| touch["Touchscreen controller"]
    board -->|I2S audio| amplifier["MAX98357A amplifier"]
    amplifier ---|Two speaker leads| speaker["Speaker"]
```

## Assembly order

1. [Identify the board, plan the GPIO assignments, and verify power](board-and-power.md).
2. [Connect and check the display, touchscreen, and TTP223](display-and-touch.md).
3. [Connect and check the microphone, amplifier, and speaker](audio.md).
4. With all modules connected, check that the board boots reliably and stays connected to Wi-Fi while the display updates and the speaker plays. Check the microphone again with Wi-Fi and the display active.
5. After the host and device software are available, verify a spoken turn, a touch cancellation, and recovery after disconnecting and reconnecting the host. See the [physical robot integration plan](../../README.md#physical-robot-integration).

Use the wiring tables to match each peripheral signal to a verified header pin on your board revision. Keep a copy of the completed pin map with the bench results. The GPIO assignments, display and touch revisions, and speaker rating need to be confirmed on the physical parts.

## Mount the tested assembly

- Mount the board and breakouts on insulated standoffs and leave the USB port accessible.
- Keep the front panel clear of the active display area. Put the TTP223 behind its intended nonconductive touch surface and check that taps and holds still register.
- Secure the speaker, leave its sound outlet and the microphone opening clear, and secure the wires so they cannot pull on the connectors.
- Repeat the display, touch, audio, and Wi-Fi checks with the enclosure closed.
