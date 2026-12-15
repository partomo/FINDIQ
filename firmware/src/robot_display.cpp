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
    animation_.boot();
    lastFrame_ = millis();
}

void RobotDisplay::setState(FaceState state) {
    resume();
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
    }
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
}
