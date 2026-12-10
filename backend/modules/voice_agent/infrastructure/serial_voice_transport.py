"""Use the ESP32 serial microphone as Pipecat input and local audio as output."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from loguru import logger
from pipecat.frames.frames import CancelFrame, EndFrame, InputAudioRawFrame, StartFrame
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.transports.base_input import BaseInputTransport
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.transports.local.audio import LocalAudioTransport, LocalAudioTransportParams

from backend.modules.voice_agent.infrastructure.serial_audio_protocol import (
    FRAME_BYTES,
    SAMPLE_RATE,
    STOP_COMMAND,
    open_inmp441_stream,
)

if TYPE_CHECKING:
    import serial


class SerialAudioInputTransport(BaseInputTransport):
    """Read signed 16-bit mono PCM from USB serial and feed Pipecat input."""

    def __init__(self, port_name: str) -> None:
        super().__init__(TransportParams(audio_in_enabled=True, audio_in_sample_rate=SAMPLE_RATE))
        self._port_name = port_name
        self._serial_port: serial.Serial | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._stopping = False

    async def start(self, frame: StartFrame) -> None:
        await super().start(frame)
        self._serial_port = await asyncio.to_thread(open_inmp441_stream, self._port_name)
        await self.set_transport_ready(frame)
        self._stopping = False
        self._reader_task = self.create_task(self._read_audio())

    async def _read_audio(self) -> None:
        while not self._stopping and self._serial_port is not None:
            try:
                pcm = await asyncio.to_thread(self._serial_port.read, FRAME_BYTES)
            except OSError as error:
                if not self._stopping:
                    logger.error("INMP441 serial input failed on {}: {}", self._port_name, error)
                break
            if self._stopping:
                break
            if pcm:
                await self.push_audio_frame(InputAudioRawFrame(pcm, SAMPLE_RATE, 1))

    async def _stop_serial_input(self) -> None:
        self._stopping = True
        if self._serial_port is not None and self._serial_port.is_open:
            try:
                self._serial_port.write(STOP_COMMAND)
                self._serial_port.flush()
            except OSError:
                pass
        if self._reader_task is not None:
            try:
                await asyncio.wait_for(self._reader_task, timeout=1.0)
            except TimeoutError:
                self._reader_task.cancel()
                await asyncio.gather(self._reader_task, return_exceptions=True)
            self._reader_task = None
        if self._serial_port is not None:
            await asyncio.to_thread(self._serial_port.close)
            self._serial_port = None

    async def stop(self, frame: EndFrame) -> None:
        await self._stop_serial_input()
        await super().stop(frame)

    async def cancel(self, frame: CancelFrame) -> None:
        await self._stop_serial_input()
        await super().cancel(frame)

    async def cleanup(self) -> None:
        await self._stop_serial_input()
        await super().cleanup()


class SerialAudioTransport(BaseTransport):
    """Combine serial microphone input with the host's default speaker output."""

    def __init__(self, port_name: str, output_device_index: int | None = None) -> None:
        super().__init__(name="ESP32 INMP441 serial audio")
        self._input = SerialAudioInputTransport(port_name)
        self._local_audio = LocalAudioTransport(
            LocalAudioTransportParams(
                audio_in_enabled=False,
                audio_out_enabled=True,
                output_device_index=output_device_index,
            )
        )

    def input(self) -> SerialAudioInputTransport:
        return self._input

    def output(self) -> FrameProcessor:
        return self._local_audio.output()
