# Board and power

[Hardware assembly](README.md)

## Identify the board and plan the wiring

1. Read the revision on the UNO board and the marking on the metal module. On the ESP32-S3-WROOM-1, `N16R8` denotes 16 MB of flash and 8 MB of PSRAM. The marking identifies the module. Use the UNO board's own schematic or pinout to identify its headers. [Espressif ESP32-S3-WROOM-1 datasheet](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf#page=3)
2. Orient the board with USB at the top, as shown in the [wiring drawing](README.md#connection-overview). Read the `IO` labels on the outer headers. If a label is ambiguous, verify the connection with a continuity meter while the board is unpowered.
3. Use GPIO4 for the MAX9814 analog output or for INMP441 BCLK with GPIO5 as WS and GPIO6 as data. Leave GPIO0, GPIO3, GPIO45, and GPIO46 available for strapping and GPIO26–GPIO37 for flash and octal PSRAM. The map also leaves GPIO19 and GPIO20 available for native USB. [Espressif GPIO reference](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/gpio.html)

The assignments below use labels visible in the supplied board views. Verify the wiring and signals during bench bring-up.

| Peripheral | Signal | UNO header label and GPIO |
| --- | --- | --- |
| MAX9814 | `OUT` | `IO4` (GPIO4, ADC1_CH3) |
| INMP441 monitor | `SCK` / `BCLK` | `IO4` (GPIO4) |
| INMP441 monitor | `WS` / `LRCLK` | `IO5` (GPIO5) |
| INMP441 monitor | `SD` | `IO6` (GPIO6) |
| TTP223 | `OUT` | `IO7` (GPIO7) |
| TFT and touchscreen | `SCK` / `T_CLK` | `IO12` (GPIO12) |
| TFT and touchscreen | `SDI` / `T_DIN` | `IO11` (GPIO11) |
| Touchscreen and optional TFT readback | `T_DO` / optional `SDO` | `IO13` (GPIO13) |
| TFT | `CS` | `IO10` (GPIO10) |
| TFT | `DC` | `IO21` (GPIO21) |
| TFT | `RESET` / `RST` | `IO9` (GPIO9) |
| Touchscreen | `T_CS` | `IO8` (GPIO8) |
| Touchscreen | `T_IRQ` (optional) | `IO6` (GPIO6) |
| MAX98357A | `BCLK` / `BCK` | `IO14` (GPIO14) |
| MAX98357A | `LRC` / `LRCLK` / `WS` | `IO17` (GPIO17) |
| MAX98357A | `DIN` | `IO18` (GPIO18) |

The MAX9814 and INMP441 entries are alternate microphone setups. Do not connect both microphones to GPIO4 at the same time. The INMP441 data line shares GPIO6 with the optional touchscreen interrupt, so remap or disconnect that interrupt when using both peripherals.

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

## Bench observations

On 2026-12-07, the connected board was identified over its USB-to-serial interface using `esptool` without writing to flash. The chip reported ESP32-S3 revision 0.2, 16 MB detected flash, 8 MB embedded PSRAM, and a 3.3 V flash-voltage eFuse setting. This confirms the detected memory capacities, but does not confirm the UNO board revision or the module's printed marking.

A source review on the same date found the firmware uses GPIO4, GPIO6–GPIO14, GPIO17, GPIO18, and GPIO21, matching the assignments in this guide. It does not assign strapping GPIO0, GPIO3, GPIO45, or GPIO46; GPIO26–GPIO37 reserved for flash or octal PSRAM; or native USB GPIO19 and GPIO20. This is a chip-level pin conflict check against the [Espressif ESP32-S3 GPIO reference](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-reference/peripherals/gpio.html), not an electrical continuity check of the UNO headers.

The UNO revision and outer-header orientation still need visual confirmation. Measure the board's 3.3 V rail against GND with a multimeter before connecting peripherals. The TFT `J1`, `VCC`, and `LED` requirements and the speaker label and amplifier supply also remain to be checked on the actual parts. Record those observations here before treating the pin and power map as bench-verified.
