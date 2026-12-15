#include "robot_display.h"
#include <math.h>

// Face drawing adapted from ESP32-S3 AI Companion by jlamb001.
// See face_engine/COMPANION_LICENSE for the MIT notice.
namespace {
constexpr uint16_t kBackground = Cfg::BG_COLOR;
constexpr uint16_t kEye = Cfg::EYE_COLOR;
constexpr uint16_t kMouth = TFT_ORANGE;
constexpr int kFaceHeight = 220;

struct Mood {
    float leftOpen, rightOpen;
    int smile, mouthWidth, mouthOpen;
    int browLeft, browRight;
    bool brows;
};

Mood moodFor(FaceState state) {
    switch (state) {
        case FaceState::Idle: return {1, 1, 7, 48, 0, 0, 0, false};
        case FaceState::Listening: return {1.15f, 1.15f, 0, 18, 12, -3, -3, true};
        case FaceState::Processing: return {0.9f, 0.8f, -2, 26, 0, -2, -8, true};
        case FaceState::Speaking: return {1, 1, 10, 48, 0, -5, -5, true};
        case FaceState::MicrophoneOff: return {0.55f, 0.55f, 0, 24, 0, 3, 3, true};
        case FaceState::Error: return {1.2f, 1.2f, -9, 28, 8, -8, -8, true};
    }
    return {1, 1, 0, 30, 0, 0, 0, false};
}
}

void RobotDisplay::begin(TFT_eSPI& screen) {
    screen_ = &screen;
    screen_->setRotation(0);
    screen_->fillScreen(kBackground);
    face_ = new TFT_eSprite(screen_);
    face_->setColorDepth(16);
    if (!face_->createSprite(240, kFaceHeight)) {
        Serial.println("Face sprite allocation failed");
        delete face_;
        face_ = nullptr;
        return;
    }
    animation_.boot();
    lastFrame_ = millis();
}

void RobotDisplay::setState(FaceState state) {
    resume();
    state_ = state;
}

void RobotDisplay::setGaze(float x, float y) {
    animation_.lookAt(constrain(x, -1.0f, 1.0f), constrain(y, -1.0f, 1.0f));
}

void RobotDisplay::blink() {
    resume();
    blink_.trigger(BlinkSystem::FAST);
}

void RobotDisplay::suspend() {
    suspended_ = true;
}

void RobotDisplay::resume() {
    if (suspended_ && screen_) {
        screen_->fillScreen(kBackground);
        suspended_ = false;
        lastFrame_ = millis();
    }
}

void RobotDisplay::renderFace(uint32_t now) {
    auto& f = *face_;
    const Mood m = moodFor(state_);
    const int dx = static_cast<int>(animation_.gazeX() * 0.45f);
    const int dy = static_cast<int>(animation_.bob() + animation_.gazeY() * 0.35f);
    const float blink = blink_.openness() * animation_.introOpen();
    const uint16_t eyeColor = state_ == FaceState::Error ? TFT_RED : kEye;
    f.fillSprite(kBackground);
    for (int i = 0; i < 2; ++i) {
        const int cx = (i == 0 ? 62 : 178) + dx;
        const int cy = 88 + dy;
        const float openness = i == 0 ? m.leftOpen : m.rightOpen;
        const int h = max(5, static_cast<int>(66 * openness * blink));
        f.fillSmoothRoundRect(cx - 29, cy - h / 2, 58, h, min(19, h / 2), eyeColor, kBackground);
        if (h > 20) {
            f.fillSmoothCircle(cx + 5, cy - 7, 12, kBackground, eyeColor);
            f.fillCircle(cx + 1, cy - 11, 3, TFT_WHITE);
        }
        if (m.brows) {
            const int by = 43 + (i == 0 ? m.browLeft : m.browRight) + dy;
            f.fillSmoothRoundRect(cx - 24, by, 48, 4, 2, eyeColor, kBackground);
        }
    }
    int open = m.mouthOpen;
    if (state_ == FaceState::Speaking) {
        const int heights[] = {7, 22, 12, 17};
        open = heights[(now / 105) % 4];
    }
    if (open > 3) {
        f.fillSmoothRoundRect(120 - m.mouthWidth / 2, 191 - open / 2,
                              m.mouthWidth, open, min(10, open / 2), kMouth, kBackground);
    } else {
        for (int x = -m.mouthWidth / 2; x <= m.mouthWidth / 2; x += 2) {
            const float t = x / (m.mouthWidth / 2.0f);
            f.fillCircle(120 + x, 187 + static_cast<int>(m.smile * (1 - t * t)), 2, kMouth);
        }
    }
    if (state_ == FaceState::Processing) {
        const int active = (now / 300) % 3;
        for (int i = 0; i < 3; ++i)
            f.fillCircle(146 + i * 7, 168, i == active ? 3 : 1, TFT_WHITE);
    }
    f.pushSprite(0, 0);
}

void RobotDisplay::update(uint32_t now) {
    if (suspended_ || !face_) return;
    const uint32_t elapsed = now - lastFrame_;
    if (elapsed < 40) return;
    lastFrame_ = now;
    blink_.update(static_cast<float>(elapsed));
    animation_.update(static_cast<float>(elapsed), 0.6f, blink_);
    renderFace(now);
}
