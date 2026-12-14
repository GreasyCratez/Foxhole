// DSP tests for src/foxtrot_engine.h (no plugin framework). Build + run: python tools/run_tests.py (or tools/build_all.py).
//
// Measures the core effect (loop period vs SIZE, repeat length vs DURATION, threshold gating, continuous re-capture,
// pitch rising in Up mode, reverse), checks bypass and Bend Off bit-exactness, renders every factory program, stresses
// every mode with random parameters and times the engine.
#include "foxtrot_map.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <functional>
#include <vector>

using namespace fxt;
using fp::kDef;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;
static const int B = 128;

struct Run
{
    Engine e;
    std::vector<float> L, R;
    explicit Run(const Settings& s) { e.prepare(FS); e.set(s); e.reset(); }
    // feed n samples of f(i); g(blockStart) gives the settings of each block (fire events included)
    void feed(int n, const std::function<float(int)>& f, const std::function<Settings(int)>& g)
    {
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        std::vector<float> a(B), b(B), oa(B), ob(B);
        for (int i = 0; i < n; i += B)
        {
            const int m = std::min(B, n - i);
            for (int k = 0; k < m; ++k) { a[k] = f(i + k); b[k] = a[k]; }
            e.set(g(i));
            e.process(a.data(), b.data(), oa.data(), ob.data(), m);
            for (int k = 0; k < m; ++k) { L[i + k] = oa[k]; R[i + k] = ob[k]; }
        }
    }
    float rms(int from, int to) const
    {
        double s = 0; int c = 0;
        for (int i = std::max(0, from); i < to && i < (int)L.size(); ++i) { s += (double)L[i] * L[i] + (double)R[i] * R[i]; c += 2; }
        return (float)std::sqrt(s / std::max(1, c));
    }
    float peak() const { float p = 0; for (size_t i = 0; i < L.size(); ++i) p = std::max(p, std::max(std::fabs(L[i]), std::fabs(R[i]))); return p; }
    bool finite() const { for (size_t i = 0; i < L.size(); ++i) if (!std::isfinite(L[i]) || !std::isfinite(R[i])) return false; return true; }
};

static Settings base()
{
    Settings s = fp::toSettings(kDef);
    s.mix = 127; s.level = 64; s.spread = 0; s.grain = 0;   // wet only, unity, no L/R offset, hard join
    return s;
}
static int sec(float t) { return (int)(t * FS); }
static float noise(int i) { uint32_t x = (uint32_t)i * 2654435761u; x ^= x >> 15; x *= 2246822519u; x ^= x >> 13; return (float)(x & 0xFFFF) / 32768.0f - 1.0f; }
// a plucked test phrase: a decaying 220..440 Hz note every 0.5 s, peak 0.5
static float phrase(int i)
{
    const int per = sec(0.5f), k = i / per, j = i % per;
    const float f = 220.0f * std::pow(2.0f, (float)(k % 4) * 3.0f / 12.0f);
    return 0.5f * std::exp(-(float)j / (0.12f * FS)) * std::sin(2.0f * 3.14159265f * f * (float)j / FS);
}

