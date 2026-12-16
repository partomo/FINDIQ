#include "audio_diagnostic.h"
#include "stream_packets.h"

#include <Arduino.h>
#include <driver/gpio.h>
#include <driver/i2s.h>

namespace {
constexpr i2s_port_t kCapturePort = I2S_NUM_0;
constexpr i2s_port_t kPlaybackPort = I2S_NUM_1;
constexpr uint32_t kSampleRate = 16000;
constexpr size_t kSamples = 256;
constexpr uint32_t kReportIntervalMs = 250;
int32_t microphoneSamples[kSamples];
int16_t capturePcm[kSamples];
int16_t playbackPcm[kSamples * 2];
bool audioStreaming = false;
bool microphoneEnabled = true;
float microphoneMeanSquare = 0;
uint32_t tonePosition = 0;
bool toneActive = false;
bool checkSignals = false;
uint32_t signalChanges[3] = {};
const gpio_num_t speakerPins[] = {GPIO_NUM_14, GPIO_NUM_17, GPIO_NUM_18};
uint32_t lastReport = 0;

void sampleSpeakerSignals() {
    for (size_t pin = 0; pin < 3; ++pin) {
        int previous = gpio_get_level(speakerPins[pin]);
        for (int sample = 0; sample < 2048; ++sample) {
            const int level = gpio_get_level(speakerPins[pin]);
            if (level != previous) ++signalChanges[pin];
            previous = level;
        }
    }
}

void pollTestTone() {
    if (!toneActive) return;
    constexpr uint32_t kToneSamples = kSampleRate * 2;
    constexpr float kPi = 3.14159265f;
    const size_t count = min(static_cast<uint32_t>(kSamples), kToneSamples - tonePosition);
    for (size_t i = 0; i < count; ++i) {
        const uint32_t position = tonePosition + i;
        const float envelope = min(1.0f, min(position / 320.0f, (kToneSamples - position) / 320.0f));
        const int16_t sample = static_cast<int16_t>(3000.0f * envelope * sinf(2.0f * kPi * 440.0f * position / kSampleRate));
        playbackPcm[2 * i] = playbackPcm[2 * i + 1] = sample;
    }
    size_t written = 0;
    const esp_err_t result = i2s_write(kPlaybackPort, playbackPcm, count * 4, &written, portMAX_DELAY);
    if (result != ESP_OK || written != count * 4) {
        toneActive = false;
        checkSignals = false;
        return;
    }
    if (checkSignals) sampleSpeakerSignals();
    tonePosition += count;
    if (tonePosition >= kToneSamples) {
        toneActive = false;
        if (checkSignals && !audioStreaming) {
            Serial.printf("Speaker GPIO transitions: BCLK14=%lu WS17=%lu DATA18=%lu\n",
                          static_cast<unsigned long>(signalChanges[0]),
                          static_cast<unsigned long>(signalChanges[1]),
                          static_cast<unsigned long>(signalChanges[2]));
        }
        checkSignals = false;
    }
}

void convertMicrophoneSamples(size_t count, uint16_t &peak, uint64_t &sum) {
    peak = 0;
    sum = 0;
    for (size_t i = 0; i < count; ++i) {
        const int16_t sample = static_cast<int16_t>(microphoneSamples[i] >> 16);
        capturePcm[i] = sample;
        const uint16_t magnitude = static_cast<uint16_t>(abs(static_cast<int32_t>(sample)));
        peak = max(peak, magnitude);
        sum += static_cast<uint64_t>(static_cast<int32_t>(sample) * static_cast<int32_t>(sample));
    }
}
}

bool startAudioDiagnostic(bool captureEnabled) {
    microphoneEnabled = captureEnabled;
    i2s_config_t capture = {};
    capture.mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_RX);
    capture.sample_rate = kSampleRate;
    capture.bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT;
    capture.channel_format = I2S_CHANNEL_FMT_ONLY_LEFT;
    capture.communication_format = I2S_COMM_FORMAT_STAND_I2S;
    capture.intr_alloc_flags = ESP_INTR_FLAG_LEVEL1;
    capture.dma_buf_count = 4;
    capture.dma_buf_len = kSamples;
    capture.use_apll = false;
    capture.tx_desc_auto_clear = false;
    capture.fixed_mclk = 0;
    if (i2s_driver_install(kCapturePort, &capture, 0, nullptr) != ESP_OK) return false;
    if (!captureEnabled && i2s_stop(kCapturePort) != ESP_OK) return false;
    i2s_pin_config_t capturePins = {};
    capturePins.bck_io_num = 4;
    capturePins.ws_io_num = 5;
    capturePins.data_out_num = I2S_PIN_NO_CHANGE;
    capturePins.data_in_num = 6;
    capturePins.mck_io_num = I2S_PIN_NO_CHANGE;
    if (i2s_set_pin(kCapturePort, &capturePins) != ESP_OK) return false;
    i2s_zero_dma_buffer(kCapturePort);

    i2s_config_t playback = {};
    playback.mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_TX);
    playback.sample_rate = kSampleRate;
    playback.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;
    playback.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT;
    playback.communication_format = I2S_COMM_FORMAT_STAND_I2S;
    playback.intr_alloc_flags = ESP_INTR_FLAG_LEVEL1;
    playback.dma_buf_count = 4;
    playback.dma_buf_len = kSamples;
    playback.use_apll = false;
    playback.tx_desc_auto_clear = true;
    playback.fixed_mclk = 0;
    i2s_pin_config_t pins = {};
    pins.bck_io_num = 14;
    pins.ws_io_num = 17;
    pins.data_out_num = 18;
    pins.data_in_num = I2S_PIN_NO_CHANGE;
    pins.mck_io_num = I2S_PIN_NO_CHANGE;
    esp_err_t result = i2s_driver_install(kPlaybackPort, &playback, 0, nullptr);
    if (result != ESP_OK) {
        Serial.printf("Speaker I2S install failed: %s\n", esp_err_to_name(result));
        return false;
    }
    result = i2s_set_pin(kPlaybackPort, &pins);
    if (result != ESP_OK) {
        Serial.printf("Speaker I2S pin setup failed: %s\n", esp_err_to_name(result));
        return false;
    }
    Serial.println("Speaker I2S ready");
    return true;
}

