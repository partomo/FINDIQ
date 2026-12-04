# Board and power

[Hardware assembly](README.md)

## Identify the board and plan the wiring

1. Read the revision on the UNO board and the marking on the metal module. On the ESP32-S3-WROOM-1, `N16R8` denotes 16 MB of flash and 8 MB of PSRAM. The marking identifies the module. Use the UNO board's own schematic or pinout to identify its headers. [Espressif ESP32-S3-WROOM-1 datasheet](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf#page=3)
2. Match each header label to a GPIO number. If documentation is unavailable for your revision, verify ambiguous connections against module pads with a continuity meter while the board is unpowered.
3. Use a free ADC1 GPIO for the microphone. ESP32-S3 ADC1 uses GPIO1–GPIO10. Reserve the strapping pins GPIO0, GPIO3, GPIO45, and GPIO46. Reserve the memory interface GPIO26–GPIO37 on this octal-PSRAM build. Keep GPIO19 and GPIO20 available when using native USB. Check for additional assignments on the carrier board, such as a serial console or an onboard LED. [Espressif GPIO reference](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/gpio.html)
4. Record the board revision and fill in the assignments before wiring the modules. Enter the header label alongside the GPIO so the same map is usable for wiring and firmware configuration.

| Peripheral | Signals to assign | Header label and GPIO |
| --- | --- | --- |
| MAX9814 | `OUT` to an ADC1 input | |
| MAX98357A | I²S `BCLK`, `LRCLK`, and data out from the ESP32-S3 | |
| TFT | SPI `SCK`, `MOSI`, optional `MISO`, `CS`, `DC`, and `RESET` | |
| Touchscreen controller | SPI `T_CLK`, `T_DIN`, `T_DO`, `T_CS`, and optional `T_IRQ` | |
| TTP223 | Digital `OUT` | |

## Check power before installing modules

```mermaid
flowchart LR
    rail["Verified 3.3 V rail"] -->|VDD / VCC| microphone["MAX9814"]
    rail -->|VCC| sensor["TTP223"]
    displaySupply["Verified display supply"] -->|VCC| display["TFT module"]
    backlight["Backlight supply or driver"] -->|LED| display
    amplifierSupply["Verified amplifier supply"] -->|VIN| amplifier["MAX98357A"]
    ground["ESP32-S3 GND"] ---|Ground return| moduleGrounds["Peripheral GND pins"]
```

1. Power the bare board from its documented USB power port. Confirm that the board boots and that its 3.3 V rail measures correctly against ground.
2. Disconnect power before adding or rewiring each module. Connect every module's signal ground to the ESP32-S3 ground. Use 3.3 V logic at the ESP32-S3 pins. Check each breakout's supply and logic requirements separately, especially the TFT backlight and its `VCC` input.
3. Verify that the supply can support Wi-Fi, display backlight, and speaker playback together. If the amplifier uses a separate regulated supply, connect its ground to the ESP32-S3 ground and feed the amplifier from that supply. Use the UNO board's documentation before combining board USB power with any external feed to its power headers.
4. Check for reversed power and ground or a short between them before reconnecting power. Add one module at a time and verify the corresponding rail under load. If the ESP32-S3 resets during playback, check for supply voltage drop at the amplifier and the board.
5. During the board bring-up, compare the detected flash and PSRAM sizes with the module marking.