int main()
{
    // ---- bypass: stomp off is the untouched input ----------------------------------------------------------------
    {
        Settings s = fp::toSettings(kDef); s.engaged = false;
        Run r(s);
        std::vector<float> in((size_t)sec(1.0f));
        r.feed(sec(1.0f), [](int i) { return 0.4f * noise(i); }, [&](int) { return s; });
        bool exact = true;
        for (int i = 0; i < sec(1.0f); ++i) if (r.L[i] != 0.4f * noise(i) || r.R[i] != 0.4f * noise(i)) { exact = false; break; }
        CHECK(exact, "bypass is not the exact input");
    }
    // ---- Bend Off is bit-identical whatever the bend knobs say -----------------------------------------------------
    {
        Settings a = fp::toSettings(kDef), b = a;
        a.threshold = 0;  b.threshold = 0;
        b.bBitRot = b.bCrystal = b.bScatter = b.bLoopback = b.bSag = b.bGhost = 127; b.bRam = 2;
        Run ra(a), rb(b);
        ra.feed(sec(3.0f), phrase, [&](int) { return a; });
        rb.feed(sec(3.0f), phrase, [&](int) { return b; });
        bool same = true;
        for (size_t i = 0; i < ra.L.size(); ++i) if (ra.L[i] != rb.L[i] || ra.R[i] != rb.R[i]) { same = false; break; }
        CHECK(same, "Bend Off is not bit-identical");
    }
    // ---- loop period = SIZE: an impulse captured by hand repeats every SIZE ------------------------------------------
    {
        Settings s = base(); s.threshold = 127; s.duration = 110;   // Manual, long duration
        const float Ls = sizeSec(s.size);
        const int fireAt = sec(0.6f), imp = sec(0.5f);
        Run r(s);
        r.feed(sec(3.0f), [&](int i) { return i == imp ? 0.8f : 0.0f; }, [&](int b0) { Settings t = s; t.fire = b0 == (fireAt / B) * B; return t; });
        std::vector<int> pk;
        for (int i = fireAt; i < sec(3.0f); ++i)
            if (std::fabs(r.L[i]) > 0.3f && (pk.empty() || i - pk.back() > sec(0.05f))) pk.push_back(i);
        CHECK(pk.size() >= 4, "manual capture: %d repeats seen", (int)pk.size());
        const int Lf = (int)(Ls * FS);
        for (size_t k = 1; k < pk.size(); ++k) CHECK(std::abs(pk[k] - pk[k - 1] - Lf) <= 1, "loop period %d, want %d", pk[k] - pk[k - 1], Lf);
        std::printf("loop period: SIZE %.0f ms -> %d frames apart (want %d)\n", (double)Ls * 1000.0, pk.size() > 1 ? pk[1] - pk[0] : -1, Lf);
    }
    // ---- DURATION: the repeat stops after DURATION (+ a 15 ms release) ---------------------------------------------
    {
        Settings s = base(); s.threshold = 127; s.duration = 40;
        const float d = durationSec(s.duration);
        Run r(s);
        const int fireAt = sec(1.0f);
        r.feed(sec(3.0f), [](int i) { return 0.3f * noise(i); }, [&](int b0) { Settings t = s; t.fire = b0 == (fireAt / B) * B; return t; });
        const float on = r.rms(fireAt + sec(0.02f), fireAt + sec(d * 0.9f));
        const float off = r.rms(fireAt + sec(d + 0.03f), sec(3.0f));
        CHECK(on > 0.1f, "no repeat while it should play (%f)", (double)on);
        CHECK(off < 1e-6f, "repeat still sounding after DURATION (%g)", (double)off);
        std::printf("duration: %.0f ms, wet rms %.3f during, %.2g after\n", (double)d * 1000.0, (double)on, (double)off);
    }
    // ---- THRESHOLD (auto): quiet input does not capture, a loud onset does --------------------------------------
    {
        Settings s = base(); s.threshold = 64;   // about -33 dBFS
        Run r(s);
        const int hit = sec(1.5f);
        r.feed(sec(3.0f), [&](int i) { return i < hit ? 0.002f * noise(i) : 0.5f * phrase(i - hit); }, [&](int) { return s; });
        CHECK(r.rms(0, hit) < 1e-6f, "quiet input captured (%g)", (double)r.rms(0, hit));
        const int Lf = (int)(sizeSec(s.size) * FS);
        CHECK(r.rms(hit, hit + Lf - sec(0.01f)) < 1e-6f, "repeat started before the grain was recorded");
        CHECK(r.rms(hit + Lf + sec(0.02f), hit + Lf + sec(0.3f)) > 0.01f, "onset did not capture");
    }
    // ---- Continuous: re-captures, never runs out of voices, stays bounded ------------------------------------------
    {
        Settings s = base(); s.threshold = 0; s.duration = 20;
        Run r(s);
        r.feed(sec(6.0f), phrase, [&](int) { return s; });
        CHECK(r.finite() && r.peak() < 1.0f, "continuous: peak %f", (double)r.peak());
        CHECK(r.rms(sec(1.0f), sec(6.0f)) > 0.02f, "continuous: no wet");
        CHECK(r.e.activeVoices() <= kVoices, "voices");
    }
    // ---- PITCH Up rises: the zero-crossing rate late in the repeat is higher than at its start -------------------------
    {
        Settings s = base(); s.threshold = 127; s.duration = 121; s.pitch = kUp; s.size = 121;
        Run r(s);
        const int fireAt = sec(1.0f);
        r.feed(sec(5.0f), [](int i) { return 0.4f * std::sin(2.0f * 3.14159265f * 300.0f * (float)i / FS); },
               [&](int b0) { Settings t = s; t.fire = b0 == (fireAt / B) * B; return t; });
        auto zc = [&](int a, int b) { int z = 0; for (int i = a + 1; i < b; ++i) z += (r.L[i - 1] < 0) != (r.L[i] < 0); return z; };
        const int early = zc(fireAt + sec(0.05f), fireAt + sec(0.15f)), late = zc(fireAt + sec(3.6f), fireAt + sec(3.7f));
        CHECK(r.e.lastPitchMode() == kUp, "pitch mode");
        CHECK(late > early * 1.1f, "Up did not rise: %d -> %d crossings", early, late);
        std::printf("pitch Up: %d -> %d zero crossings per 100 ms\n", early, late);
    }
    // ---- Reverse: a captured ramp plays backwards ----------------------------------------------------------------
    {
        Settings s = base(); s.threshold = 127; s.duration = 110; s.reverse = 127;
        Run r(s);
        const int fireAt = sec(2.0f);
        const int Lf = (int)(sizeSec(s.size) * FS);
        r.feed(sec(3.0f), [&](int i) { return 0.5f * (float)(i % Lf) / (float)Lf; },   // a rising saw of period SIZE
               [&](int b0) { Settings t = s; t.fire = b0 == (fireAt / B) * B; return t; });
        int down = 0, up = 0;
        for (int i = fireAt + sec(0.02f); i < fireAt + sec(0.25f); ++i) { if (r.L[i] < r.L[i - 1]) ++down; else if (r.L[i] > r.L[i - 1]) ++up; }
        CHECK(down > up * 5, "reverse: %d falling vs %d rising steps", down, up);
    }
    // ---- every factory program: finite, under full scale, not silent, with a repeat -----------------------------------
    {
        for (const fp::ProgDef& pd : fp::programs())
        {
            float v[fp::kNumParams];
            for (int i = 0; i < fp::kNumParams; ++i) v[i] = kDef[i];
            for (const fp::KV& x : pd.kv) v[x.p] = x.v;
            Settings s = fp::toSettings(v);
            s.bpm = 120.0;
            Run r(s);
            const int n = sec(8.0f);
            // a manual program gets a press every 2 s
            r.feed(n, phrase, [&](int b0) { Settings t = s; t.fire = (b0 % sec(2.0f)) < B && b0 > 0; return t; });
            // the repeat shows as energy beyond what the dry phrase alone gives
            Settings d = s; d.mix = 0;
            Run rd(d);
            rd.feed(n, phrase, [&](int) { return d; });
            const float wetDiff = [&] { double a = 0; for (int i = 0; i < n; ++i) { const double x = r.L[i] - rd.L[i] * std::min(1.0f, 2.0f * (1.0f - s.mix / 127.0f)); a += x * x; } return (float)std::sqrt(a / n); }();
            const bool ok = r.finite() && r.peak() < 1.0f && r.rms(0, n) > 1e-3f && wetDiff > 3e-3f;
            CHECK(ok, "program '%s': finite %d peak %.3f rms %.4f wet %.4f", pd.name, (int)r.finite(), (double)r.peak(), (double)r.rms(0, n), (double)wetDiff);
            std::printf("  %-24s peak %.3f  rms %.4f  wet %.4f\n", pd.name, (double)r.peak(), (double)r.rms(0, n), (double)wetDiff);
        }
    }
    // ---- stress: random parameters every block, every mode ---------------------------------------------------------
    {
        Rng rng; rng.s = 12345;
        Settings s = fp::toSettings(kDef);
        Run r(s);
        float pk = 0.0f; bool fin = true;
        for (int round = 0; round < 10; ++round)
        {
            r.feed(sec(3.0f), [](int i) { return 0.9f * noise(i * 7 + 3); }, [&](int) {
                Settings t = s;
                t.mix = rng.uni() * 127; t.threshold = rng.uni() * 127; t.duration = rng.uni() * 127; t.size = rng.uni() * 127;
                t.preamp = rng.uni() * 127; t.pitch = (int)(rng.uni() * 5) % 5; t.engaged = rng.uni() > 0.1f; t.fire = rng.uni() < 0.05f;
                t.filter = (int)(rng.uni() * 4) % 4; t.tone = rng.uni() * 127; t.reso = rng.uni() * 127; t.hold = rng.uni() < 0.1f;
                t.trails = rng.uni() < 0.5f; t.reverse = rng.uni() * 127; t.spread = rng.uni() * 127; t.grain = rng.uni() * 127;
                t.sync = rng.uni() < 0.3f; t.bpm = rng.uni() < 0.5f ? 0.0 : 40.0 + 200.0 * rng.uni();
                t.bend = rng.uni() < 0.5f; t.bBitRot = rng.uni() * 127; t.bCrystal = rng.uni() * 127; t.bScatter = rng.uni() * 127;
                t.bLoopback = rng.uni() * 127; t.bSag = rng.uni() * 127; t.bGhost = rng.uni() * 127; t.bRam = (int)(rng.uni() * 3) % 3;
                return t; });
            fin = fin && r.finite(); pk = std::max(pk, r.peak());
        }
        CHECK(fin && pk < 4.0f, "stress: finite %d peak %f", (int)fin, (double)pk);
        std::printf("stress: 30 s random, peak %.2f\n", (double)pk);
    }
    // ---- CPU: a busy program (continuous, spread, filter, every bend) --------------------------------------------------
    {
        Settings s = fp::toSettings(kDef); s.threshold = 0; s.duration = 10; s.spread = 127; s.grain = 127; s.filter = 2;
        s.bend = true; s.bBitRot = s.bCrystal = s.bScatter = s.bLoopback = s.bSag = s.bGhost = 80; s.bRam = 1;
        Run r(s);
        const auto t0 = std::chrono::steady_clock::now();
        r.feed(sec(20.0f), phrase, [&](int) { return s; });
        const double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("CPU (PC, worst case): %.1f x real time (%.2f %% of a core)\n", 20.0 / el, el / 20.0 * 100.0);
    }

    std::printf(fails ? "\n%d FAILED\n" : "\nALL PASS%.0d\n", fails);
    return fails ? 1 : 0;
}
