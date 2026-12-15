#pragma once

#include "audio_diagnostic.h"

void pollNetworkAudio(bool usbOrSetupActive);
AudioPacketSink networkAudioSink();
const char* takeNetworkFaceState();
bool takeNetworkBitmap(const uint8_t*& data, uint32_t& timeoutMs);
bool sendNetworkTap(const char* source);
