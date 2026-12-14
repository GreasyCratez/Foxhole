"""bent_spec.py - Foxhole's BENT page: the buffer board after a circuit bender got to it (drawn by tools/bent_board.py,
the family's shared board; this file only says what is on Foxhole's board).

The board of a buffer / granular repeat pedal: the DSP (U1), the ring memory (U2, a 1M x 16 SRAM), the codec (U3), its
12.288 MHz crystal (Y1), the clip LED (D2), the 3.3 V regulator (U4) and the EXP/CV jack (J3). The bends:
  BIT ROT   the codec's low data lines lifted, a flying wire on the sign bit  -> requantised wet, sign-flip crackle
  CRYSTAL   a finger on the crystal                                            -> the repeat rate wanders
  SCATTER   a loose address line on the SRAM                                   -> each pass starts somewhere older
  LOOPBACK  the codec's output bodged back into its ADC                        -> repeats of repeats
  SAG       a trimpot starving the regulator                                   -> the wet browns out
  GHOST     a second read pointer at twice the clock                           -> an octave-up copy under the repeat
  RAM       three jumpers on the memory width: 16 BIT (stock) / 12 BIT / 8 BIT
  BEND      the toggle that switches all of it in (down = the stock pedal)
Sage solder mask, a fox mid-dance-step in the copper (one forepaw raised: a foxtrot), REV GC-74.

Q-Links in COLUMNS (the house direction): left column (bank 1) Bit Rot, Crystal, Scatter, Loopback; right column
(bank 2) Sag, Ghost, RAM, BEND. The two-column layout is registered here at import (the Knockz / Lost Hertz way), so
bent_board.py stays byte-identical to MoodRing's master. The sage mask and the fox are registered here too.
"""

import math

import bent_board as bb

# ---- Foxhole's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("sage", dict(sub=(26, 38, 32), pour=(66, 90, 76), hi=(80, 106, 90), hi2=(104, 132, 114),
                                 hatch=(98, 126, 108), panel=(16, 24, 20), line=(228, 238, 230), dim=(204, 218, 208),
                                 edge=(14, 24, 18), bevel=(92, 120, 102)))

_mascot_mask = bb.mascot_mask


def _fox_mask(kind, x, y, s=1.0):
    """A fox up on its hind legs mid-dance-step: one forepaw raised, one hind leg stepping out, the brush swinging."""
    if kind != "dancing fox":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        (ax, ay) = T(cx, cy)
        bb._ell(d, ax, ay, rx * s, ry * s, fill)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    def limb(p0, p1, w0, w1):
        ax, ay = p0
        bx, by = p1
        L = math.hypot(bx - ax, by - ay) or 1.0
        nx, ny = -(by - ay) / L, (bx - ax) / L
        poly([(ax + nx * w0, ay + ny * w0), (bx + nx * w1, by + ny * w1), (bx - nx * w1, by - ny * w1),
              (ax - nx * w0, ay - ny * w0)])
        ell(bx, by, w1, w1)

    # the brush: a fat curve of overlapping ellipses swinging out behind
    for k in range(9):
        t = k / 8
        cx = 84 - 64 * t + 10 * math.sin(t * 3.0)
        cy = 206 - 96 * t
        r = 16 + 14 * math.sin(math.pi * min(1.0, t * 1.15))
        ell(cx, cy, r, r * 1.15)
    ell(26, 104, 10, 12, 0)                                      # the white tip, cut out
    # torso, chest, hips
    ell(112, 158, 40, 60)
    ell(124, 120, 30, 34)
    ell(106, 206, 38, 26)
    # head, snout, ears
    ell(126, 60, 30, 26)
    poly([(140, 50), (188, 68), (186, 74), (140, 84)])
    poly([(104, 48), (100, 6), (124, 38)])
    poly([(126, 40), (140, 6), (148, 46)])
    ell(132, 56, 4.5, 4.5, 0)                                    # the eye
    ell(186, 70, 4, 4)                                           # the nose
    # the raised forepaw (the step) and the one held to the chest
    limb((142, 112), (176, 94), 11, 8)
    limb((176, 94), (198, 70), 8, 7)
    limb((98, 118), (84, 156), 10, 8)
    limb((84, 156), (108, 176), 8, 7)
    # hind legs: one stepping out forward, one taking the weight
    limb((124, 214), (156, 246), 14, 9)
    limb((156, 246), (168, 286), 9, 7)
    ell(178, 290, 15, 6)
    limb((92, 216), (88, 256), 14, 9)
    limb((88, 256), (74, 288), 9, 7)
    ell(66, 292, 15, 6)
    # the dance: motion arcs by the raised paw, a little floor line under the feet
    extras.append((bb.bezier(T(212, 52), T(226, 62), T(228, 82), T(218, 96), 24), 2.0))
    extras.append((bb.bezier(T(226, 40), T(246, 56), T(248, 88), T(234, 106), 24), 2.0))
    extras.append(([T(40, 302), T(210, 302)], 2.0))
    dots.append((T(212, 30)[0], T(212, 30)[1], 3.0 * s))
    return m, extras, dots


