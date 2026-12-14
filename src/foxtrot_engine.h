// foxtrot_engine.h - Foxhole DSP: a digital buffer / granular repeat engine in the style of the Charlie Foxtrot pedal.
//
// SPDX-License-Identifier: MIT  (all code here is ours; no code or text from the pedal's maker)
//
// Signal flow (per sample):
//
//   in -> PREAMP gain -> converter clip (soft knee, hard at 0 dBFS) -+-> dry ------------------------------+-> MIX -> out
//                                                                    |                                     |
//                                                                    +-> ring buffer (2^20 frames, always  |
//                                                                        recording; BENT: RAM word size,  |
//                                                                        Loopback feeds the wet back in)  |
//                                                                              |                            |
//                     capture (THRESHOLD: Continuous / Auto onset / Manual) ---+                            |
//                                                                              v                            |
//                    up to 3 repeat voices: a SIZE-long grain of the ring, looped with an equal-power      |
//                    crossfade at the join (GRAIN), read at a rate set by PITCH MODE (stutter, up, down,   |
//                    both, random), optionally reversed, L/R offset by SPREAD; each lasts DURATION         |
//                                                                              |                            |
//                                                   FILTER (TPT state-variable: off / LP / BP / HP) -> BENT -> Level
//
// Bypass (stomp off, THRESHOLD not on Manual) crossfades to the untouched input in 10 ms; with TRAILS the repeat still
// playing finishes its DURATION on top of the clean signal.
//
// Realtime: the ring and every table are allocated in the constructor. process() allocates nothing, locks nothing and
// calls no transcendental function per sample (pow / tan / sin once per block, an equal-power table for crossfades).

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace fxt {

constexpr float kPi = 3.14159265358979f;
constexpr int kRingBits = 20;
constexpr int64_t kRing = int64_t(1) << kRingBits;   // 21.8 s at 48 kHz, 10.9 s at 96 kHz
constexpr int64_t kMask = kRing - 1;
constexpr int kVoices = 3;
constexpr float kRndZone = 122.0f;   // SIZE / DURATION at or above this = Random (our reading of "adjustable or random")

inline float dbToGain(float db) { return std::pow(10.0f, db * 0.05f); }

// ----- knob maps (knob values are 0..127, the family's convention) -------------------------------------------------
// Level (ours, parameter 0): wet level trim. 64 = 0 dB, 127 = +6 dB, 0 = off.
inline float levelDb(float v) { return v >= 64.0f ? (v - 64.0f) / 63.0f * 6.0f : (v - 64.0f) * 0.75f; }
inline float levelGain(float v) { return v < 0.5f ? 0.0f : dbToGain(levelDb(v)); }
// PREAMP: input gain, unity at noon (the manual), -20 .. +20 dB.
inline float preampDb(float v) { return (v - 64.0f) / 64.0f * 20.0f; }
// DURATION: 100 ms .. 10 s (the manual's range), log taper; the top of the knob is Random.
inline bool durationRandom(float v) { return v >= kRndZone; }
inline float durationSec(float v) { return 0.1f * std::pow(100.0f, std::clamp(v, 0.0f, 121.0f) / 121.0f); }
// SIZE: buffer / grain size 200 .. 600 ms (the manual's range), log taper; the top of the knob is Random.
inline bool sizeRandom(float v) { return v >= kRndZone; }
inline float sizeSec(float v) { return 0.2f * std::pow(3.0f, std::clamp(v, 0.0f, 121.0f) / 121.0f); }
// THRESHOLD: fully CCW = Continuous ("CC"), fully CW = Manual trigger (the manual), between = auto-capture level.
enum Capture { kContinuous = 0, kAuto = 1, kManual = 2 };
inline int thresholdMode(float v) { return v <= 3.0f ? kContinuous : (v >= 124.0f ? kManual : kAuto); }
inline float thresholdDb(float v) { return -60.0f + (std::clamp(v, 4.0f, 123.0f) - 4.0f) / 119.0f * 54.0f; }   // -60 .. -6 dBFS
// FILTER tone: 80 Hz .. 16 kHz, log.
inline float toneHz(float v) { return 80.0f * std::pow(200.0f, std::clamp(v, 0.0f, 127.0f) / 127.0f); }
// GRAIN (ours): the loop-join crossfade as a fraction of SIZE: 2 % (hard stutter) .. 50 % (smooth granular wash).
inline float grainFrac(float v) { const float t = std::clamp(v, 0.0f, 127.0f) / 127.0f; return 0.02f + 0.48f * t * std::sqrt(t); }

// Synced SIZE and DURATION (ours, SYNC on and the MPC playing): note lengths in quarter notes.
constexpr int kSizeSteps = 5;
constexpr float kSizeBeats[kSizeSteps] = { 0.25f, 1.0f / 3.0f, 0.5f, 0.75f, 1.0f };
constexpr const char* kSizeName[kSizeSteps] = { "1/16", "1/8T", "1/8", "1/8.", "1/4" };
constexpr int kDurSteps = 9;
constexpr float kDurBeats[kDurSteps] = { 0.5f, 1.0f, 2.0f, 3.0f, 4.0f, 8.0f, 12.0f, 16.0f, 32.0f };
constexpr const char* kDurName[kDurSteps] = { "1/8", "1/4", "1/2", "3/4", "1 bar", "2 bars", "3 bars", "4 bars", "8 bars" };
inline int sizeStep(float v) { return std::clamp((int)(std::clamp(v, 0.0f, 121.0f) / 121.0f * kSizeSteps), 0, kSizeSteps - 1); }
inline int durStep(float v) { return std::clamp((int)(std::clamp(v, 0.0f, 121.0f) / 121.0f * kDurSteps), 0, kDurSteps - 1); }

enum Pitch { kStutter = 0, kUp, kDown, kBoth, kRandom };

struct Settings
{
    float level = 64, mix = 56, threshold = 50, duration = 64, size = 64, preamp = 64;
    int pitch = kStutter;
    bool engaged = true;
    bool fire = false;          // event: capture now (Manual stomp, CAPTURE button)
    int filter = 0;             // 0 off, 1 LP, 2 BP, 3 HP
    float tone = 90, reso = 20;
    bool hold = false, trails = false, sync = false;
    float reverse = 0, spread = 0, grain = 40;
    double bpm = 0.0;           // 0 = free (no tempo)
    // BENT (inert while bend is false)
    bool bend = false;
    float bBitRot = 0, bCrystal = 0, bScatter = 0, bLoopback = 0, bSag = 0, bGhost = 0;
    int bRam = 0;               // 0 16-bit (untouched), 1 12-bit, 2 8-bit
};

// Small fast random generator (xorshift32), audio thread only.
struct Rng
{
    uint32_t s = 0x9E3779B9u;
    uint32_t next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }
    float uni() { return (float)(next() >> 8) * (1.0f / 16777216.0f); }     // 0..1
    float bi() { return uni() * 2.0f - 1.0f; }                               // -1..1
};

