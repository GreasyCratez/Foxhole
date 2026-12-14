# Foxtrotz: skin brief for the UI agent

> Renamed **Foxhole** by the user on 2026-12-12 (uid `Fxtz` kept, slug `foxhole`, folder `plugins/Foxhole`, ref photos in `briefs/Foxhole-ref/`). This brief is kept as written.

You draw the hand-made MPC skin for **Foxtrotz** (GreasyCratez), a Charlie Foxtrot-style buffer / granular repeat
pedal. The DSP, parameters, programs and checks are finished and pass. Your job is **skin only**: it replaces the
interim SDK UI-kit layout (`ui.json`) with a hand-drawn `skins/` folder made by code.

## Identity (permanent, do not change)

| | |
|---|---|
| Name / folder | Foxtrotz / `plugins/Foxtrotz`, output `GreasyCratez - VST - Foxtrotz` |
| uid / slug | `Fxtz` / `foxtrotz` |
| Kind | effect, 2 in / 2 out, **31 parameters**, 20 programs |
| Version now | 0.1.0 (built, tested offline, never installed). Bump to **0.1.1** in `plugin.json` and set `PluginInfo.version` to 101 in `src/Foxtrotz.cpp`. That is the only `src/` edit allowed |
| BENT | **REV GC-74**, **sage** solder mask (soft grey-green), mascot **a fox mid-dance-step** (one forepaw raised, as in a foxtrot) |
| Name status | "Foxtrotz" was proposed by the agent and is **not yet confirmed by the user** |

## Read first (house rules; they win over this brief)

1. `plugins/GreasyCratez-Handbook/skills/greasycratez/SKILL.md`
2. `references/pedal-face-process.md`: the whole process (photo gate, part-by-part study, one spin, the quality bar,
   at least 4 look-and-fix rounds with `tools/face_compare.py`, the review list, the proof that nothing else changed).
   Copy the structure of `references/examples/reskin-brief-2026-12-08.md` for your own notes.
