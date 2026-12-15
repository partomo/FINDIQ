#pragma once

#include "audio_diagnostic.h"

void pollNetworkAudio(bool usbOrSetupActive);
AudioPacketSink networkAudioSink();
