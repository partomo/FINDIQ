"""Deterministic laptop voice-worker doubles for integration tests."""

import asyncio
import time
from collections.abc import Callable

from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    ControlFrame,
    Frame,
    LLMContextFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    TranscriptionFrame,
    TTSAudioRawFrame,
    TTSSpeakFrame,
    TTSTextFrame,
)
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.workers.runner import WorkerRunner

from backend.modules.personal_memory.application.assistant import PersonalMemoryAssistant
from backend.modules.voice_agent.application.turns import TurnCoordinator
from backend.modules.voice_agent.infrastructure.local_voice import assemble_voice_worker


class ReplyDelivered(ControlFrame):
    pass


class PassThrough(FrameProcessor):
    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        await self.push_frame(frame, direction)


class TransportDouble:
    def input(self) -> PassThrough:
        return PassThrough()

    def output(self) -> PassThrough:
        return PassThrough()


class ModelDouble(FrameProcessor):
    def __init__(self) -> None:
        super().__init__()
        self.requests: asyncio.Queue[list[dict[str, str]]] = asyncio.Queue()
        self.summaries: list[list[dict[str, str]]] = []

    async def run_inference(self, context, **_kwargs) -> str:
        self.summaries.append(list(context.get_messages()))
        return "Earlier preferences and decisions."

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMContextFrame):
            self.requests.put_nowait(list(frame.context.get_messages()))
            await self.push_frame(LLMFullResponseStartFrame())
            await self.push_frame(TTSAudioRawFrame(bytes(640), 16000, 1))
            await self.push_frame(TTSTextFrame("Understood.", "sentence"))
            await self.push_frame(LLMFullResponseEndFrame())
            await self.push_frame(ReplyDelivered())
        else:
            await self.push_frame(frame, direction)


class SpeechDouble(FrameProcessor):
    def __init__(self) -> None:
        super().__init__()
        self.spoken: asyncio.Queue[str] = asyncio.Queue()

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSSpeakFrame):
            self.spoken.put_nowait(frame.text)
            await self.push_frame(BotStartedSpeakingFrame(), direction)
            await self.push_frame(TTSAudioRawFrame(bytes(640), 16000, 1), direction)
            await self.push_frame(BotStoppedSpeakingFrame(), direction)
            await self.push_frame(ReplyDelivered(), direction)
        else:
            await self.push_frame(frame, direction)


class LaptopVoiceSession:
    """Start a laptop worker and expose its user-visible turn boundary."""

    def __init__(self, worker: PipelineWorker, model: ModelDouble, speech: SpeechDouble) -> None:
        self.worker = worker
        self.model = model
        self.speech = speech
        self.runner = WorkerRunner(handle_sigint=False)
        self._running: asyncio.Task | None = None
        self._ready: asyncio.Future | None = None
        self._delivered: asyncio.Queue[None] = asyncio.Queue()

    @classmethod
    async def start(
        cls,
        personal_memory: PersonalMemoryAssistant,
        *,
        context_budget: int = 6_000,
        always_listen: bool = True,
        turn_clock: Callable[[], float] = time.monotonic,
    ) -> "LaptopVoiceSession":
        model = ModelDouble()
        speech = SpeechDouble()
        worker = assemble_voice_worker(
            TransportDouble(),
            PassThrough(),
            model,
            speech,
            TurnCoordinator(always_listen=always_listen, clock=turn_clock),
            context_budget=context_budget,
            personal_memory=personal_memory,
        )
        session = cls(worker, model, speech)
        session._ready = asyncio.get_running_loop().create_future()
        worker.set_reached_downstream_filter((ReplyDelivered,))

        @worker.event_handler("on_pipeline_started")
        async def on_pipeline_started(_worker, _frame):
            if not session._ready.done():
                session._ready.set_result(None)

        @worker.event_handler("on_frame_reached_downstream")
        async def on_frame_reached_downstream(_worker, _frame):
            session._delivered.put_nowait(None)

        await session.runner.add_workers(worker)
        session._running = asyncio.create_task(session.runner.run())
        async with asyncio.timeout(10):
            await session._ready
        return session

    async def say(self, text: str, language: str = "en") -> str:
        await self.worker.queue_frame(TranscriptionFrame(text, "", language))
        async with asyncio.timeout(10):
            response = await self.speech.spoken.get()
            await self._delivered.get()
        return response

    async def send_to_model(self, text: str, language: str = "en") -> list[dict[str, str]]:
        await self.worker.queue_frame(TranscriptionFrame(text, "", language))
        async with asyncio.timeout(10):
            request = await self.model.requests.get()
            await self._delivered.get()
        return request

    async def stop(self) -> None:
        await self.runner.cancel()
        if self._running:
            await asyncio.wait_for(self._running, 10)
