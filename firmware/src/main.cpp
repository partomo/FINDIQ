#include <Arduino.h>
#ifndef AUDIO_MONITOR_ONLY
#include <SPI.h>
#include <Preferences.h>
#include <TFT_eSPI.h>
#include <XPT2046_Touchscreen.h>
#endif

#include "audio_diagnostic.h"
#include "stream_packets.h"
#ifndef AUDIO_MONITOR_ONLY
#include "network_audio.h"
#include "network_setup.h"
#include "robot_display.h"
#include "touch_calibration.h"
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
bool microphoneEnabled = true;
FaceState requestedFace = FaceState::Idle;
uint32_t offlineAt = 0;

void drawDiagnostic();

void setFace(FaceState state) {
    requestedFace = state;
    if (!microphoneEnabled && (state == FaceState::Idle || state == FaceState::Listening))
        robotDisplay.setState(FaceState::MicrophoneOff);
    else robotDisplay.setState(state);
}

void toggleMicrophone() {
    const bool next = !microphoneEnabled;
    Preferences prefs;
    if (!prefs.begin("findiq-mic", false)) { setFace(FaceState::Error); return; }
    if (!setMicrophoneCaptureEnabled(next)) {
        prefs.end();
        setFace(FaceState::Error);
        return;
    }
    if (prefs.putBool("enabled", next) != 1) {
        setMicrophoneCaptureEnabled(microphoneEnabled);
        prefs.end();
        setFace(FaceState::Error);
        return;
    }
    prefs.end();
    microphoneEnabled = next;
    robotDisplay.setMicrophoneControl(microphoneEnabled, touchCalibrated());
    setFace(requestedFace);
}

void handleStartTap(uint8_t source) {
    if (!microphoneEnabled) { setFace(FaceState::Idle); return; }
    if (isAudioMonitorActive() && isFramedStream()) {
        sendStreamPacket('K', &source, 1);
        return;
    }
    if (!isAudioMonitorActive() && sendNetworkTap(source == 1 ? "screen" : "ttp223")) return;
    offlineAt = millis();
    setFace(FaceState::Disconnected);
}

void showNetworkSetup() {
    if (touchCalibrationActive()) return;
    bitmapActive = false;
    robotDisplay.suspend();
    openNetworkSetup();
    if (!networkSetupVisible()) robotDisplay.setState(FaceState::Error);
}

void hideNetworkSetup() {
    closeNetworkSetup();
    setFace(FaceState::Idle);
}
#endif

void handleSerialCommand(char command) {
#ifndef AUDIO_MONITOR_ONLY
    // Keep the setup page visible while host state updates continue.
    if ((networkSetupVisible() || touchCalibrationActive()) && (command == 'i' || command == 'l' || command == 'p' ||
        command == 's' || command == 'm' || command == 'e' || command == 'b' || command == 'd')) return;
#endif
    switch (command) {
#ifndef AUDIO_MONITOR_ONLY
        case 'i': setFace(FaceState::Idle); errorShown = sleepPending = false; break;
        case 'l': setFace(FaceState::Listening); errorShown = sleepPending = false; break;
        case 'p': setFace(FaceState::Processing); errorShown = sleepPending = false; break;
        case 's': setFace(FaceState::Speaking); errorShown = sleepPending = false; break;
        case 'm': setFace(FaceState::MicrophoneOff); errorShown = sleepPending = false; break;
        case 'e':
            setFace(FaceState::Error);
            errorShown = true;
            errorShownAt = millis();
            break;
        case 'h':
            if (!hostActive && !networkSetupVisible() && !touchCalibrationActive()) {
                setFace(FaceState::Idle);
                errorShown = sleepPending = false;
            }
            hostActive = true;
            lastHeartbeat = millis();
            break;
        case 'q':
            hostActive = false;
            if (errorShown && millis() - errorShownAt < 3000) sleepPending = true;
            else if (!networkSetupVisible() && !touchCalibrationActive()) setFace(FaceState::Sleeping);
            break;
        case 'w':
            if (networkSetupVisible()) hideNetworkSetup();
            else showNetworkSetup();
            break;
        case 'c':
            if (!networkSetupVisible()) {
                bitmapActive = false;
                robotDisplay.suspend();
                startTouchCalibration(display);
            }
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
    static bool suppressTouch = false;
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
            if (touchCalibrationActive()) {
                suppressTouch = true;
                captureTouchCalibration(lastX, lastY);
                if (!touchCalibrationActive()) {
                    robotDisplay.setMicrophoneControl(microphoneEnabled, touchCalibrated());
                    setFace(requestedFace);
                }
                return;
            }
            if (!touchCalibrated()) {
                suppressTouch = true;
                robotDisplay.suspend();
                startTouchCalibration(display);
                return;
            }
            int x, y;
            mapTouch(lastX, lastY, x, y);
            if (!bitmapActive && x >= 166 && y < 21) {
                suppressTouch = true;
                showNetworkSetup();
                return;
            }
            if (x >= 40 && x < 200 && y >= 292) {
                suppressTouch = true;
                if (touchCalibrated()) toggleMicrophone();
                else {
                    robotDisplay.suspend();
                    startTouchCalibration(display);
                }
                return;
            }
            if (touchCalibrated() && x >= 24 && x < 216 && y >= 242 && y < 289) {
                suppressTouch = true;
                handleStartTap(1);
                return;
            }
            if (!microphoneEnabled) {
                suppressTouch = true;
                setFace(FaceState::Idle);
                return;
            }
            if (!networkSetupVisible()) robotDisplay.blink();
        }
        if (suppressTouch) { suppressTouch = false; return; }
        if (isFramedStream() && isAudioMonitorActive()) {
            sendTouchSample(stableTouch, lastX, lastY);
            lastSampleAt = now;
        } else if (!isAudioMonitorActive()) {
            Serial.printf("touch %s\n", stableTouch ? "pressed" : "released");
        }
    }
    if (suppressTouch) return;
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
        if (!ttpHeld && !networkSetupVisible() && !touchCalibrationActive()) handleStartTap(2);
    }
    if (stableTtp) return;
}
#endif
}

