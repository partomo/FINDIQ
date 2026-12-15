#pragma once

#include <stddef.h>
#include <stdint.h>

void playSerialPcm(const uint8_t* data, size_t length);
void stopSerialPlayback();

using AudioPacketSink = void (*)(const uint8_t* data, size_t length);

bool startAudioDiagnostic(bool captureEnabled = true);
void pollAudioDiagnostic(AudioPacketSink networkSink = nullptr);
bool setMicrophoneCaptureEnabled(bool enabled);
float microphoneLevel();
void playAudioTestTone();
void checkSpeakerSignals();
void startAudioMonitor();
void stopAudioMonitor();
bool isAudioMonitorActive();