class Engine
{
public:
    Engine()
    {
        ringL_.assign((size_t)kRing, 0.0f);
        ringR_.assign((size_t)kRing, 0.0f);
        for (int i = 0; i <= kXfTab; ++i) xf_[i] = std::sin((float)i / kXfTab * kPi * 0.5f);
        prepare(48000.0f);
    }

    void prepare(float fs)
    {
        fs_ = std::max(8000.0f, fs);
        reset();
    }

    // Clears the voices and the detector. The ring itself is not wiped (8 MB on the audio thread would spike the block):
    // reads before validFrom_ return silence instead.
    void reset()
    {
        for (Voice& v : voice_) v = Voice();
        validFrom_ = w_;
        env_ = 0.0f; armed_ = true;
        byp_ = s_.engaged || thresholdMode(s_.threshold) == kManual ? 0.0f : 1.0f;
        for (auto& f : svf_) f = Svf();
        fc_ = toneHz(s_.tone);
        preG_ = dbToGain(preampDb(s_.preamp));
        lastWet_[0] = lastWet_[1] = 0.0f; dcFb_[0] = dcFb_[1] = 0.0f; dcFbX_[0] = dcFbX_[1] = 0.0f;
        drift_ = driftT_ = 0.0f; wowPh_ = 0.0f;
        sagGate_ = 1.0f; sagLeft_ = 0; rotLeft_ = 0;
        prevEngaged_ = false;   // so Continuous starts capturing on the first block after a load or reset
        mode_ = thresholdMode(s_.threshold);
        mixDry_ = mixWet_ = -1.0f;
    }

    void set(const Settings& s) { s_ = s; }

