"""Play PCM audio received from the robot microphone over USB serial."""

from __future__ import annotations

import time


SAMPLE_RATE = 16_000
SERIAL_BAUD_RATE = 921_600
FRAME_BYTES = 512
START_COMMAND = b"a"
STOP_COMMAND = b"x"
STREAM_HEADER = b"MIC1 16000"


def run_serial_audio_monitor(port_name: str, output_device_index: int | None = None) -> None:
    """Stream INMP441 PCM from the board to a local speaker until Ctrl+C."""
    import pyaudio
    import serial

    audio = pyaudio.PyAudio()
    serial_port = None
    output = None
    try:
        serial_port = serial.Serial(
            port=port_name,
            baudrate=SERIAL_BAUD_RATE,
            timeout=0.5,
            write_timeout=2.0,
            dsrdtr=False,
            rtscts=False,
        )
        serial_port.dtr = False
        serial_port.rts = False
        time.sleep(2.0)
        serial_port.reset_input_buffer()
        serial_port.write(START_COMMAND)
        serial_port.flush()

        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            line = serial_port.readline().strip()
            if line == STREAM_HEADER:
                break
        else:
            raise RuntimeError(f"No INMP441 audio stream started on {port_name}.")

        output = audio.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=SAMPLE_RATE,
            output=True,
            output_device_index=output_device_index,
            frames_per_buffer=256,
        )
        print(
            f"INMP441 live monitor is playing through the laptop speaker on {port_name}. Press Ctrl+C to stop.",
            flush=True,
        )
        pending = bytearray()
        while True:
            pending.extend(serial_port.read(FRAME_BYTES))
            playable_bytes = len(pending) & ~1
            if playable_bytes:
                output.write(bytes(pending[:playable_bytes]), exception_on_underflow=False)
                del pending[:playable_bytes]
    finally:
        if serial_port is not None and serial_port.is_open:
            try:
                serial_port.write(STOP_COMMAND)
                serial_port.flush()
            except serial.SerialException:
                pass
            serial_port.close()
        if output is not None:
            output.stop_stream()
            output.close()
        audio.terminate()
