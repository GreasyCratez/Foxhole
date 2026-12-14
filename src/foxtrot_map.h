// foxtrot_map.h - parameter defaults, the plain-value -> engine Settings map (with the EXP/CV sweep) and the factory
// programs. Shared by the plugin and tests/dsp_test.cpp, so the tests render exactly the programs the user gets.
//
// SPDX-License-Identifier: MIT

#pragma once

#include "foxtrot_engine.h"
#include "foxtrot_params.h"

#include <algorithm>
#include <cmath>
#include <initializer_list>

namespace fp {

// Plain defaults, in parameter order (knobs 0..127, choices = index, switches 0/1).
constexpr float kDef[kNumParams] = {
    60,                 // Level (wet a touch under 0 dB: level-matched against bypass)
    64, 64,             // Size (~360 ms), Preamp (unity)
    64, 56,             // Duration (~1.1 s), Mix (dry full, wet ~88 %)
    0, 50,              // Pitch Mode (Stutter), Threshold (auto, -39 dBFS)
    1,                  // Stomp on: program 0 is a working pedal (MPC Sample Knob FX has no footswitch)
    0, 64, 64, 64, 64,  // Expression, the four EXP depths (64 = not assigned)
    0, 90, 20,          // Filter off, Tone (~3.4 kHz), Reso
    0, 0, 0, 0, 30, 40, 0,   // Hold, Capture, Trails, Reverse, Spread, Grain, Sync
    0, 0, 0, 0, 0, 0, 0, 0,  // BENT
};

// EXP/CV: a depth knob per target; 64 = none, above sweeps up as the expression goes up, below sweeps down.
inline float expSweep(float base, float depth, float exp01, float range)
{
    return base + (depth - 64.0f) / 64.0f * range * exp01;
}

// The engine's settings from plain parameter values. fire = a capture event decided by the plugin.
inline fxt::Settings toSettings(const float* v)
{
    auto i = [&](int k) { return (int)std::lround(v[k]); };
    auto b = [&](int k) { return v[k] >= 0.5f; };
    const float e = std::clamp(v[kExpression] / 127.0f, 0.0f, 1.0f);
    fxt::Settings s;
    s.level = v[kLevel]; s.mix = v[kMix]; s.preamp = v[kPreamp];
    s.threshold = std::clamp(expSweep(v[kThreshold], v[kExpThreshold], e, 127.0f), 0.0f, 127.0f);
    s.duration = std::clamp(expSweep(v[kDuration], v[kExpDuration], e, 127.0f), 0.0f, 127.0f);
    s.size = std::clamp(expSweep(v[kSize], v[kExpSize], e, 127.0f), 0.0f, 127.0f);
    s.pitch = std::clamp((int)std::lround(expSweep((float)i(kPitch), v[kExpPitch], e, 4.0f)), 0, 4);
    s.engaged = b(kStomp);
    s.filter = std::clamp(i(kFilter), 0, 3); s.tone = v[kTone]; s.reso = v[kReso];
    s.hold = b(kHold); s.trails = b(kTrails); s.sync = b(kSync);
    s.reverse = v[kReverse]; s.spread = v[kSpread]; s.grain = v[kGrain];
    s.bend = b(kBend);
    s.bBitRot = v[kBBitRot]; s.bCrystal = v[kBCrystal]; s.bScatter = v[kBScatter]; s.bLoopback = v[kBLoopback];
    s.bSag = v[kBSag]; s.bGhost = v[kBGhost]; s.bRam = std::clamp(i(kBRam), 0, 2);
    return s;
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::initializer_list<KV> kv; };

// Factory programs: each built around a different part of the pedal; the last five carry bends.
// Threshold 0 = Continuous ("CC"), 127 = Manual (press the stomp or CAPTURE), between = auto-capture.
inline const std::initializer_list<ProgDef>& programs()
{
    static const std::initializer_list<ProgDef> p = {
        { "Init", {} },
        { "Stutter Step", { { kThreshold, 0 }, { kDuration, 30 }, { kSize, 40 }, { kMix, 60 } } },
        { "Riser", { { kPitch, 1 }, { kDuration, 90 }, { kMix, 64 } } },
        { "Sinking Ship", { { kPitch, 2 }, { kDuration, 86 }, { kFilter, 1 }, { kTone, 74 }, { kMix, 66 } } },
        { "Seasick", { { kPitch, 3 }, { kThreshold, 0 }, { kDuration, 72 }, { kSize, 100 }, { kGrain, 90 }, { kSpread, 70 }, { kMix, 62 } } },
        { "Roulette", { { kPitch, 4 }, { kSize, 127 }, { kDuration, 127 }, { kThreshold, 46 }, { kMix, 62 } } },
        { "Manual Override", { { kThreshold, 127 }, { kDuration, 50 }, { kSize, 70 }, { kMix, 64 } } },
        { "Grain Cloud", { { kThreshold, 0 }, { kSize, 110 }, { kGrain, 127 }, { kSpread, 127 }, { kReverse, 40 }, { kDuration, 40 },
                           { kFilter, 1 }, { kTone, 100 }, { kMix, 70 } } },
        { "Backwards Talk", { { kReverse, 127 }, { kThreshold, 40 }, { kDuration, 76 }, { kMix, 64 } } },
        { "Radio Chop", { { kThreshold, 0 }, { kDuration, 14 }, { kSize, 20 }, { kGrain, 10 }, { kFilter, 2 }, { kTone, 76 }, { kReso, 60 },
                          { kMix, 60 }, { kPreamp, 76 } } },
        { "Hot Preamp", { { kPreamp, 100 }, { kThreshold, 64 }, { kDuration, 60 }, { kMix, 56 }, { kLevel, 52 } } },
        { "Tape Wobble Loop", { { kPitch, 3 }, { kThreshold, 0 }, { kDuration, 110 }, { kGrain, 70 }, { kMix, 64 } } },
        { "Dub Siren", { { kPitch, 1 }, { kThreshold, 0 }, { kDuration, 46 }, { kSize, 30 }, { kFilter, 3 }, { kTone, 56 }, { kMix, 60 }, { kLevel, 52 } } },
        { "Long Goodbye", { { kDuration, 121 }, { kSize, 121 }, { kGrain, 100 }, { kThreshold, 56 }, { kTrails, 1 }, { kMix, 66 } } },
        { "Synced Slices", { { kSync, 1 }, { kThreshold, 0 }, { kSize, 50 }, { kDuration, 30 }, { kMix, 64 } } },
        { "Bent: Bit Rot", { { kBend, 1 }, { kBBitRot, 90 }, { kBRam, 2 }, { kThreshold, 0 }, { kDuration, 50 }, { kMix, 64 }, { kLevel, 54 } } },
        { "Bent: Crystal Wander", { { kBend, 1 }, { kBCrystal, 100 }, { kDuration, 96 }, { kMix, 64 } } },
        { "Bent: Scatterbrain", { { kBend, 1 }, { kBScatter, 110 }, { kThreshold, 0 }, { kSize, 90 }, { kGrain, 80 }, { kMix, 66 } } },
        { "Bent: Hall of Mirrors", { { kBend, 1 }, { kBLoopback, 90 }, { kThreshold, 0 }, { kDuration, 60 }, { kMix, 60 }, { kLevel, 50 } } },
        { "Bent: Brownout", { { kBend, 1 }, { kBSag, 100 }, { kBGhost, 60 }, { kDuration, 80 }, { kMix, 64 } } },
    };
    return p;
}

}  // namespace fp
