#include <Arduino.h>
#ifndef AUDIO_MONITOR_ONLY
#include <SPI.h>
#include <TFT_eSPI.h>
#include <XPT2046_Touchscreen.h>
#endif

#include "audio_diagnostic.h"
#include "stream_packets.h"
#ifndef AUDIO_MONITOR_ONLY
#include "network_audio.h"
#include "network_setup.h"
#include "robot_display.h"
#endif

namespace {
#ifndef AUDIO_MONITOR_ONLY
constexpr int kTouchCs = 8;
constexpr int kTtp223 = 7;
constexpr uint32_t kDebounceMs = 35;
constexpr uint32_t kHoldMs = 700;
constexpr int kWidth = 240;
constexpr int kHeight = 320;

TFT_eSPI display;
XPT2046_Touchscreen touchscreen(kTouchCs);
bool stableTouch = false;
bool stableTtp = false;
bool lastTouch = false;
bool lastTtp = false;
uint32_t touchChangedAt = 0;
uint32_t ttpChangedAt = 0;
uint32_t ttpPressedAt = 0;
bool ttpHeld = false;
RobotDisplay robotDisplay;
bool hostActive = false;
uint32_t lastHeartbeat = 0;
bool errorShown = false;
uint32_t errorShownAt = 0;
bool sleepPending = false;
FaceState networkFace = FaceState::Idle;
bool bitmapActive = false;
uint32_t bitmapShownAt = 0;
uint32_t bitmapDuration = 0;

void drawDiagnostic();

void showNetworkSetup() {
    bitmapActive = false;
    robotDisplay.suspend();
    openNetworkSetup();
    if (!networkSetupVisible()) robotDisplay.setState(FaceState::Error);
}

void hideNetworkSetup() {
    closeNetworkSetup();
    robotDisplay.setState(FaceState::Idle);
}
#endif

void handleSerialCommand(char command) {
#ifndef AUDIO_MONITOR_ONLY
    // Keep the setup page visible while host state updates continue.
    if (networkSetupVisible() && (command == 'i' || command == 'l' || command == 'p' ||
        command == 's' || command == 'm' || command == 'e' || command == 'b' || command == 'd')) return;
#endif
    switch (command) {
#ifndef AUDIO_MONITOR_ONLY
        case 'i': robotDisplay.setState(FaceState::Idle); errorShown = sleepPending = false; break;
        case 'l': robotDisplay.setState(FaceState::Listening); errorShown = sleepPending = false; break;
        case 'p': robotDisplay.setState(FaceState::Processing); errorShown = sleepPending = false; break;
        case 's': robotDisplay.setState(FaceState::Speaking); errorShown = sleepPending = false; break;
        case 'm': robotDisplay.setState(FaceState::MicrophoneOff); errorShown = sleepPending = false; break;
        case 'e':
            robotDisplay.setState(FaceState::Error);
            errorShown = true;
            errorShownAt = millis();
            break;
        case 'h':
            if (!hostActive && !networkSetupVisible()) {
                robotDisplay.setState(FaceState::Idle);
                errorShown = sleepPending = false;
            }
            hostActive = true;
            lastHeartbeat = millis();
            break;
        case 'q':
            hostActive = false;
            if (errorShown && millis() - errorShownAt < 3000) sleepPending = true;
            else if (!networkSetupVisible()) robotDisplay.setState(FaceState::Sleeping);
            break;
        case 'w':
            if (networkSetupVisible()) hideNetworkSetup();
            else showNetworkSetup();
            break;
        case '?':
            if (!isAudioMonitorActive()) Serial.printf("Face state: %s\n", robotDisplay.stateLabel());
            break;
        case 'b': robotDisplay.blink(); break;
#endif
        case 't': playAudioTestTone(); break;
        case 'u': checkSpeakerSignals(); break;
        case 'a':
#ifndef AUDIO_MONITOR_ONLY
            if (networkSetupVisible()) hideNetworkSetup();
#endif
            setFramedStream(false); startAudioMonitor(); break;
        case 'A':
#ifndef AUDIO_MONITOR_ONLY
            if (networkSetupVisible()) hideNetworkSetup();
#endif
            setFramedStream(true); startAudioMonitor(); break;
        case 'x': stopAudioMonitor(); break;
        case 'z': stopSerialPlayback(); break;
#ifndef AUDIO_MONITOR_ONLY
        case 'd': robotDisplay.suspend(); drawDiagnostic(); break;
#endif
    }
}

// Host audio packets are 'v', a little-endian byte count, then PCM16 mono.
void pollHostSerial() {
    enum class Phase { Command, LengthLow, LengthHigh, Payload };
    static Phase phase = Phase::Command;
    static uint16_t length = 0;
    static size_t received = 0;
    static uint32_t lastByteAt = 0;
    static uint8_t payload[640];
    if (phase != Phase::Command && millis() - lastByteAt > 250) phase = Phase::Command;
    while (Serial.available()) {
        const uint8_t byte = Serial.read();
        lastByteAt = millis();
        switch (phase) {
            case Phase::Command:
                if (byte == 'v') phase = Phase::LengthLow;
                else handleSerialCommand(static_cast<char>(byte));
                break;
            case Phase::LengthLow:
                length = byte;
                phase = Phase::LengthHigh;
                break;
            case Phase::LengthHigh:
                length |= static_cast<uint16_t>(byte) << 8;
                received = 0;
                phase = length && length <= sizeof(payload) && length % 2 == 0
                    ? Phase::Payload : Phase::Command;
                break;
            case Phase::Payload:
                payload[received++] = byte;
                if (received == length) {
                    playSerialPcm(payload, length);
                    phase = Phase::Command;
                }
                break;
        }
    }
}

#ifndef AUDIO_MONITOR_ONLY
void drawDiagnostic() {
    display.fillScreen(TFT_BLACK);
    display.setRotation(kDisplayRotation);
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
    static uint32_t lastSampleAt = 0;
    static uint16_t lastX = 0, lastY = 0;
    const bool reading = touchscreen.touched();
    if (reading != lastTouch) {
        lastTouch = reading;
        touchChangedAt = now;
    }
    if (now - touchChangedAt >= kDebounceMs && stableTouch != reading) {
        stableTouch = reading;
        if (stableTouch) {
            const TS_Point point = touchscreen.getPoint();
            lastX = constrain(point.x, 0, 4095);
            lastY = constrain(point.y, 0, 4095);
            if (!networkSetupVisible()) robotDisplay.blink();
        }
        if (isFramedStream() && isAudioMonitorActive()) {
            sendTouchSample(stableTouch, lastX, lastY);
            lastSampleAt = now;
        } else {
            Serial.printf("touch %s\n", stableTouch ? "pressed" : "released");
        }
    }
    if (stableTouch && now - lastSampleAt >= 50) {
        const TS_Point point = touchscreen.getPoint();
        lastX = constrain(point.x, 0, 4095);
        lastY = constrain(point.y, 0, 4095);
        lastSampleAt = now;
        if (isFramedStream() && isAudioMonitorActive()) sendTouchSample(true, lastX, lastY);
        else if (!isAudioMonitorActive()) Serial.printf("touch raw x=%d y=%d z=%d\n", point.x, point.y, point.z);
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
        if (!isAudioMonitorActive()) Serial.println("ttp223 pressed");
    } else {
        if (!isAudioMonitorActive()) Serial.println(ttpHeld ? "ttp223 released after hold" : "ttp223 tapped");
    }
    if (stableTtp) return;
}
#endif
}

