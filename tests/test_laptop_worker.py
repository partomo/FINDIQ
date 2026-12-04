import asyncio
import sys
import unittest
from contextlib import ExitStack
from unittest.mock import AsyncMock, patch

from pipecat.frames.frames import (
    BotStartedSpeakingFrame, BotStoppedSpeakingFrame, ControlFrame, Frame, InputAudioRawFrame,
    LLMContextFrame, LLMFullResponseEndFrame, LLMFullResponseStartFrame, TranscriptionFrame,
    TTSAudioRawFrame, TTSTextFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.workers.runner import WorkerRunner

from backend import main
from backend.modules.voice_agent.infrastructure import local_voice


class PassThrough(FrameProcessor):
    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        await self.push_frame(frame, direction)


class ReplyDelivered(ControlFrame):
    pass


class ModelDouble(FrameProcessor):
    def __init__(self) -> None:
        super().__init__()
        self.requests = asyncio.Queue()

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMContextFrame):
            self.requests.put_nowait(list(frame.context.get_messages()))
            await self.push_frame(LLMFullResponseStartFrame())
            await self.push_frame(TTSAudioRawFrame(bytes(640), 16000, 1))
            await self.push_frame(TTSTextFrame("Hello there.", "sentence"))
            await self.push_frame(LLMFullResponseEndFrame())
            await self.push_frame(ReplyDelivered())
        else:
            await self.push_frame(frame, direction)


class LaptopWorkerTests(unittest.IsolatedAsyncioTestCase):
    async def test_microphone_gate_drops_only_playback_input(self):
        gate = local_voice.PlaybackAudioGate()
        gate.push_frame = AsyncMock()
        audio = InputAudioRawFrame(bytes(640), 16000, 1)
        await gate.process_frame(BotStartedSpeakingFrame(), FrameDirection.UPSTREAM)
        await gate.process_frame(audio, FrameDirection.DOWNSTREAM)
        self.assertEqual(gate.push_frame.await_count, 1)
        await gate.process_frame(BotStoppedSpeakingFrame(), FrameDirection.UPSTREAM)
        await gate.process_frame(audio, FrameDirection.DOWNSTREAM)
        gate.push_frame.assert_awaited_with(audio, FrameDirection.DOWNSTREAM)

    async def test_cli_builds_each_provider_and_delivers_the_woken_request(self):
        for provider in ("ollama", "gemini"):
            with self.subTest(provider=provider), ExitStack() as patches:
                options = [] if provider == "ollama" else ["--llm-provider", "gemini"]
                patches.enter_context(patch.object(sys, "argv", [
                    "findiq", "--input-device", "2", "--output-device", "7", *options,
                ]))
                model = ModelDouble()
                transport = patches.enter_context(patch("pipecat.transports.local.audio.LocalAudioTransport"))
                transport.return_value.input.return_value = PassThrough()
                transport.return_value.output.return_value = PassThrough()
                patches.enter_context(patch.object(local_voice, "build_stt", return_value=PassThrough()))
                patches.enter_context(patch.object(local_voice, "build_tts", return_value=PassThrough()))
                ollama = patches.enter_context(patch.object(local_voice, "OLLamaLLMService", return_value=model))
                gemini = patches.enter_context(patch.object(local_voice, "OpenAILLMService", return_value=model))
                preflight = patches.enter_context(patch.object(main, "check_ollama"))
                key = patches.enter_context(patch.object(main, "load_gemini_api_key", return_value="test-key"))
                started = asyncio.get_running_loop().create_future()
                delivered = asyncio.Event()
                failed = asyncio.Event()

                class TestRunner(WorkerRunner):
                    async def add_workers(self, worker):
                        worker.set_reached_downstream_filter((ReplyDelivered,))

                        @worker.event_handler("on_frame_reached_downstream")
                        async def delivered_reply(_worker, _frame):
                            delivered.set()

                        @worker.event_handler("on_pipeline_error")
                        async def failed_reply(_worker, _frame):
                            failed.set()

                        @worker.event_handler("on_pipeline_started")
                        async def ready(_worker, _frame):
                            started.set_result(worker)
                        await super().add_workers(worker)

                runner = TestRunner(handle_sigint=False)
                patches.enter_context(patch("pipecat.workers.runner.WorkerRunner", return_value=runner))

                running = asyncio.create_task(main.run_voice(main.parse_arguments()))
                try:
                    async with asyncio.timeout(10):
                        await asyncio.wait((started, running), return_when=asyncio.FIRST_COMPLETED)
                        if running.done():
                            await running
                        worker = await started
                        await worker.queue_frame(TranscriptionFrame("background chatter", "", ""))
                        await worker.queue_frame(TranscriptionFrame("Fandog, hello", "", ""))
                        messages = await model.requests.get()
                        self.assertEqual(messages, [{"role": "user", "content": "hello"}])
                        await delivered.wait()
                        delivered.clear()
                        await worker.queue_frame(TranscriptionFrame("follow up", "", ""))
                        messages = await model.requests.get()
                        self.assertEqual([message["content"] for message in messages],
                                         ["hello", "Hello there.", "follow up"])
                        await delivered.wait()
                        await model.push_error("test service error")
                        await failed.wait()
                        await worker.queue_frame(TranscriptionFrame("background again", "", ""))
                        await worker.queue_frame(TranscriptionFrame("Fandog, restart", "", ""))
                        messages = await model.requests.get()
                        self.assertEqual(messages[-1]["content"], "restart")
                finally:
                    await runner.cancel()
                    await asyncio.wait_for(running, 10)

                device_params = transport.call_args.args[0]
                self.assertEqual((device_params.input_device_index, device_params.output_device_index), (2, 7))
                if provider == "gemini":
                    key.assert_called_once_with()
                    preflight.assert_not_called()
                    ollama.assert_not_called()
                    self.assertEqual(gemini.call_args.kwargs["api_key"], "test-key")
                    gemini.Settings.assert_called_once_with(model=main.DEFAULT_GEMINI_MODEL,
                        system_instruction=local_voice.SYSTEM_PROMPT, max_tokens=512, temperature=0.35)
                else:
                    key.assert_not_called()
                    gemini.assert_not_called()
                    preflight.assert_called_once_with("http://127.0.0.1:11434", main.DEFAULT_OLLAMA_MODEL)
                    self.assertEqual(ollama.call_args.kwargs["base_url"], "http://127.0.0.1:11434/v1")
