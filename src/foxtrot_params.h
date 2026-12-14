// foxtrot_params.h - Foxhole parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, Q-Links and the MPC Sample Knob FX map depend on
// it). Only ever append, after BENT.
//
// The pedal has no MIDI, so knobs use the family's 0..127 scale (noon = 64), which also lines up with a MIDI CC
// sent from an MPC track or a ROTO-CONTROL.

#pragma once

namespace fp {

enum P
{
    kLevel,                                   // ours: wet level trim (parameter 0 is nudged by the host on load: harmless)
    // --- pedal face, column by column of the upright pedal (top knob, then the one under it) ------------------------
    kSize, kPreamp,                           // left column:   SIZE (buffer / grain), PREAMP (+ CLIP LED)
    kDuration, kMix,                          // centre column: DURATION, MIX
    kPitch, kThreshold,                       // right column:  PITCH MODE (ST / Up / Down / Both / R), THRESH (CC .. MAN TRIG)
    kStomp,                                   // the stomp switch: on / off (in Manual: each press fires a repeat)
    // --- the pedal's EXP/CV assignment (hold stomp + turn knobs on the pedal; here, a depth knob each) ------------------
    kExpression, kExpSize, kExpDuration, kExpPitch, kExpThreshold,
    // --- the pedal's filter type selection (named in the manual, not explained: our reading) ---------------------------
    kFilter, kTone, kReso,
    // --- ours: outboard performance controls --------------------------------------------------------------------------
    kHold, kCapture, kTrails, kReverse, kSpread, kGrain, kSync,
    // --- BENT page (appended): circuit bends on the buffer board, all inert while Bend is down -----------------------
    kBBitRot, kBCrystal, kBScatter, kBLoopback, kBSag, kBGhost, kBRam, kBend,
    kNumParams
};

}  // namespace fp
