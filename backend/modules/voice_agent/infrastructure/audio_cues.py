"""Short PCM cues played through the selected host output."""

import math
import struct

from pipecat.frames.frames import OutputAudioRawFrame


def ready_beep(sample_rate: int) -> OutputAudioRawFrame:
    """Create a quiet, tapered tone for a recoverable robot error."""
    count = int(sample_rate * 0.14)
    ramp = max(1, int(sample_rate * 0.01))
    samples = [
        int(3500 * min(1.0, index / ramp, (count - 1 - index) / ramp)
            * math.sin(2 * math.pi * 660 * index / sample_rate))
        for index in range(count)
    ]
    return OutputAudioRawFrame(struct.pack(f"<{count}h", *samples), sample_rate, 1)
