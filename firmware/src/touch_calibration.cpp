#include "touch_calibration.h"

#include <Preferences.h>
#include <cmath>

namespace {
struct Calibration {
    uint32_t version;
    int32_t x[3];
    int32_t y[3];
};
constexpr int kTargetX[] = {16, 224, 16};
constexpr int kTargetY[] = {16, 16, 304};
Calibration saved = {}, current = {};
bool valid = false;
int target = -1;
TFT_eSPI* screen = nullptr;

int64_t determinant(const Calibration& value) {
    return static_cast<int64_t>(value.x[1] - value.x[0]) * (value.y[2] - value.y[0]) -
           static_cast<int64_t>(value.y[1] - value.y[0]) * (value.x[2] - value.x[0]);
}

void drawTarget() {
    screen->fillScreen(TFT_BLACK);
    screen->drawCircle(kTargetX[target], kTargetY[target], 10, TFT_CYAN);
    screen->drawFastHLine(kTargetX[target] - 8, kTargetY[target], 17, TFT_WHITE);
    screen->drawFastVLine(kTargetX[target], kTargetY[target] - 8, 17, TFT_WHITE);
    screen->setTextColor(TFT_WHITE, TFT_BLACK);
    screen->setTextSize(1);
    screen->setCursor(60, 155);
    screen->println("Touch the target");
}
}

void loadTouchCalibration() {
    Preferences prefs;
    if (!prefs.begin("findiq-touch", true)) return;
    if (prefs.getBytesLength("calibration") == sizeof(saved) &&
        prefs.getBytes("calibration", &saved, sizeof(saved)) == sizeof(saved))
        valid = saved.version == 1 && std::abs(determinant(saved)) > 100000;
    prefs.end();
}

bool touchCalibrated() { return valid; }
bool touchCalibrationActive() { return target >= 0; }

void startTouchCalibration(TFT_eSPI& display) {
    screen = &display;
    current = {};
    current.version = 1;
    target = 0;
    drawTarget();
}

void captureTouchCalibration(int rawX, int rawY) {
    if (target < 0) return;
    current.x[target] = rawX;
    current.y[target] = rawY;
    if (++target < 3) { drawTarget(); return; }
    if (std::abs(determinant(current)) > 100000) {
        Preferences prefs;
        if (prefs.begin("findiq-touch", false)) {
            if (prefs.putBytes("calibration", &current, sizeof(current)) == sizeof(current)) {
                saved = current;
                valid = true;
                prefs.end();
                target = -1;
                return;
            }
            prefs.end();
        }
    }
    target = 0;
    drawTarget();
}

void mapTouch(int rawX, int rawY, int& x, int& y) {
    if (!valid) {
        x = constrain(rawX * 240 / 4096, 0, 239);
        y = constrain(rawY * 320 / 4096, 0, 319);
        return;
    }
    const double dx1 = saved.x[1] - saved.x[0], dy1 = saved.y[1] - saved.y[0];
    const double dx2 = saved.x[2] - saved.x[0], dy2 = saved.y[2] - saved.y[0];
    const double dx = rawX - saved.x[0], dy = rawY - saved.y[0];
    const double det = dx1 * dy2 - dy1 * dx2;
    x = constrain(static_cast<int>(16 + 208 * (dx * dy2 - dy * dx2) / det), 0, 239);
    y = constrain(static_cast<int>(16 + 288 * (dx1 * dy - dy1 * dx) / det), 0, 319);
}
