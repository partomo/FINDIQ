#include "network_setup.h"

#include <Arduino.h>
#include <Preferences.h>
#include <WebServer.h>
#include <WiFi.h>
#include <esp_system.h>

namespace {
struct NetworkSettings {
    uint32_t version;
    char ssid[33];
    char password[65];
    char host[64];
    uint16_t port;
};

constexpr uint32_t kSettingsVersion = 1;
constexpr uint32_t kConnectTimeoutMs = 20000;
TFT_eSPI* screen = nullptr;
WebServer server(80);
NetworkSettings saved = {};
NetworkSettings candidate = {};
bool hasSettings = false;
bool visible = false;
bool testing = false;
bool completed = false;
uint32_t attemptAt = 0;
uint32_t completedAt = 0;
String networkName;
String networkPassword;
String statusText = "Enter network settings.";

bool validHost(const String& host) {
    if (host.length() == 0 || host.length() >= sizeof(saved.host)) return false;
    if (host[0] == '.' || host[host.length() - 1] == '.') return false;
    for (size_t i = 0; i < host.length(); ++i) {
        const char c = host[i];
        if (!(isalnum(static_cast<unsigned char>(c)) || c == '.' || c == '-')) return false;
    }
    return true;
}

bool makeSettings(NetworkSettings& result) {
    const String ssid = server.arg("ssid");
    const String password = server.arg("password");
    String host = server.arg("host");
    host.trim();
    const String portText = server.arg("port");
    if (!ssid.length() || ssid.length() > 32 || password.length() > 64 || !validHost(host)) return false;
    if (password.length() && password.length() < 8) return false;
    if (password.length() == 64) {
        for (size_t i = 0; i < password.length(); ++i)
            if (!isxdigit(static_cast<unsigned char>(password[i]))) return false;
    }
    if (!portText.length() || portText.length() > 5) return false;
    for (size_t i = 0; i < portText.length(); ++i)
        if (!isdigit(static_cast<unsigned char>(portText[i]))) return false;
    const long port = portText.toInt();
    if (port < 1 || port > 65535) return false;
    result = {};
    result.version = kSettingsVersion;
    ssid.toCharArray(result.ssid, sizeof(result.ssid));
    password.toCharArray(result.password, sizeof(result.password));
    host.toCharArray(result.host, sizeof(result.host));
    result.port = static_cast<uint16_t>(port);
    return true;
}

bool saveSettings(const NetworkSettings& settings) {
    Preferences preferences;
    if (!preferences.begin("findiq-network", false)) return false;
    const bool success = preferences.putBytes("settings", &settings, sizeof(settings)) == sizeof(settings);
    preferences.end();
    return success;
}

void drawSetup() {
    if (!screen) return;
    screen->fillScreen(TFT_BLACK);
    screen->setTextDatum(TL_DATUM);
    screen->setTextFont(1);
    screen->setTextSize(2);
    screen->setTextColor(TFT_WHITE, TFT_BLACK);
    screen->setCursor(12, 16);
    screen->println("Network setup");
    screen->setTextSize(1);
    screen->setCursor(12, 55);
    screen->println("Join this Wi-Fi network:");
    screen->setTextSize(2);
    screen->setTextColor(TFT_CYAN, TFT_BLACK);
    screen->setCursor(12, 76);
    screen->println(networkName);
    screen->setCursor(12, 101);
    screen->setTextSize(1);
    screen->setTextColor(TFT_WHITE, TFT_BLACK);
    screen->println("Password");
    screen->setTextSize(2);
    screen->setTextColor(TFT_CYAN, TFT_BLACK);
    screen->setCursor(12, 114);
    screen->println(networkPassword);
    screen->setTextSize(1);
    screen->setTextColor(TFT_WHITE, TFT_BLACK);
    screen->setCursor(12, 150);
    screen->println("Open in your browser:");
    screen->setTextSize(2);
    screen->setCursor(12, 170);
    screen->println("http://192.168.4.1");
    screen->setTextSize(1);
    screen->setCursor(12, 220);
    screen->println("Save settings to exit setup.");
    screen->setCursor(12, 242);
    screen->println(statusText);
}

bool fromSetupNetwork() {
    return visible && server.client().localIP() == WiFi.softAPIP();
}

void beginStation(const NetworkSettings& settings) {
    WiFi.disconnect(false, false);
    WiFi.begin(settings.ssid, settings.password);
}

void registerRoutes() {
    server.on("/", HTTP_GET, [] {
        if (!fromSetupNetwork()) { server.send(403); return; }
        server.sendHeader("Cache-Control", "no-store");
        server.send(200, "text/html", R"HTML(<!doctype html><html><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Findiq network setup</title><h1>Findiq network setup</h1>
<form id="setup"><p>Wi-Fi name <input name="ssid" required maxlength="32"></p>
<p>Wi-Fi password <input name="password" type="password" maxlength="64" autocomplete="new-password"></p>
<p>Laptop IP or hostname <input name="host" required maxlength="63"></p>
<p>Host port <input name="port" type="number" min="1" max="65535" value="8765" required></p>
<button>Connect and save</button></form><p id="status"></p>
<script>
const form=document.getElementById('setup'), statusText=document.getElementById('status');
form.onsubmit=async e=>{e.preventDefault();try{
let r=await fetch('/save',{method:'POST',body:new URLSearchParams(new FormData(form))});
statusText.textContent=await r.text();if(r.ok) poll();
}catch(e){statusText.textContent='Connection lost. Check the display.';}};
async function poll(){try{let r=await fetch('/status');let s=await r.text();statusText.textContent=s;
if(s==='Connecting...')setTimeout(poll,1000);}catch(e){statusText.textContent='Check the display for the result.';}}
</script></html>)HTML");
    });
    server.on("/save", HTTP_POST, [] {
        if (!fromSetupNetwork()) { server.send(403); return; }
        if (testing || completed) { server.send(409, "text/plain", "A connection attempt is already active."); return; }
        if (!makeSettings(candidate)) { server.send(400, "text/plain", "Check the network, password, host and port."); return; }
        testing = true;
        attemptAt = millis();
        statusText = "Connecting...";
        beginStation(candidate);
        drawSetup();
        server.send(202, "text/plain", "Connecting...");
    });
    server.on("/status", HTTP_GET, [] {
        if (!fromSetupNetwork()) { server.send(403); return; }
        server.send(200, "text/plain", statusText);
    });
    server.onNotFound([] { server.send(404); });
}
}

