#include "robot_display.h"

namespace {
constexpr int kCenterX = 120;
constexpr int kEyeY = 122;
constexpr int kEyeSpacing = 56;
constexpr int kEyeWidth = 34;
constexpr int kEyeHeight = 48;
constexpr uint16_t kBackground = 0x0841;
constexpr uint16_t kFaceColor = TFT_CYAN;

const char* label(FaceState state) {
    switch (state) {
        case FaceState::Idle: return "READY";
        case FaceState::Listening: return "LISTENING";
        case FaceState::Processing: return "THINKING";
        case FaceState::Speaking: return "SPEAKING";
        case FaceState::MicrophoneOff: return "MICROPHONE OFF";
        case FaceState::Error: return "VOICE SERVICE ERROR";
    }
    return "";
}
}

void RobotDisplay::begin(TFT_eSPI& screen) {
    screen_ = &screen;
    screen_->setRotation(0);
    nextBlink_ = millis() + 2400;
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
    blinkUntil_ = millis() + 150;
    dirty_ = true;
}

void RobotDisplay::update(uint32_t now) {
    if (now >= nextBlink_) {
        blink();
        nextBlink_ = now + 2400 + random(1800);
    }
    if (now - lastFrame_ < 40) return;
    lastFrame_ = now;
    if (dirty_ || state_ == FaceState::Processing || state_ == FaceState::Speaking) render(now);
}

void RobotDisplay::render(uint32_t now) {
    if (!screen_) return;
    screen_->fillScreen(kBackground);
    const int eyeY = kEyeY + static_cast<int>(gazeY_ * 9.0f);
    const int leftX = kCenterX - kEyeSpacing - kEyeWidth / 2 + static_cast<int>(gazeX_ * 10.0f);
    const int rightX = kCenterX + kEyeSpacing - kEyeWidth / 2 + static_cast<int>(gazeX_ * 10.0f);
    const bool blinkNow = now < blinkUntil_;
    const int eyeHeight = blinkNow ? 5 : state_ == FaceState::MicrophoneOff ? 27 : kEyeHeight;
    screen_->fillRoundRect(leftX, eyeY, kEyeWidth, eyeHeight, 15, kFaceColor);
    screen_->fillRoundRect(rightX, eyeY, kEyeWidth, eyeHeight, 15, kFaceColor);

    if (state_ == FaceState::Listening) {
        screen_->drawCircle(kCenterX, 207, 16, TFT_GREEN);
        screen_->drawCircle(kCenterX, 207, 21, TFT_GREEN);
    } else if (state_ == FaceState::Speaking) {
        const int mouthHeight = 12 + static_cast<int>((now / 120) % 3) * 5;
        screen_->fillRoundRect(kCenterX - 18, 199, 36, mouthHeight, 10, TFT_ORANGE);
    } else if (state_ == FaceState::Processing) {
        const int dot = static_cast<int>((now / 300) % 3);
        for (int i = 0; i < 3; ++i) {
            screen_->fillCircle(kCenterX - 18 + i * 18, 208, i == dot ? 5 : 3, TFT_YELLOW);
        }
    } else if (state_ == FaceState::MicrophoneOff) {
        screen_->drawLine(kCenterX - 15, 195, kCenterX + 15, 220, TFT_RED);
        screen_->drawLine(kCenterX + 15, 195, kCenterX - 15, 220, TFT_RED);
    } else if (state_ == FaceState::Error) {
        screen_->drawLine(kCenterX - 18, 216, kCenterX, 198, TFT_RED);
        screen_->drawLine(kCenterX, 198, kCenterX + 18, 216, TFT_RED);
    } else {
        screen_->drawLine(kCenterX - 18, 204, kCenterX, 214, TFT_CYAN);
        screen_->drawLine(kCenterX, 214, kCenterX + 18, 204, TFT_CYAN);
    }

    screen_->setTextColor(TFT_WHITE, kBackground);
    screen_->setTextDatum(MC_DATUM);
    screen_->drawString(label(state_), kCenterX, 270, 2);
    screen_->fillRoundRect(58, 286, 124, 26, 8, state_ == FaceState::Listening ? TFT_GREEN : TFT_DARKGREY);
    screen_->setTextColor(TFT_WHITE, state_ == FaceState::Listening ? TFT_GREEN : TFT_DARKGREY);
    screen_->drawString("START", kCenterX, 299, 2);
    dirty_ = false;
}