void pollAudioDiagnostic(AudioPacketSink networkSink) {
    pollTestTone();
    if (!microphoneEnabled) return;
    size_t bytesRead = 0;
    if (i2s_read(kCapturePort, microphoneSamples, sizeof(microphoneSamples), &bytesRead, 0) != ESP_OK
            || bytesRead == 0) return;
    const size_t count = bytesRead / sizeof(microphoneSamples[0]);
    if (!count) return;
    uint16_t peak = 0;
    uint64_t sum = 0;
    convertMicrophoneSamples(count, peak, sum);
    microphoneMeanSquare = static_cast<float>(sum) / count;
    if (!audioStreaming && networkSink) {
        networkSink(reinterpret_cast<const uint8_t*>(capturePcm), count * sizeof(capturePcm[0]));
        return;
    }
    if (audioStreaming) {
        if (isFramedStream()) {
            sendStreamPacket('M', reinterpret_cast<const uint8_t *>(capturePcm), count * sizeof(capturePcm[0]));
        } else {
            Serial.write(reinterpret_cast<const uint8_t *>(capturePcm), count * sizeof(capturePcm[0]));
        }
        return;
    }
    const uint32_t now = millis();
    if (now - lastReport < kReportIntervalMs) return;
    lastReport = now;
    const uint32_t rms = static_cast<uint32_t>(sqrt(static_cast<double>(sum) / count));
    Serial.printf("mic samples=%u rms=%lu peak=%u\n",
                  static_cast<unsigned>(count), static_cast<unsigned long>(rms), peak);
}

bool setMicrophoneCaptureEnabled(bool enabled) {
    if (microphoneEnabled == enabled) return true;
    const esp_err_t result = enabled ? i2s_start(kCapturePort) : i2s_stop(kCapturePort);
    if (result != ESP_OK) return false;
    microphoneEnabled = enabled;
    return true;
}

float microphoneLevel() {
    return microphoneEnabled ? sqrtf(microphoneMeanSquare) / 32768.0f : 0.0f;
}

void startAudioMonitor() {
    audioStreaming = true;
    Serial.println(isFramedStream() ? "MIC2 16000" : "MIC1 16000");
}

void stopAudioMonitor() {
    audioStreaming = false;
    Serial.println("MIC_STOPPED");
}

bool isAudioMonitorActive() {
    return audioStreaming;
}

void playSerialPcm(const uint8_t* data, size_t length) {
    constexpr size_t kMaxMonoSamples = 320;
    if (length % 2 || length / 2 > kMaxMonoSamples) return;
    toneActive = false;
    int16_t stereo[kMaxMonoSamples * 2];
    const size_t count = length / 2;
    for (size_t i = 0; i < count; ++i) {
        const int16_t sample = static_cast<int16_t>(data[2 * i] | (data[2 * i + 1] << 8));
        stereo[2 * i] = stereo[2 * i + 1] = sample;
    }
    size_t written = 0;
    i2s_write(kPlaybackPort, stereo, count * 4, &written, portMAX_DELAY);
}

void stopSerialPlayback() {
    toneActive = false;
    checkSignals = false;
    i2s_stop(kPlaybackPort);
    i2s_zero_dma_buffer(kPlaybackPort);
    i2s_start(kPlaybackPort);
}

void playAudioTestTone() {
    checkSignals = false;
    tonePosition = 0;
    toneActive = true;
}

void checkSpeakerSignals() {
    if (audioStreaming) return;
    for (size_t pin = 0; pin < 3; ++pin) {
        gpio_set_direction(speakerPins[pin], GPIO_MODE_INPUT_OUTPUT);
        signalChanges[pin] = 0;
    }
    playAudioTestTone();
    checkSignals = true;
}
