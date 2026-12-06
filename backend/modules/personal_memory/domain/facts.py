"""Domain types and validation for owner-approved personal facts."""

from dataclasses import dataclass
from enum import StrEnum
import calendar
import re


class MemoryField(StrEnum):
    NAME = "name"
    BIRTHDAY = "birthday"
    FIELD_OF_STUDY = "field_of_study"
    PET_NAMES = "pet_names"


@dataclass(frozen=True)
class PersonalFact:
    field: MemoryField
    value: str


@dataclass(frozen=True)
class PersonalNote:
    text: str


_ENGLISH_MONTHS = {
    month.lower(): index for index, month in enumerate(calendar.month_name) if month
}
_ENGLISH_MONTHS.update(
    {month.lower(): index for index, month in enumerate(calendar.month_abbr) if month}
)
_PERSIAN_MONTHS = {
    "ژانویه": 1,
    "فوریه": 2,
    "مارس": 3,
    "آوریل": 4,
    "مه": 5,
    "می": 5,
    "ژوئن": 6,
    "ژوئیه": 7,
    "اوت": 8,
    "سپتامبر": 9,
    "اکتبر": 10,
    "نوامبر": 11,
    "دسامبر": 12,
}
_MONTH_PATTERN = "|".join(
    sorted(
        (re.escape(month) for month in (*_ENGLISH_MONTHS, *_PERSIAN_MONTHS)),
        key=len,
        reverse=True,
    )
)
_PERSIAN_ORDINAL_DAYS = {
    "اول": 1,
    "یکم": 1,
    "دوم": 2,
    "سوم": 3,
    "چهارم": 4,
    "پنجم": 5,
    "ششم": 6,
    "هفتم": 7,
    "هشتم": 8,
    "نهم": 9,
    "دهم": 10,
    "یازدهم": 11,
    "دوازدهم": 12,
    "سیزدهم": 13,
    "چهاردهم": 14,
    "پانزدهم": 15,
    "شانزدهم": 16,
    "هفدهم": 17,
    "هجدهم": 18,
    "نوزدهم": 19,
    "بیستم": 20,
}
_MONTH_FIRST = re.compile(rf"^({_MONTH_PATTERN})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?$", re.IGNORECASE)
_DAY_FIRST = re.compile(rf"^(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_PATTERN})\.?$", re.IGNORECASE)
_ISO_DATE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_NUMERIC_DATE = re.compile(r"^(\d{1,2})[/-](\d{1,2})$")


def normalize_fact(field: MemoryField, value: str) -> PersonalFact | None:
    """Normalize and validate a supported profile value before it is stored."""
    normalized = " ".join(value.strip().strip(" .,!؟،؛").split())
    if not normalized or len(normalized) > 120 or any(ord(char) < 32 for char in normalized):
        return None
    if field == MemoryField.BIRTHDAY and not _is_valid_birthday(normalized):
        return None
    return PersonalFact(field=field, value=normalized)


def normalize_note(value: str) -> PersonalNote | None:
    """Normalize a short owner-written note and enforce its storage limit."""
    normalized = " ".join(value.strip().strip(" .,!؟،؛").split())
    if not normalized or len(normalized) > 120 or any(ord(char) < 32 for char in normalized):
        return None
    return PersonalNote(text=normalized)


def _is_valid_birthday(value: str) -> bool:
    candidate = value.casefold().replace(" of ", " ").strip()
    ordinal_match = re.fullmatch(r"(\S+)\s+(?:ماه\s+)?(\S+)", candidate)
    if ordinal_match and ordinal_match.group(1) in _PERSIAN_ORDINAL_DAYS:
        day = _PERSIAN_ORDINAL_DAYS[ordinal_match.group(1)]
        month = _month_number(ordinal_match.group(2))
        return _valid_month_day(month, day)

    iso_match = _ISO_DATE.fullmatch(candidate)
    if iso_match:
        year, month, day = map(int, iso_match.groups())
        return 1 <= year <= 9999 and 1 <= month <= 12 and 1 <= day <= calendar.monthrange(year, month)[1]

    month_first = _MONTH_FIRST.fullmatch(candidate)
    day_first = _DAY_FIRST.fullmatch(candidate)
    if month_first:
        month_name, day_text = month_first.groups()
        month = _month_number(month_name)
        return _valid_month_day(month, int(day_text))
    if day_first:
        day_text, month_name = day_first.groups()
        month = _month_number(month_name)
        return _valid_month_day(month, int(day_text))

    numeric = _NUMERIC_DATE.fullmatch(candidate)
    if numeric:
        month, day = map(int, numeric.groups())
        return _valid_month_day(month, day)

    return False


def _month_number(name: str) -> int:
    normalized = name.casefold().rstrip(".")
    return _ENGLISH_MONTHS.get(normalized, _PERSIAN_MONTHS.get(normalized, 0))


def _valid_month_day(month: int, day: int) -> bool:
    return 1 <= month <= 12 and 1 <= day <= calendar.monthrange(2000, month)[1]
