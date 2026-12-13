"""Play PCM audio received from the robot microphone over USB serial."""

from __future__ import annotations

from backend.modules.voice_agent.infrastructure.serial_audio_protocol import (
    FRAME_BYTES,
    SAMPLE_RATE,
    STOP_COMMAND,
    open_inmp441_stream,
)


def run_serial_audio_monitor(port_name: str, output_device_index: int | None = None) -> None:
    """Stream INMP441 PCM from the board to a local speaker until Ctrl+C."""
    import pyaudio
    import serial

    audio = pyaudio.PyAudio()
    serial_port = None
    output = None
    try:
        serial_port = open_inmp441_stream(port_name)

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
