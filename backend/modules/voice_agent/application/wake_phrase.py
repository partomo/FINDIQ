"""Recognize Fındıq and the Persian name in a local speech transcript."""

import re


# Recognizers may split the name, change a vowel or final consonant, or add diacritics.
_PERSIAN_MARKS = r"[\u064b-\u0652]*"
_PERSIAN_NAME = (
    rf"\u0641{_PERSIAN_MARKS}[\u0627\u0622]?\u0646{_PERSIAN_MARKS}[\s-]*"
    rf"\u062f{_PERSIAN_MARKS}[\s-]*(?:\u0648?[\u0642\u063a\u06a9\u0643\u06af]|\u0648\u0631){_PERSIAN_MARKS}"
)
_PERSIAN_GREETINGS = r"\u0633\u0644\u0627\u0645|\u062f\u0631\u0648\u062f"  # Salam and dorood.
_ENGLISH_NAME = (
    r"(?:f[aeiouı]?n[\s-]*d(?:oo|ou|aw|ow|[aeiouı])?(?:gh|ck|[qkgc])"
    r"|fando|san[\s-]*dog|kan[\s-]*do[gk])"
)

_WAKE_PREFIX = re.compile(
    r'''^[\s"'«»]*'''
    rf"(?:(?:hey|hi|hello|okay|ok|{_PERSIAN_GREETINGS})[\s\u060c,;:!?\u061f\-—]+)?"
    rf"(?:{_PERSIAN_NAME}|{_ENGLISH_NAME})"
    r'''(?![\w\u200c\u200d])[\s\u060c,:\u061b;\u061f?!.…\-—"'«»]*''',
    re.IGNORECASE,
)


def command_after_wake_phrase(transcript: str) -> str | None:
    """Return the command after the name, or None when no wake phrase is present."""
    match = _WAKE_PREFIX.match(transcript)
    if match is None:
        return None
    return transcript[match.end():].strip()
