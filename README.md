# Foxhole

![Foxhole](docs/screenshots/foxhole.png)

A buffer / granular repeat pedal for Akai MPC standalones, in the style of the Charlie Foxtrot. It grabs a grain of
what you play (200-600 ms) and repeats it for anything from 100 ms to 10 s, with stutter, rising, falling, wobbling or
random pitch. Captures happen continuously, when you play past a threshold, or by hand. GreasyCratez, MIT licence.

## Controls

**The pedal's face** (columns of the upright pedal):

| SIZE | DURATION | PITCH MODE |
|---|---|---|
| grain 200..600 ms, top = Random | repeat 100 ms..10 s, top = Random | ST / Up / Down / Both / Rnd |
| **PREAMP** | **MIX** | **THRESH** |
| input gain into a converter clip, unity at noon | dry full to noon, wet full from noon | fully left CC = Continuous, fully right = Manual (the stomp fires), between = auto-capture -60..-6 dBFS |

**STOMP** turns the effect on and off. In Manual, each press fires a repeat.

**EXP page:** an Expression knob and four depth knobs (Size, Duration, Pitch Mode, Threshold; noon = off). This is
the pedal's "hold the stomp and turn" assignment, made visible. The **Filter** on the wet (Off / LP / BP / HP, Tone,
Reso) is our reading of the pedal's filter-type selection.

**Ours, on the control deck:**

- **HOLD** keeps the current repeat forever.
- **CAPTURE** fires a repeat now, in any mode.
- **TRAILS** lets a repeat finish after bypass.
- **REVERSE** is the chance that a repeat plays backwards.
- **SPREAD** offsets and detunes the right channel.
- **GRAIN** sets the loop-join crossfade, from a hard stutter to a smooth wash.
- **SYNC** sets Size and Duration in note lengths while the MPC plays.
- **LEVEL** trims the wet.

**BENT page** (REV GC-74): Bit Rot, Crystal, Scatter, Loopback, Sag, Ghost, RAM (16 / 12 / 8 bit) and Bend.
Bend down is the stock pedal, bit for bit.

**MPC Sample (Knob FX):**

- Knobs: Duration, Size, Mix.
- SHIFT: Pitch, Thresh, Preamp.

Program 0 is a working, engaged pedal in auto-capture.

## Programs (20)

Init, Stutter Step, Riser, Sinking Ship, Seasick, Roulette, Manual Override, Grain Cloud, Backwards Talk, Radio Chop,
Hot Preamp, Tape Wobble Loop, Dub Siren, Long Goodbye, Synced Slices, and the bent ones: Bent: Bit Rot, Bent: Crystal
Wander, Bent: Scatterbrain, Bent: Hall of Mirrors, Bent: Brownout.

## Look

0.2.0 has the 3D skin (`tools/make_skin.py`, from the checked-in plates in `tools/chassis/`; `tools/bent_spec.py` for
BENT). `tools/face_paint.py` paints the print, `tools/render_pedal.py` bakes it in Blender; neither is needed to build.

- **PEDAL**: the pedal as a 3D object on a butcher-block desk, after a front photo of the real one. A die-cast box in
  taupe flake with a sky-blue border, six black fluted knobs with the pedal's own lettering and legends (R, ST, the
  pitch arrows, CC, MAN TRIG), a red CLIP lamp, the hex-nut footswitch with its lamp in the skull's eye, side jacks.
  - Our spin: the maker's orange halftone marks become grains along record grooves spiralling around the title.
    A fox skull replaces the horned skull, FOXHOLE replaces the name, and the Greasy.wtf mark runs down the channel.
  - The control deck to the right is a sheet of the same flake metal. It holds the Q-Link columns with their values:
    the pedal's six knobs (A, B, C), then ours, marked OURS: Grain, Reverse, Spread, Expression (D), the Hold /
    Capture / Trails / Sync keys and Level.
- **EXP**: the EXP/CV assignment made visible, on the same desk and sheet. An expression treadle, four bipolar depth
  knobs (noon = not assigned) and the repeat filter (OFF / LP / BP / HP segment keys, Tone, Reso).
- **BENT**: REV GC-74, sage mask, a dancing fox. Bit Rot, Crystal, Scatter, Loopback | Sag, Ghost, RAM, Bend.

