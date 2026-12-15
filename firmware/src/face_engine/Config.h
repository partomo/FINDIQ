#pragma once
#include <Arduino.h>

#define RGB565(r, g, b) ((uint16_t)(((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)))

// Geometry and animation timings adapted from Robot Face Engine for Findiq.
namespace Cfg {
constexpr uint16_t BG_COLOR = RGB565(2, 4, 8);
constexpr uint16_t EYE_COLOR = RGB565(40, 205, 255);
constexpr uint16_t LOVE_COLOR = RGB565(255, 80, 120);
constexpr uint16_t ERROR_COLOR = RGB565(255, 70, 70);
constexpr float EYE_W = 76.0f;
constexpr float EYE_H = 90.0f;
constexpr float EYE_RADIUS = 30.0f;
constexpr float PUPIL_RANGE = 18.0f;
constexpr int SPRITE_W = 110;
constexpr int SPRITE_H = 150;
constexpr uint32_t BLINK_MIN_GAP = 2200;
constexpr uint32_t BLINK_MAX_GAP = 6000;
constexpr uint32_t BLINK_FAST_MS = 130;
constexpr uint32_t BLINK_SLOW_MS = 380;
constexpr uint32_t SACCADE_MIN_GAP = 1400;
constexpr uint32_t SACCADE_MAX_GAP = 4200;
constexpr uint32_t SACCADE_MS = 220;
constexpr float MICRO_JITTER = 2.5f;
constexpr uint32_t BREATH_PERIOD_MS = 3800;
constexpr float BREATH_AMPLITUDE = 4.0f;
}
