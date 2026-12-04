#include <Arduino.h>
#include <SPI.h>
#include <TFT_eSPI.h>
#include <XPT2046_Touchscreen.h>

#include "audio_diagnostic.h"
#include "robot_display.h"

namespace {
constexpr int kTouchCs = 8;
constexpr int kTouchIrq = 6;
constexpr int kTtp223 = 7;
constexpr uint32_t kDebounceMs = 35;
constexpr uint32_t kHoldMs = 700;
constexpr int kWidth = 240;
constexpr int kHeight = 320;

TFT_eSPI display;
XPT2046_Touchscreen touchscreen(kTouchCs, kTouchIrq);
bool stableTouch = false;
bool stableTtp = false;
bool lastTouch = false;
bool lastTtp = false;
uint32_t touchChangedAt = 0;
uint32_t ttpChangedAt = 0;
uint32_t ttpPressedAt = 0;
bool ttpHeld = false;
RobotDisplay robotDisplay;

void handleSerialCommand(char command) {
    switch (command) {
        case 'i': robotDisplay.setState(FaceState::Idle); break;
        case 'l': robotDisplay.setState(FaceState::Listening); break;
        case 'p': robotDisplay.setState(FaceState::Processing); break;
        case 's': robotDisplay.setState(FaceState::Speaking); break;
        case 'm': robotDisplay.setState(FaceState::MicrophoneOff); break;
        case 'e': robotDisplay.setState(FaceState::Error); break;
        case 'b': robotDisplay.blink(); break;
        case 't': playAudioTestTone(); break;
        case 'd': drawDiagnostic(); break;
    }
}

void drawDiagnostic() {
    display.fillScreen(TFT_BLACK);
    display.setRotation(0);
    const uint16_t colors[] = {TFT_RED, TFT_GREEN, TFT_BLUE};
    for (int i = 0; i < 3; ++i) {
        display.fillRect(i * 80, 0, 80, 20, colors[i]);
    }
    display.drawRect(0, 20, kWidth, kHeight - 21, TFT_WHITE);
    display.setTextColor(TFT_WHITE, TFT_BLACK);
    display.setTextSize(2);
    display.setCursor(12, 38);
    display.println("Findiq display");
    display.setTextSize(1);
    display.setCursor(12, 68);
    display.println("Tap touchscreen or TTP223");
    display.setCursor(12, 88);
    display.println("Raw touch coordinates:");
}

void pollTouch(uint32_t now) {
    const bool reading = touchscreen.touched();
    if (reading != lastTouch) {
        lastTouch = reading;
        touchChangedAt = now;
    }
    if (now - touchChangedAt >= kDebounceMs && stableTouch != reading) {
        stableTouch = reading;
        Serial.printf("touch %s\n", stableTouch ? "pressed" : "released");
    }
    if (stableTouch) {
        const TS_Point point = touchscreen.getPoint();
        Serial.printf("touch raw x=%d y=%d z=%d\n", point.x, point.y, point.z);
    }
}

void pollTtp223(uint32_t now) {
    const bool reading = digitalRead(kTtp223) == HIGH;
    if (reading != lastTtp) {
        lastTtp = reading;
        ttpChangedAt = now;
    }
    if (now - ttpChangedAt < kDebounceMs || stableTtp == reading) return;
    stableTtp = reading;
    if (stableTtp) {
        ttpPressedAt = now;
        ttpHeld = false;
        Serial.println("ttp223 pressed");
    } else {
        Serial.println(ttpHeld ? "ttp223 released after hold" : "ttp223 tapped");
    }
    if (stableTtp) return;
}
}

void setup() {
    Serial.begin(115200);
    pinMode(kTtp223, INPUT);
    SPI.begin(12, 13, 11);
    display.init();
    touchscreen.begin(SPI);
    drawDiagnostic();
    robotDisplay.begin(display);
    if (!startAudioDiagnostic()) {
        Serial.println("Audio diagnostic initialization failed");
    }
    Serial.println("Display and touch diagnostic ready");
}

void loop() {
    const uint32_t now = millis();
    pollTouch(now);
    pollTtp223(now);
    if (Serial.available()) handleSerialCommand(Serial.read());
    robotDisplay.update(now);
    static uint32_t lastAudioReport = 0;
    if (now - lastAudioReport >= 250) {
        pollAudioDiagnostic();
        lastAudioReport = now;
    }
    if (stableTtp && !ttpHeld && now - ttpPressedAt >= kHoldMs) {
        ttpHeld = true;
        Serial.println("ttp223 hold");
    }
    delay(8);
}
