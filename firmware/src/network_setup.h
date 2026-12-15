#pragma once

#include <TFT_eSPI.h>
#include <stdint.h>

void beginNetworkSetup(TFT_eSPI& screen);
void pollNetworkSetup();
void openNetworkSetup();
void closeNetworkSetup();
bool networkSetupVisible();
const char* networkHost();
uint16_t networkHostPort();
