# Display and touch wiring

[Hardware assembly](README.md) · [Board and power](board-and-power.md)

## ILI9341 display

Match the labels below to the TJCTM24028 module in hand. Confirm its `VCC` and `LED` supply requirements from the breakout documentation or schematic. The controller datasheet describes the SPI interface. The breakout determines how its regulator, logic pins, and backlight are wired. [Ilitek ILI9341 datasheet](https://www.codevision.be/download/datasheets/ILI9341.pdf#page=63)

The `T_*` header pins lead to the touch controller. The `SD_*` pins are for the SD card and can stay disconnected for this assembly.

```mermaid
flowchart LR
    board["ESP32-S3 UNO"] -->|SCK, SDI / MOSI| display["ILI9341 display"]
    board -->|CS, DC, RESET| display
    display -.->|Optional SDO / MISO| board
    supply["Verified display supply"] -->|VCC| display
    backlight["Backlight supply or driver"] -->|LED| display
    ground["Common GND"] ---|GND| display
```

| Module pin | Connect to |
| --- | --- |
| `VCC`, `GND` | The documented breakout supply and common ground |
| `SCK` | ESP32-S3 SPI clock |
| `SDI` / `MOSI` | ESP32-S3 SPI data out |
| `SDO` / `MISO` | ESP32-S3 SPI data in if the display driver needs reads |
| `CS` | A dedicated display chip-select output |
| `DC` | A display data/command output |
| `RESET` / `RST` | A display reset output |
| `LED` | The breakout's documented backlight supply or control |

Check the backlight and show solid red, green, and blue screens plus a border. Verify color order, orientation, and the full 240 × 320 display area before adding touch.

## Touchscreen controller

Identify the touch controller from its marking. Use the following SPI wiring when the controller and header match, as with an XPT2046 variant carrying these labels. [XPTEK XPT2046 datasheet](https://files.waveshare.com/upload/9/98/XPT2046-EN.pdf)

```mermaid
flowchart LR
    board["ESP32-S3 UNO"] -->|T_CLK, T_DIN, T_CS| touch["Touchscreen controller"]
    touch -->|T_DO| board
    touch -.->|Optional T_IRQ| board
```

| Module pin | Connect to |
| --- | --- |
| `T_CLK` | Touch SPI clock |
| `T_DIN` | Touch SPI data out from the ESP32-S3 |
| `T_DO` | Touch SPI data in to the ESP32-S3 |
| `T_CS` | A dedicated touch chip-select output |
| `T_IRQ` | A digital input if the driver uses a touch interrupt |

The display and touch controller can share SPI clock and data lines if their bus settings are handled per device. Give each its own chip-select and keep it inactive while communicating with the other device. When sharing the data-in line, verify that each module releases its output when deselected. A write-only display can leave its `SDO` pin disconnected.

Set the display rotation before calibrating. Record raw touch coordinates at the four corners and the center. Check that the mapped coordinates match the drawn targets, including the on-screen start control.

When checking host compatibility, test the reference 128 × 64 monochrome bitmap on the TFT. Design the eyes and Persian text layout for the TFT resolution. Full-resolution color images require a separate protocol decision. [Saba display protocol](https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/PROTOCOL.md#3-display-subsystem--full-screen-text-mode)

## TTP223 touch sensor

```mermaid
flowchart LR
    rail["Verified 3.3 V rail"] -->|VCC| sensor["TTP223 breakout"]
    ground["Common GND"] ---|GND| sensor
    sensor -->|OUT| input["ESP32-S3 digital input"]
```

Connect `VCC` to the verified 3.3 V rail, `GND` to common ground, and `OUT` to a digital input. Use direct output mode so the signal follows the finger throughout a press. Check the module's polarity and jumper settings, then measure or log the output at rest, during a tap, while held, and after release. Test again with the sensor mounted behind its intended enclosure surface. [Tontek TTP223 specifications](https://www.tontek.com.tw/product/product2?idx=243&lang=en)
