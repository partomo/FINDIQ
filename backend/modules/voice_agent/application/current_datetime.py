"""Answer current date and time questions from the host clock."""

from collections.abc import Callable
from datetime import datetime
import re
from zoneinfo import ZoneInfo

import jdatetime


TEHRAN_TIMEZONE = ZoneInfo("Asia/Tehran")
_PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_DATE_REQUESTS = {
    "what is the date",
    "whats the date",
    "what is todays date",
    "whats todays date",
    "what is the date today",
    "whats the date today",
    "what date is it today",
    "what day is it today",
    "todays date",
    "date today",
    "امروز چه تاریخی است",
    "امروز چه تاریخی هست",
    "امروز چه تاریخیه",
    "امروز تاریخ چنده",
    "امروز تاریخ چندمه",
    "امروز چندمه",
    "تاریخ امروز چیه",
    "تاریخ امروز چیست",
    "تاریخ امروز",
    "امروز تاریخ امروز چیه",
    "امروز چه روزیه",
    "امروز چه روزی است",
}
_TIME_REQUESTS = {
    "what time is it",
    "what is the time",
    "whats the time",
    "tell me the time",
    "current time",
    "time now",
    "ساعت چنده",
    "ساعت چند است",
    "الان ساعت چنده",
    "الان ساعت چند است",
    "الان چه ساعتیه",
    "ساعت الان چنده",
    "زمان چنده",
    "زمان الان چنده",
}
_DATE_TIME_REQUESTS = {
    "what is the date and time",
    "whats the date and time",
    "what is todays date and time",
    "whats todays date and time",
    "what are the date and time",
    "تاریخ و ساعت چنده",
    "تاریخ و ساعت الان چنده",
    "امروز تاریخ و ساعت چنده",
}


class CurrentDateTimeAssistant:
    """Handle direct date and time questions without an LLM provider."""

    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or (lambda: datetime.now(TEHRAN_TIMEZONE))

    def handle(self, transcript: str, language: str) -> str | None:
        """Return a localized answer for a recognized current date/time question."""
        request = _normalize(transcript)
        asks_date = request in _DATE_REQUESTS
        asks_time = request in _TIME_REQUESTS
        asks_both = request in _DATE_TIME_REQUESTS
        if not (asks_date or asks_time or asks_both):
            return None

        now = self._clock().astimezone(TEHRAN_TIMEZONE)
        if language == "fa":
            parts = []
            if asks_date or asks_both:
                jalali_date = jdatetime.date.fromgregorian(date=now.date())
                date = f"{jalali_date:%Y/%m/%d}".translate(_PERSIAN_DIGITS)
                parts.append(f"امروز {date} است")
            if asks_time or asks_both:
                time = now.strftime("%H:%M").translate(_PERSIAN_DIGITS)
                parts.append(f"ساعت {time} به وقت تهران است")
            return ". ".join(parts) + "."

        parts = []
        if asks_date or asks_both:
            date = now.strftime("%B %d, %Y").replace(" 0", " ")
            parts.append(f"Today is {date}")
        if asks_time or asks_both:
            time = now.strftime("%I:%M %p").lstrip("0")
            parts.append(f"The time in Tehran is {time}")
        return ". ".join(parts) + "."


def _normalize(transcript: str) -> str:
    text = transcript.casefold().translate(str.maketrans({"ي": "ی", "ك": "ک", "‌": " "}))
    text = re.sub(r"(?<=\w)['’](?=\w)", "", text)
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()
