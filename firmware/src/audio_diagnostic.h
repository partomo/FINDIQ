#pragma once

#include <stddef.h>
#include <stdint.h>

void playSerialPcm(const uint8_t* data, size_t length);
void stopSerialPlayback();

using AudioPacketSink = void (*)(const uint8_t* data, size_t length);

bool startAudioDiagnostic();
void pollAudioDiagnostic(AudioPacketSink networkSink = nullptr);
void playAudioTestTone();
void checkSpeakerSignals();
void startAudioMonitor();
void stopAudioMonitor();
bool isAudioMonitorActive();
