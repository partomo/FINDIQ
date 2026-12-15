#include "robot_display.h"

#include "face_engine/EyeRenderer.h"

namespace {
constexpr uint32_t kFrameIntervalMs = 33;
constexpr int kLeftCenterX = 62;
constexpr int kRightCenterX = 178;
constexpr int kEyeCenterY = 96;

EmotionManager::Emotion emotionFor(FaceState state) {
    switch (state) {
        case FaceState::Idle: return EmotionManager::NORMAL;
        case FaceState::Listening: return EmotionManager::LISTENING;
        case FaceState::Processing: return EmotionManager::THINKING;
        case FaceState::Speaking: return EmotionManager::HAPPY;
        case FaceState::MicrophoneOff: return EmotionManager::SLEEPY;
        case FaceState::Error: return EmotionManager::ERROR;
    }
    return EmotionManager::NORMAL;
}
}

void RobotDisplay::begin(TFT_eSPI& screen) {
    screen_ = &screen;
    screen_->setRotation(0);
    screen_->fillScreen(Cfg::BG_COLOR);

    left_ = new TFT_eSprite(screen_);
    right_ = new TFT_eSprite(screen_);
    left_->setColorDepth(16);
    right_->setColorDepth(16);
    if (!left_->createSprite(Cfg::SPRITE_W, Cfg::SPRITE_H) ||
        !right_->createSprite(Cfg::SPRITE_W, Cfg::SPRITE_H)) {
        Serial.println("Face sprite allocation failed");
        delete left_;
        delete right_;
        left_ = nullptr;
        right_ = nullptr;
        return;
    }
    mouth_ = new TFT_eSprite(screen_);
    mouth_->setColorDepth(16);
    if (!mouth_->createSprite(112, 42)) {
        Serial.println("Mouth sprite allocation failed");
        delete mouth_;
        mouth_ = nullptr;
    }
    animation_.boot();
    lastFrame_ = millis();
}

void RobotDisplay::setState(FaceState state) {
    resume();
    if (state_ != state) {
        state_ = state;
        lastMouthFrame_ = -1;
    }
    emotion_.setEmotion(emotionFor(state));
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
        screen_->fillScreen(Cfg::BG_COLOR);
        suspended_ = false;
        lastFrame_ = millis();
        lastMouthFrame_ = -1;
    }
}

void RobotDisplay::drawMouth(uint32_t now) {
    if (!mouth_) return;
    int frame = 0;
    if (state_ == FaceState::Speaking) frame = (now / 105) % 4;
    if (state_ == FaceState::Processing) frame = (now / 300) % 3;
    if (state_ == FaceState::Listening) frame = (now / 450) % 2;
    const int key = static_cast<int>(state_) * 4 + frame;
    if (key == lastMouthFrame_) return;
    lastMouthFrame_ = key;
    auto& m = *mouth_;
    const uint16_t color = Cfg::EYE_COLOR;
    m.fillSprite(Cfg::BG_COLOR);
    switch (state_) {
        case FaceState::Idle:
            m.drawLine(37, 17, 47, 24, color);
            m.drawFastHLine(47, 24, 18, color);
            m.drawLine(65, 24, 75, 17, color);
            break;
        case FaceState::Listening:
            m.fillSmoothRoundRect(44, 9, 24, 24, 11, color, Cfg::BG_COLOR);
            m.fillSmoothRoundRect(47, 12, 18, 18, 8, Cfg::BG_COLOR, color);
            m.fillCircle(56, 21, 3 + frame * 2, color);
            break;
        case FaceState::Processing:
            m.drawRoundRect(24, 10, 64, 22, 10, color);
            for (int i = 0; i < 3; ++i)
                m.fillCircle(40 + i * 16, 21, i == frame ? 4 : 2, color);
            break;
        case FaceState::Speaking: {
            const int heights[] = {8, 24, 15, 20};
            const int h = heights[frame];
            m.fillSmoothRoundRect(26, 21 - h / 2, 60, h, h / 2, color, Cfg::BG_COLOR);
            m.fillRoundRect(34, 20 - h / 5, 44, max(2, h / 3), 2, Cfg::BG_COLOR);
            break;
        }
        case FaceState::MicrophoneOff:
            m.drawFastHLine(34, 21, 44, color);
            m.drawLine(45, 29, 66, 12, color);
            break;
        case FaceState::Error:
            m.drawLine(36, 24, 56, 15, Cfg::ERROR_COLOR);
            m.drawLine(56, 15, 76, 24, Cfg::ERROR_COLOR);
            break;
    }
    m.pushSprite(64, 175);
}

EyeState RobotDisplay::resolveEye(Side side) const {
    EyeState eye;
    eye.p = emotion_.params();
    eye.side = side;
    eye.gazeX = animation_.gazeX();
    eye.gazeY = animation_.gazeY();
    const float wink = side == Side::LEFT ? animation_.winkL() : animation_.winkR();
    const float tilt = side == Side::LEFT ? animation_.tiltL() : animation_.tiltR();
    eye.blink = blink_.openness() * wink * animation_.introOpen();
    eye.bob = animation_.bob() + tilt;
    return eye;
}

void RobotDisplay::update(uint32_t now) {
    if (suspended_ || !screen_ || !left_ || !right_) return;
    const uint32_t elapsed = now - lastFrame_;
    if (elapsed < kFrameIntervalMs) return;
    lastFrame_ = now;
    const float dt = static_cast<float>(elapsed);
    emotion_.update(dt);
    blink_.setRateScale(emotion_.blinkRateScale());
    blink_.update(dt);
    animation_.update(dt, emotion_.gazeEnergy(), blink_);

    EyeRenderer::render(*left_, resolveEye(Side::LEFT));
    EyeRenderer::render(*right_, resolveEye(Side::RIGHT));
    screen_->startWrite();
    left_->pushSprite(kLeftCenterX - Cfg::SPRITE_W / 2, kEyeCenterY - Cfg::SPRITE_H / 2);
    right_->pushSprite(kRightCenterX - Cfg::SPRITE_W / 2, kEyeCenterY - Cfg::SPRITE_H / 2);
    screen_->endWrite();
    drawMouth(now);
}
