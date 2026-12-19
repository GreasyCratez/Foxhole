// Foxhole.cpp - Foxhole: a buffer / granular repeat pedal for standalone MPCs, modelled on the Charlie Foxtrot.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/foxtrot_engine.h (signal flow at its top), the parameter list in src/foxtrot_params.h, the
// defaults / settings map / factory programs in src/foxtrot_map.h (all shared with the tests). This file turns the
// parameters into engine settings, decides when a capture fires, follows the MPC's tempo for SYNC, and formats the
// values for the screen.
//
// The pedal's controls:
//   MIX          dry / wet blend (dry stays full to noon, wet full from noon)
//   THRESHOLD    fully left "CC" = Continuous (re-captures at the end of every DURATION), fully right = Manual (each
//                stomp press fires one repeat), between = auto-capture when the input crosses this level
//   DURATION     how long a repeat lasts, 100 ms .. 10 s; the top of the knob = Random per capture
//   SIZE         buffer / grain size, 200 .. 600 ms; the top of the knob = Random per capture
//   PITCH MODE   ST (stutter, no pitch), Up, Down, Both, R (random among them, biased to ST)
//   PREAMP       input gain, unity at noon; push it into the converter clip for grit
//   STOMP        on / off; in Manual each press is a trigger
//   EXP / CV     one Expression knob and four depth knobs (SIZE, DURATION, PITCH MODE, THRESHOLD), the pedal's
//                "hold the stomp and turn" assignment made visible
//   FILTER       the pedal's filter type selection (our reading): off / low-pass / band-pass / high-pass on the wet
// Ours (outboard): HOLD (keep the repeat playing), CAPTURE (fire now in any mode), TRAILS, REVERSE chance, SPREAD,
// GRAIN (the loop-join crossfade), SYNC (SIZE / DURATION in note lengths while the MPC plays). Then BENT.
//
// Threads: no worker threads, no host calls from process() (the preset report in gc_preset_report.h is the house
// exception), prepare()/reset() only raise a flag and the engine is reset at the start of the next audio block.
// Edge-detected buttons (CAPTURE, the stomp in Manual) re-sync instead of firing when a program pick or a state load
// moves many parameters in one block.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "foxtrot_engine.h"
#include "foxtrot_map.h"
#include "foxtrot_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace fp;

