# Display and touch wiring

[Hardware assembly](README.md) · [Board and power](board-and-power.md)

## TFT V1.1 header

With the back of the module facing you and the microSD socket at the bottom, read the 14-pin header down the left edge from `T_IRQ` to `VCC`. This is the orientation in the supplied photo. The order also matches the TJCTM24028-SPI V1.1 schematic in ST's application note. [ST AN5595, Figure 14](https://www.st.com.cn/resource/en/application_note/an5595-spc58xexspc58xgx-multimedia-card-via-spi-interface-stmicroelectronics.pdf#page=13)

| Label on LCD board | Connect to |
| --- | --- |
| `T_IRQ` | Leave unconnected; the firmware polls touch state over SPI |
| `T_DO` | `IO13` (GPIO13, SPI data into the UNO) |
| `T_DIN` | `IO11` (GPIO11, shared SPI data out) |
| `T_CS` | `IO8` (GPIO8, touchscreen chip-select) |
| `T_CLK` | `IO12` (GPIO12, shared SPI clock) |
| `SDO(MISO)` | `IO13` (GPIO13), optional for display readback after the shared-line check below |
| `LED` | The breakout's documented backlight supply or control |
| `SCK` | `IO12` (GPIO12, shared SPI clock) |
| `SDI(MOSI)` | `IO11` (GPIO11, shared SPI data out) |
| `DC` | `IO21` (GPIO21, data/command) |
| `RESET` | `IO9` (GPIO9, display reset) |
| `CS` | `IO10` (GPIO10, display chip-select) |
| `GND` | Common ground |
| `VCC` | The breakout's documented supply |

The separate pads on the right are `SD_SCK`, `SD_MISO`, `SD_MOSI`, and `SD_CS` from top to bottom. Leave them open for this assembly.

## ILI9341 display

The firmware project contains a first diagnostic image for the 240 × 320 panel. It draws red, green, and blue bars and a full-area border. Build it from `firmware/` with PlatformIO and select the `esp32-s3-uno` environment. Confirm rotation, color order, and the border on the physical panel before changing the display rotation used for touch calibration.

