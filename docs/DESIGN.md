# Foxhole: design notes

Modelled on the Charlie Foxtrot buffer / granular pedal. We copied numbers and behaviour only. No text, artwork or
code comes from the maker. The name, the skin and the presets carry no brand or product name. The README may say
"Charlie Foxtrot-style".

## Sources

- The pedal's manual (7 pages, read on ManualsLib 2026-12-12: features, controls and connections, expression / CV
  control, removing an assignment, operation). The manual is short. It gives **no** numbers for the pitch modes, the
  threshold scale, the filter or the converter, and it does not describe tap tempo, presets, trails or hidden
  functions. Every number below that the manual does not give is marked "our reading".
- The user's photo of the face, `briefs/Foxhole-ref/photo_user_small.png` (157 x 190 px). It is enough to read the
  layout, but it is too small for the skin. The skin pass needs `photo_front.jpg` (see `docs/SKIN-BRIEF.md`).
- Tone3000, checked 2026-12-12 in the browser: no capture of the Charlie Foxtrot. "charlie foxtrot" finds only an
  unrelated drive ("Angry Charlie"), and "malekko" finds only Diabolik drive captures. No capture is possible anyway,
  because a buffer / granular repeater varies over time.

## What the pedal has

Face (from the photo; upright, top to bottom): **SIZE, DURATION, PITCH MODE** in the top row, then **PREAMP, MIX,
THRESH** in the second row. THRESH is marked "CC" fully counter-clockwise and "MAN TRIG" fully clockwise. A red CLIP
LED sits under PREAMP. One stomp switch is at the bottom, and the main LED is the eye of the face art. There is an
EXP/CV jack and one 9 V input.

| Control | Manual | Foxhole |
|---|---|---|
| SIZE | buffer / grain size, about 200..600 ms, adjustable or random | 200..600 ms log taper. **Knob 122..127 = Random**, rolled per capture (our reading: the photo shows a mark at the clockwise end) |
| DURATION | repeat length, about 100 ms..10 s, adjustable or random | 100 ms..10 s log taper. **122..127 = Random**, 150 ms..3 s per capture (our reading) |
| PITCH MODE | ST (no pitch), Up, Down, Both (randomised speed and amount), R (random of the four, biased to ST) | ST / Up / Down / Both / Rnd. Up and Down rise or fall 2..12 semitones over 0.25..2.5 s, then hold. Both is a sine wobble of 0.4..7 semitones at 0.3..6 Hz. Rnd gives ST 40 % and the others 20 % each. Every value is rolled per capture (our reading) |
| PREAMP | input gain, unity at noon, set by the CLIP LED | -20..+20 dB into a converter clip (linear to 0.8, soft knee to 1.0, hard at 1.0). Boost is given back after the clip, so the knob changes grit and capture sensitivity rather than loudness (ours: level match) |
| MIX | 100 % dry .. 100 % wet | Dry stays full up to the middle and then falls. Wet is full from the middle on |
| THRESH | CCW "CC" = capture continuously at the end of each DURATION; CW = manual trigger (the stomp fires once); between = auto-capture threshold | <= 3 Continuous, >= 124 Manual, between -60..-6 dBFS. Auto fires on a rising crossing (re-arms below half the threshold) while no repeat is playing. The grain starts 3 ms before the onset and plays once it has been recorded, so Auto behaves like a granular delay |
| Stomp | on / off; also used for the EXP / filter assignment | On / off. In Manual each press (each change of the switch) fires a repeat |
| EXP/CV | assign SIZE, DURATION, PITCH MODE, THRESHOLD in any mix by holding the stomp and turning; the knob's distance from noon sets the sweep | Expression knob (0..127) plus one **depth knob per target** (64 = unassigned; above sweeps up, below sweeps down, the full knob range at the ends). This is the pedal's invisible assignment made visible |
| Filter type | named in the manual ("assign filter type selection"), never explained | **Our reading:** Off / LP / BP / HP on the wet only, with Tone (80 Hz..16 kHz) and Reso. TPT state-variable filter (clean under modulation) |

## How Foxhole does it

- **Memory.** A 2^20-frame stereo ring (21.8 s at 48 kHz) always records the preamped, clipped input. It is
  allocated in the constructor. A reset does not wipe it: reads before the reset point return silence, so a reset
  costs no time on the audio thread.