    // Diagnostics for tests and the plugin's screen text.
    int activeVoices() const { int n = 0; for (const Voice& v : voice_) n += v.on ? 1 : 0; return n; }
    float lastLoopSec() const { return lastLoopSec_; }
    float lastDurSec() const { return lastDurSec_; }
    int lastPitchMode() const { return lastPitchMode_; }
    float fs() const { return fs_; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        const Settings& s = s_;
        const int mode = thresholdMode(s.threshold);
        const bool engaged = s.engaged || mode == kManual;   // Manual: the stomp is the trigger, the pedal is always on
        const float bypTarget = engaged ? 0.0f : 1.0f;
        const float bypStep = 1.0f / (0.010f * fs_);

        // engage / mode edges
        if (engaged && !prevEngaged_ && mode == kContinuous) startCapture(true);
        if (!engaged && prevEngaged_ && !s.trails) releaseAll(0.012f);
        prevEngaged_ = engaged;
        if (mode != mode_)
        {
            if (mode == kContinuous && engaged) startCapture(true);
            mode_ = mode;
        }
        if (s.fire && engaged) startCapture(true);

        // ---- block constants -----------------------------------------------------------------------------------------
        const float preTarget = dbToGain(preampDb(s.preamp));
        const float preStep = (preTarget - preG_) / (float)std::max(1, n);
        const float m = std::clamp(s.mix / 127.0f, 0.0f, 1.0f);
        // MIX law: dry stays full to the middle, then falls; the wet rises to full at the middle (a delay pedal's blend).
        const float dryT = std::min(1.0f, 2.0f * (1.0f - m));
        const float wetT = std::min(1.0f, 2.0f * m) * levelGain(s.level);
        if (mixDry_ < 0.0f) { mixDry_ = dryT; mixWet_ = wetT; }
        const float dryStep = (dryT - mixDry_) / (float)std::max(1, n), wetStep = (wetT - mixWet_) / (float)std::max(1, n);
        const float thr = dbToGain(thresholdDb(s.threshold));
        const float envAtk = 1.0f - std::exp(-1.0f / (0.0007f * fs_)), envRel = 1.0f - std::exp(-1.0f / (0.060f * fs_));

        // filter coefficients (cut-off smoothed per block, TPT SVF so moving coefficients do not click)
        const float fcT = std::min(toneHz(s.tone), 0.45f * fs_);
        fc_ += (fcT - fc_) * std::min(1.0f, (float)n / (0.03f * fs_));
        const float g = std::tan(kPi * std::min(fc_, 0.45f * fs_) / fs_);
        const float k = 2.0f - 1.9f * std::clamp(s.reso / 127.0f, 0.0f, 1.0f);
        const float a1 = 1.0f / (1.0f + g * (g + k)), a2 = g * a1, a3 = g * a2;

        // per-voice rates for this block (start and end of the block, interpolated per sample)
        const float dtBlock = (float)n / fs_;
        float crystal = 1.0f;
        if (s.bend && s.bCrystal > 0.0f)
        {
            const float a = s.bCrystal / 127.0f;
            if (rng_.uni() < dtBlock * 3.0f) driftT_ = rng_.bi() * a * 0.07f;   // the crystal wanders to a new spot
            drift_ += (driftT_ - drift_) * std::min(1.0f, dtBlock * 2.5f);
            wowPh_ += dtBlock * (0.6f + 2.4f * a); if (wowPh_ > 1.0f) wowPh_ -= 1.0f;
            crystal = 1.0f + drift_ + a * 0.012f * std::sin(2.0f * kPi * wowPh_);
        }
        for (Voice& v : voice_)
        {
            if (!v.on) continue;
            v.rate0 = v.rate1;
            v.rate1 = pitchRate(v, v.age + dtBlock) * crystal;
            if (v.rate0 <= 0.0f) v.rate0 = v.rate1;
        }
        const float bitQ = (s.bend && s.bBitRot > 0.0f) ? std::pow(2.0f, 15.0f - 11.0f * s.bBitRot / 127.0f) : 0.0f;
        const float ramQ = (s.bend && s.bRam > 0) ? (s.bRam == 1 ? 2048.0f : 128.0f) : 0.0f;
        const float fb = (s.bend && s.bLoopback > 0.0f) ? 0.88f * s.bLoopback / 127.0f : 0.0f;
        const float ghost = (s.bend && s.bGhost > 0.0f) ? 0.6f * s.bGhost / 127.0f : 0.0f;
        const float sagA = (s.bend && s.bSag > 0.0f) ? s.bSag / 127.0f : 0.0f;
        const float invN = 1.0f / (float)std::max(1, n);
        const float dcR = 1.0f - 2.0f * kPi * 20.0f / fs_;

        // ring writing pauses while HOLD keeps a repeat that is playing (so a held grain never gets overwritten)
        bool anyWaiting = false, anyPlaying = false;
        for (const Voice& v : voice_) { if (v.on && v.waiting) anyWaiting = true; if (v.on && !v.waiting && !v.releasing) anyPlaying = true; }
        const bool frozen = s.hold && anyPlaying && !anyWaiting;

        for (int i = 0; i < n; ++i)
        {
            preG_ += preStep; mixDry_ += dryStep; mixWet_ += wetStep;
            preComp_ = 1.0f / std::max(1.0f, preG_);
            const float xl = clip(inL[i] * preG_), xr = clip(inR[i] * preG_);

            // ---- onset detector (Auto capture) ----
            const float lev = std::max(std::fabs(xl), std::fabs(xr));
            env_ += (lev - env_) * (lev > env_ ? envAtk : envRel);
            if (mode == kAuto && engaged && !s.hold)
            {
                if (armed_ && env_ > thr)
                {
                    armed_ = false;
                    if (!busy()) startCapture(false);
                }
                else if (!armed_ && env_ < thr * 0.5f) armed_ = true;
            }

            // ---- repeat voices ----
            float wl = 0.0f, wr = 0.0f;
            const float t = (float)i * invN;
            for (Voice& v : voice_)
            {
                if (!v.on) continue;
                if (v.waiting)
                {
                    if (w_ >= v.start + v.L + v.X) { v.waiting = false; v.age = 0.0f; }
                    else continue;
                }
                const double rate = (double)(v.rate0 + (v.rate1 - v.rate0) * t);
                float sl = voiceRead(v, v.pL, ringL_), sr = voiceRead(v, v.pR, ringR_);
                if (ghost > 0.0f)
                {
                    double gp = v.pL * 2.0; while (gp >= v.L) gp -= v.L;
                    sl += ghost * voiceRead(v, gp, ringL_); sr += ghost * voiceRead(v, gp, ringR_);
                }
                // envelope: fade in, then release when the duration is over
                if (v.releasing) { v.env -= v.relStep; if (v.env <= 0.0f) { v.on = false; continue; } }
                else if (v.env < 1.0f) v.env = std::min(1.0f, v.env + v.atkStep);
                wl += sl * v.env; wr += sr * v.env;
                v.pL += rate * v.detL; v.pR += rate * v.detR;
                if (v.pL >= v.L) { v.pL -= v.L; onWrap(v); }
                if (v.pR >= v.L) v.pR -= v.L;
                if (!v.releasing)
                {
                    v.age += 1.0f / fs_;
                    if (!s.hold && v.age >= v.dur) endVoice(v, mode, engaged);
                }
            }

            // ---- filter (wet only) ----
            if (s.filter > 0)
            {
                wl = svf(svf_[0], wl, g, k, a1, a2, a3, s.filter);
                wr = svf(svf_[1], wr, g, k, a1, a2, a3, s.filter);
            }

            // ---- BENT on the wet (all inert while Bend is down) ----
            if (s.bend)
            {
                if (bitQ > 0.0f)
                {
                    wl = std::round(wl * bitQ) / bitQ; wr = std::round(wr * bitQ) / bitQ;
                    if (rotLeft_ > 0) { --rotLeft_; wl = -wl; }              // a flipped sign bit: crackle
                    else if (rng_.uni() < 0.0004f * s.bBitRot / 127.0f) rotLeft_ = 8 + (int)(rng_.next() & 63);
                }
                if (sagA > 0.0f)
                {
                    if (sagLeft_ > 0) { --sagLeft_; sagGate_ += (0.0f - sagGate_) * 0.02f; }
                    else
                    {
                        sagGate_ += (1.0f - sagGate_) * 0.004f;
                        if (rng_.uni() < sagA * sagA * 0.0006f) sagLeft_ = (int)((0.005f + 0.04f * rng_.uni()) * fs_);
                    }
                    const float sag = sagGate_ * (1.0f - 0.35f * sagA);
                    wl *= sag; wr *= sag;
                }
                lastWet_[0] = wl; lastWet_[1] = wr;
            }

            // ---- record ----
            if (!frozen)
            {
                float rl = xl, rr = xr;
                if (s.bend)
                {
                    if (fb > 0.0f)
                    {
                        // Loopback: the wet goes back into the memory through a DC blocker and a soft clip (loop gain < 0.9)
                        const float fl = lastWet_[0] - dcFbX_[0] + dcR * dcFb_[0]; dcFbX_[0] = lastWet_[0]; dcFb_[0] = fl;
                        const float fr = lastWet_[1] - dcFbX_[1] + dcR * dcFb_[1]; dcFbX_[1] = lastWet_[1]; dcFb_[1] = fr;
                        rl = clip(rl + fb * fl); rr = clip(rr + fb * fr);
                    }
                    if (ramQ > 0.0f) { rl = std::round(rl * ramQ) / ramQ; rr = std::round(rr * ramQ) / ramQ; }
                }
                ringL_[(size_t)(w_ & kMask)] = rl;
                ringR_[(size_t)(w_ & kMask)] = rr;
                ++w_;
            }

            // ---- mix and bypass ----
            // PREAMP boosts are given back after the converter clip: the knob changes grit and capture sensitivity, not loudness
            const float ol = preComp_ * (mixDry_ * xl + mixWet_ * wl), orr = preComp_ * (mixDry_ * xr + mixWet_ * wr);
            if (byp_ != bypTarget) byp_ = bypTarget > byp_ ? std::min(bypTarget, byp_ + bypStep) : std::max(bypTarget, byp_ - bypStep);
            if (byp_ <= 0.0f) { outL[i] = ol; outR[i] = orr; }
            else
            {
                const float tl = s.trails ? mixWet_ * wl : 0.0f, tr = s.trails ? mixWet_ * wr : 0.0f;
                outL[i] = byp_ * (inL[i] + tl) + (1.0f - byp_) * ol;
                outR[i] = byp_ * (inR[i] + tr) + (1.0f - byp_) * orr;
            }
        }
        preG_ = preTarget; mixDry_ = dryT; mixWet_ = wetT;
    }

private:
    struct Voice
    {
        bool on = false, waiting = false, releasing = false;
        int64_t start = 0, base = 0;   // absolute ring frame where the loop starts (base = as captured)
        int L = 1, X = 1;              // loop and crossfade lengths in frames
        double pL = 0.0, pR = 0.0;     // read phases, 0..L
        float detL = 1.0f, detR = 1.0f;
        float env = 0.0f, atkStep = 1.0f, relStep = 1.0f;
        float age = 0.0f, dur = 1.0f;
        int pitch = kStutter;
        bool reverse = false;
        float pAmt = 0.0f, pTime = 1.0f, pFreq = 1.0f;   // pitch-mode randomisation, rolled per capture
        float rate0 = 0.0f, rate1 = 1.0f;
    };
    struct Svf { float ic1 = 0.0f, ic2 = 0.0f; };

