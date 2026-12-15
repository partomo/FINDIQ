"""Run touchscreen reactions without starting the voice agent."""

import time

from backend.modules.voice_agent.infrastructure.serial_audio_protocol import open_inmp441_stream, STOP_COMMAND
from backend.modules.voice_agent.infrastructure.serial_touch_protocol import StreamDecoder, TouchSample
from backend.modules.voice_agent.infrastructure.touch_gestures import TouchGestures
from backend.modules.voice_agent.infrastructure.touch_sound import TouchSoundPlayer


def run_touch_test(port_name: str, output_device: int | None = None) -> None:
    port = open_inmp441_stream(port_name, framed=True)
    player = TouchSoundPlayer(output_device)
    decoder = StreamDecoder()
    gestures = TouchGestures()
    try:
        print("Touch test ready. Tap twice, rub, or hold the screen. Ctrl+C to stop.", flush=True)
        while True:
            packets = decoder.feed(port.read(max(1, min(port.in_waiting, 4096))))
            now = time.monotonic()
            reactions = []
            for packet in packets:
                if isinstance(packet, TouchSample):
                    reactions.extend(gestures.update(packet, now))
            reactions.extend(gestures.tick(now))
            for reaction in reactions:
                print(f"Touch: {reaction.value}", flush=True)
                player.play(reaction)
    finally:
        try:
            port.write(STOP_COMMAND)
            port.flush()
        finally:
            port.close()
            player.close()