- **A capture** picks SIZE (L frames) and a crossfade X = GRAIN x L. "Now" captures (Continuous, Manual, CAPTURE)
  take the grain that ends X before now, so there are X frames on both sides of it. Auto captures start 3 ms before
  the onset and wait until L + X frames have been recorded.
- **The loop** reads the grain at the pitch rate with linear interpolation. At the join it makes an equal-power
  crossfade with the audio just before the grain (when going forward) or just after it (in reverse). Measured: the
  loop period equals SIZE to the frame.
- **Voices.** There are 3: the one playing, the one fading out (15 ms) and an Auto one waiting for its grain. A new
  capture fades out whatever is playing.
- **DURATION** counts from the moment the repeat starts to sound, followed by a 15 ms release. In Continuous the
  release overlaps the next capture.
- **Ours:** HOLD keeps the playing repeat forever and pauses the ring, so a held grain is never overwritten. CAPTURE
  fires in any mode. TRAILS lets a repeat finish its DURATION after bypass. REVERSE is the chance that a repeat plays
  backwards. SPREAD offsets the right channel by up to a quarter of the grain and detunes it by up to ~10 cents.
  GRAIN sets the crossfade from 2 % (hard stutter) to 50 % (smooth wash). SYNC, while the MPC plays, sets SIZE in
  1/16..1/4 and DURATION in 1/8..8 bars.
- **Bypass** crossfades to the untouched input in 10 ms. It is the exact input when no trail is playing (tested).
- **Edge-detected buttons** (CAPTURE, and the stomp in Manual) do not fire when one block changes 3 or more
  parameters, as a program pick or state load does (house rule 2026-12-12).

## Guesses (the manual gives no number)

All the pitch-mode figures, the threshold scale and re-arm, the Random zones and their ranges, the 3 ms pre-roll,
the crossfade law, the converter clip curve, the PREAMP range and its make-up, the filter types and ranges, and the
MIX law. The enclosure colour (warm metallic taupe) and the inks (sky blue, orange-red) are sampled from a small
photo.

## BENT page (REV GC-74, sage mask, fox)

This is the buffer board: DSP U1, SRAM U2 (the ring), codec U3, crystal Y1 at 12.288 MHz, the clip LED D2 and the
regulator. The eight parameters are appended at the end and are all inert while Bend is down. Bend Off is tested
bit-identical with every bend knob at full.

| Bend | What the bender did | What happens |
|---|---|---|
| Bit Rot | lifted the DAC's low data lines, and a flying wire on the sign bit | the wet is requantised to 15..4 bits, and the sign flips in short bursts (crackle) |
| Crystal | a finger on the clock crystal | the repeat rate wanders by up to ±7 % with a 0.6..3 Hz wow |
| Scatter | a loose address line | each pass of the loop starts at a random older spot, up to 2 x SIZE back |
| Loopback | the output bodged into the ADC | the wet is recorded again (DC-blocked, soft-clipped, loop gain at most 0.88), so you get repeats of repeats |
| Sag | a starved regulator | the wet browns out: random 5..45 ms dropouts and a lower level |
| Ghost | a second read pointer at double clock | an octave-up copy of the grain under the repeat |
| RAM (switch) | jumpers on the memory width | the ring stores 16 / 12 / 8 bit words |
| Bend | the master toggle | down = the stock pedal |

## Face (0.1.1 skin, from `briefs/Foxhole-ref/photo_front.jpg`, Rubadub's 1600 px front photo)

