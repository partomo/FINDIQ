"""Expose the laptop personal-memory capability as an ElevenLabs Realtime tool."""

from threading import Lock

from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.frames.frames import (
    Frame,
    FunctionCallResultFrame,
    OutputAudioRawFrame,
    TranscriptionFrame,
    TTSTextFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.services.llm_service import FunctionCallParams

from backend.modules.personal_memory.application.assistant import (
    PersonalMemoryAssistant,
    is_personal_fact_recall_request,
)


class RealtimeMemorySpeechState:
    """Track when a spoken profile recall is waiting for its local tool result."""

    def __init__(self) -> None:
        self._waiting_for_result = False
        self._lock = Lock()

    def observe_transcript(self, transcript: str) -> None:
        with self._lock:
            self._waiting_for_result = is_personal_fact_recall_request(transcript)

    def tool_result_received(self) -> None:
        with self._lock:
            self._waiting_for_result = False

    @property
    def waiting_for_result(self) -> bool:
        with self._lock:
            return self._waiting_for_result


class RealtimeMemoryQuestionTracker(FrameProcessor):
    """Recognize personal-fact questions from Realtime's completed transcripts."""

    def __init__(self, state: RealtimeMemorySpeechState) -> None:
        super().__init__()
        self._state = state

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if direction == FrameDirection.UPSTREAM and isinstance(frame, TranscriptionFrame):
            self._state.observe_transcript(frame.text)
        await self.push_frame(frame, direction)


class RealtimeMemorySpeechGate(FrameProcessor):
    """Drop pre-tool audio for personal-fact recall and release the actual result."""

    def __init__(self, state: RealtimeMemorySpeechState) -> None:
        super().__init__()
        self._state = state

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, FunctionCallResultFrame) and frame.function_name == "manage_personal_memory":
            self._state.tool_result_received()

        if (
            direction == FrameDirection.DOWNSTREAM
            and self._state.waiting_for_result
            and isinstance(frame, (OutputAudioRawFrame, TTSTextFrame))
        ):
            return
        await self.push_frame(frame, direction)


def build_realtime_personal_memory_tool(
    assistant: PersonalMemoryAssistant,
) -> FunctionSchema:
    """Build a tool that routes spoken memory commands through local validation and storage."""

    async def manage_personal_memory(params: FunctionCallParams) -> None:
        arguments = params.arguments
        request = arguments.get("request")
        language = arguments.get("language")
        if not isinstance(request, str) or not request.strip():
            result = {
                "handled": False,
                "reply": "The memory request was empty; do not change memory.",
            }
        else:
            reply = assistant.handle(request, "fa" if language == "fa" else "en")
            if reply is None:
                result = {
                    "handled": False,
                    "reply": "No personal-memory operation was recognized; do not change memory.",
                }
            else:
                result = {"handled": True, "reply": reply.text}

        await params.result_callback(result)

    return FunctionSchema(
        name="manage_personal_memory",
        description=(
            "Required before answering questions about the user's own saved facts or notes, including "
            "casual questions (for example 'What is my name?', 'Do you remember my birthday?', "
            "'اسم من چیه؟', or 'اسمم رو یادت هست؟'). Also use for explicit save, recall, update, forget, "
            "or list requests, a supported fact that may need a save proposal, or yes/no to a pending "
            "save confirmation. Never call this tool for general knowledge, word meanings, definitions, "
            "translations, or unrelated questions, and never mention memory for those. Pass the exact "
            "latest user utterance without paraphrasing and use fa for Persian or en for English. Call this tool "
            "silently without announcing the lookup. For a fact recall, the result is only the stored "
            "value; speak that value exactly, with no introduction or label. After other tool requests, "
            "give one concise spoken reply only. "
            "The local application validates and authorizes any write. If handled is true, speak the returned reply "
            "faithfully; if it reports a value is not saved, say so instead of guessing."
        ),
        properties={
            "request": {
                "type": "string",
                "description": "The exact latest user utterance related to personal memory.",
            },
            "language": {
                "type": "string",
                "enum": ["fa", "en"],
                "description": "The language of the user's utterance.",
            },
        },
        required=["request", "language"],
        handler=manage_personal_memory,
    )