    // converter clip: linear to 0.8, a smooth knee to 1.0 (the CLIP LED's territory), hard at 1.0
    static float clip(float x)
    {
        const float a = std::fabs(x);
        if (a <= 0.8f) return x;
        const float t = std::min((a - 0.8f) / 0.4f, 1.0f);           // 0.8 .. 1.2 in -> 0.8 .. 1.0 out
        const float y = 0.8f + 0.2f * (2.0f * t - t * t);
        return x < 0.0f ? -y : y;
    }

    static float svf(Svf& f, float x, float g, float k, float a1, float a2, float a3, int type)
    {
        const float v3 = x - f.ic2;
        const float v1 = a1 * f.ic1 + a2 * v3;
        const float v2 = f.ic2 + a2 * f.ic1 + a3 * v3;
        f.ic1 = 2.0f * v1 - f.ic1; f.ic2 = 2.0f * v2 - f.ic2;
        (void)g;
        if (type == 1) return v2;
        if (type == 2) return k * v1;
        return x - k * v1 - v2;
    }

    float ring(const std::vector<float>& r, int64_t idx) const
    {
        if (idx < validFrom_ || idx >= w_ || idx <= w_ - kRing) return 0.0f;
        return r[(size_t)(idx & kMask)];
    }
    float ringLerp(const std::vector<float>& r, double pos) const
    {
        const double fl = std::floor(pos);
        const int64_t i0 = (int64_t)fl;
        const float fr = (float)(pos - fl);
        const float a = ring(r, i0), b = ring(r, i0 + 1);
        return a + (b - a) * fr;
    }
    float xfade(float t) const   // equal-power rise 0..1 over t = 0..1 (table + lerp)
    {
        const float x = std::clamp(t, 0.0f, 1.0f) * kXfTab;
        const int i = std::min((int)x, kXfTab - 1);
        return xf_[i] + (xf_[i + 1] - xf_[i]) * (x - (float)i);
    }