| Part | Real pedal | Ours |
|---|---|---|
| Enclosure | taupe flake metal, rounded box | `flake_metal`, sampled metal (150,143,127) a step darker |
| Border | sky-blue line, channel for the maker's mark at the lower left | same line and channel, blue muted one step |
| Dot art | orange halftone plane / cross marks in wavy rows, merging into a network at the bottom | **spin**: grains along record grooves spiralling around the title (`grain_field`), merging lower down; orange muted |
| Title | CHARLIE FOXTROT, two lines, sky-blue square lettering | **spin**: FOXHOLE on one line, the same blue, heavier |
| Skull | horned skull, LED in the left eye, stomp as its mouth | **spin**: fox skull (ears, cheek tufts, almond eyes, nose), LED in the left eye, teeth arc around the stomp |
| Maker's mark | MALEKKO upright in the channel | GREASYCRATEZ upright in the channel |
| Knobs | 6 black scalloped domed knobs, white line pointer | 6 drawn scalloped knobs (`knob_base`), 70 px, 4 px pointer |
| Lettering | SIZE, DURATION, PITCH MODE, PREAMP, MIX, THRESH; R, ST, pitch arrows, CC, MAN TRIG | the same words and legends in Jura Bold, condensed to fit, legends nudged inside the Q-Link frames |
| CLIP LED | red, upper left | red LED (`led_clip`), lit when PREAMP > +6 dB (no meters on the MPC) |
| Stomp | chrome hex nut, black button | drawn hex nut with shaded facets, washer, black domed button |
| Jacks | side jacks, EXP/CV and 9VDC upright, arrow triangles | chrome nut + black barrel, the same print and triangles |
| Value slots | none | ours: dark pills under each label (the MPC shows values there) |
| Outboard panel | none | ours, marked OURS: Grain, Reverse, Spread, Expression, Hold / Capture / Trails / Sync keys, Level |

Still differs, and why:

- The dot art is our groove spiral, not the maker's pattern (the spin rule). It is also lighter and less merged at the
  bottom, because the house mutes loud real faces.
- The title is on one line, and the knobs and labels are condensed to fit the MPC's 616 px height. The real lettering
  is a square display face; ours is Jura Bold, an OFL font.
- The stomp, knob tops and flake are drawn, not photographed, so they are smoother than the real metal.
- On PEDAL the stomp and the outboard keys are touch-only for Q-Links. A frame is one rectangle per column, and one
  reaching the stomp would cut the title. Program Mode carries the full 16.

## Tests (tests/dsp_test.cpp, PC, 2026-12-12)

- Bypass is exact. Bend Off is bit-identical.
- Loop period = SIZE exactly (358 ms = 17164 frames).
- DURATION 458 ms: wet rms 0.173 while playing, 0 after.
- Auto: a -54 dBFS hiss does not capture. A note captures, and the repeat starts only after the grain is recorded.
- Continuous keeps going and stays under full scale. Up mode rises (61 -> 81 zero crossings per 100 ms). Reverse
  plays a rising saw falling.
- All 20 programs: finite, peak < 1.0, a repeat present.
- Stress: 30 s of random parameters every block, peak 2.8.
- CPU on the PC: worst case (everything on) about 0.6 % of one core.
- Level check (`briefs/level_check.exe`): defaults +0.2 / +0.1 dB against bypass, programs -1.0..+2.3 dB, highest
  peak 0.87.

## 3D face (0.2.0, 2026-12-18)

Skin only. The 0.1.x face made 3D by the handbook route (pedal-3d-process.md, desk-and-margins.md). Same layout,
colours, lettering, fox skull, lamps and groove-grain spin.

- `tools/face_geom.py` holds positions, `tools/face_paint.py` the flat print (`chassis/face.png`), `tools/render_pedal.py`
  the box, six fluted knobs, footswitch, lamp bezels and jacks (`chassis/pedal.png`, `anchors.json`), the desk
  (`--desk`, `desk.png`) and the deck knob (`--knob`, `deck_knob.png`). `build_all.py` needs no Blender.
  Re-bake: `python tools/face_paint.py`, `python tools/desk_wood.py --out build/desk`, then
  `blender -b -P tools/render_pedal.py` three times (plain, `-- --desk`, `-- --knob`; add `--cpu` if the GPU is full).
- The pedal's knobs carry pointers only, drawn from the anchors in the plate's perspective. The dark value pills are
  gone from the face (the real pedal has none); values are on the control deck beside it.
- The deck (a sheet of the same flake metal) holds the Q-Link columns, A to D, in the same parameters as 0.1.2.
  `Q-Links.json` is byte-identical.
- Changes to the print: the typed GREASYCRATEZ in the channel is now the Greasy.wtf mark (house rule 2026-12-18); the
  channel is a little wider and shorter to fit it; legends and arrows sit a little further out, so the standing knobs
  do not hide them; the CLIP lamp is back near its photo position, higher than in 0.1.2.
- Not seen on an MPC screen.
