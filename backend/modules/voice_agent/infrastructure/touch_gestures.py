"""Recognize gestures on the resistive touchscreen from raw coordinates."""

from dataclasses import dataclass
from enum import Enum
from math import hypot

from backend.modules.voice_agent.infrastructure.serial_touch_protocol import TouchSample


class TouchReaction(Enum):
    TAP = "tap"
    DOUBLE_TAP = "double_tap"
    PET = "pet"
    HOLD = "hold"


@dataclass
class TouchGestures:
    """Classify debounced samples using displacement and monotonic time."""

    _down: bool = False
    _started: float = 0.0
    _anchor: tuple[int, int] = (0, 0)
    _last: tuple[int, int] = (0, 0)
    _travel: float = 0.0
    _pet: bool = False
    _held: bool = False
    _pending_tap: float | None = None

    def update(self, sample: TouchSample, now: float) -> list[TouchReaction]:
        reactions = self.tick(now)
        point = (sample.x, sample.y)
        if sample.pressed and not self._down:
            self._down = True
            self._started = now
            self._anchor = self._last = point
            self._travel = 0
            self._pet = self._held = False
        elif sample.pressed:
            # Accumulate only movements larger than typical resistive jitter.
            distance = hypot(point[0] - self._anchor[0], point[1] - self._anchor[1])
            if distance >= 180:
                self._travel += distance
                self._anchor = point
            self._last = point
            if self._travel >= 650 and not self._pet:
                self._pet = True
                self._pending_tap = None
                reactions.append(TouchReaction.PET)
            if now - self._started >= 1.2 and not self._pet and not self._held:
                self._held = True
                self._pending_tap = None
                reactions.append(TouchReaction.HOLD)
        elif self._down:
            self._down = False
            if not self._pet and not self._held and now - self._started < 1.2:
                if self._pending_tap is not None and now - self._pending_tap <= 0.45:
                    self._pending_tap = None
                    reactions.append(TouchReaction.DOUBLE_TAP)
                else:
                    self._pending_tap = now
        return reactions

    def tick(self, now: float) -> list[TouchReaction]:
        if self._pending_tap is not None and now - self._pending_tap > 0.45:
            self._pending_tap = None
            return [TouchReaction.TAP]
        return []
