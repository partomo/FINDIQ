"""Recognize Fındıq and the Persian name in a local speech transcript."""

import re


# Recognizers may split the name, change a vowel or final consonant, or add diacritics.
_PERSIAN_MARKS = r"[\u064b-\u0652]*"
_PERSIAN_NAME = (
    rf"\u0641{_PERSIAN_MARKS}[\u0627\u0622]?\u0646{_PERSIAN_MARKS}[\s-]*"
    rf"\u062f{_PERSIAN_MARKS}[\s-]*(?:\u0648?[\u0642\u063a\u06a9\u0643\u06af]|\u0648\u0631){_PERSIAN_MARKS}"
)
_PERSIAN_GREETINGS = r"\u0633\u0644\u0627\u0645|\u062f\u0631\u0648\u062f"  # Salam and dorood.
_ENGLISH_WAKE_GREETINGS = (
    r"hey(?:\s+there)?|hi(?:\s+there)?|hello(?:\s+there)?|"
    r"how\s+are\s+you(?:\s+doing)?|what(?:'|’)s\s+up|whats\s+up|"
    r"good\s+(?:morning|afternoon|evening)|are\s+you\s+there|wake\s+up"
)
_WAKE_PUNCTUATION = r"[\s\u060c,;:\u061b!?\u061f\-—]+"
_TRAILING_PUNCTUATION = r"[\s\u060c,:\u061b;\u061f?!.…\-—\"'«»]*"
_ENGLISH_NAME = (
    r"(?:f[aeiouı]?n[\s-]*d(?:oo|ou|aw|ow|[aeiouı])?(?:gh|ck|[qkgc])"
    r"|fando|san[\s-]*dog|kan[\s-]*do[gk])"
)

_WAKE_PREFIX = re.compile(
    r'''^[\s"'«»]*'''
    rf"(?:"
    rf"(?:(?:{_ENGLISH_WAKE_GREETINGS}|okay|ok|{_PERSIAN_GREETINGS}){_WAKE_PUNCTUATION})?"
    rf"(?:{_PERSIAN_NAME}|{_ENGLISH_NAME})(?![\w\u200c\u200d])"
    rf"|(?:{_ENGLISH_WAKE_GREETINGS}|{_PERSIAN_GREETINGS})(?![\w\u200c\u200d])"
    rf")"
    rf"{_TRAILING_PUNCTUATION}",
    re.IGNORECASE,
)


def command_after_wake_phrase(transcript: str) -> str | None:
    """Return text after a recognized wake phrase, or None when none is present."""
    match = _WAKE_PREFIX.match(transcript)
    if match is None:
        return None
    return transcript[match.end():].strip()
