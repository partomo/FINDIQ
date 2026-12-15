#pragma once

#include <stddef.h>
#include <stdint.h>

void playSerialPcm(const uint8_t* data, size_t length);
void stopSerialPlayback();

bool startAudioDiagnostic();
void pollAudioDiagnostic();
void playAudioTestTone();
void startAudioMonitor();
void stopAudioMonitor();
bool isAudioMonitorActive();
