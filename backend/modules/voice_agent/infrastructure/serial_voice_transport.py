"""Use the ESP32 serial microphone as Pipecat input and local audio as output."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from loguru import logger
from pipecat.frames.frames import (
    CancelFrame, EndFrame, InputAudioRawFrame, InputTransportMessageFrame, InterruptionFrame, OutputAudioRawFrame, StartFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.transports.base_input import BaseInputTransport
from pipecat.transports.base_output import BaseOutputTransport
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.transports.local.audio import LocalAudioTransport, LocalAudioTransportParams

from backend.modules.voice_agent.infrastructure.serial_audio_protocol import (
    MAX_PLAYBACK_BYTES,
    SAMPLE_RATE,
    STOP_COMMAND,
    open_inmp441_stream,
    playback_packet,
)

from backend.modules.voice_agent.infrastructure.serial_touch_protocol import StartTap, StreamDecoder, TouchSample
from backend.modules.voice_agent.infrastructure.interaction_controls import RobotControls
from backend.modules.voice_agent.infrastructure.touch_gestures import TouchGestures
from backend.modules.voice_agent.infrastructure.touch_sound import TouchSoundPlayer

if TYPE_CHECKING:
    import serial


class SerialAudioInputTransport(BaseInputTransport):
    """Read signed 16-bit mono PCM from USB serial and feed Pipecat input."""

    def __init__(self, port_name: str, output_device_index: int | None = None) -> None:
        super().__init__(TransportParams(audio_in_enabled=True, audio_in_sample_rate=SAMPLE_RATE))
        self._port_name = port_name
        self._decoder = StreamDecoder()
        self._gestures = TouchGestures()
        self._touch_player = TouchSoundPlayer(output_device_index)
        self._serial_port: serial.Serial | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._stopping = False
        self.start_controls_enabled = False
        self._write_lock = asyncio.Lock()

    async def write_host_data(self, data: bytes) -> bool:
        """Serialize commands and audio packets on the same USB connection."""
        async with self._write_lock:
            if self._serial_port is None or not self._serial_port.is_open or self._stopping:
                return False
            task = asyncio.create_task(asyncio.to_thread(self._serial_port.write, data))
            try:
                written = await asyncio.shield(task)
            except asyncio.CancelledError:
                await task
                raise
            except OSError as error:
                logger.error("ESP32 serial write failed on {}: {}", self._port_name, error)
                return False
            return written == len(data)

    async def start(self, frame: StartFrame) -> None:
        await super().start(frame)
        self._serial_port = await asyncio.to_thread(open_inmp441_stream, self._port_name, framed=True)
        await self.set_transport_ready(frame)
        self._stopping = False
        self._reader_task = self.create_task(self._read_audio())

    async def _read_audio(self) -> None:
        next_heartbeat = 0.0
        while not self._stopping and self._serial_port is not None:
            now = asyncio.get_running_loop().time()
            if now >= next_heartbeat:
                await self.write_host_data(b"h")
                next_heartbeat = now + 1.0
            try:
                data = await asyncio.to_thread(self._serial_port.read, max(1, min(self._serial_port.in_waiting, 4096)))
            except OSError as error:
                if not self._stopping:
                    logger.error("INMP441 serial input failed on {}: {}", self._port_name, error)
                    await self.write_host_data(b"e")
                break
            if self._stopping:
                break
            now = asyncio.get_running_loop().time()
            for packet in self._decoder.feed(data):
                if isinstance(packet, StartTap):
                    if self.start_controls_enabled:
                        await self.push_frame(InputTransportMessageFrame({
                            "topic": "sensor.trigger",
                            "data": {"sensor": "touch", "type": "tap", "source": packet.source},
                        }))
                elif isinstance(packet, TouchSample):
                    for reaction in self._gestures.update(packet, now):
                        self._touch_player.play(reaction)
                else:
                    await self.push_audio_frame(InputAudioRawFrame(packet, SAMPLE_RATE, 1))
            for reaction in self._gestures.tick(now):
                self._touch_player.play(reaction)

    async def _stop_serial_input(self) -> None:
        self._stopping = True
        async with self._write_lock:
            if self._serial_port is not None and self._serial_port.is_open:
                try:
                    self._serial_port.write(b"q" + STOP_COMMAND)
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
        await asyncio.to_thread(self._touch_player.close)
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


class SerialSpeakerOutput(BaseOutputTransport):
    """Play Pipecat audio through the ESP32 I2S speaker at real-time speed."""

    def __init__(self, serial_input: SerialAudioInputTransport) -> None:
        super().__init__(TransportParams(
            audio_out_enabled=True, audio_out_sample_rate=SAMPLE_RATE,
            audio_out_10ms_chunks=2, audio_out_end_silence_secs=0,
        ))
        self._serial_input = serial_input

    async def start(self, frame: StartFrame) -> None:
        await super().start(frame)
        await self.set_transport_ready(frame)

    async def write_audio_frame(self, frame: OutputAudioRawFrame) -> bool:
        if frame.sample_rate != SAMPLE_RATE or frame.num_channels != 1 or len(frame.audio) % 2:
            return False
        for offset in range(0, len(frame.audio), MAX_PLAYBACK_BYTES):
            pcm = frame.audio[offset:offset + MAX_PLAYBACK_BYTES]
            started = asyncio.get_running_loop().time()
            if not await self._serial_input.write_host_data(playback_packet(pcm)):
                return False
            duration = len(pcm) / (SAMPLE_RATE * 2)
            await asyncio.sleep(max(0, duration - (asyncio.get_running_loop().time() - started)))
        return True

    async def process_frame(self, frame, direction) -> None:
        if isinstance(frame, InterruptionFrame):
            await self._serial_input.write_host_data(b"z")
        await super().process_frame(frame, direction)

    async def cancel(self, frame: CancelFrame) -> None:
        await self._serial_input.write_host_data(b"z")
        await super().cancel(frame)


class SerialAudioTransport(BaseTransport):
    """Combine the board microphone with a host or board speaker."""

    def __init__(
        self, port_name: str, output_device_index: int | None = None, *, robot_speaker: bool = False,
    ) -> None:
        super().__init__(name="ESP32 INMP441 serial audio")
        self._input = SerialAudioInputTransport(port_name, output_device_index)
        self._controls = None
        self.display_observer = None
        self._output = SerialSpeakerOutput(self._input) if robot_speaker else LocalAudioTransport(
            LocalAudioTransportParams(
                audio_in_enabled=False,
                audio_out_enabled=True,
                output_device_index=output_device_index,
            )
        ).output()

    def configure_display(self, coordinator, *, realtime: bool) -> None:
        from backend.modules.voice_agent.infrastructure.serial_face import SerialFaceObserver

        self.display_observer = SerialFaceObserver(self._input.write_host_data, coordinator, realtime=realtime)
        if not realtime:
            self._input.start_controls_enabled = True
            self._controls = Pipeline([self._input, RobotControls(coordinator)])

    async def show_error(self) -> None:
        await self._input.write_host_data(b"e")

    def input(self):
        return self._controls if self._controls is not None else self._input

    def output(self) -> FrameProcessor:
        return self._output
