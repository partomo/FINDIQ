#pragma once

#include <TFT_eSPI.h>

void loadTouchCalibration();
bool touchCalibrated();
bool touchCalibrationActive();
void startTouchCalibration(TFT_eSPI& screen);
void captureTouchCalibration(int rawX, int rawY);
void mapTouch(int rawX, int rawY, int& x, int& y);
