#include "network_audio.h"

#include <Arduino.h>
#include <ArduinoJson.h>
#include <WebSocketsClient.h>
#include <WiFi.h>
#include <mbedtls/base64.h>

#include "network_setup.h"

namespace {
WebSocketsClient socket;
bool started = false;
bool connected = false;
bool captureEnabled = false;
char pendingFaceState[16] = {};
uint8_t bitmap[1024] = {};
bool bitmapChanged = false;
bool bitmapVisible = false;
uint32_t bitmapTimeout = 0;
uint32_t lastTelemetry = 0;
uint32_t microphoneDrops = 0;
uint32_t restartAt = 0;
uint32_t restartDelay = 0;
bool restartPending = false;

int hexDigit(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

bool decodeBitmap(JsonVariantConst params) {
    const char* hex = params["bitmap_hex"] | "";
    const char* base64 = params["bitmap_base64"] | "";
    if (*hex) {
        if (strlen(hex) != sizeof(bitmap) * 2) return false;
        for (size_t i = 0; i < sizeof(bitmap); ++i) {
            const int high = hexDigit(hex[2 * i]), low = hexDigit(hex[2 * i + 1]);
            if (high < 0 || low < 0) return false;
        }
        for (size_t i = 0; i < sizeof(bitmap); ++i)
            bitmap[i] = (hexDigit(hex[2 * i]) << 4) | hexDigit(hex[2 * i + 1]);
        return true;
    }
    size_t written = 0;
    return *base64 && mbedtls_base64_decode(bitmap, sizeof(bitmap), &written,
        reinterpret_cast<const unsigned char*>(base64), strlen(base64)) == 0 && written == sizeof(bitmap);
}

void sendDocument(JsonDocument& document) {
    String message;
    serializeJson(document, message);
    socket.sendTXT(message);
}

void sendHello() {
    char deviceId[24];
    snprintf(deviceId, sizeof(deviceId), "findiq-%012llX",
             static_cast<unsigned long long>(ESP.getEfuseMac()));
    JsonDocument message;
    message["v"] = "1.0";
    message["kind"] = "event";
    message["topic"] = "system.hello";
    message["data"]["device_id"] = deviceId;
    sendDocument(message);
}

void sendTelemetry() {
    JsonDocument message;
    message["v"] = "1.0";
    message["kind"] = "event";
    message["topic"] = "sensor.telemetry";
    JsonObject data = message["data"].to<JsonObject>();
    data["free_heap"] = ESP.getFreeHeap();
    data["wifi_rssi"] = WiFi.RSSI();
    data["spk_buffered_bytes"] = 0;
    data["spk_underruns"] = 0;
    data["spk_level"] = 0;
    data["mic_drops"] = microphoneDrops;
    data["mic_level"] = microphoneLevel();
    sendDocument(message);
}

void handleRequest(const uint8_t* payload, size_t length) {
    if (length > 4096) return;
    JsonDocument request;
    if (deserializeJson(request, payload, length)) return;
    const char* kind = request["kind"] | "";
    if (!strcmp(request["v"] | "", "1.0") && !strcmp(kind, "event") &&
        !strcmp(request["topic"] | "", "display.state")) {
        const char* state = request["data"]["state"] | "";
        if (!strcmp(state, "idle") || !strcmp(state, "listening") || !strcmp(state, "processing") ||
            !strcmp(state, "speaking") || !strcmp(state, "error")) {
            strlcpy(pendingFaceState, state, sizeof(pendingFaceState));
        }
        return;
    }
    const char* id = request["id"] | "";
    const char* method = request["method"] | "";
    if (strcmp(request["v"] | "", "1.0") || strcmp(kind, "req") || !*id) return;

    JsonDocument response;
    response["v"] = "1.0";
    response["kind"] = "res";
    response["id"] = id;
    if (!strcmp(method, "audio.set_mic_capture") && request["params"]["stream"].is<bool>()) {
        captureEnabled = request["params"]["stream"].as<bool>();
        response["status"] = "ok";
        response["result"]["stream"] = captureEnabled;
    } else if (!strcmp(method, "display.show_bitmap")) {
        const int64_t timeout = request["params"]["timeout_ms"] | 0;
        if (timeout < 0 || timeout > 3600000 || !decodeBitmap(request["params"])) {
            response["status"] = "error";
            response["error"]["code"] = 400;
            response["error"]["message"] = "Invalid bitmap or timeout";
        } else {
            bitmapTimeout = static_cast<uint32_t>(timeout);
            bitmapChanged = bitmapVisible = true;
            response["status"] = "ok";
            response["result"]["screen_state"] = "bitmap_active";
        }
    } else if (!strcmp(method, "display.clear_bitmap")) {
        bitmapVisible = false;
        bitmapChanged = true;
        response["status"] = "ok";
        response["result"]["screen_state"] = "face";
    } else if (!strcmp(method, "system.get_capabilities")) {
        response["status"] = "ok";
        response["result"]["microphone"] = true;
        response["result"]["speaker"] = false;
        response["result"]["touchscreen"] = true;
    } else if (!strcmp(method, "system.reboot")) {
        const int delayMs = request["params"]["delay_ms"] | 500;
        if (delayMs < 100 || delayMs > 5000) {
            response["status"] = "error";
            response["error"]["code"] = 400;
            response["error"]["message"] = "Invalid restart delay";
        } else {
            restartAt = millis();
            restartDelay = delayMs;
            restartPending = true;
            response["status"] = "ok";
            response["result"]["restart_scheduled"] = true;
        }
    } else if (!strcmp(method, "audio.abort") || !strcmp(method, "audio.eos")) {
        response["status"] = "ok";
        response["result"]["acknowledged"] = true;
    } else {
        response["status"] = "error";
        response["error"]["code"] = 404;
        response["error"]["message"] = "Unsupported method";
    }
    sendDocument(response);
}

void onSocketEvent(WStype_t type, uint8_t* payload, size_t length) {
    switch (type) {
        case WStype_CONNECTED:
            connected = true;
            captureEnabled = false;
            sendHello();
            lastTelemetry = millis();
            break;
        case WStype_DISCONNECTED:
            connected = captureEnabled = false;
            bitmapVisible = false;
            bitmapChanged = true;
            strlcpy(pendingFaceState, "sleeping", sizeof(pendingFaceState));
            break;
        case WStype_TEXT:
            if (connected) handleRequest(payload, length);
            break;
        default: break;
    }
}

void sendAudio(const uint8_t* data, size_t length) {
    if (!connected || !captureEnabled || !length || length > 2048 || length % 2) return;
    if (!socket.sendBIN(const_cast<uint8_t*>(data), length)) {
        ++microphoneDrops;
        connected = captureEnabled = false;
        socket.disconnect();
    }
}
}

void pollNetworkAudio(bool usbOrSetupActive) {
    if (restartPending && millis() - restartAt >= restartDelay) ESP.restart();
    const char* host = networkHost();
    if (usbOrSetupActive || !host || WiFi.status() != WL_CONNECTED) {
        if (started) socket.disconnect();
        started = connected = captureEnabled = false;
        return;
    }
    if (!started) {
        socket.begin(host, networkHostPort(), "/ws/robot");
        socket.onEvent(onSocketEvent);
        socket.setReconnectInterval(5000);
        started = true;
    }
    socket.loop();
    if (connected && millis() - lastTelemetry >= 2000) {
        lastTelemetry = millis();
        sendTelemetry();
    }
}

AudioPacketSink networkAudioSink() {
    return connected && captureEnabled ? sendAudio : nullptr;
}

const char* takeNetworkFaceState() {
    static char state[sizeof(pendingFaceState)];
    if (!pendingFaceState[0]) return nullptr;
    strlcpy(state, pendingFaceState, sizeof(state));
    pendingFaceState[0] = 0;
    return state;
}

bool takeNetworkBitmap(const uint8_t*& data, uint32_t& timeoutMs) {
    if (!bitmapChanged) return false;
    bitmapChanged = false;
    data = bitmapVisible ? bitmap : nullptr;
    timeoutMs = bitmapTimeout;
    return true;
}

bool sendNetworkTap(const char* source) {
    if (!connected) return false;
    JsonDocument message;
    message["v"] = "1.0";
    message["kind"] = "event";
    message["topic"] = "sensor.trigger";
    message["data"]["sensor"] = "touch";
    message["data"]["type"] = "tap";
    message["data"]["source"] = source;
    String payload;
    serializeJson(message, payload);
    return socket.sendTXT(payload);
}
