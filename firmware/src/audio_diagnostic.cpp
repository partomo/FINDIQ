#include "audio_diagnostic.h"

#include <Arduino.h>
#include <driver/adc.h>
#include <driver/i2s.h>

namespace {
constexpr i2s_port_t kCapturePort = I2S_NUM_0;
constexpr i2s_port_t kPlaybackPort = I2S_NUM_1;
constexpr adc1_channel_t kMicrophoneChannel = ADC1_CHANNEL_3;
constexpr uint32_t kSampleRate = 16000;
constexpr size_t kSamples = 256;
int16_t capturePcm[kSamples];
int16_t playbackPcm[kSamples];
}

bool startAudioDiagnostic() {
    adc1_config_width(ADC_WIDTH_BIT_12);
    adc1_config_channel_atten(kMicrophoneChannel, ADC_ATTEN_DB_11);

    i2s_config_t capture = {};
    capture.mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_RX | I2S_MODE_ADC_BUILT_IN);
    capture.sample_rate = kSampleRate;
    capture.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;
    capture.channel_format = I2S_CHANNEL_FMT_ONLY_LEFT;
    capture.communication_format = I2S_COMM_FORMAT_STAND_I2S;
    capture.intr_alloc_flags = ESP_INTR_FLAG_LEVEL1;
    capture.dma_buf_count = 4;
    capture.dma_buf_len = kSamples;
    capture.use_apll = false;
    capture.tx_desc_auto_clear = false;
    capture.fixed_mclk = 0;
    if (i2s_driver_install(kCapturePort, &capture, 0, nullptr) != ESP_OK) return false;
    i2s_set_adc_mode(ADC_UNIT_1, kMicrophoneChannel);
    i2s_adc_enable(kCapturePort);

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
    return i2s_driver_install(kPlaybackPort, &playback, 0, nullptr) == ESP_OK
        && i2s_set_pin(kPlaybackPort, &pins) == ESP_OK;
}

void pollAudioDiagnostic() {
    uint16_t adc[kSamples];
    size_t bytesRead = 0;
    if (i2s_read(kCapturePort, adc, sizeof(adc), &bytesRead, 0) != ESP_OK || bytesRead == 0) return;
    const size_t count = bytesRead / sizeof(adc[0]);
    uint32_t sum = 0;
    int32_t offset = 0;
    for (size_t i = 0; i < count; ++i) offset += adc[i] & 0x0fff;
    offset /= static_cast<int32_t>(count);
    uint16_t peak = 0;
    for (size_t i = 0; i < count; ++i) {
        const int32_t centered = static_cast<int32_t>(adc[i] & 0x0fff) - offset;
        const int16_t sample = static_cast<int16_t>(constrain(centered * 8, -32768, 32767));
        capturePcm[i] = sample;
        peak = max<uint16_t>(peak, abs(sample));
        sum += static_cast<uint32_t>(sample * static_cast<int32_t>(sample));
    }
    const uint32_t rms = sqrtf(static_cast<float>(sum) / count);
    Serial.printf("mic samples=%u dc=%ld rms=%lu peak=%u\n",
                  static_cast<unsigned>(count), static_cast<long>(offset),
                  static_cast<unsigned long>(rms), peak);
}

void playAudioTestTone() {
    constexpr float kPi = 3.14159265f;
    for (size_t i = 0; i < kSamples; ++i) {
        playbackPcm[i] = static_cast<int16_t>(500.0f * sinf(2.0f * kPi * 440.0f * i / kSampleRate));
    }
    size_t written = 0;
    i2s_write(kPlaybackPort, playbackPcm, sizeof(playbackPcm), &written, portMAX_DELAY);
}
