import asyncio
import contextlib
import io
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import AsyncMock, patch

from pipecat.frames.frames import (
    BotStartedSpeakingFrame, BotStoppedSpeakingFrame, ControlFrame, Frame, InputAudioRawFrame,
    LLMContextFrame, LLMFullResponseEndFrame, LLMFullResponseStartFrame, TranscriptionFrame,
    TTSAudioRawFrame, TTSSpeakFrame, TTSTextFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.workers.runner import WorkerRunner

from backend import main
from backend.modules.voice_agent.infrastructure import local_voice


class LaptopOutputConfigurationTests(unittest.TestCase):
    def test_robot_speaker_is_disabled_for_this_version(self):
        with patch.object(sys, "argv", ["findiq", "--serial-input", "COM6", "--robot-speaker"]):
            with contextlib.redirect_stderr(io.StringIO()) as stderr:
                with self.assertRaises(SystemExit) as result:
                    main.parse_arguments()
        self.assertEqual(result.exception.code, 2)
        self.assertIn("Remove --robot-speaker", stderr.getvalue())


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
        self.summaries = []
        self.fail_summaries = False
        self.summary_failures = 0

    async def run_inference(self, context, **_kwargs):
        self.summaries.append(list(context.get_messages()))
        if self.fail_summaries:
            self.summary_failures += 1
            raise RuntimeError("summary unavailable")
        return "prefs"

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


class SpeechDouble(FrameProcessor):
    def __init__(self) -> None:
        super().__init__()
        self.spoken = asyncio.Queue()

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSSpeakFrame):
            self.spoken.put_nowait(frame.text)
            await self.push_frame(BotStartedSpeakingFrame(), direction)
            await self.push_frame(TTSAudioRawFrame(bytes(640), 16000, 1), direction)
            await self.push_frame(BotStoppedSpeakingFrame(), direction)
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

    async def test_cli_builds_each_provider_and_compacts_long_conversations(self):
        for provider in ("ollama", "gemini"):
            with self.subTest(provider=provider), ExitStack() as patches:
                temporary_directory = tempfile.TemporaryDirectory()
                self.addCleanup(temporary_directory.cleanup)
                options = [] if provider == "ollama" else ["--llm-provider", "gemini"]
                patches.enter_context(patch.object(sys, "argv", [
                    "findiq", "--input-device", "2", "--output-device", "7",
                    "--context-budget", "200", "--memory-path",
                    str(Path(temporary_directory.name) / "memory.sqlite3"), *options,
                ]))
                model = ModelDouble()
                speech = SpeechDouble()
                transport = patches.enter_context(patch("pipecat.transports.local.audio.LocalAudioTransport"))
                transport.return_value.input.return_value = PassThrough()
                transport.return_value.output.return_value = PassThrough()
                stt_builder = patches.enter_context(
                    patch.object(local_voice, "build_stt", side_effect=lambda *_args: PassThrough())
                )
                tts_builder = patches.enter_context(
                    patch.object(local_voice, "build_tts", side_effect=lambda *_args, **_kwargs: speech)
                )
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
                runner_factory = patches.enter_context(
                    patch("pipecat.workers.runner.WorkerRunner", return_value=runner)
                )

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
                        await delivered.wait()
                        for turn in range(1, 16):
                            await worker.queue_frame(TranscriptionFrame(f"detail turn {turn}", "", ""))
                            await model.requests.get()
                            await delivered.wait()
                            delivered.clear()
                        await worker.queue_frame(TranscriptionFrame("final current question", "", ""))
                        compacted_messages = await model.requests.get()
                        self.assertTrue(model.summaries)
                        self.assertIn("Earlier conversation summary:", compacted_messages[0]["content"])
                        self.assertIn("prefs", compacted_messages[0]["content"])
                        summarized_text = "\n".join(
                            message["content"] for summary in model.summaries for message in summary
                        )
                        self.assertIn("detail turn", summarized_text)
                        self.assertEqual(compacted_messages[-1], {
                            "role": "user", "content": "final current question",
                        })
                        recent_user_turns = [
                            message["content"] for message in compacted_messages
                            if message["role"] == "user" and message["content"].startswith("detail turn ")
                        ]
                        self.assertEqual(recent_user_turns[-3:], ["detail turn 13", "detail turn 14", "detail turn 15"])
                        recent_assistant_turns = [
                            message["content"] for message in compacted_messages
                            if message["role"] == "assistant"
                        ]
                        self.assertEqual(recent_assistant_turns[-3:], ["Hello there."] * 3)
                        await delivered.wait()
                        delivered.clear()

                        model.fail_summaries = True
                        fallback_seen = False
                        for turn in range(16, 36):
                            failures_before_turn = model.summary_failures
                            await worker.queue_frame(TranscriptionFrame(f"detail turn {turn}", "", ""))
                            fallback_messages = await model.requests.get()
                            await delivered.wait()
                            delivered.clear()
                            if model.summary_failures > failures_before_turn:
                                summary_messages = [
                                    message["content"] for message in fallback_messages
                                    if message["role"] == "user"
                                    and message["content"].startswith("Earlier conversation summary:")
                                ]
                                fallback_seen = bool(summary_messages)
                                if fallback_seen:
                                    self.assertLessEqual(len(summary_messages[0]), 800)
                                    fallback_user_turns = [
                                        message["content"] for message in fallback_messages
                                        if message["role"] == "user"
                                        and message["content"].startswith("detail turn ")
                                    ]
                                    self.assertEqual(
                                        fallback_user_turns[-3:],
                                        [f"detail turn {turn - offset}" for offset in (2, 1, 0)],
                                    )
                                    fallback_assistant_turns = [
                                        message["content"] for message in fallback_messages
                                        if message["role"] == "assistant"
                                    ]
                                    self.assertEqual(fallback_assistant_turns[-2:], ["Hello there."] * 2)
                                    break
                        self.assertTrue(fallback_seen)

                        rejected_question = "x" * 1_000
                        await worker.queue_frame(TranscriptionFrame(rejected_question, "", ""))
                        retry_prompt = await speech.spoken.get()
                        self.assertIn("too long", retry_prompt)
                        self.assertTrue(model.requests.empty())
                        await worker.queue_frame(TranscriptionFrame("short retry", "", ""))
                        retry_messages = await model.requests.get()
                        self.assertEqual(retry_messages[-1], {"role": "user", "content": "short retry"})
                        await delivered.wait()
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

                if provider == "ollama":
                    restarted_model = ModelDouble()
                    ollama.side_effect = lambda **_kwargs: restarted_model
                    stt_builder.side_effect = lambda *_args: PassThrough()
                    tts_builder.side_effect = lambda *_args, **_kwargs: SpeechDouble()
                    transport.return_value.input.return_value = PassThrough()
                    transport.return_value.output.return_value = PassThrough()
                    started = asyncio.get_running_loop().create_future()
                    delivered = asyncio.Event()
                    failed = asyncio.Event()
                    runner = TestRunner(handle_sigint=False)
                    runner_factory.return_value = runner
                    running = asyncio.create_task(main.run_voice(main.parse_arguments()))
                    try:
                        async with asyncio.timeout(10):
                            await asyncio.wait((started, running), return_when=asyncio.FIRST_COMPLETED)
                            if running.done():
                                await running
                            worker = await started
                            await worker.queue_frame(TranscriptionFrame("Fandog, fresh", "", ""))
                            restarted_messages = await restarted_model.requests.get()
                            self.assertEqual(restarted_messages, [{"role": "user", "content": "fresh"}])
                            await delivered.wait()
                    finally:
                        await runner.cancel()
                        await asyncio.wait_for(running, 10)

    def test_worker_factory_uses_provider_specific_context_budgets(self):
        for provider, expected_budget in (("ollama", 2_400), ("gemini", 6_000)):
            with self.subTest(provider=provider), ExitStack() as patches:
                options = [] if provider == "ollama" else ["--llm-provider", provider]
                patches.enter_context(patch.object(sys, "argv", ["findiq", *options]))
                args = main.parse_arguments()
                patches.enter_context(patch.object(main, "load_gemini_api_key", return_value="test-key"))
                patches.enter_context(patch.object(main, "check_ollama"))
                patches.enter_context(patch.object(local_voice, "build_stt", return_value=PassThrough()))
                patches.enter_context(patch.object(local_voice, "build_tts", return_value=PassThrough()))
                patches.enter_context(patch.object(local_voice, "build_llm_service", return_value=PassThrough()))
                assemble = patches.enter_context(
                    patch.object(local_voice, "assemble_voice_worker", return_value=object())
                )

                build_worker = main.voice_worker_factory(args)
                build_worker(object(), object())

                self.assertEqual(assemble.call_args.kwargs["context_budget"], expected_budget)
