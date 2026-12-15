#pragma once

#include <TFT_eSPI.h>
#include "face_engine/AnimationManager.h"
#include "face_engine/BlinkSystem.h"
#include "face_engine/EmotionManager.h"

constexpr uint8_t kDisplayRotation = 2;

enum class FaceState {
    Idle,
    Listening,
    Processing,
    Speaking,
    MicrophoneOff,
    Error,
    Disconnected,
    Sleeping,
};

class RobotDisplay {
public:
    void begin(TFT_eSPI& screen);
    void setState(FaceState state);
    void setGaze(float x, float y);
    void blink();
    void update(uint32_t now);
    void suspend();
    void showBitmap(const uint8_t* data);
    void setMicrophoneControl(bool enabled, bool calibrated);
    const char* stateLabel() const;

private:
    void resume();
    void drawMouth(uint32_t now);
    void drawStateLabel();
    EyeState resolveEye(Side side) const;

    TFT_eSPI* screen_ = nullptr;
    TFT_eSprite* left_ = nullptr;
    TFT_eSprite* right_ = nullptr;
    TFT_eSprite* mouth_ = nullptr;
    FaceState state_ = FaceState::Idle;
    int lastMouthFrame_ = -1;
    int lastLabelState_ = -1;
    EmotionManager emotion_;
    AnimationManager animation_;
    BlinkSystem blink_;
    uint32_t lastFrame_ = 0;
    bool suspended_ = false;
    bool microphoneEnabled_ = true;
    bool touchCalibrated_ = false;
};
