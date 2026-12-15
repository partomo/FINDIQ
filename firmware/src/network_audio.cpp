#include "network_audio.h"

#include <Arduino.h>
#include <ArduinoJson.h>
#include <WebSocketsClient.h>
#include <WiFi.h>

#include "network_setup.h"

namespace {
WebSocketsClient socket;
bool started = false;
bool connected = false;
bool captureEnabled = false;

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

void handleRequest(const uint8_t* payload, size_t length) {
    if (length > 2048) return;
    JsonDocument request;
    if (deserializeJson(request, payload, length)) return;
    const char* kind = request["kind"] | "";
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
    } else if (!strcmp(method, "system.get_capabilities")) {
        response["status"] = "ok";
        response["result"]["microphone"] = true;
        response["result"]["speaker"] = false;
        response["result"]["touchscreen"] = true;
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
            break;
        case WStype_DISCONNECTED:
            connected = captureEnabled = false;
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
        connected = captureEnabled = false;
        socket.disconnect();
    }
}
}

void pollNetworkAudio(bool usbOrSetupActive) {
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
}

AudioPacketSink networkAudioSink() {
    return connected && captureEnabled ? sendAudio : nullptr;
}
