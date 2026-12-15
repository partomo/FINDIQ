#include "stream_packets.h"

namespace {
bool framed = false;
}

void setFramedStream(bool enabled) {
    framed = enabled;
}

bool isFramedStream() {
    return framed;
}

void sendStreamPacket(uint8_t kind, const uint8_t* data, uint16_t length) {
    const uint8_t header[] = {kind, static_cast<uint8_t>(length), static_cast<uint8_t>(length >> 8)};
    Serial.write(header, sizeof(header));
    Serial.write(data, length);
}

void sendTouchSample(bool pressed, uint16_t x, uint16_t y) {
    const uint8_t data[] = {static_cast<uint8_t>(pressed), static_cast<uint8_t>(x),
        static_cast<uint8_t>(x >> 8), static_cast<uint8_t>(y), static_cast<uint8_t>(y >> 8)};
    sendStreamPacket('T', data, sizeof(data));
}
