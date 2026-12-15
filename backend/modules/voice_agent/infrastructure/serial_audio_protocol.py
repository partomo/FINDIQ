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
MAX_PLAYBACK_BYTES = 640


def playback_packet(pcm: bytes) -> bytes:
    """Encode one mono PCM16 packet for the board's 16 kHz speaker."""
    if not pcm or len(pcm) % 2 or len(pcm) > MAX_PLAYBACK_BYTES:
        raise ValueError("Playback packets must contain 2 to 640 even-numbered PCM bytes.")
    return b"v" + len(pcm).to_bytes(2, "little") + pcm


def report_serial_startup_error(port_name: str) -> None:
    """Best-effort error indication when the voice worker could not start."""
    import serial

    try:
        with serial.Serial(port_name, SERIAL_BAUD_RATE, timeout=0.1, write_timeout=1) as port:
            port.dtr = False
            port.rts = False
            time.sleep(2.0)
            port.write(b"eq")
            port.flush()
    except OSError:
        pass  # The device may be disconnected or owned by another process.


def open_inmp441_stream(port_name: str, *, framed: bool = False) -> "serial.Serial":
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
        serial_port.write(b"A" if framed else START_COMMAND)
        serial_port.flush()

        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            if serial_port.readline().strip() == (b"MIC2 16000" if framed else STREAM_HEADER):
                return serial_port
        raise RuntimeError(f"No INMP441 audio stream started on {port_name}.")
    except Exception:
        serial_port.close()
        raise