Check the state of the `J1` solder jumper shown in the photo and confirm the breakout's `VCC` and `LED` requirements before powering it. The controller datasheet covers the SPI interface. Use the breakout's documentation for its regulator and backlight wiring. [Ilitek ILI9341 datasheet](https://www.codevision.be/download/datasheets/ILI9341.pdf#page=63)

```mermaid
flowchart LR
    board["ESP32-S3 UNO"] -->|IO12 to SCK, IO11 to SDI| display["ILI9341 display"]
    board -->|IO10 to CS, IO21 to DC, IO9 to RESET| display
    display -.->|Optional SDO to IO13| board
    supply["Verified display supply"] -->|VCC| display
    backlight["Backlight supply or driver"] -->|LED| display
    ground["Common GND"] ---|GND| display
```

Check the backlight and show solid red, green, and blue screens plus a border. Verify color order, orientation, and the full 240 × 320 display area before adding touch.

## Touchscreen controller

The microphone button appears below the face label. To calibrate it for the first time, touch the uncalibrated face screen. To repeat calibration, stop the host session, open a serial terminal at 921600 baud and send `c`. Touch and release each of the three targets. Calibration is stored in NVS and can be repeated with `c`. After calibration, tap the button to toggle capture. The microphone setting persists after restart. Check the mapped button and verify that no microphone samples reach the host while muted on the actual device.

Tap the state label or briefly tap the TTP223 to start a conversation. Tap SETUP at the top right of the calibrated face screen or hold the TTP223 to open network setup. A start tap during a response cancels it. When no host is connected, the display shows `HOST OFFLINE`.

Identify the touch controller from its marking. Use the following SPI wiring when the controller and header match, as with an XPT2046 variant carrying these labels. [XPTEK XPT2046 datasheet](https://files.waveshare.com/upload/9/98/XPT2046-EN.pdf)

```mermaid
flowchart LR
    board["ESP32-S3 UNO"] -->|IO12 to T_CLK, IO11 to T_DIN, IO8 to T_CS| touch["Touchscreen controller"]
    touch -->|T_DO to IO13| board
```

The display and touch controller share the same FSPI instance, clock and data-out lines, with separate chip-selects and bus settings for each device. The PlatformIO configuration selects the FSPI port explicitly for the ESP32-S3 display driver. The touchscreen IRQ is left open because the firmware polls touch state over SPI and GPIO6 is used by the INMP441 data line. Start with `T_DO` as the only peripheral output on GPIO13. Connect TFT `SDO` to GPIO13 for display readback only after verifying that both outputs release the line when their corresponding device is deselected.

Set the display rotation before calibrating. Record raw touch coordinates at the four corners and the center. Check that the mapped coordinates match the drawn calibration targets. The state label is the on-screen start control.

The diagnostic firmware logs raw coordinates and TTP223 press, tap, hold, and release events over serial. Its initial high-level touch assumptions are provisional until checked against the installed breakout.

The firmware uses the Robot Face Engine eyes and adapts the mouth shapes from [ESP32-S3 AI Companion](https://github.com/jlamb001/esp32-ai-companion). Its MIT notice is in `firmware/src/face_engine/COMPANION_LICENSE`. The display uses rotation 2 (180 degrees from rotation 0) for both the face and the diagnostic. Three-point calibration maps raw touch readings to this orientation. Separate eye and mouth sprites avoid visible full-screen clearing. Speaking keeps the normal eye shape open while the mouth animates. The face occupies rows 0–219; rows 225–319 show the current English state label. A divider remains above the centered label. The TFT_eSPI build requires `LOAD_GLCD` for the label font when `USER_SETUP_LOADED` is set. The label updates only when the state changes. The existing Robot Face Engine animation helpers provide blinking and gaze movement. Use serial keys `i`, `l`, `p`, `s`, `m`, and `e` to preview idle, listening, processing, speaking, microphone-off and error, and `b` to blink. Press `d` for the display diagnostic, then any face-state key or `b` to resume. These keys remain available for local previews. During a USB voice session the host sends state changes automatically. Speaking motion is timed while audio is playing and does not follow individual phonemes. Replacing the state label with answer text remains future work.

The [firmware face preview](images/robot-face-preview.png) shows six 240 × 320 frames rendered using the display code with touch calibration enabled.

When checking host compatibility, test the reference 128 × 64 monochrome bitmap on the TFT. Answer text rendering, including Persian and right-to-left layout, remains future work. Full-resolution color images require a separate protocol decision. [Saba display protocol](https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/PROTOCOL.md#3-display-subsystem--full-screen-text-mode)

During a USB voice session, a host error displays `ERROR` for at least three seconds. Closing the host sends the board to `SLEEPING`. If the host disappears, the board sleeps after five seconds without a heartbeat. Starting a new session wakes the face. The `?` serial command reports the face state when microphone streaming is stopped.

On the LAN, the host sends `display.state` events to update the same face. A compatible peer can request `display.show_bitmap` with a 128 × 64 monochrome bitmap encoded as 1024 bytes in base64 or 2048 hexadecimal characters. Bits are read most significant first, row by row. The firmware scales the image to the TFT width. `timeout_ms` can restore the face automatically, and `display.clear_bitmap` restores it immediately. Bitmap content and Persian rendering still require an on-device check.

## TTP223 touch sensor

```mermaid
flowchart LR
    rail["Verified 3.3 V rail"] -->|VCC| sensor["TTP223 breakout"]
    ground["Common GND"] ---|GND| sensor
    sensor -->|OUT| input["UNO IO7 / GPIO7"]
```

Connect `VCC` to the verified 3.3 V rail, `GND` to common ground, and `OUT` to `IO7` (GPIO7). Use direct output mode so the signal follows the finger throughout a press. Check the module's polarity and jumper settings, then measure or log the output at rest, during a tap, while held, and after release. Test again with the sensor mounted behind its intended enclosure surface. [Tontek TTP223 specifications](https://www.tontek.com.tw/product/product2?idx=243&lang=en)


## Touch reactions

Tap SETUP on the calibrated face screen to open network setup, or hold the TTP223 for 700 ms to open or exit it. First boot without saved settings also opens setup. Join the displayed temporary network and open the displayed address on a phone. After successful Wi-Fi association, settings are saved even when the laptop is offline. Verify failed credentials, retained settings after a power cycle and sensor holds on the actual device before accepting the setup flow. Starting USB voice input exits setup.

Connect the XPT2046 touch pins as listed above. Flash the current firmware before using touch reactions. During a USB voice session, the host receives touch samples alongside microphone audio and plays ElevenLabs Sound Effects through the laptop speaker. A double tap within 450 ms produces an ouch-like exclamation, rubbing produces a gentle hum, a hold produces a sustained curious hum, and a single tap produces a short curious vocal chirp. The face blinks on contact. Resistive touch measures one contact at a time, so double taps mean successive taps.

Test without starting the voice service using `python -m backend.main --touch-test COM6` from the project environment. Use the actual port and close other serial applications first. Add `--output-device INDEX` to select a host speaker. Touch thresholds use raw coordinates and may need adjustment for the installed panel. The separate raw microphone monitor does not report touch.


ElevenLabs generates each reaction on first use with `ELEVENLABS_API_KEY` and stores the result in the ignored `.local/touch-sounds` directory. The first reaction can take several seconds and uses API credits. Subsequent touches reuse the cached audio. Edit `PROMPTS` in `backend/modules/voice_agent/infrastructure/touch_sound.py` to change the character sounds. Changing a prompt generates a new cache entry.

To generate all four sounds before testing, run `python -m backend.main --prepare-touch-sounds` from the project environment. This uses credits for missing sounds. API errors are reported in the host log. The host needs network access and a key with Sound Effects permission and available credits.


Offline voice previews can be generated with the installed Piper English Amy model using `python scripts/generate_touch_sounds.py`. The script writes `local-double_tap.wav`, `local-pet.wav`, `local-tap.wav`, `local-hold.wav`, and `local-laugh.wav` under `.local/touch-sounds`. The first four are played in preference to ElevenLabs effects. The laugh is a preview and has no assigned gesture. These voices are locally synthesized and differ from the Realtime voice. Remove or rename a local WAV to use the ElevenLabs path for that gesture.