bb.mascot_mask = _fox_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
Y1 = (430, 104)          # 12.288 MHz crystal (CRYSTAL's finger)
U1 = (600, 104)          # the DSP
U4 = (850, 104)          # 3.3 V regulator (SAG)
D2 = (420, 236)          # clip LED
U2 = (640, 300)          # the ring memory (SCATTER, GHOST, RAM)
JMP = (820, 300)         # RAM width jumpers
U3 = (520, 452)          # the codec (BIT ROT, LOOPBACK)
J3 = (820, 452)          # EXP/CV jack
SAGPOT = (850, 196)      # the trimpot in the regulator's feed


def parts(d, lyr):
    _ = lyr
    bb.crystal(d, Y1[0], Y1[1], "12.288", w=64, h=24)
    bb.silk_text(d, (Y1[0] - 40, Y1[1] + 18), "Y1  12.288 MHz", 12)
    bb.dip(d, U1[0], U1[1], 16, 170, 58, ["DSP", "24-BIT"], print_size=14)
    bb.silk_text(d, (U1[0] - 86, U1[1] - 50), "U1", 14)
    bb.film_box(d, U4[0], U4[1], 48, 30, "3V3", col=(38, 38, 42))
    bb.silk_text(d, (U4[0] - 30, U4[1] + 22), "U4  REG 3V3", 12)
    bb.trimpot(d, SAGPOT[0], SAGPOT[1], 26, 150)
    bb.silk_text(d, (SAGPOT[0] - 16, SAGPOT[1] + 20), "VR1", 12)
    bb.led(d, D2[0], D2[1], 9, (226, 36, 40))
    bb.silk_text(d, (D2[0] - 28, D2[1] + 16), "D2  CLIP", 12)
    bb.dip(d, U2[0], U2[1], 20, 210, 62, ["SRAM", "1M x 16"], print_size=14)
    bb.silk_text(d, (U2[0] - 106, U2[1] - 52), "U2", 14)
    for k in range(3):                                      # RAM width jumpers
        bb.silk_rect(d, (JMP[0] - 34 + k * 34 - 12, JMP[1] - 10, JMP[0] - 34 + k * 34 + 12, JMP[1] + 10), r=3)
    bb.silk_text(d, (JMP[0] - 54, JMP[1] + 16), "JP1  16  12  8", 12)
    bb.dip(d, U3[0], U3[1], 16, 150, 54, ["CODEC", "24/48"], print_size=14)
    bb.silk_text(d, (U3[0] - 76, U3[1] - 48), "U3", 14)
    bb.silk_rect(d, (J3[0] - 30, J3[1] - 22, J3[0] + 30, J3[1] + 22), r=6)   # EXP/CV jack footprint
    for k in (-16, 0, 16):
        bb.solder_joint(d, J3[0] + k, J3[1], 5.0)
    bb.silk_text(d, (J3[0] - 30, J3[1] + 28), "J3  EXP/CV", 12)
    bb.electrolytic(d, 740, 440, 15, "C9 100u")
    bb.film_box(d, 770, 58, 34, 18, "100n")
    bb.silk_text(d, (762, 76), "C4", 12)
    bb.resistor(d, 360, 430, 548)
    bb.silk_text(d, (388, 520), "R7", 13)


