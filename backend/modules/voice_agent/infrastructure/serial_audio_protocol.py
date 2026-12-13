"""Shared wire details for the ESP32-S3 INMP441 USB audio stream."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import serial


SAMPLE_RATE = 16_000
SERIAL_BAUD_RATE = 921_600
FRAME_BYTES = 512
START_COMMAND = b"a"
STOP_COMMAND = b"x"
STREAM_HEADER = b"MIC1 16000"


def open_inmp441_stream(port_name: str) -> "serial.Serial":
    """Open the board port and wait until firmware starts sending PCM16 audio."""
    import serial

    serial_port = serial.Serial(
        port=port_name,
        baudrate=SERIAL_BAUD_RATE,
        timeout=0.1,
        write_timeout=2.0,
        dsrdtr=False,
        rtscts=False,
    )
    try:
        serial_port.dtr = False
        serial_port.rts = False
        time.sleep(2.0)
        serial_port.reset_input_buffer()
        serial_port.write(START_COMMAND)
        serial_port.flush()

        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            if serial_port.readline().strip() == STREAM_HEADER:
                return serial_port
        raise RuntimeError(f"No INMP441 audio stream started on {port_name}.")
    except Exception:
        serial_port.close()
        raise