    // One channel of a voice at phase p (0..L): the loop with an equal-power crossfade at the join. Forward play blends
    // the end of the grain with the audio just before its start; reverse play blends with the audio just after its end.
    // A capture keeps X frames on both sides of the grain for exactly this.
    float voiceRead(const Voice& v, double p, const std::vector<float>& r) const
    {
        const double L = v.L, X = v.X;
        if (!v.reverse)
        {
            const float main = ringLerp(r, (double)v.start + p);
            if (p < L - X) return main;
            const float t = (float)((p - (L - X)) / X);
            return xfade(1.0f - t) * main + xfade(t) * ringLerp(r, (double)v.start + p - L);
        }
        const double q = L - p;   // L .. 0
        const float main = ringLerp(r, (double)v.start + q);
        if (p < L - X) return main;
        const float t = (float)((p - (L - X)) / X);
        return xfade(1.0f - t) * main + xfade(t) * ringLerp(r, (double)v.start + q + L);
    }

    // Playback rate of a voice at time 'age' (seconds since it started) from its PITCH MODE.
    static float pitchRate(const Voice& v, float age)
    {
        float semis = 0.0f;
        switch (v.pitch)
        {
            case kUp:   semis = v.pAmt * std::min(1.0f, age / v.pTime); break;    // a riser: up by pAmt over pTime, then held
            case kDown: semis = -v.pAmt * std::min(1.0f, age / v.pTime); break;
            case kBoth: semis = v.pAmt * std::sin(2.0f * kPi * v.pFreq * age); break;   // up and down
            default: break;
        }
        return std::clamp(std::pow(2.0f, semis / 12.0f), 0.25f, 4.0f);
    }