SPEC = dict(
    mask="sage",
    title="FOXHOLE",
    rev="REV GC-74",
    mascot=("dancing fox", 560, 160, 0.9),
    seed=74,
    top=[
        dict(kind="knob", param="Bit Rot", name="Bit Rot", pad_dx=LPAD, to=(U3[0] - 60, U3[1] - 26),
             path=bb.route_hv(lpad(0), (U3[0] - 60, U3[1] - 26))),
        dict(kind="knob", param="Crystal", name="Crystal", pad_dx=LPAD, to=(Y1[0] - 30, Y1[1] + 8),
             path=bb.route_hv(lpad(1), (Y1[0] - 30, Y1[1] + 8))),
        dict(kind="knob", param="Scatter", name="Scatter", pad_dx=LPAD, to=(U2[0] - 100, U2[1] + 20),
             path=bb.route_hv(lpad(2), (U2[0] - 100, U2[1] + 20))),
        dict(kind="knob", param="Loopback", name="Loopback", pad_dx=LPAD, to=(U3[0] - 70, U3[1] + 20),
             path=bb.route_hv(lpad(3), (U3[0] - 70, U3[1] + 20))),
    ],
    bottom=[
        dict(kind="knob", param="Sag", name="Sag", pad_dx=RPAD, to=(SAGPOT[0] + 14, SAGPOT[1] + 10),
             path=bb.route_hv(rpad(0), (SAGPOT[0] + 14, SAGPOT[1] + 10))),
        dict(kind="knob", param="Ghost", name="Ghost", pad_dx=RPAD, to=(U2[0] + 104, U2[1] - 20),
             path=bb.route_hv(rpad(1), (U2[0] + 104, U2[1] - 20))),
        dict(kind="seg", param="RAM", name="RAM", options=["16 bit", "12 bit", "8 bit"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(Y1[0] + 34, Y1[1]), (U1[0] - 86, U1[1])],                                   # crystal -> DSP clock
        [(U1[0], U1[1] + 30), (U2[0], U2[1] - 32)],                                   # DSP -> SRAM bus
        [(U1[0] + 86, U1[1]), (U4[0] - 26, U4[1])],                                   # DSP <- 3V3
        [(U3[0] + 40, U3[1] - 28), (U2[0] - 40, U2[1] + 32)],                         # codec <-> SRAM via DSP
        [(U3[0] + 76, U3[1]), (J3[0] - 30, J3[1])],                                   # codec -> EXP/CV sense
        [(D2[0], D2[1] + 10), (U3[0] - 50, U3[1] - 28)],                              # clip LED from the codec
        [(U4[0], U4[1] + 16), (SAGPOT[0], SAGPOT[1] - 14)],                           # regulator feed
    ],
    parts=parts,
    tape=[(372, 470, 70, 20, -8, 74)],
    wires=[
        ((SAGPOT[0] - 12, SAGPOT[1] - 6), (912, 170), (912, 92), (U4[0] + 22, U4[1] - 8), (226, 60, 60)),       # SAG
        ((U2[0] + 60, U2[1] - 32), (690, 220), (580, 220), (U1[0] - 40, U1[1] + 30), (240, 200, 40)),              # GHOST
        ((U3[0] + 60, U3[1] + 28), (560, 540), (470, 540), (U3[0] - 60, U3[1] + 28), (60, 160, 236)),              # LOOPBACK
    ],
    leads=[((U2[0] - 80, U2[1] + 32), (U2[0] + 60, U2[1] + 32), 20, 160, (220, 40, 40), 50)],                    # SCATTER
    glue=[(Y1[0], Y1[1], 40, 22)],
    kapton=[(U3[0] + 40, U3[1] + 38, 60, 14, -6, 21)],
    sticker=(880, 360),
    notes=[
        (412, 146, "finger here = CRYSTAL", 18, -3),
        (370, 176 + 2, "", 18, 0),
        (452, 366, "addr line loose -> SCATTER", 18, 2),
        (766, 238, "2x clk read = GHOST", 17, -2),
        (612, 534, "D0-D3 lifted", 17, -2),
        (612, 478, "out -> ADC bodge", 18, 2),
        (618, 502, "(keep < 9 o'clock)", 17, 2),
        (800, 26, "starve it", 19, 3),
        (856, 574, "flip it", 20, -5),
    ],
    arrows=[[(900, 560), (920, 552), (944, 540)]],
    skulls=[(1150, 120, 10)],
    stars=[(360, 250)],
    tag=(860, 410),
    legend=(360, 570),
)
SPEC["notes"] = [n for n in SPEC["notes"] if n[2]]

PRODUCT = "Foxhole"
TABS = ["PEDAL", "EXP", "BENT"]
ACTIVE = 2
DEMO = {"Bit Rot": (0.3, "30 %"), "Crystal": (0.2, "20 %"), "Scatter": (0.0, "Off"), "Loopback": (0.35, "35 %"),
        "Sag": (0.0, "Off"), "Ghost": (0.4, "40 %"), "RAM": (1, ""), "Bend": (1, "")}
