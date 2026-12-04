#pragma once

#include <TFT_eSPI.h>

enum class FaceState {
    Idle,
    Listening,
    Processing,
    Speaking,
    MicrophoneOff,
    Error,
};

class RobotDisplay {
public:
    void begin(TFT_eSPI& screen);
    void setState(FaceState state);
    void setGaze(float x, float y);
    void blink();
    void update(uint32_t now);

private:
    TFT_eSPI* screen_ = nullptr;
    FaceState state_ = FaceState::Idle;
    float gazeX_ = 0.0f;
    float gazeY_ = 0.0f;
    uint32_t nextBlink_ = 0;
    uint32_t blinkUntil_ = 0;
    uint32_t lastFrame_ = 0;
    bool dirty_ = true;

    void render(uint32_t now);
};
