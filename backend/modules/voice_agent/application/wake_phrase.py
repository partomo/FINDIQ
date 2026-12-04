"""Recognize Fındıq and the Persian name in a local speech transcript."""

import re


# Recognizers may split the name, change a vowel or final consonant, or add diacritics.
_PERSIAN_MARKS = r"[\u064b-\u0652]*"
_PERSIAN_NAME = rf"ف{_PERSIAN_MARKS}[اآ]?ن{_PERSIAN_MARKS}[\s-]*د{_PERSIAN_MARKS}[\s-]*(?:و?[قغکكگ]|ور){_PERSIAN_MARKS}"
_ENGLISH_NAME = (
    r"(?:f[aeiouı]?n[\s-]*d(?:oo|ou|aw|ow|[aeiouı])?(?:gh|ck|[qkgc])"
    r"|fando|san[\s-]*dog|kan[\s-]*do[gk])"
)

_WAKE_PREFIX = re.compile(
    r'''^[\s"'«»]*(?:(?:hey|hi|hello|okay|ok|سلام|درود)[\s،,;:!?؟\-—]+)?'''
    rf"(?:{_PERSIAN_NAME}|{_ENGLISH_NAME})"
    r'''(?![\w\u200c\u200d])[\s،,:؛;؟?!.…\-—"'«»]*''',
    re.IGNORECASE,
)


def command_after_wake_phrase(transcript: str) -> str | None:
    """Return the command after the name, or None when no wake phrase is present."""
    match = _WAKE_PREFIX.match(transcript)
    if match is None:
        return None
    return transcript[match.end():].strip()