3. `references/brand-and-look.md`, `references/layout-and-qlinks.md`, `references/bent-guide.md` (column variant),
   and `references/engineering.md` § Skins (32 KB film-strip frames, a pointer at least 4 px wide, all 16 "Program
   Mode Q-Links" keys, overlapping touch areas, a unit printed twice).
4. `docs/DESIGN.md` (what every control does) and `src/foxtrot_params.h` (the order).

**Template to copy from:** `plugins/Knockz/tools/` (pedal face + outboard, `led_glow.py`, the two-column BENT board
registered in `bent_spec.py`, `"Bank Direction": "Column"`, fonts with their licences). Copy the files into
`plugins/Foxtrotz/tools/` and never import across plugins. `bent_board.py` must stay byte-identical to the master.

## Step 0: the photo gate (blocking)

`briefs/Foxtrotz-ref/photo_user_small.png` is the user's photo, only 157 x 190 px. It shows the layout and the
colours, but it is too small to draw from. **Before any skin work, ask the user for a straight-on front photo** (or
ask their OK to download a product photo, naming the file, the site and its size). Save it as
`briefs/Foxtrotz-ref/photo_front.jpg`.

## What the photo shows (verify each item on the big photo)

| Part | Real pedal (small photo, our reading) |
|---|---|
| Enclosure | Portrait 125B-size die-cast box. **Warm metallic taupe / champagne-grey** finish with a fine flake. Sampled about RGB (135,130,124) on bare metal. Rounded corners, 2 jacks on each side, DC at the top |
| Artwork | A field of **orange-red halftone dots in wavy rows** (like a moiré or scan-line wave) over most of the face, behind everything. A thin **sky-blue line border** inset around the face. At the bottom, a big **horned skull / demon face in sky-blue line art**: horns up to the sides, two eye sockets (the **left eye holds the red main LED**), a nose hole and teeth, and a fin or horn shape rising between the knob rows and the title |
| Knobs | 6 **black knobs with a fluted / scalloped skirt** and a **white line pointer**, in 2 rows of 3, with small sky-blue tick marks near the ends |
| Lettering | Labels in **sky-blue small caps** under each knob: SIZE, DURATION, PITCH MODE (two lines), PREAMP, MIX, THRESH. Scale legends: "R" or a dot at the clockwise end of SIZE and DURATION, "ST" at the start of PITCH MODE, **"CC"** fully left and **"MAN TRIG"** (two lines) fully right on THRESH. Title "CHARLIE / FOXTROT" in **big outlined sky-blue square-ish caps** (a sort of rounded techno sans) across the middle. Maker's name set **vertically** along the lower left edge, in an outlined square font |
| LEDs | Small **red CLIP LED** under PREAMP (left edge). **Red main LED** in the skull's eye |
| Footswitch | Round chrome stomp switch with a domed button and washer rings, bottom centre, over the skull's jaw |

## Our spin (one idea)

**The halftone dots are grains.** The maker's dot field becomes the grooves of a record seen up close. The same
wavy orange-red rows of dots spiral out from a record label hidden under the title, as if the needle scattered the
grooves into grains. Where the maker's horned skull sits, draw **our fox skull**, in the same sky-blue line-art
medium and at the same size and density. It has fox ears where the horns were, the main LED in its left eye, and
a tooth-grin over the footswitch. The title becomes **FOXTROTZ** in the same outlined square sky-blue style. The
vertical maker's mark becomes **GREASYCRATEZ** (or the crate icon plus the script mark) in the same place. Do not
use the maker's name, logo, product name or traced art anywhere. The pedal is loud (orange on blue on metal), so
follow the "loud pedals get softened" rule: keep the motif and density, and mute the orange and the blue a step.

## Pages (at most 6 function keys; names in capitals, 8 characters at most)

### 1. PEDAL: the upright face on the left, our outboard panel on the right

Q-Links in **vertical columns, read top to bottom** (house rule). Columns A / B / C are the pedal's three knob
columns. Column D is our outboard. This map is the recommendation: keep it unless a validator or frame-fit reason
forces a change, and if you change it, say why.

| Column | Q-Link 1 (top) | 2 | 3 | 4 |
|---|---|---|---|---|
| A (left strip) | 1 Size | 2 Preamp | 16 Hold | 22 Sync |
| B (centre strip) | 3 Duration | 4 Mix | 7 Stomp | 0 Level |
| C (right strip) | 5 Pitch Mode | 6 Threshold | 17 Capture | 18 Trails |
| D (outboard, OURS) | 21 Grain | 19 Reverse | 20 Spread | 8 Expression |

- **Every control in columns A to C that is not on the real pedal** (Hold, Sync, Level, Capture, Trails) is drawn
  on the outboard panel, not on the face. The face holds only its 6 knobs, 2 LEDs and the stomp. If the Q-Link frames
  cannot then enclose real cells, move these switches into column D's area and give A to C only their knobs plus
  Stomp. The rule is that a frame must never cut a control or lettering.
- **Pitch Mode** is a 5-position knob: draw the legends ST, ↑, ↓, ↕, R around it (ST at the start, R at the end).
  Steps: ST / Up / Down / Both / Rnd.
- **Threshold**: draw the legends "CC" at the start and "MAN TRIG" at the end of the scale. The value slot shows
  "CC (Continuous)", "-39 dB" or "Manual".
- **Size / Duration**: draw an "R" (Random) mark at the clockwise end (knob 122..127 is Random).
- **Stomp** latches. Its **main LED (the fox's eye) is bound to parameter 7**: lit = on, dark = off. It is never lit
  in both states (house rule 2026-12-10), and `led_glow.py` gives it the halo.
- **CLIP LED**: the plugin cannot drive a live meter (no parameter writes from the audio thread). Bind it to
  **Preamp (2)** as a film strip that is dark up to +6 dB and lit above (about knob ≥ 84). Say in the README that it
  warns of a hot preamp and is not a live clip meter.
- **Capture** is a pulse: each touch flips it and fires. Draw it as a momentary-looking key (DSP fires on any change).
  **Hold** latches and needs a lit or unlit state. **Trails** and **Sync** are small latching keys.
- The outboard panel, labelled as ours ("this box is ours, not on the pedal"): GRAIN, REVERSE, SPREAD and
  EXPRESSION knobs, the four keys, and LEVEL. It should be calm, in the pedal's family (taupe metal, sky-blue ink, one
  orange accent).

### 2. EXP: the pedal's hidden assignment layer, made visible

On the real pedal you hold the stomp and turn knobs to assign EXP/CV. Here it is a page.

| Column | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| A | 8 Expression (draw it as an expression-pedal treadle or a tall fader) | | | |
| B | 9 Exp Size | 10 Exp Duration | 11 Exp Pitch | 12 Exp Thresh |
| C | 13 Filter (4-way: Off / LP / BP / HP, a drawn segment switch or pick-list; **never** the native MenuOverlay) | 14 Tone | 15 Reso | |

The Exp depth knobs are **bipolar**: 64 = Off (draw a centre detent mark), the value reads "+50 %" or "-50 %".
Expression appears on both pages, which is allowed (the same parameter on two tabs).

### 3. BENT (always last)

Column variant (Knockz is the template). Bank 1 (left column): **23 Bit Rot, 24 Crystal, 25 Scatter, 26 Loopback**.
Bank 2 (right column): **27 Sag, 28 Ghost, 29 RAM** (3-way segmented: 16 bit / 12 bit / 8 bit), **30 Bend**. Board:
sage mask, the fox in the copper (hatched, gold outline, tone-on-tone), REV GC-74.

Parts, named after a buffer pedal's real circuit (generic, no brand part numbers):

- U1 "DSP 24-BIT"
- U2 "SRAM 1M x 16" (the ring memory, where the Scatter / Loopback / RAM bodges land)
- U3 "CODEC 24/48"
- Y1 "12.288 MHz" (Crystal's finger)
- D2 "CLIP"
- U4 "REG 3V3" (Sag)
- J3 "EXP/CV"

Paint-marker notes in the house tone, for example "addr line loose → SCATTER", "out → ADC bodge (keep < 9 o'clock)",
"finger here = CRYSTAL", "D0-D3 lifted", "2nd read ptr @ 2x clk = GHOST".

## Values the screen shows (from `formatValue`)

Level "+0.0 dB" / Off. Size "358 ms" / "Random" / "1/8" when synced. Duration "1.14 s" / "Random" / "2 bars".
Preamp "+0.0 dB". Mix, Reverse, Spread, Reso and Expression in "%". Threshold "CC (Continuous)" / "-39 dB" / "Manual".
Grain "11 %". Tone "3.4 kHz". Exp depths "Off" / "+50 %". Bends "Off" / "%". Keep the value slots wide enough for
"CC (Continuous)" and "2 bars", or set a `replacementStrings` override only where the text is a choice. Do not change
`formatValue`.

## Deliverables

- `tools/make_skin.py` (reads `build/params.json`, writes `skins/` + `docs/skin-preview/*.png`), plus
  `tools/bent_spec.py`, `tools/bent_board.py` (master copy), `tools/led_glow.py` and `tools/fonts/` (OFL, with their
  licence files).
- `tools/build_all.py`: replace the `# SKIN:` comment with the make_skin, then led_glow, steps, as in Knockz's
  `build_all.py`. Delete `ui.json` once `skins/` exists.
- `Q-Links.json` with `"Bank Direction": "Column"` on every tab and all 16 "Program Mode Q-Links" keys.
- `docs/DESIGN.md`: add a `## Face` table (real pedal vs ours, part by part) and what still differs and why.
- `README.md`: rewrite the `## Look` section and the status line ("skin only; built and tested offline; not installed,
  not seen on the MPC screen").
- Handbook: in `references/bent-guide.md`, change the GC-74 row from "claimed" to "done" with the column names. In
  `references/plugins.md`, update the Foxtrotz entry. Run `python tools/gc_check.py` in the handbook.

## Checks before you report (all of them, after your last edit)

1. In `plugins/Foxtrotz`: `python tools/build_all.py` exits 0, the validator says **0 errors, 0 warnings**, host_sim
   says PASS, and the DSP tests say ALL PASS.
2. `<sdk>/.sdk-tools/preset_report_check.exe build/native/foxtrotz.dll` says PASS.
3. `python tools/face_compare.py compare "Foxtrotz" Foxtrotz-ref --ours-left <f>` in the handbook folder. Open
   `briefs/Foxtrotz-ref/compare.png`, then crop the knob rows, the title and the footswitch. Do **at least 4
   look-and-fix rounds**.
4. Open every PNG in `docs/skin-preview/`, clean and framed. No Q-Link frame may cross a control, a label, the title
   or the maker's-mark lettering.
5. From the SDK root: `python tools/desktop_all.py Foxtrotz --snap`, then look at `build/desktop-snap/sheet.png`.
6. `src/` is unchanged apart from the version, and the parameter count and order are the same (31).
   `python tools/knobfx_check.py --check Foxtrotz` in the handbook still gives 0 errors.
7. A second agent reviews the face (pedal-face-process step 6) before anything is called done.

**Hard limits:** no installs on any MPC, no git commits or pushes, no downloads without the user's OK, and no
changes to DSP, parameter order, ids, the uid or the Knob FX map. Work only in `plugins/Foxtrotz/`,
`briefs/Foxtrotz-ref/` and the handbook lines named above.

**Report:** the rounds you ran, the previews you opened after the last edit, any Q-Link slot that moved from the map
above and why, the check results, and what still differs from the photo.