void setup() {
    Serial.setRxBufferSize(4096);
    Serial.begin(921600);
#ifndef AUDIO_MONITOR_ONLY
    pinMode(kTtp223, INPUT);
    SPI.begin(12, 13, 11);
    display.init();
    touchscreen.begin(SPI);
    drawDiagnostic();
    robotDisplay.begin(display);
    beginNetworkSetup(display);
    if (networkSetupVisible()) robotDisplay.suspend();
#endif
    if (!startAudioDiagnostic()) {
        Serial.println("Audio diagnostic initialization failed");
    }
#ifdef AUDIO_MONITOR_ONLY
    Serial.println("INMP441 audio monitor ready");
#else
    Serial.println("Display and touch diagnostic ready");
#endif
}

void loop() {
    pollHostSerial();
#ifndef AUDIO_MONITOR_ONLY
    const uint32_t now = millis();
#endif
#ifndef AUDIO_MONITOR_ONLY
    if (hostActive && now - lastHeartbeat > 5000) {
        hostActive = false;
        if (isAudioMonitorActive()) stopAudioMonitor();
        if (!networkSetupVisible()) robotDisplay.setState(FaceState::Sleeping);
        errorShown = sleepPending = false;
    }
    if (sleepPending && now - errorShownAt >= 3000 && !networkSetupVisible()) {
        robotDisplay.setState(FaceState::Sleeping);
        sleepPending = errorShown = false;
    }
    if (!networkSetupVisible() && (!isAudioMonitorActive() || isFramedStream())) pollTouch(now);
    pollTtp223(now);
    const bool setupWasVisible = networkSetupVisible();
    pollNetworkSetup();
    if (setupWasVisible && !networkSetupVisible()) robotDisplay.setState(FaceState::Idle);
    pollNetworkAudio(isAudioMonitorActive() || networkSetupVisible());
    if (const char* state = takeNetworkFaceState()) {
        if (!isAudioMonitorActive() && !networkSetupVisible()) {
            if (!strcmp(state, "idle")) networkFace = FaceState::Idle;
            else if (!strcmp(state, "listening")) networkFace = FaceState::Listening;
            else if (!strcmp(state, "processing")) networkFace = FaceState::Processing;
            else if (!strcmp(state, "speaking")) networkFace = FaceState::Speaking;
            else if (!strcmp(state, "error")) networkFace = FaceState::Error;
            else if (!strcmp(state, "sleeping")) networkFace = FaceState::Sleeping;
            if (!bitmapActive) robotDisplay.setState(networkFace);
        }
    }
    const uint8_t* bitmap = nullptr;
    uint32_t timeout = 0;
    if (takeNetworkBitmap(bitmap, timeout)) {
        if (bitmap && !isAudioMonitorActive() && !networkSetupVisible()) {
            bitmapActive = true;
            bitmapShownAt = now;
            bitmapDuration = timeout;
            robotDisplay.showBitmap(bitmap);
        } else if (bitmapActive) {
            bitmapActive = false;
            if (!networkSetupVisible()) robotDisplay.setState(isAudioMonitorActive() ? FaceState::Idle : networkFace);
        }
    }
    if (bitmapActive && bitmapDuration && now - bitmapShownAt >= bitmapDuration) {
        bitmapActive = false;
        robotDisplay.setState(networkFace);
    }
    robotDisplay.update(now);
    if (stableTtp && !ttpHeld && now - ttpPressedAt >= kHoldMs) {
        ttpHeld = true;
        if (networkSetupVisible()) hideNetworkSetup();
        else showNetworkSetup();
    }
#endif
#ifndef AUDIO_MONITOR_ONLY
    pollAudioDiagnostic(networkAudioSink());
#else
    pollAudioDiagnostic();
#endif
    delay(1);
}
