"""Decode the multiplexed USB microphone and touch stream."""

from dataclasses import dataclass
import struct


@dataclass(frozen=True)
class TouchSample:
    pressed: bool
    x: int
    y: int


@dataclass(frozen=True)
class StartTap:
    source: str


class StreamDecoder:
    """Incrementally decode packets across arbitrary serial read boundaries."""

    def __init__(self) -> None:
        self._buffer = bytearray()

    def feed(self, data: bytes) -> list[bytes | TouchSample | StartTap]:
        self._buffer.extend(data)
        packets: list[bytes | TouchSample | StartTap] = []
        while len(self._buffer) >= 3:
            kind = self._buffer[0]
            length = int.from_bytes(self._buffer[1:3], "little")
            if not ((kind == ord("M") and 0 < length <= 512 and length % 2 == 0)
                    or (kind == ord("T") and length == 5)
                    or (kind == ord("K") and length == 1)):
                raise ValueError("Invalid robot stream packet header.")
            if len(self._buffer) < 3 + length:
                break
            payload = bytes(self._buffer[3:3 + length])
            del self._buffer[:3 + length]
            if kind == ord("M"):
                packets.append(payload)
            elif kind == ord("K"):
                if payload[0] not in (1, 2):
                    raise ValueError("Invalid robot start control.")
                packets.append(StartTap("screen" if payload[0] == 1 else "ttp223"))
            else:
                pressed, x, y = struct.unpack("<BHH", payload)
                if pressed > 1 or x > 4095 or y > 4095:
                    raise ValueError("Invalid robot touch sample.")
                packets.append(TouchSample(bool(pressed), x, y))
        return packets