    bool busy() const
    {
        for (const Voice& v : voice_) if (v.on && !v.releasing) return true;
        return false;
    }

    void releaseAll(float sec)
    {
        for (Voice& v : voice_)
            if (v.on && !v.releasing)
            {
                if (v.waiting) { v.on = false; continue; }
                v.releasing = true; v.relStep = std::max(v.env, 1e-3f) / std::max(1.0f, sec * fs_);
            }
    }

    void endVoice(Voice& v, int mode, bool engaged)
    {
        v.releasing = true;
        v.relStep = std::max(v.env, 1e-3f) / std::max(1.0f, 0.015f * fs_);
        if (mode == kContinuous && engaged) startCapture(true);   // CC: capture again at the end of each DURATION
    }

    // Each completed pass of the loop: BENT Scatter moves the next pass to a random older spot of the memory.
    void onWrap(Voice& v)
    {
        if (!(s_.bend && s_.bScatter > 0.0f)) return;
        const float a = s_.bScatter / 127.0f;
        v.start = v.base - (int64_t)(rng_.uni() * a * 2.0f * (float)v.L);
        if (v.start - v.X < validFrom_) v.start = v.base;
        if (w_ - (v.start - v.X) > kRing - 4096) v.start = v.base;
    }

    float loopSec()
    {
        if (s_.sync && s_.bpm > 0.0)
        {
            const int st = sizeRandom(s_.size) ? (int)(rng0() * kSizeSteps) % kSizeSteps : sizeStep(s_.size);
            return std::clamp((float)(kSizeBeats[st] * 60.0 / s_.bpm), 0.04f, 2.0f);
        }
        if (sizeRandom(s_.size)) return 0.2f * std::pow(3.0f, rng0());
        return sizeSec(s_.size);
    }
    float durSec()
    {
        if (s_.sync && s_.bpm > 0.0)
        {
            const int st = durationRandom(s_.duration) ? (int)(rng0() * kDurSteps) % kDurSteps : durStep(s_.duration);
            return std::clamp((float)(kDurBeats[st] * 60.0 / s_.bpm), 0.05f, 12.0f);
        }
        if (durationRandom(s_.duration)) return 0.15f * std::pow(20.0f, rng0());   // 150 ms .. 3 s, log
        return durationSec(s_.duration);
    }
    float rng0() { return rng_.uni(); }

