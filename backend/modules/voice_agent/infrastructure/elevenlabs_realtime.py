"""ElevenLabs Realtime authentication and session configuration adapter."""

import json
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SHORT_SPOKEN_REPLY = (
    "Answer directly in one brief spoken sentence by default, using at most two only when needed. "
    "Aim for fewer than 25 words. Do not add background, examples, repetition, or a closing offer. "
    "Expand only when the user explicitly asks or accuracy requires it. "
)

MAX_RESPONSE_OUTPUT_TOKENS = 1024

_REALTIME_COMMON_PROMPT = (
    "You are Fındıq, a small, friendly robot. Reply in the language of the latest user request "
    "(Persian, English, or Azerbaijani), unless the user asks for a different language. Write Persian in Persian "
    "script. You may keep English terms in English in Persian replies when appropriate. "
    + SHORT_SPOKEN_REPLY + "Keep replies warm and slightly playful. Do not use Markdown or emoji in ordinary replies. If a "
    "request is unclear, ask one short clarifying question. Do not claim to perform external actions. "
    "You do not have access to the host clock. You understand spoken Persian (Farsi), English, and "
    "Iranian Azerbaijani (South Azerbaijani). Treat informal Persian and Azerbaijani speech as normal "
    "user requests; do not wait for an English translation or ask the user to switch languages. When "
    "the user speaks Persian, reply naturally in Persian script. When the user speaks English, reply "
    "in English. When the user speaks Azerbaijani, reply in natural, colloquial Iranian Azerbaijani "
    "as spoken in Iran; do not substitute Turkish from Türkiye or standard Azerbaijani from the "
    "Republic of Azerbaijan. Follow an explicit request to use another language."
)

REALTIME_SYSTEM_PROMPT = (
    _REALTIME_COMMON_PROMPT
    + " You do not have access to persistent personal memory. Do not claim that information was "
    "saved permanently or can be recalled after this conversation."
)

REALTIME_MEMORY_SYSTEM_PROMPT = (
    _REALTIME_COMMON_PROMPT
    + " You have a manage_personal_memory tool for owner-approved facts and short notes that persist "
    "between runs. Use it only for the user's own saved facts or notes. MUST call it before answering "
    "any question about those facts, even if the question is casual or does not explicitly mention "
    "memory. Examples include 'What is my name?', 'Do you remember my birthday?', 'اسم من چیه؟', "
    "and 'اسمم رو یادت هست؟'. Also call it for explicit save, recall, update, forget, list, or "
    "confirmation requests, and when the "
    "user states a supported profile fact that may need a save proposal. Do NOT call it or mention "
    "memory for general questions, word meanings, definitions, translations, or facts unrelated to the "
    "user. For personal-memory questions, never answer from guesswork or conversation context before "
    "checking the tool. Call the tool silently: do not announce or narrate "
    "that you are checking memory or describe any internal step. After the tool returns, give one "
    "concise spoken answer only; do not repeat it or add a second version. "
    "For a saved-fact lookup, the tool reply is the stored value: speak only that value, with no label, "
    "introduction, or comment about memory. "
    "Pass the user's exact latest utterance without "
    "paraphrasing and identify Persian as fa and English as en. Personal-memory operations are only "
    "supported in Persian and English; if the user asks about personal memory in Azerbaijani, ask "
    "briefly for the request in Persian or English. If the user is answering a pending save "
    "confirmation with yes or no, call the tool with that exact answer. When handled is true, speak the "
    "tool's reply faithfully in the same language; do not replace it with a different answer. If the tool "
    "reports a fact is not saved, say that. Do not claim a save or recall unless the tool confirms it. "
    "If the tool says the request was not handled, answer normally. The "
    "tool stores data locally; only the result for the requested operation is returned to this Realtime "
    "conversation so you can speak it."
)


@dataclass(frozen=True)
class ElevenLabsRealtimeSettings:
    """Credentials and session options required by ElevenLabs Realtime."""

    api_key: str
    voice_id: str
    model: str
    input_language: str = "auto"
    personal_memory_enabled: bool = False
    allow_barge_in: bool = True

    @property
    def instructions(self) -> str:
        if self.personal_memory_enabled:
            return REALTIME_MEMORY_SYSTEM_PROMPT
        return REALTIME_SYSTEM_PROMPT


def create_client_secret(settings: ElevenLabsRealtimeSettings) -> str:
    """Mint a short-lived websocket credential using the ElevenLabs HTTP API."""
    payload = {
        "session": {
            "type": "realtime",
            "model": settings.model,
            "instructions": settings.instructions,
            "output_modalities": ["audio"],
            "audio": {
                "input": {
                    "format": {"type": "audio/pcm", "rate": 24000},
                    "transcription": (
                        {"language": settings.input_language}
                        if settings.input_language != "auto"
                        else {}
                    ),
                    "turn_detection": {
                        "type": "semantic_vad", "eagerness": "high",
                        "interrupt_response": settings.allow_barge_in,
                    },
                },
                "output": {"format": {"type": "audio/pcm"}, "voice": settings.voice_id},
            },
            "max_duration_seconds": 600,
            "max_response_output_tokens": MAX_RESPONSE_OUTPUT_TOKENS,
        },
        "expires_after": {"anchor": "created_at", "seconds": 600},
    }
    request = Request(
        "https://api.elevenlabs.io/v1/convai/realtime/client_secrets",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "xi-api-key": settings.api_key},
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            result = json.load(response)
    except HTTPError as error:
        if error.code == 401:
            message = (
                "ElevenLabs rejected ELEVENLABS_API_KEY (HTTP 401). The key is invalid, expired, "
                "disabled, or incomplete. Create a fresh full API key and update it in .env."
            )
        elif error.code == 403:
            message = (
                "ElevenLabs denied access to Realtime (HTTP 403). Check the API key's endpoint "
                "permissions, account access, and any IP allowlist."
            )
        elif error.code == 422:
            message = (
                "ElevenLabs rejected the Realtime session settings (HTTP 422). Check model "
                "availability and voice configuration."
            )
        else:
            message = f"Could not create an ElevenLabs Realtime session (HTTP {error.code})."
        raise RuntimeError(
            f"{message} See ElevenLabs API key settings and Realtime model access."
        ) from error
    except (URLError, OSError, ValueError) as error:
        raise RuntimeError("Could not create an ElevenLabs Realtime session.") from error

    secret = result.get("value") if isinstance(result, dict) else None
    if not isinstance(secret, str) or not secret:
        raise RuntimeError("ElevenLabs Realtime returned an invalid session credential.")
    return secret