void setup() {
    Serial.setRxBufferSize(4096);
    Serial.begin(921600);
#ifndef AUDIO_MONITOR_ONLY
    pinMode(kTtp223, INPUT_PULLDOWN);
    display.init();
    touchscreen.begin(display.getSPIinstance());
    drawDiagnostic();
    robotDisplay.begin(display);
    loadTouchCalibration();
    beginNetworkSetup(display);
    if (networkSetupVisible()) robotDisplay.suspend();
#endif
#ifndef AUDIO_MONITOR_ONLY
    Preferences micPreferences;
    if (micPreferences.begin("findiq-mic", true)) {
        microphoneEnabled = micPreferences.getBool("enabled", true);
        micPreferences.end();
    }
#endif
    const bool audioReady = startAudioDiagnostic(
#ifndef AUDIO_MONITOR_ONLY
        microphoneEnabled
#else
        true
#endif
    );
    if (!audioReady) Serial.println("Audio diagnostic initialization failed");
#ifndef AUDIO_MONITOR_ONLY
    robotDisplay.setMicrophoneControl(microphoneEnabled, touchCalibrated());
    if (!networkSetupVisible()) setFace(audioReady ? FaceState::Idle : FaceState::Error);
#endif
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
        if (!networkSetupVisible() && !touchCalibrationActive()) setFace(FaceState::Sleeping);
        errorShown = sleepPending = false;
    }
    if (sleepPending && now - errorShownAt >= 3000 && !networkSetupVisible() && !touchCalibrationActive()) {
        setFace(FaceState::Sleeping);
        sleepPending = errorShown = false;
    }
    if (!networkSetupVisible()) pollTouch(now);
    pollTtp223(now);
    const bool setupWasVisible = networkSetupVisible();
    pollNetworkSetup();
    if (setupWasVisible && !networkSetupVisible()) setFace(FaceState::Idle);
    pollNetworkAudio(isAudioMonitorActive() || networkSetupVisible() || touchCalibrationActive());
    if (const char* state = takeNetworkFaceState()) {
        if (!isAudioMonitorActive() && !networkSetupVisible() && !touchCalibrationActive()) {
            if (!strcmp(state, "idle")) networkFace = FaceState::Idle;
            else if (!strcmp(state, "listening")) networkFace = FaceState::Listening;
            else if (!strcmp(state, "processing")) networkFace = FaceState::Processing;
            else if (!strcmp(state, "speaking")) networkFace = FaceState::Speaking;
            else if (!strcmp(state, "error")) networkFace = FaceState::Error;
            else if (!strcmp(state, "sleeping")) networkFace = FaceState::Sleeping;
            if (!bitmapActive) setFace(networkFace);
        }
    }
    const uint8_t* bitmap = nullptr;
    uint32_t timeout = 0;
    if (takeNetworkBitmap(bitmap, timeout)) {
        if (bitmap && !isAudioMonitorActive() && !networkSetupVisible() && !touchCalibrationActive()) {
            bitmapActive = true;
            bitmapShownAt = now;
            bitmapDuration = timeout;
            robotDisplay.showBitmap(bitmap);
        } else if (bitmapActive) {
            bitmapActive = false;
            if (!networkSetupVisible() && !touchCalibrationActive()) setFace(isAudioMonitorActive() ? FaceState::Idle : networkFace);
        }
    }
    if (bitmapActive && bitmapDuration && now - bitmapShownAt >= bitmapDuration) {
        bitmapActive = false;
        setFace(networkFace);
    }
    if (requestedFace == FaceState::Disconnected && now - offlineAt >= 3000 &&
        !networkSetupVisible() && !touchCalibrationActive()) setFace(FaceState::Idle);
    robotDisplay.update(now);
    if (!touchCalibrationActive() && stableTtp && !ttpHeld && now - ttpPressedAt >= kHoldMs) {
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
