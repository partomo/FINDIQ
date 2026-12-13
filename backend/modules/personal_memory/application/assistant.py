"""Match local voice commands for owner-approved personal memory."""

from dataclasses import dataclass
import re
import time
from collections.abc import Callable

from backend.modules.personal_memory.application.ports import PersonalMemoryRepository
from backend.modules.personal_memory.domain.facts import (
    MemoryField,
    PersonalFact,
    normalize_fact,
    normalize_note,
)


PROPOSAL_SECONDS = 30
_PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_FIELD_NAMES: tuple[tuple[MemoryField, tuple[str, ...]], ...] = (
    (
        MemoryField.FIELD_OF_STUDY,
        ("field of study", "major", "what do i study", "رشته تحصیلی من", "رشته من", "رشته ام"),
    ),
    (
        MemoryField.PET_NAMES,
        (
            "pet names", "pet name", "dog's name", "cat's name", "my dog", "my cat", "my pet",
            "اسم حیوانات خانگی من", "اسم حیوان خانگی من", "اسم سگم", "اسم گربه ام",
        ),
    ),
    (MemoryField.BIRTHDAY, ("birthday", "birth date", "تاریخ تولد من", "تولدم", "تولد من")),
    (MemoryField.NAME, ("my name", "name", "اسم من", "نام من", "اسمم", "نامم", "اسم خودم", "نام خودم")),
)
_FIELD_PATTERNS: dict[MemoryField, tuple[str, ...]] = {
    MemoryField.BIRTHDAY: (
        r"(?:my\s+birthday|my\s+birth\s+date|birthday)\s+is\s+(.+)",
        r"(?:تاریخ تولد من|تاریخ تولدم|تولدم|تولد من)\s+(?:در\s+)?(.+)",
    ),
    MemoryField.FIELD_OF_STUDY: (
        r"(?:my\s+field\s+of\s+study|my\s+major|my\s+field)\s+is\s+(.+)",
        r"i\s+study\s+(.+)",
        r"(?:رشته تحصیلی من|رشته تحصیلی ام|رشته من|رشته ام)\s+(.+)",
    ),
    MemoryField.PET_NAMES: (
        r"my\s+(?:pets?\s+names?|pet's\s+name|dog's\s+name|cat's\s+name)\s+is\s+(.+)",
        r"(?:اسم حیوانات خانگی من|اسم حیوان خانگی من|اسم سگم|اسم گربه ام)\s+(.+)",
    ),
    MemoryField.NAME: (
        r"(?:my\s+name|name)\s+is\s+(.+)",
        r"(?:اسم من|نام من|اسمم|نامم)\s+(.+)",
    ),
}
_UPDATE_PATTERNS: dict[MemoryField, tuple[str, ...]] = {
    MemoryField.NAME: (
        r"(?:change|update|replace)\s+(?:my\s+)?name\s+(?:to|with)\s+(.+)",
        r"(?:اسمم|اسم من|نام من|نامم)\s+(?:را|رو)\s+(?:به\s+)?(.+?)\s+(?:تغییر بده|عوض کن)",
    ),
    MemoryField.BIRTHDAY: (
        r"(?:change|update|replace)\s+(?:my\s+)?birthday\s+(?:to|with)\s+(.+)",
        r"(?:تولدم|تاریخ تولدم)\s+(?:را|رو)\s+(?:به\s+)?(.+?)\s+(?:تغییر بده|عوض کن)",
    ),
    MemoryField.FIELD_OF_STUDY: (
        r"(?:change|update|replace)\s+(?:my\s+)?(?:field\s+of\s+study|major)\s+(?:to|with)\s+(.+)",
        r"(?:رشته تحصیلی ام|رشته ام)\s+(?:را|رو)\s+(?:به\s+)?(.+?)\s+(?:تغییر بده|عوض کن)",
    ),
    MemoryField.PET_NAMES: (
        r"(?:change|update|replace)\s+(?:my\s+)?(?:pet\s+names?|dog's\s+name|cat's\s+name)\s+(?:to|with)\s+(.+)",
        r"(?:اسم سگم|اسم گربه ام|اسم حیوان خانگی ام)\s+(?:را|رو)\s+(?:به\s+)?(.+?)\s+(?:تغییر بده|عوض کن)",
    ),
}
_EXPLICIT_PREFIX = re.compile(
    r"^(?:please\s+)?(?:remember(?:\s+that)?|save\s+(?:to\s+memory|this\s+fact)|store\s+this\s+fact)\s*[:,]?\s*",
    re.IGNORECASE,
)
_PERSIAN_EXPLICIT_PREFIX = re.compile(
    r"^(?:(?:لطفا|لطفاً)\s*)?(?:یادت\s+باشه(?:\s+که)?|به\s+خاطر\s+بسپار(?:\s+که)?|ذخیره\s+کن(?:\s+که)?|یادم\s+بمونه(?:\s+که)?)\s*[:،]?\s*"
)
_AFFIRMATIVE = re.compile(
    r"^(?:yes(?:\s+save\s+it)?|yeah|yep|sure|okay|ok|save it|please do|"
    r"بله(?:\s+ذخیره کن)?|آره(?:\s+ذخیره کن)?|اره(?:\s+ذخیره کن)?|"
    r"حتما|حتماً|باشه(?:\s+ذخیره\s+کن)?)\W*$",
    re.IGNORECASE,
)
_REFUSAL = re.compile(
    r"^(?:no(?:\s+do\s+not\s+save\s+it)?|nope|don't|do not|not now|cancel|"
    r"نه(?:\s+ذخیره نکن)?|نخیر|ذخیره نکن|بیخیال|بی خیال)\W*$",
    re.IGNORECASE,
)