Q-Links run in vertical columns on every page. On PEDAL the frames are on the control deck: A Size/Preamp, B
Duration/Mix, C Pitch Mode/Thresh and D Grain/Reverse/Spread/Expression. The knobs and footswitch on the pedal, the
deck keys and Level are touch controls. Program Mode Q-Links carry all 16 controls of the brief's map.

The CLIP LED cannot show live clipping, because a plugin cannot drive a meter on the MPC. It lights when PREAMP is
above +6 dB.

## What works, what does not

- The pedal's manual-described behaviour is implemented: SIZE, DURATION, all five pitch modes, the three capture
  modes, PREAMP, MIX, the stomp, EXP assignment and the filter. Numbers the manual does not give are our reading,
  listed in `docs/DESIGN.md`.
- The pedal's own preset or "hidden" functions are not modelled, because the manual describes none. A physical
  EXP/CV pedal is not read: the MPC gives effects no CV. Expression is a knob you can put on a Q-Link or automate.
- Effects get no MIDI on the MPC, so there is no MIDI or CC map. Knobs use 0..127, so a CC sent from a track or a
  ROTO-CONTROL lines up.
- CPU: about 0.15 % of a PC core in host_sim, 0.6 % worst case with everything on (PC figures, not the MPC's).
  One instance should be light on the MPC, but this has not been measured there.

## Status

0.2.0: 3D skin only; built and tested offline; tested on the MPC Key 61 (MPC OS 3.11.0.12), 2026-12-19 (`tested.json`).

- 0.2.0 (2026-12-18): the 3D pedal skin, with no DSP, parameter or Q-Link change.

- 0.1.2 (2026-12-13) reworks the knobs, with no DSP change:
  - Face knobs: the Charlie Foxtrot cap as the photo shows it (a tall skirt of 18 shallow flutes, a flat satin top
    with a rolled lip, a thin long white pointer), lit from a float height map (no banding).
  - OURS and EXP knobs: a smaller cap inside a sky-blue value ring; the four EXP depth knobs light from noon (bipolar).
  - BENT knobs: a contact shadow, a domed cap, light-catching knurl teeth, a glowing value ring.
  - Checks: build_all clean (validator 0/0, host_sim 20 PASS / 0 WARN), preset report PASS, desktop snap OK.
- 0.1.1 (2026-12-12) is skin only, with no DSP changes. Checks:
  - build_all clean (DSP tests ALL PASS, validator 0 errors / 0 warnings, host_sim PASS).
  - preset report PASS.
  - Knob FX audit 0 errors.
  - desktop editor snap OK (3 tabs).
- 0.1.0 (2026-12-12) was built and tested offline:
  - Level check: defaults +0.2 dB against bypass, programs -1.0..+2.3 dB.

It has not been heard on hardware.

## Build

```
python tools/build_all.py        # DSP tests, native + arm32 + arm64, validate, host_sim, zip in dist/
python tools/build_all.py test   # DSP tests only
```

Needs MPC OS 3.10.1 or later, with External plugins enabled (Preferences → Enhancements (Beta) → Enable Enhancements
and External Plugin Support). Copy `build/GreasyCratez - VST - Foxhole/` into `VST2 Plugins` on an MPC drive. On an
MPC Sample (firmware 1.4.0+, MIDI Config → Dev Enhancements (Beta) → Custom Plug-In Support) it runs as Knob FX from
the microSD card (SD Card Access mode).

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez).

## Licence

MIT licence. Copyright (c) 2026 GreasyCratez. No third-party DSP code; Barlow Semi Condensed, Barlow Black Italic, Jura
and Sedgwick Ave (OFL, licences in `tools/fonts/`) are used for the skin art.

## Changes

* **0.2.0** (2026-12-18): Skin only: the pedal as a path-traced 3D object on a butcher-block desk with a control deck
  beside it; the Greasy.wtf mark replaces the typed name in the face's channel. No parameter, Q-Link or sound change.
* **0.1.2** (2026-12-13): Skin only: the knobs redrawn (fluted face caps, value rings on the OURS, EXP and BENT knobs). No DSP change.
* **0.1.1** (2026-12-12): Skin only: the hand-drawn pedal face. No DSP change.
* **0.1.0** (2026-12-12): First build.