void beginNetworkSetup(TFT_eSPI& display) {
    screen = &display;
    WiFi.persistent(false);
    Preferences preferences;
    if (preferences.begin("findiq-network", true)) {
        if (preferences.getBytesLength("settings") == sizeof(saved) &&
            preferences.getBytes("settings", &saved, sizeof(saved)) == sizeof(saved)) {
            hasSettings = saved.version == kSettingsVersion &&
                saved.ssid[0] && saved.ssid[sizeof(saved.ssid) - 1] == 0 &&
                saved.password[sizeof(saved.password) - 1] == 0 &&
                saved.host[0] && saved.host[sizeof(saved.host) - 1] == 0 && saved.port;
        }
        preferences.end();
    }
    registerRoutes();
    if (hasSettings) {
        WiFi.mode(WIFI_STA);
        beginStation(saved);
    } else {
        openNetworkSetup();
    }
}

void openNetworkSetup() {
    if (visible) return;
    char name[24];
    snprintf(name, sizeof(name), "Findiq-%06lX", static_cast<unsigned long>(ESP.getEfuseMac() & 0xFFFFFF));
    networkName = name;
    WiFi.mode(WIFI_AP_STA);
    char password[13];
    snprintf(password, sizeof(password), "%06lX%06lX",
             static_cast<unsigned long>(esp_random() & 0xFFFFFF),
             static_cast<unsigned long>(esp_random() & 0xFFFFFF));
    networkPassword = password;
    if (!WiFi.softAP(networkName.c_str(), networkPassword.c_str())) {
        statusText = "Could not start setup Wi-Fi.";
        return;
    }
    visible = true;
    testing = completed = false;
    statusText = "Enter network settings.";
    server.begin();
    drawSetup();
}

void closeNetworkSetup() {
    if (!visible) return;
    server.stop();
    WiFi.softAPdisconnect(true);
    WiFi.mode(WIFI_STA);
    if (hasSettings) beginStation(saved);
    else WiFi.mode(WIFI_OFF);
    visible = testing = completed = false;
    candidate = {};
}

bool networkSetupVisible() { return visible; }

const char* networkHost() { return hasSettings ? saved.host : nullptr; }
uint16_t networkHostPort() { return hasSettings ? saved.port : 0; }

void pollNetworkSetup() {
    if (!visible) return;
    server.handleClient();
    if (testing && millis() - attemptAt > 500 && WiFi.status() == WL_CONNECTED &&
        WiFi.SSID() == candidate.ssid) {
        testing = false;
        if (saveSettings(candidate)) {
            saved = candidate;
            hasSettings = true;
            completed = true;
            completedAt = millis();
            statusText = "Saved. Setup complete.";
        } else {
            statusText = "Save failed. Try again.";
            WiFi.disconnect(false, false);
            if (hasSettings) beginStation(saved);
        }
        candidate = {};
        drawSetup();
    } else if (testing && millis() - attemptAt >= kConnectTimeoutMs) {
        testing = false;
        candidate = {};
        statusText = "Connection failed. Try again.";
        WiFi.disconnect(false, false);
        if (hasSettings) beginStation(saved);
        drawSetup();
    }
    if (completed && millis() - completedAt >= 8000) closeNetworkSetup();
}
