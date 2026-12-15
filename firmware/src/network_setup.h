#pragma once

#include <TFT_eSPI.h>

void beginNetworkSetup(TFT_eSPI& screen);
void pollNetworkSetup();
void openNetworkSetup();
void closeNetworkSetup();
bool networkSetupVisible();
