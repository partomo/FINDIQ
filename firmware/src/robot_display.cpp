#include "robot_display.h"

#include "face_engine/EyeRenderer.h"

namespace {
constexpr uint32_t kFrameIntervalMs = 33;
constexpr int kLeftCenterX = 62;
constexpr int kRightCenterX = 178;
constexpr int kEyeCenterY = 96;

const char* labelFor(FaceState state) {
    switch (state) {
        case FaceState::Idle: return "IDLE";
        case FaceState::Listening: return "LISTENING";
        case FaceState::Processing: return "PROCESSING";
        case FaceState::Speaking: return "SPEAKING";
        case FaceState::MicrophoneOff: return "MICROPHONE OFF";
        case FaceState::Error: return "ERROR";
        case FaceState::Disconnected: return "HOST OFFLINE";
        case FaceState::Sleeping: return "SLEEPING";
    }
    return "UNKNOWN";
}

EmotionManager::Emotion emotionFor(FaceState state) {
    switch (state) {
        case FaceState::Idle: return EmotionManager::NORMAL;
        case FaceState::Listening: return EmotionManager::LISTENING;
        case FaceState::Processing: return EmotionManager::THINKING;
        // Keep the eyes open while the mouth conveys speech.
        case FaceState::Speaking: return EmotionManager::NORMAL;
        case FaceState::MicrophoneOff: return EmotionManager::SLEEPY;
        case FaceState::Error: return EmotionManager::ERROR;
        case FaceState::Disconnected: return EmotionManager::ERROR;
        case FaceState::Sleeping: return EmotionManager::SLEEP;
    }
    return EmotionManager::NORMAL;
}
}

void RobotDisplay::begin(TFT_eSPI& screen) {
    screen_ = &screen;
    screen_->setRotation(kDisplayRotation);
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

const char* RobotDisplay::stateLabel() const {
    return labelFor(state_);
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

void RobotDisplay::setMicrophoneControl(bool enabled, bool calibrated) {
    microphoneEnabled_ = enabled;
    touchCalibrated_ = calibrated;
    lastLabelState_ = -1;
}

void RobotDisplay::showBitmap(const uint8_t* data) {
    if (!screen_ || !data) return;
    suspend();
    screen_->fillScreen(Cfg::BG_COLOR);
    uint16_t row[240];
    for (int y = 0; y < 120; ++y) {
        for (int x = 0; x < 240; ++x) {
            const int source = (y * 64 / 120) * 128 + (x * 128 / 240);
            row[x] = data[source / 8] & (0x80 >> (source % 8)) ? TFT_WHITE : TFT_BLACK;
        }
        screen_->pushImage(0, 100 + y, 240, 1, row);
    }
}

void RobotDisplay::resume() {
    if (suspended_ && screen_) {
        screen_->fillScreen(Cfg::BG_COLOR);
        suspended_ = false;
        lastFrame_ = millis();
        lastMouthFrame_ = -1;
        lastLabelState_ = -1;
    }
}

void RobotDisplay::drawStateLabel() {
    const int key = static_cast<int>(state_);
    if (!screen_ || key == lastLabelState_) return;
    screen_->fillRoundRect(166, 0, 74, 20, 4, TFT_DARKGREY);
    screen_->setTextFont(1);
    screen_->setTextSize(1);
    screen_->setTextColor(TFT_WHITE, TFT_DARKGREY);
    screen_->setTextDatum(MC_DATUM);
    screen_->drawString("SETUP", 203, 10);
    screen_->fillRect(0, 225, 240, 95, Cfg::BG_COLOR);
    screen_->drawFastHLine(24, 237, 192, Cfg::EYE_COLOR);
    screen_->setTextFont(1);
    screen_->setTextSize(2);
    screen_->setTextColor(Cfg::EYE_COLOR, Cfg::BG_COLOR);
    screen_->setTextDatum(MC_DATUM);
    screen_->setTextSize(1);
    screen_->drawString(touchCalibrated_ ? "TAP STATE TO START" : "TOUCH TO CALIBRATE", 120, 249);
    screen_->setTextSize(2);
    screen_->drawString(labelFor(state_), 120, 269);
    screen_->fillRoundRect(40, 292, 160, 25, 5, microphoneEnabled_ ? TFT_DARKGREEN : TFT_MAROON);
    screen_->setTextSize(1);
    screen_->setTextColor(TFT_WHITE, microphoneEnabled_ ? TFT_DARKGREEN : TFT_MAROON);
    screen_->drawString(!touchCalibrated_ ? "CALIBRATE TOUCH" :
                       microphoneEnabled_ ? "MIC ON - TAP TO MUTE" : "MIC OFF - TAP TO ENABLE", 120, 304);
    lastLabelState_ = key;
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
    // Mouth shapes adapted from ESP32-S3 AI Companion by jlamb001.
    // The MIT notice is in face_engine/COMPANION_LICENSE.
    constexpr uint16_t color = TFT_ORANGE;
    m.fillSprite(Cfg::BG_COLOR);
    int width = 48;
    int smile = 7;
    int open = 0;
    switch (state_) {
        case FaceState::Idle: break;
        case FaceState::Listening: width = 20; smile = 0; open = 12 + frame * 3; break;
        case FaceState::Processing: width = 30; smile = -2; break;
        case FaceState::Speaking: {
            const int heights[] = {7, 22, 12, 17};
            open = heights[frame];
            width = 48;
            break;
        }
        case FaceState::MicrophoneOff: width = 24; smile = 0; break;
        case FaceState::Error: width = 28; smile = -7; open = 8; break;
        case FaceState::Disconnected: width = 28; smile = -7; open = 8; break;
        case FaceState::Sleeping: width = 24; smile = 0; break;
    }
    if (open > 3) {
        m.fillSmoothRoundRect(56 - width / 2, 21 - open / 2, width, open,
                              min(10, open / 2), color, Cfg::BG_COLOR);
    } else {
        for (int x = -width / 2; x <= width / 2; x += 2) {
            const float t = x / (width / 2.0f);
            m.fillCircle(56 + x, 18 + static_cast<int>(smile * (1 - t * t)), 2, color);
        }
    }
    if (state_ == FaceState::Processing) {
        for (int i = 0; i < 3; ++i)
            m.fillCircle(48 + i * 8, 29, i == frame ? 3 : 1, color);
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
    if (suspended_ || !screen_) return;
    drawStateLabel();
    if (!left_ || !right_) return;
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
