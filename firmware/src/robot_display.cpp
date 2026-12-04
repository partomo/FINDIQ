#include "robot_display.h"

#include <math.h>

namespace {
constexpr int kCenterX = 120;
constexpr int kBackgroundY = 0;
constexpr uint16_t kBackground = 0x0841;
constexpr uint16_t kFaceColor = TFT_CYAN;

const char* label(FaceState state) {
    switch (state) {
        case FaceState::Idle: return "IDLE";
        case FaceState::Listening: return "LISTENING";
        case FaceState::Processing: return "PROCESSING";
        case FaceState::Speaking: return "SPEAKING";
        case FaceState::MicrophoneOff: return "MICROPHONE OFF";
        case FaceState::Error: return "ERROR";
    }
    return "";
}
}

void RobotDisplay::begin(TFT_eSPI& screen) {
    screen_ = &screen;
    screen_->setRotation(0);
    nextBlink_ = millis() + 1800;
    render(millis());
}

void RobotDisplay::setState(FaceState state) {
    if (state_ == state) return;
    state_ = state;
    dirty_ = true;
}

void RobotDisplay::setGaze(float x, float y) {
    gazeX_ = constrain(x, -1.0f, 1.0f);
    gazeY_ = constrain(y, -1.0f, 1.0f);
    dirty_ = true;
}

void RobotDisplay::blink() {
    blinkUntil_ = millis() + 130;
    dirty_ = true;
}

void RobotDisplay::update(uint32_t now) {
    if (now >= nextBlink_) {
        blink();
        nextBlink_ = now + 2200 + random(2200);
    }
    if (state_ == FaceState::Idle) {
        gazeX_ = sinf(now / 1700.0f) * 0.18f;
        gazeY_ = sinf(now / 2300.0f) * 0.12f;
    }
    if (now - lastFrame_ < 40) return;
    lastFrame_ = now;
    render(now);
}

void RobotDisplay::render(uint32_t now) {
    if (!screen_) return;
    screen_->fillScreen(kBackground);

    // Antenna, ears, and rounded head shell.
    screen_->drawLine(kCenterX, 37, kCenterX, 58, kFaceColor);
    screen_->fillCircle(kCenterX, 31, 8, kFaceColor);
    screen_->fillRoundRect(27, 89, 15, 49, 7, kFaceColor);
    screen_->fillRoundRect(198, 89, 15, 49, 7, kFaceColor);
    screen_->drawRoundRect(39, 55, 162, 175, 37, kFaceColor);

    const int gazeX = static_cast<int>(gazeX_ * 8.0f);
    const int gazeY = static_cast<int>(gazeY_ * 6.0f);
    const int eyeY = 99 + gazeY;
    const bool blinkNow = now < blinkUntil_;
    const bool worried = state_ == FaceState::Error;
    const bool sleepy = state_ == FaceState::MicrophoneOff;
    int eyeHeight = blinkNow ? 4 : sleepy ? 24 : worried ? 38 : 45;
    if (state_ == FaceState::Listening) eyeHeight = blinkNow ? 4 : 50;
    const int leftX = 69 + gazeX;
    const int rightX = 144 + gazeX;

    screen_->fillRoundRect(leftX, eyeY, 32, eyeHeight, 15, kFaceColor);
    screen_->fillRoundRect(rightX, eyeY, 32, eyeHeight, 15, kFaceColor);
    if (!blinkNow && !sleepy) {
        const int pupilY = eyeY + eyeHeight / 2 + (state_ == FaceState::Processing ? -7 : 1);
        screen_->fillCircle(leftX + 16, pupilY, 9, kBackground);
        screen_->fillCircle(rightX + 16, pupilY, 9, kBackground);
        screen_->fillCircle(leftX + 19, pupilY - 4, 3, TFT_WHITE);
        screen_->fillCircle(rightX + 19, pupilY - 4, 3, TFT_WHITE);
    }
    if (worried) {
        screen_->drawLine(leftX - 1, eyeY - 6, leftX + 16, eyeY - 11, kFaceColor);
        screen_->drawLine(rightX + 14, eyeY - 11, rightX + 31, eyeY - 6, kFaceColor);
    }

    if (state_ == FaceState::Listening) {
        const int radius = 17 + static_cast<int>((now / 180) % 8);
        screen_->drawCircle(kCenterX, 190, radius, TFT_GREEN);
        screen_->drawCircle(kCenterX, 190, radius + 7, TFT_GREEN);
        screen_->drawLine(103, 194, 113, 201, TFT_GREEN);
        screen_->drawLine(113, 201, 129, 183, TFT_GREEN);
    } else if (state_ == FaceState::Speaking) {
        const int mouthHeight = 12 + static_cast<int>((now / 110) % 4) * 4;
        screen_->fillRoundRect(102, 187, 36, mouthHeight, 12, TFT_ORANGE);
        screen_->drawCircle(33, 115, 17 + (now / 150) % 5, TFT_ORANGE);
        screen_->drawCircle(207, 115, 17 + (now / 150) % 5, TFT_ORANGE);
    } else if (state_ == FaceState::Processing) {
        const int activeDot = static_cast<int>((now / 240) % 3);
        for (int i = 0; i < 3; ++i) {
            screen_->fillCircle(102 + i * 18, 194, i == activeDot ? 5 : 3, TFT_YELLOW);
        }
    } else if (state_ == FaceState::MicrophoneOff) {
        screen_->drawCircle(kCenterX, 195, 15, TFT_RED);
        screen_->drawLine(107, 182, 133, 208, TFT_RED);
        screen_->drawLine(133, 182, 107, 208, TFT_RED);
    } else if (state_ == FaceState::Error) {
        screen_->drawTriangle(kCenterX, 180, 99, 211, 141, 211, TFT_RED);
        screen_->drawLine(kCenterX, 190, kCenterX, 200, TFT_RED);
        screen_->fillCircle(kCenterX, 205, 2, TFT_RED);
    } else {
        screen_->drawLine(101, 191, 110, 200, kFaceColor);
        screen_->drawLine(110, 200, 120, 204, kFaceColor);
        screen_->drawLine(120, 204, 130, 200, kFaceColor);
        screen_->drawLine(130, 200, 139, 191, kFaceColor);
    }

    screen_->setTextDatum(MC_DATUM);
    screen_->setTextColor(TFT_WHITE, kBackground);
    screen_->drawString(label(state_), kCenterX, 253, 2);
    const uint16_t button = state_ == FaceState::Listening ? TFT_GREEN : TFT_DARKGREY;
    screen_->fillRoundRect(58, 278, 124, 28, 8, button);
    screen_->setTextColor(TFT_WHITE, button);
    screen_->drawString("START", kCenterX, 292, 2);
    dirty_ = false;
}