def is_personal_fact_recall_request(transcript: str) -> bool:
    """Return whether an utterance asks for the user's own saved profile fact."""
    text = _normalize_transcript(transcript)
    field = _requested_field(text)
    if field is None or _is_forget_command(text):
        return False

    personal_terms = {
        MemoryField.NAME: ("my name", "اسم من", "نام من", "اسمم", "نامم", "اسم خودم", "نام خودم"),
        MemoryField.BIRTHDAY: (
            "my birthday", "my birth date", "تاریخ تولد من", "تاریخ تولدم", "تولدم", "تولد من",
        ),
        MemoryField.FIELD_OF_STUDY: (
            "my field", "my major", "what do i study", "رشته تحصیلی من", "رشته من", "رشته ام",
        ),
        MemoryField.PET_NAMES: (
            "my pet", "my dog", "my cat", "my pet names", "اسم حیوان خانگی من", "اسم حیوانات خانگی من",
            "اسم سگم", "اسم گربه ام",
        ),
    }
    return any(term in text for term in personal_terms[field])


@dataclass(frozen=True)
class MemoryReply:
    text: str
    language: str


@dataclass(frozen=True)
class PendingFact:
    fact: PersonalFact
    language: str
    expires_at: float


class PersonalMemoryAssistant:
    """Handle memory voice requests locally without involving the language model."""

    def __init__(
        self,
        repository: PersonalMemoryRepository,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._repository = repository
        self._clock = clock
        self._pending: PendingFact | None = None

    def handle(self, transcript: str, language: str) -> MemoryReply | None:
        """Handle a recognized memory command, proposal, or confirmation."""
        text = _normalize_transcript(transcript)
        language = "fa" if language == "fa" else "en"
        pending = self._pending
        if pending and self._clock() >= pending.expires_at:
            self._pending = None
            pending = None

        if pending and _AFFIRMATIVE.fullmatch(text):
            self._pending = None
            self._repository.save_fact(pending.fact.field, pending.fact.value)
            return _saved_reply(pending.fact, pending.language)
        if pending and _REFUSAL.fullmatch(text):
            self._pending = None
            return MemoryReply(
                "باشه، ذخیره نکردم." if pending.language == "fa" else "Okay, I did not save it.",
                pending.language,
            )

        # Any other spoken turn makes the pending proposal ineligible. A new
        # explicit memory command can still be handled on this same turn.
        self._pending = None

        note_reply = self._handle_note_command(text, language)
        if note_reply is not None:
            return note_reply

        explicit, fact_text = _strip_explicit_prefix(text)
        update_fact = _extract_update_fact(fact_text)
        if not explicit and not update_fact:
            field_reply = self._handle_field_request(text, language)
            if field_reply is not None:
                return field_reply

        if update_fact:
            explicit = True
            candidate = update_fact
        else:
            candidate = _extract_fact(fact_text)
        if candidate:
            fact = normalize_fact(*candidate)
            if not fact:
                return _invalid_fact_reply(candidate[0], language)
            if explicit:
                self._repository.save_fact(fact.field, fact.value)
                return _saved_reply(fact, language)
            self._pending = PendingFact(fact, language, self._clock() + PROPOSAL_SECONDS)
            return _proposal_reply(fact, language)

        return None

    def _handle_field_request(self, text: str, language: str) -> MemoryReply | None:
        field = _requested_field(text)
        if field is None:
            return None
        if _is_forget_command(text):
            if self._repository.forget_fact(field):
                return MemoryReply(
                    f"اطلاعات { _field_label(field, 'fa') } را فراموش کردم."
                    if language == "fa"
                    else f"I forgot your {_field_label(field, 'en')}.",
                    language,
                )
            return _missing_fact_reply(field, language)
        value = self._repository.get_fact(field)
        if value is None:
            return _missing_fact_reply(field, language)
        return _recalled_reply(value, language)

    def _handle_note_command(self, text: str, language: str) -> MemoryReply | None:
        save_match = re.match(
            r"^(?:save|remember|keep|make)\s+(?:a\s+)?note\s*[:,]?\s*(.+)$",
            text,
            re.IGNORECASE,
        )
        if not save_match:
            save_match = re.match(
                r"^this\s+(?:is\s+)?a?\s*note\s*[:,]?\s*(.+)$", text, re.IGNORECASE
            )
        if not save_match:
            save_match = re.match(
                r"^(?:یادداشت کن|این را یادداشت کن|این رو یادداشت کن|"
                r"(?:ذخیره کن|یادم بمونه)\s+(?:این\s+)?یادداشت)\s*[:،]?\s*(.+)$",
                text,
            )
        if save_match:
            note = normalize_note(save_match.group(1))
            if note is None:
                return MemoryReply(
            "یادداشت باید بین ۱ تا ۱۲۰ نویسه باشد."
            if language == "fa"
            else "A note must be between 1 and 120 characters.",
                    language,
                )
            inserted = self._repository.add_note(note)
            response = "یادداشت را ذخیره کردم." if language == "fa" else "I saved that note."
            if not inserted:
                response = "این یادداشت از قبل ذخیره شده است." if language == "fa" else "That note is already saved."
            return MemoryReply(response, language)

        if re.fullmatch(
            r"(?:list|show|read)(?:\s+me)?\s+(?:my\s+)?notes?\W*|"
            r"what\s+are\s+my\s+notes\W*|what\s+notes\s+(?:did\s+i\s+save|have\s+i\s+saved)\W*|"
            r"(?:یادداشت(?:های من)?|یادداشت هام|یادداشت ام)\s*(?:(?:را|رو)\s*)?(?:فهرست کن|بگو|بخون)?\W*",
            text,
            re.IGNORECASE,
        ):
            notes = self._repository.latest_notes(3)
            if not notes:
                return MemoryReply("یادداشتی ذخیره نشده." if language == "fa" else "You have no saved notes.", language)
            return MemoryReply(
                "سه یادداشت آخر: " + "؛ ".join(notes) if language == "fa" else "Your latest notes: " + "; ".join(notes),
                language,
            )

        delete_match = re.match(
            r"^(?:delete|remove|forget)\s+(?:my\s+)?note\s*[:,]?\s*(.+)$",
            text,
            re.IGNORECASE,
        )
        if not delete_match:
            delete_match = re.match(r"^forget\s+this\s+note\s*[:,]?\s*(.+)$", text, re.IGNORECASE)
        if not delete_match:
            delete_match = re.match(
                r"^(?:یادداشت(?:م)? (?:را|رو) حذف کن|این یادداشت (?:را|رو) فراموش کن)\s*[:،]?\s*(.+)$",
                text,
            )
        if delete_match:
            requested_note = normalize_note(delete_match.group(1).strip().strip('"“”'))
            deleted = bool(requested_note and self._repository.delete_note(requested_note.text))
            response = "یادداشت را حذف کردم." if language == "fa" else "I deleted that note."
            if not deleted:
                response = "یادداشتی با همین متن پیدا نکردم." if language == "fa" else "I could not find a note with that exact text."
            return MemoryReply(response, language)

        return None


def _normalize_transcript(text: str) -> str:
    normalized = text.translate(_PERSIAN_DIGITS).replace("\u200c", " ")
    normalized = normalized.replace("ي", "ی").replace("ك", "ک").replace("’", "'")
    return " ".join(normalized.split()).strip()


def _strip_explicit_prefix(text: str) -> tuple[bool, str]:
    match = _EXPLICIT_PREFIX.match(text) or _PERSIAN_EXPLICIT_PREFIX.match(text)
    return (True, text[match.end():].strip()) if match else (False, text)


def _extract_fact(text: str) -> tuple[MemoryField, str] | None:
    value = text.strip().rstrip(".?!،؟")
    for field, patterns in _FIELD_PATTERNS.items():
        for pattern in patterns:
            match = re.search(pattern, value, re.IGNORECASE)
            if match:
                extracted = match.group(1).strip().strip('"“”\' ')
                extracted = re.sub(r"\s+(?:است|هست|ه)$", "", extracted).strip()
                if extracted:
                    return field, extracted
    return None


def _extract_update_fact(text: str) -> tuple[MemoryField, str] | None:
    value = text.strip().rstrip(".?!،؟")
    for field, patterns in _UPDATE_PATTERNS.items():
        for pattern in patterns:
            match = re.search(pattern, value, re.IGNORECASE)
            if match:
                extracted = match.group(1).strip().strip('"“”\' ')
                if extracted:
                    return field, extracted
    return None


def _requested_field(text: str) -> MemoryField | None:
    normalized = text.casefold()
    is_question = any(mark in text for mark in ("?", "؟")) or _is_forget_command(text) or any(
        word in normalized
        for word in ("what", "when", "tell", "remember", "چیه", "چیست", "کیه", "کیست", "بگو")
    )
    if not is_question:
        return None
    for field, names in _FIELD_NAMES:
        if any(name in normalized for name in names):
            return field
    return None


def _is_forget_command(text: str) -> bool:
    return bool(re.search(r"\b(?:forget|delete|remove)\b|فراموش کن|حذف کن", text, re.IGNORECASE))


def _field_label(field: MemoryField, language: str) -> str:
    labels = {
        MemoryField.NAME: ("نامت", "name"),
        MemoryField.BIRTHDAY: ("تاریخ تولدت", "birthday"),
        MemoryField.FIELD_OF_STUDY: ("رشته تحصیلی‌ات", "field of study"),
        MemoryField.PET_NAMES: ("اسم حیوان خانگی‌ات", "pet names"),
    }
    return labels[field][0 if language == "fa" else 1]


def _saved_reply(fact: PersonalFact, language: str) -> MemoryReply:
    if language == "fa":
        return MemoryReply(f"حتماً، { _field_label(fact.field, language) } را به خاطر می‌سپارم: {fact.value}.", language)
    return MemoryReply(f"I'll remember your {_field_label(fact.field, language)}: {fact.value}.", language)


def _proposal_reply(fact: PersonalFact, language: str) -> MemoryReply:
    if language == "fa":
        return MemoryReply(f"می‌خواهی { _field_label(fact.field, language) } را ذخیره کنم: {fact.value}؟ تا ۳۰ ثانیه بگو بله.", language)
    return MemoryReply(f"Would you like me to save your {_field_label(fact.field, language)} as {fact.value}? Say yes within 30 seconds.", language)


def _invalid_fact_reply(field: MemoryField, language: str) -> MemoryReply:
    if field == MemoryField.BIRTHDAY:
        return MemoryReply(
            "تاریخ تولد را با ماه و روز معتبر بگو؛ مثلاً ۲ مه." if language == "fa" else "Please give a valid birthday, such as May 2.",
            language,
        )
    return MemoryReply(
        "این مقدار معتبر نیست و ذخیره نشد." if language == "fa" else "That value is not valid, so I did not save it.",
        language,
    )


def _missing_fact_reply(field: MemoryField, language: str) -> MemoryReply:
    return MemoryReply(
        f"{_field_label(field, language)} را ذخیره‌شده ندارم." if language == "fa" else f"I do not have your {_field_label(field, language)} saved.",
        language,
    )


def _recalled_reply(value: str, language: str) -> MemoryReply:
    return MemoryReply(value, language)
