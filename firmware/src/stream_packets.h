#pragma once

#include <Arduino.h>

// Framed USB stream used when touch and microphone data share the connection.
void setFramedStream(bool enabled);
bool isFramedStream();
void sendStreamPacket(uint8_t kind, const uint8_t* data, uint16_t length);
void sendTouchSample(bool pressed, uint16_t x, uint16_t y);