    // Start a repeat. now = grab the last SIZE of audio and play it at once (Continuous, Manual, CAPTURE);
    // otherwise (Auto) the grain starts at the onset just detected and plays when it has been recorded.
    void startCapture(bool now)
    {
        const float Ls = loopSec();
        const int L = std::max(64, (int)(Ls * fs_));
        const int X = std::max(16, (int)(grainFrac(s_.grain) * (float)L));
        // a free voice, or the quietest one
        Voice* v = nullptr;
        for (Voice& c : voice_) if (!c.on) { v = &c; break; }
        if (v == nullptr) { v = &voice_[0]; for (Voice& c : voice_) if (c.env < v->env) v = &c; }
        // whatever else is playing fades out under the new grain
        for (Voice& c : voice_)
            if (&c != v && c.on && !c.releasing)
            {
                if (c.waiting) { c.on = false; continue; }
                c.releasing = true; c.relStep = std::max(c.env, 1e-3f) / std::max(1.0f, 0.015f * fs_);
            }
        *v = Voice();
        v->on = true;
        v->L = L; v->X = X;
        if (now)
        {
            v->start = w_ - L - X;      // the grain ends X before now: the reverse join needs those X frames after it
            v->waiting = false;
        }
        else
        {
            v->start = w_ - (int64_t)(0.003f * fs_);   // 3 ms pre-roll, so the attack is in the grain
            v->waiting = true;
        }
        v->base = v->start;
        v->dur = durSec();
        v->atkStep = 1.0f / std::max(1.0f, 0.004f * fs_);
        int pm = s_.pitch;
        if (pm == kRandom)
        {
            // Random picks one of the other four, biased towards Stutter (the manual)
            const float r = rng_.uni();
            pm = r < 0.4f ? kStutter : (r < 0.6f ? kUp : (r < 0.8f ? kDown : kBoth));
        }
        v->pitch = pm;
        if (pm == kUp || pm == kDown) { v->pAmt = 2.0f + 10.0f * rng_.uni(); v->pTime = 0.25f + 2.25f * rng_.uni(); }
        else if (pm == kBoth) { v->pAmt = 0.4f + 6.6f * rng_.uni(); v->pFreq = 0.3f + 5.7f * rng_.uni(); }
        v->reverse = rng_.uni() * 127.0f < s_.reverse;
        const float sp = s_.spread / 127.0f;
        v->pR = (double)(sp * 0.25f * (float)L);
        v->detL = 1.0f; v->detR = 1.0f + sp * 0.006f;   // up to ~10 cents apart: the two sides drift through the grain
        v->rate1 = pitchRate(*v, 0.0f);
        v->rate0 = v->rate1;
        lastLoopSec_ = (float)L / fs_; lastDurSec_ = v->dur; lastPitchMode_ = pm;
    }

    static constexpr int kXfTab = 512;
    float xf_[kXfTab + 1] = {};
    std::vector<float> ringL_, ringR_;
    int64_t w_ = 0, validFrom_ = 0;
    float fs_ = 48000.0f;
    Settings s_;
    Voice voice_[kVoices];
    Svf svf_[2];
    float fc_ = 1000.0f, preG_ = 1.0f, preComp_ = 1.0f, mixDry_ = -1.0f, mixWet_ = -1.0f;
    float env_ = 0.0f; bool armed_ = true;
    float byp_ = 0.0f; bool prevEngaged_ = true; int mode_ = kAuto;
    Rng rng_;
    // BENT state
    float lastWet_[2] = {}, dcFb_[2] = {}, dcFbX_[2] = {};
    float drift_ = 0.0f, driftT_ = 0.0f, wowPh_ = 0.0f, sagGate_ = 1.0f;
    int sagLeft_ = 0, rotLeft_ = 0;
    float lastLoopSec_ = 0.0f, lastDurSec_ = 0.0f; int lastPitchMode_ = 0;
};

}  // namespace fxt
