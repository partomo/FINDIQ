# Hardware assembly

Bring up the first physical Fındıq on the bench before mounting it in an enclosure. The ESP32-S3 UNO connects to the microphone, amplifier, display, and touch inputs. The laptop runs the voice pipeline.

## Parts

| Role | Saba AI reference | Fındıq |
| --- | --- | --- |
| Board | ESP32-S3 SuperMini | ESP32-S3 UNO with an `ESP32-S3-WROOM` module marked `N16R8`. Nominal capacity is 16 MB of flash and 8 MB of PSRAM. |
| Microphone | INMP441 digital microphone over I²S | INMP441 digital microphone over I²S. |
| Display | Monochrome SSD1306 over I²C | 2.8-inch TJCTM24028 V1.1 color display with an ILI9341 controller, a 240 × 320 resolution, and an SPI interface. |
| Touch | TTP223 | One TTP223 sensor and the touch panel on the TJCTM24028 display. |
| Audio output | MAX98357A I²S amplifier and built-in speaker | MAX98357A mono I²S amplifier and a built-in speaker with a known impedance and power rating. |

Have a USB data cable, a multimeter, and jumper wires on the bench. Use a regulated peripheral supply if the amplifier and backlight exceed the board's available current. Bluetooth speaker playback was considered for the software prototype. [Saba hardware reference](https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/HARDWARE.md)

## Connection overview

![Fındıq wiring overview with the ESP32-S3 UNO and its display, microphone, amplifier, speaker, and touch sensor](images/wiring-overview.svg)

The drawing shows the UNO with USB at the top and the TFT V1.1 from the back, matching the supplied photos. Check the [UNO GPIO assignments](board-and-power.md#identify-the-board-and-plan-the-wiring) and the [TFT header order](display-and-touch.md#tft-v11-header) against the printed labels before wiring.

## Assembly order

1. [Identify the board, plan the GPIO assignments, and verify power](board-and-power.md).
2. [Connect and check the display, touchscreen, and TTP223](display-and-touch.md).
3. [Connect and check the microphone, amplifier, and speaker](audio.md).
4. With all modules connected, check that the board boots reliably and stays connected to Wi-Fi while the display updates and the speaker plays. Check the microphone again with Wi-Fi and the display active.
5. After the host and device software are available, verify a spoken turn, a touch cancellation, and recovery after disconnecting and reconnecting the host. See the [physical robot integration plan](../../README.md#physical-robot-integration).

Use the wiring tables at the bench and record any changes to the GPIO assignments with the test results. Confirm the GPIO assignments, display and touch revisions, and speaker rating on the physical parts.

## Mount the tested assembly

- Mount the board and breakouts on insulated standoffs and leave the USB port accessible.
- Keep the front panel clear of the active display area. Put the TTP223 behind its intended nonconductive touch surface and check that taps and holds still register.
- Secure the speaker, leave its sound outlet and the microphone opening clear, and secure the wires so they cannot pull on the connectors.
- Repeat the display, touch, audio, and Wi-Fi checks with the enclosure closed.
