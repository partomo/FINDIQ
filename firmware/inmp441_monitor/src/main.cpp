#include <Arduino.h>
#include <driver/i2s.h>

namespace {
constexpr i2s_port_t kMicrophonePort = I2S_NUM_0;
constexpr uint32_t kSampleRate = 16000;
constexpr size_t kSamplesPerFrame = 256;
constexpr int kBitClockPin = 4;
constexpr int kWordSelectPin = 5;
constexpr int kDataPin = 6;

int32_t microphoneSamples[kSamplesPerFrame];
int16_t pcmSamples[kSamplesPerFrame];
bool streaming = false;

bool startMicrophone() {
    i2s_config_t config = {};
    config.mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_RX);
    config.sample_rate = kSampleRate;
    config.bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT;
    config.channel_format = I2S_CHANNEL_FMT_ONLY_LEFT;
    config.communication_format = I2S_COMM_FORMAT_STAND_I2S;
    config.intr_alloc_flags = ESP_INTR_FLAG_LEVEL1;
    config.dma_buf_count = 8;
    config.dma_buf_len = kSamplesPerFrame;
    config.use_apll = false;
    config.tx_desc_auto_clear = false;
    config.fixed_mclk = 0;
    if (i2s_driver_install(kMicrophonePort, &config, 0, nullptr) != ESP_OK) return false;

    i2s_pin_config_t pins = {};
    pins.bck_io_num = kBitClockPin;
    pins.ws_io_num = kWordSelectPin;
    pins.data_out_num = I2S_PIN_NO_CHANGE;
    pins.data_in_num = kDataPin;
    pins.mck_io_num = I2S_PIN_NO_CHANGE;
    if (i2s_set_pin(kMicrophonePort, &pins) != ESP_OK) return false;
    i2s_zero_dma_buffer(kMicrophonePort);
    return true;
}

void streamMicrophoneFrame() {
    size_t bytesRead = 0;
    if (i2s_read(kMicrophonePort, microphoneSamples, sizeof(microphoneSamples), &bytesRead, 0) != ESP_OK
            || bytesRead == 0) return;

    const size_t sampleCount = bytesRead / sizeof(microphoneSamples[0]);
    for (size_t i = 0; i < sampleCount; ++i) {
        pcmSamples[i] = static_cast<int16_t>(microphoneSamples[i] >> 16);
    }
    Serial.write(reinterpret_cast<const uint8_t *>(pcmSamples), sampleCount * sizeof(pcmSamples[0]));
}

void handleHostCommand() {
    if (!Serial.available()) return;
    const char command = static_cast<char>(Serial.read());
    if (command == 'a' && !streaming) {
        Serial.println("MIC1 16000");
        streaming = true;
    } else if (command == 'x' && streaming) {
        streaming = false;
        Serial.println("MIC_STOPPED");
    }
}
}

void setup() {
    Serial.begin(921600);
    if (!startMicrophone()) {
        Serial.println("INMP441 initialization failed");
        while (true) delay(1000);
    }
    Serial.println("INMP441 monitor ready");
}

void loop() {
    handleHostCommand();
    if (streaming) {
        streamMicrophoneFrame();
    } else {
        delay(1);
    }
}