class Foxhole : public mpc::Plugin
{
public:
    Foxhole() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 127.0f, kDef[idx], "", 0)); };
        auto choice = [&](const char* id, const char* name, std::vector<std::string> c, int idx) { addParam(choiceParam(id, name, std::move(c), (int)kDef[idx])); };
        auto sw = [&](const char* id, const char* name, int idx) { addParam(boolParam(id, name, kDef[idx] >= 0.5f)); };
        knob("level", "Level", kLevel);
        // pedal face
        knob("size", "Size", kSize);
        knob("preamp", "Preamp", kPreamp);
        knob("duration", "Duration", kDuration);
        knob("mix", "Mix", kMix);
        choice("pitch", "Pitch Mode", { "ST", "Up", "Down", "Both", "Rnd" }, kPitch);
        knob("threshold", "Threshold", kThreshold);
        sw("stomp", "Stomp", kStomp);
        // EXP / CV
        knob("expr", "Expression", kExpression);
        knob("exp_size", "Exp Size", kExpSize);
        knob("exp_duration", "Exp Duration", kExpDuration);
        knob("exp_pitch", "Exp Pitch", kExpPitch);
        knob("exp_threshold", "Exp Thresh", kExpThreshold);
        // filter
        choice("filter", "Filter", { "Off", "LP", "BP", "HP" }, kFilter);
        knob("tone", "Tone", kTone);
        knob("reso", "Reso", kReso);
        // ours
        sw("hold", "Hold", kHold);
        { Param p = boolParam("capture", "Capture", false); p.automatable = false; addParam(p); }
        sw("trails", "Trails", kTrails);
        knob("reverse", "Reverse", kReverse);
        knob("spread", "Spread", kSpread);
        knob("grain", "Grain", kGrain);
        sw("sync", "Sync", kSync);
        // BENT: circuit bends on the buffer board. Plugin-only; inert while Bend is down.
        knob("b_bitrot", "Bit Rot", kBBitRot);       // fewer bits on the way out, and a sign bit that flips: crackle
        knob("b_crystal", "Crystal", kBCrystal);     // finger on the clock crystal: the repeats' pitch wanders
        knob("b_scatter", "Scatter", kBScatter);     // a loose address line: each pass starts somewhere older
        knob("b_loopback", "Loopback", kBLoopback);  // output bodged into the input: repeats of repeats
        knob("b_sag", "Sag", kBSag);                 // a starved supply: the wet browns out and drops away
        knob("b_ghost", "Ghost", kBGhost);           // a second read head at double speed: an octave-up ghost
        choice("b_ram", "RAM", { "16 bit", "12 bit", "8 bit" }, kBRam);   // word size of the buffer memory
        addParam(boolParam("b_bend", "Bend", false));                       // master: down = stock
        if (numParams() != kNumParams) mpc::log("Foxhole: parameter count mismatch");

        for (const ProgDef& pd : programs())
        {
            std::vector<float> v((size_t)numParams());
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
            addProgram(pd.name, v);
        }
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(true); }
        const bool doReset = resetPending_.exchange(false, std::memory_order_acq_rel);

        float v[kNumParams], nv[kNumParams];
        int changed = 0;
        for (int i = 0; i < kNumParams; ++i)
        {
            nv[i] = getNormalised(i);
            v[i] = param(i).toPlain(nv[i]);
            if (nv[i] != last_[i]) ++changed;
        }
        fxt::Settings s = toSettings(v);
        double bpm = 0.0;
        if (ctx.transport.playing && ctx.transport.tempoValid) bpm = std::clamp(ctx.transport.bpm, 20.0, 400.0);
        s.bpm = bpm;
        lastBpm_.store((float)bpm, std::memory_order_relaxed);

        if (doReset) { engine_.set(s); engine_.reset(); }
        // Fire: CAPTURE in any mode, the stomp in Manual. A program pick or state load moves many parameters in one
        // block; then the buttons only re-sync (house rule: edge-detected keys never act on a pick).
        const bool pick = doReset || changed >= 3;
        const bool manual = fxt::thresholdMode(s.threshold) == fxt::kManual;
        s.fire = !pick && (nv[kCapture] != last_[kCapture] || (manual && nv[kStomp] != last_[kStomp]));
        for (int i = 0; i < kNumParams; ++i) last_[i] = nv[i];

        engine_.set(s);
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, ctx.numFrames);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[40];
        const int iv = (int)std::lround(v);
        const bool synced = getBool(kSync) && lastBpm_.load(std::memory_order_relaxed) > 0.0f;
        auto secs = [&](float t) {
            if (t < 1.0f) std::snprintf(buf, sizeof buf, "%.0f ms", (double)t * 1000.0);
            else std::snprintf(buf, sizeof buf, "%.2f s", (double)t);
            return std::string(buf);
        };
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        auto depth = [&](float x) {
            const int d = (int)std::lround((x - 64.0f) / 64.0f * 100.0f);
            if (d == 0) return std::string("Off");
            std::snprintf(buf, sizeof buf, "%+d %%", std::clamp(d, -100, 100));
            return std::string(buf);
        };
        switch (index)
        {
            case kLevel:
            {
                if (fxt::levelGain(v) <= 0.0f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%+.1f dB", (double)fxt::levelDb(v));
                out = buf; return true;
            }
            case kMix: case kReverse: case kSpread: case kReso:
                out = pct(v); return true;
            case kThreshold:
            {
                const int m = fxt::thresholdMode(v);
                if (m == fxt::kContinuous) { out = "CC (Continuous)"; return true; }
                if (m == fxt::kManual) { out = "Manual"; return true; }
                std::snprintf(buf, sizeof buf, "%.0f dB", (double)fxt::thresholdDb(v));
                out = buf; return true;
            }
            case kDuration:
                if (fxt::durationRandom(v)) { out = "Random"; return true; }
                if (synced) { out = fxt::kDurName[fxt::durStep(v)]; return true; }
                out = secs(fxt::durationSec(v)); return true;
            case kSize:
                if (fxt::sizeRandom(v)) { out = "Random"; return true; }
                if (synced) { out = fxt::kSizeName[fxt::sizeStep(v)]; return true; }
                out = secs(fxt::sizeSec(v)); return true;
            case kPreamp:
                std::snprintf(buf, sizeof buf, "%+.1f dB", (double)fxt::preampDb(v));
                out = buf; return true;
            case kExpression:
                out = pct(v); return true;
            case kExpSize: case kExpDuration: case kExpPitch: case kExpThreshold:
                out = depth(v); return true;
            case kTone:
            {
                const float hz = fxt::toneHz(v);
                if (hz < 1000.0f) std::snprintf(buf, sizeof buf, "%.0f Hz", (double)hz);
                else std::snprintf(buf, sizeof buf, "%.1f kHz", (double)hz * 0.001);
                out = buf; return true;
            }
            case kGrain:
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(fxt::grainFrac(v) * 100.0f));
                out = buf; return true;
            case kBBitRot: case kBCrystal: case kBScatter: case kBLoopback: case kBSag: case kBGhost:
                if (iv <= 0) { out = "Off"; return true; }
                out = pct(v); return true;
            default: break;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Foxhole";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('F', 'x', 't', 'z');   // == "uid" in plugin.json
        i.version = 200;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;   // effects get no MIDI on the MPC (host contract)
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    fxt::Engine engine_;
    double fs_ = 48000.0;
    float last_[kNumParams] = {};
    std::atomic<float> lastBpm_{ 0.0f };
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(Foxhole)
