#!/usr/bin/env python3
"""Foxhole skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

PEDAL  The pedal upright on the left, drawn from the photo of the real one (briefs/Foxhole-ref/photo_front.jpg): a
       portrait die-cast box in warm metallic taupe with a fine flake, a thin sky-blue border, six black fluted knobs in
       two rows of three with white line pointers, sky-blue small-caps labels, a red CLIP LED under PREAMP, a red main
       LED in the left eye of the line-art skull, and a round chrome stomp with a hex nut over the skull's jaw.
       The one spin: the maker's field of orange-red dots in wavy rows becomes grains scattered along record grooves.
       The same marks spiral out from a record label hidden under the title. Where the maker's horned skull sits,
       ours is a fox skull in the same sky-blue line art: ears where the horns were, the main LED in its left eye, a
       tooth-grin over the stomp. FOXHOLE in the title's place, GREASYCRATEZ set vertically where the maker's name
       runs. The loud orange and blue are muted a step (house rule 2026-12-09).
       Right: our outboard panel ("this box is ours, not on the pedal"), in the pedal's family: Grain, Reverse,
       Spread, Expression (Q-Link column D), the HOLD / CAPTURE / TRAILS / SYNC keys and LEVEL (touch).
EXP    The pedal's hidden EXP/CV assignment, made visible: the expression treadle (A), one bipolar depth knob per
       target (B), the filter type, tone and reso (C).
BENT   The circuit-bent buffer board (tools/bent_board.py, shared by the family; tools/bent_spec.py).

Q-Links (vertical columns, house rule). A Q-Link frame is one rectangle per column, so a face column can only hold
what stands in that strip of the pedal: A = Size, Preamp; B = Duration, Mix; C = Pitch Mode, Threshold; D = Grain,
Reverse, Spread, Expression. The stomp sits under the title (a frame down to it would cut FOXHOLE) and the keys and
Level are on the outboard, so those are touch controls on the PEDAL page. Program Mode Q-Links carry all 16 in the
brief's map (A Size, Preamp, Hold, Sync / B Duration, Mix, Stomp, Level / C Pitch, Threshold, Capture, Trails /
D Grain, Reverse, Spread, Expression).

One layout table drives both the TUI.json and the previews, so the previews show exactly the geometry the MPC gets
(text is approximate: the MPC draws live values in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
MIT, (c) 2026 GreasyCratez.
"""
import argparse
import json
import math
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
import gc_mark  # noqa: E402  the Greasy.wtf mark (tools/brand/greasy-wtf.svg), the family logo since 2026-12-12
MARK_W = 120     # px; the mark stops reading under about 90
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402

FONT_JURA = os.path.join(HERE, "fonts", "Jura-VF.ttf")
FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/foxtrot_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Level", "Size", "Preamp", "Duration", "Mix", "Pitch Mode", "Threshold", "Stomp",
          "Expression", "Exp Size", "Exp Duration", "Exp Pitch", "Exp Thresh", "Filter", "Tone", "Reso",
          "Hold", "Capture", "Trails", "Reverse", "Spread", "Grain", "Sync",
          "Bit Rot", "Crystal", "Scatter", "Loopback", "Sag", "Ghost", "RAM", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {"Pitch Mode": ["ST", "Up", "Down", "Both", "Rnd"], "Filter": ["Off", "LP", "BP", "HP"],
           "RAM": ["16 bit", "12 bit", "8 bit"]}
BOOLS = ["Stomp", "Hold", "Capture", "Trails", "Sync", "Bend"]
THRESH_CHOICES = []        # filled from params.json (57 labels); the skin shows "CC" for the first


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette: sampled from the photo, then muted a step (loud pedals get softened, house rule 2026-12-09)
# ------------------------------------------------------------------------------------------------------------------
def mute(rgb, sat=0.78, val=0.94):
    import colorsys
    h, s, v = colorsys.rgb_to_hsv(*[c / 255 for c in rgb])
    r, g, b = colorsys.hsv_to_rgb(h, s * sat, v * val)
    return (int(r * 255), int(g * 255), int(b * 255))


METAL = (148, 142, 128)              # bare metal, photo median (150, 143, 127)
METAL_DK = (118, 113, 101)
FLAKE = (224, 218, 202)
BLUE = mute((150, 207, 240), 0.86, 0.99)          # the sky-blue ink
BLUE_HI = mix_hi = (196, 226, 242)
ORANGE = mute((228, 101, 68), 0.82, 0.93)         # the orange-red dots
LED_RED = (236, 40, 34)
SLOT_FILL = (70, 66, 58)
BG_TOP, BG_BOT = (38, 36, 33), (16, 15, 14)
INK_DARK = (52, 64, 72)
W, HT = 1280, 628
SS = 3

# --- the pedal (photo pixels -> screen) -----------------------------------------------------------------------------
PH_X0, PH_Y0, PH_W, PH_H = 432, 109, 740, 1386     # the box in the 1600 px photo
SC = 616 / PH_H
PED_X0, PED_Y0 = 30, 6
PED_W, PED_H = int(round(PH_W * SC)), 616          # 329 x 616


def PXs(px):
    return PED_X0 + (px - PH_X0) * SC


def PYs(py):
    return PED_Y0 + (py - PH_Y0) * SC


BORDER = (57, 35, 335, 602)            # the inset sky-blue line (photo 493..1118 x 174..1450)
CHANNEL_X, CHANNEL_Y = 87, 398         # the maker's-mark channel along the lower left
KNOB = 70
KX = (86, 189, 290)                    # knob columns A / B / C
KY = (94, 216)                         # knob rows
LAB_Y = (KY[0] + 44, KY[1] + 46)       # label centres (one line)
SLOT_Y = (KY[0] + 65, KY[1] + 56)      # value slot tops
VAL_H = 17
SLOT_W = 70
CELL_W = 76
TOP_PAD = 16                           # the top row's cells carry their legend ring above the knob
SWEEP = 290.0
CLIP_LED = (66, 314)
SKULL_X = 198                          # the fox skull's axis (lined up with the stomp, as the real jaw is)
EYE_Y = 446
EYE_LED = (SKULL_X - 40, EYE_Y)
STOMP = (198, 548)
NUT = 88                               # hex nut across flats, screen px
STOMP_BTN = 50
LED = 22

# --- the outboard panel (ours) ----------------------------------------------------------------------------------------
OB_X, OB_Y, OB_W, OB_H = 396, 6, 874, 616
OBK = 58
DX = 478                               # column D
D_TOP = (60, 196, 332, 468)            # cell tops (label margin, knob, slot)
LABEL_PAD = 28
KEY_HOLD = (590, 118, 150, 62)
CAPTURE = (840, 149, 64)               # centre x, centre y, size
KEY_SMALL = (112, 44)
TRAILS_XY = (590, 262)
SYNC_XY = (762, 262)
LEVEL_XY = (936, 262)                  # level knob cell top-left anchor (centre x, cell top)

# --- the EXP page ---------------------------------------------------------------------------------------------------
TREADLE_W, TREADLE_H, TREADLE_FR = 170, 150, 64
EA_X = 176
EB_X = 470
EC_X = 760
E_TOP = (66, 202, 338, 474)
SEG_W, SEG_H, SEG_GAP = 50, 38, 6


def font(path, size):
    return ImageFont.truetype(path, size)


def jura(size, weight="Bold"):
    f = ImageFont.truetype(FONT_JURA, size)
    f.set_variation_by_name(weight)
    return f


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm", stroke=0):
    """Text with letter spacing. anchor 'mm' = centred on xy, 'lm' = left, 'rm' = right. stroke: extra weight (px)."""
    widths = [d.textlength(ch, font=fnt) + stroke for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    for ch, w_ in zip(text, widths):
        d.text((x + stroke / 2, xy[1]), ch, font=fnt, fill=fill, anchor="lm", stroke_width=int(stroke), stroke_fill=fill)
        x += w_ + track
    return total


def text_width(text, fnt, track):
    d = ImageDraw.Draw(Image.new("L", (4, 4)))
    return sum(d.textlength(ch, font=fnt) for ch in text) + track * (len(text) - 1)


def fit_label(dst, xy, text, fnt, fill, max_w, track=0.0, stroke=0):
    """A label centred on xy, condensed sideways (never shrunk in height) when it is wider than max_w, the way the
    pedal's own square condensed lettering fits under a knob. dst: an RGBA layer or an RGB page."""
    w = text_width(text, fnt, track) + stroke * len(text)
    hgt = int(fnt.size * 1.7)
    t = Image.new("RGBA", (int(w + fnt.size), hgt), (0, 0, 0, 0))
    tracked(ImageDraw.Draw(t), (t.width / 2, hgt / 2), text, fnt, fill, track=track, stroke=stroke)
    if w > max_w:
        t = t.resize((max(1, int(t.width * max_w / w)), hgt), Image.LANCZOS)
    comp(dst, t, (int(round(xy[0] - t.width / 2)), int(round(xy[1] - hgt / 2))))


def comp(dst, src, pos=(0, 0)):
    if dst.mode == "RGB":
        dst.paste(src, pos, src)
    else:
        dst.alpha_composite(src, pos)


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def linear(w, h, c1, c2, angle_deg=90):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    a = math.radians(angle_deg)
    p = xx * math.cos(a) + yy * math.sin(a)
    t = (p - p.min()) / max(1e-6, p.max() - p.min())
    out = np.array(c1, np.float32)[None, None, :] * (1 - t[..., None]) + np.array(c2, np.float32)[None, None, :] * t[..., None]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def blur_arr(a, r):
    im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(r))
    return np.asarray(im, np.float32) / 255


def lit(height, albedo, light=(-0.52, -0.64, 0.56), amb=0.34, diff=0.72, spec=0.30, shin=26.0):
    """One top-left light on a height map (pixels). albedo: HxWx3 float. Returns HxWx3 float 0..255."""
    gy, gx = np.gradient(height)
    n = np.dstack([-gx, -gy, np.ones_like(height)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    L = np.array(light, np.float32)
    L /= np.linalg.norm(L)
    dif = np.clip((n * L).sum(2), 0, 1)
    Hv = L + np.array([0, 0, 1], np.float32)
    Hv /= np.linalg.norm(Hv)
    sp = np.clip((n * Hv).sum(2), 0, 1) ** shin
    return albedo * (amb + diff * dif)[..., None] + 255.0 * spec * sp[..., None]


def frac_to_angle(f, sweep=SWEEP):
    return math.radians(-90 - sweep / 2 + sweep * f)


# ------------------------------------------------------------------------------------------------------------------
# Hardware
# ------------------------------------------------------------------------------------------------------------------
_knob_cache = {}


def knob_base(size):
    """The pedal's knob, lit once, as the photo shows it: a black cap with a tall skirt of 18 shallow flutes that
    catches the light top-left and falls dark bottom-right, a flat satin top with a rolled lip, and a soft contact
    shadow on the face. Returns the big (SS) RGBA image."""
    if size in _knob_cache:
        return _knob_cache[size]
    big = size * SS
    c = big / 2
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx + 0.5 - c, yy + 0.5 - c
    r = np.hypot(dx, dy)
    th = np.arctan2(dy, dx)
    R0 = big * 0.455
    groove = (0.5 - 0.5 * np.cos(18 * th)) ** 2           # 0 on a ridge, 1 in a flute
    Rs = R0 * (1 - 0.030 * groove)
    inside = np.clip((Rs - r) / 1.5 + 0.5, 0, 1)
    Rt = R0 * 0.72                                          # the flat top
    skirt = np.clip((Rs - r) / (Rs - Rt), 0, 1)
    h = 0.20 * big * (1 - (1 - skirt) ** 1.6)               # the skirt rolls up from the face to the top
    band = (r > Rt * 0.97) * skirt
    h = h - 0.022 * big * groove * band                     # flutes run down the skirt
    lip = np.exp(-((r - Rt) / (0.035 * big)) ** 2)
    h = h + 0.010 * big * lip                               # a rolled lip round the top
    h = h + 0.012 * big * np.sqrt(np.clip(1 - (r / Rt) ** 2, 0, 1))
    k = np.array((0.25, 0.5, 0.25), np.float32)          # a float blur: an 8-bit one bands the flat top
    for ax in (0, 1):
        h = np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), ax, h)
    alb = np.zeros((big, big, 3), np.float32) + np.array((24, 24, 26), np.float32)
    rgb = lit(h, alb, amb=0.42, diff=0.95, spec=0.22, shin=14.0)
    # satin sheen on the top, brushed light from the top-left
    sheen = np.exp(-(((dx + 0.16 * big) / (0.20 * big)) ** 2 + ((dy + 0.18 * big) / (0.12 * big)) ** 2))
    rgb += 18 * sheen[..., None] * (r < Rt)[..., None]
    # a thin bright rim where the flute ridges meet the light
    rim = np.clip(1 - np.abs(r - Rs * 0.985) / (0.012 * big), 0, 1) * (1 - groove) * np.clip(-(dx + dy) / (r + 1e-3), 0, 1)
    rgb += 40 * rim[..., None]
    im = np.dstack([np.clip(rgb, 0, 255), inside * 255]).astype(np.uint8)
    knob = Image.fromarray(im, "RGBA")
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - R0 + big * 0.025, c - R0 + big * 0.05, c + R0 + big * 0.045,
                                c + R0 + big * 0.075], fill=(0, 0, 0, 160))
    sh = sh.filter(ImageFilter.GaussianBlur(big * 0.028))
    out = Image.alpha_composite(sh, knob)
    _knob_cache[size] = out
    return out


def _pointer(d, c, ang, r0, r1, pw):
    """The white line pointer, printed on the cap: a hair of shadow below-right, the line with round ends."""
    ux, uy = math.cos(ang), math.sin(ang)
    p0 = (c + ux * r0, c + uy * r0)
    p1 = (c + ux * r1, c + uy * r1)
    off = (SS * 0.5, SS * 0.8)
    for (x0, y0), (x1, y1), col in (((p0[0] + off[0], p0[1] + off[1]), (p1[0] + off[0], p1[1] + off[1]), (0, 0, 0, 110)),
                                    (p0, p1, (242, 240, 232, 255))):
        d.line([(x0, y0), (x1, y1)], fill=col, width=int(pw))
        for x, y in ((x0, y0), (x1, y1)):
            d.ellipse([x - pw / 2, y - pw / 2, x + pw / 2, y + pw / 2], fill=col)


def knob_strip(size, frames=127, sweep=SWEEP, positions=None, ring=None):
    """Film strip of the pedal knob: the base lit once, only the pointer (and value ring) repainted per frame.
    positions: fractions for a stepped knob (Pitch Mode).
    ring: None = the face knob, edge to edge, as on the pedal; "uni" / "bi" = an outboard knob (ours): the cap a
    little smaller inside a sky-blue value ring, lit from the left end ("uni") or from noon ("bi", the EXP depths)."""
    cap = size if ring is None else int(round(size * 0.80))
    base = knob_base(cap)
    big = size * SS
    c = big / 2
    co = (big - cap * SS) // 2
    capc = cap * SS / 2
    R0 = cap * SS * 0.455
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    pw = max(2.6 * SS, big * 0.040) if ring is None else max(2.4 * SS, cap * SS * 0.050)
    ra = big * 0.462                                        # the ring's radius
    rw = max(2.6 * SS, big * 0.052)
    box = [c - ra, c - ra, c + ra, c + ra]
    a_lo = -90 - sweep / 2
    for fi in range(frames):
        f = positions[fi] if positions else fi / (frames - 1)
        ang = frac_to_angle(f, sweep)
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        if ring is not None:
            d = ImageDraw.Draw(im)
            d.arc(box, a_lo, a_lo + sweep, fill=(30, 30, 32, 200), width=int(rw))
            lo, hi = (a_lo, a_lo + sweep * f) if ring == "uni" else sorted((-90.0, a_lo + sweep * f))
            if hi - lo > 0.8:
                glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
                ImageDraw.Draw(glow).arc(box, lo, hi, fill=rgba(BLUE, 150), width=int(rw * 2.2))
                im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(rw * 0.6)))
                d = ImageDraw.Draw(im)
                d.arc(box, lo, hi, fill=rgba(BLUE_HI), width=int(rw))
            if ring == "bi":
                d.line([(c, c - ra - rw * 0.9), (c, c - ra + rw * 0.9)], fill=rgba(BLUE_HI), width=int(SS * 1.4))
        im.alpha_composite(base, (co, co))
        d = ImageDraw.Draw(im)
        _pointer(d, co + capc, ang, R0 * 0.18, R0 * 0.90, pw)
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def lamp_led(size, colour, frames_lit):
    """A small domed red LED in a dark bezel. frames_lit: list of bools, one per frame."""
    out = Image.new("RGBA", (size, size * len(frames_lit)), (0, 0, 0, 0))
    big = size * SS
    c = big / 2
    for fi, on in enumerate(frames_lit):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse([c - big * 0.34, c - big * 0.34, c + big * 0.34, c + big * 0.34], fill=(40, 36, 32, 255))
        d.ellipse([c - big * 0.34, c - big * 0.34, c + big * 0.34, c + big * 0.34], outline=(96, 90, 80, 255), width=SS)
        yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
        rr = np.hypot(xx + 0.5 - c, yy + 0.5 - c) / (big * 0.25)
        lo = np.array(colour if on else (70, 14, 12), np.float32)
        hi = np.array(mix(colour, (255, 240, 220), 0.6) if on else (140, 40, 34), np.float32)
        t = np.clip(np.hypot(xx + 0.5 - c * 0.86, yy + 0.5 - c * 0.84) / (big * 0.26), 0, 1)[..., None]
        lens = hi * (1 - t) + lo * t
        a = np.clip((1 - rr) * big * 0.25 / 1.5 + 0.5, 0, 1) * 255
        lens_im = Image.fromarray(np.dstack([lens, a]).astype(np.uint8), "RGBA")
        im = Image.alpha_composite(im, lens_im)
        hl = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(hl).ellipse([c - big * 0.14, c - big * 0.17, c - big * 0.02, c - big * 0.08], fill=(255, 255, 255, 170))
        im = Image.alpha_composite(im, hl.filter(ImageFilter.GaussianBlur(SS * 0.6)))
        out.paste(downsample(im, size, size), (0, fi * size))
    return out


def chrome(height, base=200.0):
    """Polished chrome: an environment gradient from the surface normal (sky above, a dark band, floor glow below)."""
    gy, gx = np.gradient(height)
    n = np.dstack([-gx, -gy, np.ones_like(height)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    ny = n[..., 1]
    nx = n[..., 0]
    env = 0.55 + 0.45 * np.tanh(-ny * 4.0)           # tilted up = bright
    env = env - 0.55 * np.exp(-((ny - 0.18) / 0.10) ** 2)    # the dark band
    env = env + 0.25 * np.exp(-((nx + 0.45) / 0.25) ** 2)    # a side light
    v = np.clip(env, 0.05, 1.0) * base + 40
    return np.dstack([v, v * 0.99, v * 0.96])


def stomp_image():
    """The stomp: a chrome hex nut and washer over a threaded bushing, a black domed button. From above, top-left
    light. Same picture on and off: the fox's eye LED shows the state."""
    size = NUT + 14
    big = size * SS
    c = big / 2
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx + 0.5 - c, yy + 0.5 - c
    r = np.hypot(dx, dy)
    th = np.arctan2(dy, dx)
    # hex nut: distance to a hexagon (flats at top and bottom)
    a = NUT * SS / 2
    hexd = np.max(np.stack([np.abs(dy), np.abs(dx * math.cos(math.radians(30)) + dy * 0.5),
                            np.abs(dx * math.cos(math.radians(30)) - dy * 0.5)]), 0)
    nut_in = np.clip((a - hexd) / 1.5 + 0.5, 0, 1)
    nut_h = np.clip((a - hexd) / (0.10 * a), 0, 1) ** 0.7 * 0.16 * a
    # washer ring + bushing threads + button
    wash = (r < a * 0.80)
    thr = (r < a * 0.70)
    btn_r = STOMP_BTN * SS / 2
    btn = r < btn_r
    h = nut_h.copy()
    h = np.where(wash, 0.18 * a + 0.02 * a * np.clip((a * 0.80 - r) / (0.05 * a), 0, 1), h)
    h = np.where(thr, 0.20 * a + 0.035 * a * np.sin(r / (a * 0.022)), h)
    dome = np.sqrt(np.clip(1 - (r / btn_r) ** 2, 0, 1))
    h = np.where(btn, 0.28 * a + 0.22 * a * dome, h)
    h = blur_arr(h / a, 0.8) * a
    col = chrome(h, 205.0)
    # the hex nut's six flat facets: each lit by its own angle to the top-left light, a bright bevel on the lit ones
    facet = np.floor(((th + math.pi / 6) % (2 * math.pi)) / (math.pi / 3))
    fang = facet * (math.pi / 3)
    lum = 0.56 + 0.30 * np.cos(fang - math.radians(225))
    lum = lum + 0.18 * np.cos((th - fang) * 3.0) * (lum > 0.5)          # a soft sheen across each lit facet
    ring = (r >= a * 0.80) & (nut_in > 0)
    fcol = np.dstack([50 + 190 * lum, 50 + 188 * lum, 48 + 182 * lum])
    col = np.where(ring[..., None], 0.75 * fcol + 0.25 * col, col)
    btn_rgb = lit(h, np.zeros_like(col) + np.array((26, 26, 28), np.float32), amb=0.45, diff=0.7, spec=0.55, shin=30)
    col = np.where(btn[..., None], btn_rgb, col)
    # crisp dark seams between the parts
    seam = (np.abs(r - a * 0.80) < SS * 0.9) | (np.abs(r - a * 0.70) < SS * 0.9) | (np.abs(r - btn_r) < SS * 1.1)
    col = np.where((seam & (hexd < a))[..., None], col * 0.45, col)
    edge = np.abs(hexd - a) < SS * 0.9
    col = np.where(edge[..., None], col * 0.55, col)
    alpha = np.maximum(nut_in, (r < a * 0.80)) * 255
    im = Image.fromarray(np.dstack([np.clip(col, 0, 255), alpha]).astype(np.uint8), "RGBA")
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).regular_polygon((c + SS * 4, c + SS * 7, a * 1.02), 6, rotation=0, fill=(0, 0, 0, 160))
    sh = sh.filter(ImageFilter.GaussianBlur(SS * 4))
    return downsample(Image.alpha_composite(sh, im), size, size)


def jack(w, h):
    """A side jack seen from above, sticking out of the right side of the box: a chrome hex nut on the wall, then the
    black plastic barrel with its rounded end (lit from the top: a bright band along the upper side)."""
    bw, bh = w * SS, h * SS
    yy = np.mgrid[0:bh, 0:bw][0].astype(np.float32)
    t = yy / bh
    # nut: chrome, the full height; barrel: 60 % of the height, rounded end
    nut_w = int(bw * 0.34)
    band = 0.5 + 0.5 * np.cos((t - 0.30) * math.pi * 2.0)
    chrome_v = 90 + 150 * band
    barrel_v = 22 + 70 * np.exp(-((t - 0.36) / 0.10) ** 2)
    rgb = np.dstack([chrome_v, chrome_v * 0.98, chrome_v * 0.94])
    brgb = np.dstack([barrel_v, barrel_v, barrel_v * 1.04])
    xx = np.mgrid[0:bh, 0:bw][1]
    col = np.where((xx < nut_w)[..., None], rgb, brgb)
    a = np.zeros((bh, bw), np.float32)
    a[:, :nut_w] = 255
    m = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(m).rounded_rectangle([nut_w - SS * 4, bh * 0.20, bw - 1, bh * 0.80], radius=bh * 0.18, fill=255)
    a = np.maximum(a, np.asarray(m, np.float32))
    im = Image.fromarray(np.dstack([np.clip(col, 0, 255), a]).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    for f in (0.33, 0.66):
        d.line([(0, bh * f), (nut_w, bh * f)], fill=(70, 70, 70, 255), width=SS)
    d.line([(nut_w, 0), (nut_w, bh)], fill=(40, 40, 40, 255), width=SS)
    return downsample(im, w, h)


def screw(size):
    big = size * SS
    c = big / 2
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    r = np.hypot(xx + 0.5 - c, yy + 0.5 - c)
    R = big * 0.42
    h = np.sqrt(np.clip(1 - (r / R) ** 2, 0, 1)) * big * 0.18
    col = chrome(h, 170.0)
    a = np.clip((R - r) / 1.5 + 0.5, 0, 1) * 255
    im = Image.fromarray(np.dstack([np.clip(col, 0, 255), a]).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    for ang in (35, 125):
        u = math.radians(ang)
        d.line([(c - math.cos(u) * R * 0.6, c - math.sin(u) * R * 0.6), (c + math.cos(u) * R * 0.6, c + math.sin(u) * R * 0.6)],
               fill=(60, 60, 64, 255), width=int(big * 0.09))
    return downsample(im, size, size)


# ------------------------------------------------------------------------------------------------------------------
# Keys (ours, on the outboard and the EXP page): taupe-metal caps with sky-blue print, one orange lamp
# ------------------------------------------------------------------------------------------------------------------
def key_cap(w, h, text, on, lamp=None, size=17, momentary=False):
    """A rectangular push key: a dark bezel, a satin metal cap (pressed a little when on), its name printed on the cap,
    an optional lamp window lit in `lamp` colour when on."""
    bw, bh = w * SS, h * SS
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    sh = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([SS * 3, SS * 5, bw - SS * 2, bh - SS * 1], radius=SS * 8, fill=(0, 0, 0, 120))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(SS * 2.5)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, bw - SS * 3, bh - SS * 4], radius=SS * 8, fill=(40, 38, 34, 255))
    inset = SS * (4 if on and not momentary else 3)
    cap = linear(bw - SS * 3 - 2 * inset, bh - SS * 4 - 2 * inset,
                 (176, 170, 156) if not on or momentary else (150, 145, 132),
                 (132, 127, 114) if not on or momentary else (118, 113, 101), 90).convert("RGBA")
    m = Image.new("L", cap.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, cap.width - 1, cap.height - 1], radius=SS * 6, fill=255)
    im.paste(cap, (inset, inset), m)
    d = ImageDraw.Draw(im)
    d.line([(inset + SS * 6, inset + SS), (bw - SS * 3 - inset - SS * 6, inset + SS)], fill=(236, 232, 220, 140), width=SS)
    f = jura(size * SS)
    tx = (bw - SS * 3) / 2
    if lamp:
        lx, ly, lr = inset + SS * 13, (bh - SS * 4) / 2, SS * 5.5
        if on:
            g = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
            ImageDraw.Draw(g).ellipse([lx - lr * 2.4, ly - lr * 2.4, lx + lr * 2.4, ly + lr * 2.4], fill=rgba(lamp, 150))
            im = Image.alpha_composite(im, g.filter(ImageFilter.GaussianBlur(SS * 3)))
            d = ImageDraw.Draw(im)
        d.ellipse([lx - lr - SS, ly - lr - SS, lx + lr + SS, ly + lr + SS], fill=(36, 32, 28, 255))
        d.ellipse([lx - lr, ly - lr, lx + lr, ly + lr], fill=rgba(mix(lamp, (255, 240, 200), 0.35) if on else mix(lamp, (30, 26, 22), 0.75)))
        tx = lx + lr + SS * 6 + (bw - SS * 3 - inset - (lx + lr + SS * 6)) / 2
    tracked(d, (tx, (bh - SS * 4) / 2 + SS * 0.5), text, f, rgba(INK_DARK), track=SS * 1.6)
    return downsample(im, w, h)


def capture_button(size):
    """CAPTURE: a round chrome push button in a dark ring, drawn the same in both states (each touch fires)."""
    big = size * SS
    c = big / 2
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    r = np.hypot(xx + 0.5 - c, yy + 0.5 - c)
    R = big * 0.40
    ring = r < big * 0.47
    h = np.where(r < R, 0.10 * big + 0.10 * big * np.sqrt(np.clip(1 - (r / R) ** 2, 0, 1)), 0.06 * big)
    h = blur_arr(h / big, 1.0) * big
    col = chrome(h, 196.0)
    col = np.where((r >= R)[..., None], np.zeros_like(col) + 36, col)
    a = np.clip((big * 0.47 - r) / 1.5 + 0.5, 0, 1) * 255
    im = Image.fromarray(np.dstack([np.clip(col, 0, 255), a]).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    d.ellipse([c - R, c - R, c + R, c + R], outline=(70, 68, 64, 255), width=SS)
    d.ellipse([c - big * 0.47, c - big * 0.47, c + big * 0.47, c + big * 0.47], outline=rgba(ORANGE), width=int(SS * 2.2))
    _ = ring
    return downsample(im, size, size)


def seg_key(text, on):
    """One segment of the FILTER switch: dark when off, a lit sky-blue window when on."""
    w, h = SEG_W, SEG_H
    bw, bh = w * SS, h * SS
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=SS * 6, fill=(40, 38, 34, 255))
    if on:
        g = linear(bw - SS * 6, bh - SS * 6, mix(BLUE, (255, 255, 255), 0.35), BLUE, 90).convert("RGBA")
        m = Image.new("L", g.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, g.width - 1, g.height - 1], radius=SS * 4, fill=255)
        im.paste(g, (SS * 3, SS * 3), m)
        col = INK_DARK
    else:
        d.rounded_rectangle([SS * 3, SS * 3, bw - SS * 3, bh - SS * 3], radius=SS * 4, fill=(62, 58, 52, 255))
        col = BLUE
    d = ImageDraw.Draw(im)
    tracked(d, (bw / 2, bh / 2), text, jura(17 * SS), rgba(col), track=SS * 1.2)
    return downsample(im, w, h)


def treadle_strip():
    """The expression treadle seen from the side: a black rubber-topped plate hinged at the heel on a dark base; the
    toe goes down as Expression goes up."""
    w, h, n = TREADLE_W, TREADLE_H, TREADLE_FR
    strip = Image.new("RGBA", (w, h * n), (0, 0, 0, 0))
    for fi in range(n):
        v = fi / (n - 1)
        big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        bx0, by = 12 * SS, (h - 20) * SS
        # base
        d.rounded_rectangle([bx0, by - 22 * SS, (w - 10) * SS, by], radius=SS * 6, fill=(44, 42, 38, 255))
        d.line([(bx0 + SS * 6, by - 21 * SS), ((w - 16) * SS, by - 21 * SS)], fill=(110, 106, 96, 255), width=SS)
        d.rounded_rectangle([bx0 + 6 * SS, by, bx0 + 26 * SS, by + 8 * SS], radius=SS * 2, fill=(20, 20, 20, 255))
        d.rounded_rectangle([(w - 40) * SS, by, (w - 20) * SS, by + 8 * SS], radius=SS * 2, fill=(20, 20, 20, 255))
        # plate: hinge at the heel (left), angle from 16 deg (toe up) to -1 deg (toe down)
        ang = math.radians(16 - 17 * v)
        hx, hy = bx0 + 8 * SS, by - 24 * SS
        L = (w - 30) * SS
        ux, uy = math.cos(ang), -math.sin(ang)
        nx, ny = -uy, ux
        th = 14 * SS
        poly = [(hx, hy), (hx + ux * L, hy + uy * L), (hx + ux * L - nx * th, hy + uy * L - ny * th), (hx - nx * th, hy - ny * th)]
        d.polygon(poly, fill=(58, 56, 52, 255))
        top = [(hx - nx * th, hy - ny * th), (hx + ux * L - nx * th, hy + uy * L - ny * th),
               (hx + ux * L - nx * (th + 6 * SS), hy + uy * L - ny * (th + 6 * SS)), (hx - nx * (th + 6 * SS), hy - ny * (th + 6 * SS))]
        d.polygon(top, fill=(24, 24, 26, 255))
        for k in range(1, 12):                                 # rubber ribs
            t = k / 12
            px, py = hx + ux * L * t - nx * (th + 6 * SS), hy + uy * L * t - ny * (th + 6 * SS)
            d.line([(px, py), (px + nx * 4 * SS, py + ny * 4 * SS)], fill=(60, 60, 62, 255), width=SS)
        d.line([(hx - nx * th, hy - ny * th), (hx + ux * L - nx * th, hy + uy * L - ny * th)], fill=(130, 126, 116, 255), width=SS)
        d.ellipse([hx - 7 * SS, hy - 7 * SS, hx + 7 * SS, hy + 7 * SS], fill=(150, 146, 136, 255), outline=(60, 58, 54, 255), width=SS)
        # the toe's travel arc, faint, and the value as an orange tick at the toe
        tx, ty = hx + ux * L, hy + uy * L
        d.ellipse([tx - 4 * SS, ty - 4 * SS, tx + 4 * SS, ty + 4 * SS], fill=rgba(ORANGE))
        strip.paste(downsample(big, w, h), (0, fi * h))
    return strip


# ------------------------------------------------------------------------------------------------------------------
# The face: metal, grain field, fox skull, lettering
# ------------------------------------------------------------------------------------------------------------------
def rr_mask(w, h, r, k=1):
    m = Image.new("L", (w * k, h * k), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=r * k, fill=255)
    return m


def flake_metal(w, h, base, seed, flake=0.010, grain=4.0):
    """Metallic paint with a fine flake: small bright and dark specks on a slightly mottled base."""
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w, 3), np.float32) + np.array(base, np.float32)
    mott = rng.normal(0, 1, (h // 8 + 2, w // 8 + 2)).astype(np.float32)
    mott = np.asarray(Image.fromarray(np.clip(mott * 40 + 128, 0, 255).astype(np.uint8), "L").resize((w, h), Image.BICUBIC),
                      np.float32) / 40 - 3.2
    a += mott[..., None] * 1.6
    a += rng.normal(0, grain, (h, w))[..., None]
    sp = rng.random((h, w))
    bright = sp < flake
    dark = (sp > 1 - flake * 0.6)
    a[bright] = a[bright] * 0.35 + np.array(FLAKE, np.float32) * 0.65
    a[dark] *= 0.86
    return a


def fox_skull_paths():
    """The fox skull in sky-blue line art (screen px): ears where the maker's horns were, cheek tufts at eye level,
    the snout narrowing to a tooth-grin over the stomp, the jaw running down past the nut. Returns
    (outline polylines, inner polylines, fill polygon of the skull, hole polygons that keep their grain)."""
    cx = SKULL_X

    def mirror(ptsr):
        return [(2 * cx - x, y) for x, y in ptsr]

    right = [(cx, 338), (cx + 22, 333), (cx + 44, 340), (cx + 84, 300), (cx + 98, 342), (cx + 108, 384),
             (cx + 110, 414), (cx + 104, 430), (cx + 116, 446), (cx + 96, 460), (cx + 84, 482), (cx + 64, 500),
             (cx + 54, 512), (cx + 50, 540), (cx + 52, 602)]
    left = mirror(right)
    outline = [right, left]
    # inner ear contours
    ear_r = [(cx + 52, 344), (cx + 80, 314), (cx + 90, 346)]
    inner = [ear_r, mirror(ear_r)]
    # brow ridge over the eyes and the snout bridge
    brow_r = [(cx + 8, 420), (cx + 34, 426), (cx + 62, 420)]
    inner += [brow_r, mirror(brow_r)]
    bridge_r = [(cx + 14, 452), (cx + 12, 466), (cx + 10, 470)]
    inner += [bridge_r, mirror(bridge_r)]
    fill = left[::-1][:-1] + right[1:]          # goes round: bottom-left up to the crown, down to bottom-right
    fill = [(2 * cx - x, y) for x, y in reversed(right)] + right
    fill = mirror(right)[::-1] + right
    holes = []
    eye_r = [(cx + 12, 452), (cx + 22, 434), (cx + 44, 428), (cx + 68, 432), (cx + 64, 452), (cx + 44, 464), (cx + 22, 462)]
    holes.append(eye_r)
    holes.append(mirror(eye_r))
    nose = [(cx - 15, 474), (cx, 470), (cx + 15, 474), (cx + 8, 486), (cx, 490), (cx - 8, 486)]
    holes.append(nose)
    return outline, inner, fill, holes


def smooth(points, n=8):
    """Catmull-Rom through the points (open)."""
    if len(points) < 3:
        return points
    out = []
    pts_ = [points[0]] + list(points) + [points[-1]]
    for i in range(1, len(pts_) - 2):
        p0, p1, p2, p3 = pts_[i - 1], pts_[i], pts_[i + 1], pts_[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 +
                                    (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in range(2)))
    out.append(points[-1])
    return out


def smooth_closed(points, n=8):
    pts_ = list(points) + list(points[:3])
    return smooth(pts_, n)[n: n * (len(points) + 1)]


def grin(cx, cy, r):
    """The tooth-grin over the stomp: a lip arc and teeth hanging from it, two fangs at the ends."""
    lines, teeth = [], []
    a0, a1 = 206, 334
    lip = [(cx + math.cos(math.radians(a)) * r, cy + math.sin(math.radians(a)) * r) for a in np.linspace(a0, a1, 40)]
    lines.append(lip)
    n = 9
    for k in range(n):
        a = math.radians(a0 + 10 + (a1 - a0 - 20) * k / (n - 1))
        ux, uy = math.cos(a), math.sin(a)
        fang = k in (0, n - 1)
        L = 11 if fang else 7
        wdt = 4.2 if fang else 3.2
        px, py = cx + ux * r, cy + uy * r
        tx, ty = -uy, ux
        tip = (px - ux * L, py - uy * L)
        teeth.append([(px + tx * wdt, py + ty * wdt), (tip[0] + tx * 1.2, tip[1] + ty * 1.2), (tip[0] - tx * 1.2, tip[1] - ty * 1.2),
                      (px - tx * wdt, py - ty * wdt)])
    return lines, teeth


def grain_field(k, holes=None):
    """The spin: the maker's wavy rows of orange marks become grains along record grooves. A spiral lattice of little
    four-point marks around a record label hidden under the title, each mark sized by a wavy groove band and by the
    face's density (sparser top left, merging into a vein network low down). holes: an L mask (1x) of the skull's
    eye sockets and nose, filled densely. Returns an L mask at k x."""
    ox, oy = 196.0, 372.0
    lam, ds = 10.5, 10.5
    m = Image.new("L", (W_FACE * k, HT * k), 0)
    d = ImageDraw.Draw(m)
    th, r = 0.0, 10.0
    x0, y0, x1, y1 = BORDER[0] + 3, BORDER[1] + 3, BORDER[2] - 3, BORDER[3] - 3       # the ink stays inside the border
    hol = np.asarray(holes, np.uint8) if holes is not None else None
    n = 0
    while r < 470:
        n += 1
        jx = 0.9 * math.sin(n * 12.9898)
        jy = 0.9 * math.sin(n * 78.233)
        x, y = ox + r * math.cos(th) + jx, oy + r * math.sin(th) + jy
        if x0 < x < x1 and y0 < y < y1 and not (x < CHANNEL_X + 4 and y > CHANNEL_Y - 4):
            fx = (x - PED_X0) / PED_W
            if y < 300:
                dens = 0.50 + 0.75 * fx + 0.12 * math.sin(y / 23.0)
            elif y < 410:
                dens = 0.80 + 0.15 * fx
            else:
                dens = 0.95 + 0.65 * min(1.0, (y - 410) / 150)
            g = 0.5 + 0.5 * math.sin(2 * math.pi * r / 46.0 + 1.5 * math.sin(3 * th + r / 55.0))
            s = dens * (0.30 + 0.85 * g) - 0.12
            if hol is not None and hol[int(y), int(x)] > 0:
                s = 1.35
            if s > 0.06:
                s = min(1.45, s)
                ang = th + math.pi / 2
                ux, uy = math.cos(ang), math.sin(ang)
                nx, ny = -uy, ux
                a = (1.6 + 3.4 * s) * k
                b = a * (0.70 + 0.30 * max(0.0, s - 0.6))
                wd = (1.8 + 2.2 * s) * k
                cxk, cyk = x * k, y * k
                d.line([(cxk - ux * a, cyk - uy * a), (cxk + ux * a, cyk + uy * a)], fill=255, width=max(1, int(wd)))
                d.line([(cxk - nx * b, cyk - ny * b), (cxk + nx * b, cyk + ny * b)], fill=255, width=max(1, int(wd * 0.9)))
                d.ellipse([cxk - wd * 0.7, cyk - wd * 0.7, cxk + wd * 0.7, cyk + wd * 0.7], fill=255)
        th += ds / r
        r = 10.0 + lam * th / (2 * math.pi)
    return m


W_FACE = 400            # the face canvas covers x 0..400 of the page


def draw_rot_text(layer, text, fnt, fill, center, angle, track, stroke=0):
    """Text rotated by `angle` degrees (counter-clockwise), centred on `center` (layer pixels)."""
    w = int(text_width(text, fnt, track) + fnt.size + stroke * len(text))
    t = Image.new("RGBA", (w, int(fnt.size * 1.6)), (0, 0, 0, 0))
    tracked(ImageDraw.Draw(t), (w / 2, t.height / 2), text, fnt, fill, track=track, stroke=stroke)
    t = t.rotate(angle, resample=Image.BICUBIC, expand=True)
    layer.alpha_composite(t, (int(center[0] - t.width / 2), int(center[1] - t.height / 2)))


def face_text_layer(k):
    """Every sky-blue print on the face (labels, legends, ticks, border, title, maker's mark, jack legends) on one RGBA
    layer at k x. Returns (layer, the title's own mask)."""
    lay = Image.new("RGBA", (W_FACE * k, HT * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    ink = rgba(BLUE)
    lw = int(2.6 * k)
    # border with the maker's-mark channel at the lower left
    x0, y0, x1, y1 = BORDER
    d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], radius=6 * k, outline=ink, width=lw)
    d.line([(x0 * k, CHANNEL_Y * k), ((CHANNEL_X - 8) * k, CHANNEL_Y * k)], fill=ink, width=lw)
    d.arc([((CHANNEL_X - 16) * k, CHANNEL_Y * k - lw // 2), (CHANNEL_X * k + lw // 2, (CHANNEL_Y + 16) * k)], 270, 360, fill=ink, width=lw)
    d.line([(CHANNEL_X * k, (CHANNEL_Y + 8) * k), (CHANNEL_X * k, y1 * k)], fill=ink, width=lw)
    # labels
    lab = jura(17 * k)
    mw = 72 * k
    for (cx, cy, t) in ((KX[0], LAB_Y[0], "SIZE"), (KX[1], LAB_Y[0], "DURATION"), (KX[2], LAB_Y[0] - 7, "PITCH"),
                        (KX[2], LAB_Y[0] + 9, "MODE"), (KX[0], LAB_Y[1], "PREAMP"), (KX[1], LAB_Y[1], "MIX"), (KX[2], LAB_Y[1], "THRESH")):
        left = cx == KX[0]                      # keep column A's names clear of the border line, as on the pedal
        fit_label(lay, ((cx + (5 if left else 0)) * k, cy * k), t, lab, ink, (62 if left else 72) * k, track=0.4 * k, stroke=0.8 * k)
    d = ImageDraw.Draw(lay)
    # scale legends and end ticks
    leg = jura(15 * k)

    def at(cx, cy, f, rad):
        a = frac_to_angle(f)
        return (cx + math.cos(a) * rad) * k, (cy + math.sin(a) * rad) * k

    for cx in (KX[0], KX[1]):
        cy = KY[0]
        for f in (0.0, 1.0):
            p0, p1 = at(cx, cy, f, 34), at(cx, cy, f, 39)
            d.line([p0, p1], fill=ink, width=int(2.2 * k))
        tracked(d, ((cx + 33) * k, (cy + 33) * k), "R", leg, ink, track=0, stroke=0.6 * k)
    for cx, cy in ((KX[0], KY[1]), (KX[1], KY[1]), (KX[2], KY[1])):
        for f in (0.0, 1.0):
            d.line([at(cx, cy, f, 34), at(cx, cy, f, 39)], fill=ink, width=int(2.2 * k))
    # Pitch Mode: ST, up, down, both, R at the five detents
    cx, cy = KX[2], KY[0]
    for i, f in enumerate((0.0, 0.25, 0.5, 0.75, 1.0)):
        px, py = at(cx, cy, f, 46)
        if i == 0:
            tracked(d, ((cx - 31) * k, (cy + 24) * k), "ST", leg, ink, track=0.2 * k, stroke=0.6 * k)
        elif i == 4:
            tracked(d, ((cx + 34) * k, (cy + 25) * k), "R", leg, ink, track=0, stroke=0.6 * k)
        else:
            px, py = at(cx, cy, {1: 0.32, 2: 0.5, 3: 0.67}[i], {1: 40, 2: 45, 3: 40}[i])
            arrows = {1: [(-1,)], 2: [(1,)], 3: [(-1,), (1,)]}[i]
            for j, (sgn,) in enumerate(arrows):
                ax = px + (j - (len(arrows) - 1) / 2) * 7 * k
                L = 6.5 * k
                tip = (ax, py + sgn * L)
                d.line([(ax, py - sgn * L), tip], fill=ink, width=int(2.0 * k))
                d.polygon([tip, (ax - 3.6 * k, tip[1] - sgn * 4.4 * k), (ax + 3.6 * k, tip[1] - sgn * 4.4 * k)], fill=ink)
    # Threshold: CC at the start, MAN TRIG past the end
    cx, cy = KX[2], KY[1]
    tracked(d, ((cx - 29) * k, (cy + 32) * k), "CC", leg, ink, track=0.2 * k, stroke=0.6 * k)
    mt = jura(15 * k)
    tracked(d, (306 * k, 311 * k), "MAN", mt, ink, track=0.8 * k, stroke=0.6 * k)
    tracked(d, (306 * k, 326 * k), "TRIG", mt, ink, track=0.8 * k, stroke=0.6 * k)
    # jack legends on the right edge (reading upwards) and the jack arrows on the border
    draw_rot_text(lay, "EXP/CV", jura(15 * k), ink, (324 * k, 370 * k), 90, 0.8 * k, stroke=0.6 * k)
    draw_rot_text(lay, "9VDC", jura(15 * k), ink, (324 * k, 524 * k), 90, 0.8 * k, stroke=0.6 * k)
    for (tx, ty, sgn) in ((x1, 318, -1), (x1, 446, -1), (x0, 446, 1)):
        d.polygon([(tx * k, (ty - 7) * k), (tx * k, (ty + 7) * k), ((tx + sgn * 10) * k, ty * k)], fill=ink)
    # the maker's mark channel: GREASYCRATEZ set vertically, reading down
    mk = jura(19 * k)
    draw_rot_text(lay, "GREASYCRATEZ", mk, ink, (((x0 + CHANNEL_X) / 2 + 1) * k, ((CHANNEL_Y + y1) / 2 + 3) * k), -90, 1.8 * k, stroke=0.8 * k)
    # the title: FOXHOLE in big square sky-blue caps
    title_mask = Image.new("L", lay.size, 0)
    tf = jura(64 * k)
    tmp = Image.new("L", (int(text_width("FOXHOLE", tf, 3 * k) + 40 * k), 100 * k), 0)
    tracked(ImageDraw.Draw(tmp), (tmp.width / 2, tmp.height / 2), "FOXHOLE", tf, 255, track=3 * k)
    bb_ = tmp.getbbox()
    tmp = tmp.crop(bb_)
    tw, th = 232 * k, 42 * k          # 7 letters at the old 8-letter title's letter width
    tmp = tmp.resize((tw, th), Image.LANCZOS)
    tx, ty = int((SKULL_X - 6) * k - tw / 2), int(370 * k - th / 2)
    title_mask.paste(tmp, (tx, ty))
    title_mask = title_mask.filter(ImageFilter.MaxFilter(7))          # the real title's strokes are heavier
    edge = title_mask.filter(ImageFilter.MaxFilter(3))
    tl = Image.new("RGBA", lay.size, rgba(mix(BLUE, INK_DARK, 0.45)))
    tl.putalpha(edge)
    lay = Image.alpha_composite(lay, tl)
    tl2 = Image.new("RGBA", lay.size, rgba(mix(BLUE, (255, 255, 255), 0.10)))
    tl2.putalpha(title_mask)
    lay = Image.alpha_composite(lay, tl2)
    return lay, title_mask


def skull_layer(k):
    """The fox skull lines (RGBA, k x) and its fill / hole masks (L, k x)."""
    outline, inner, fill, holes = fox_skull_paths()
    lay = Image.new("RGBA", (W_FACE * k, HT * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    ink = rgba(BLUE)
    lw = int(2.6 * k)
    sc = lambda ps: [(x * k, y * k) for x, y in ps]
    for line in outline:
        d.line(sc(smooth(line)), fill=ink, width=lw, joint="curve")
    for line in inner:
        d.line(sc(smooth(line)), fill=ink, width=int(2.2 * k), joint="curve")
    for hl in holes:
        d.line(sc(smooth_closed(hl) + smooth_closed(hl)[:1]), fill=ink, width=lw, joint="curve")
    gl, teeth = grin(STOMP[0], STOMP[1], 56)
    for line in gl:
        d.line(sc(line), fill=ink, width=lw, joint="curve")
    for t in teeth:
        d.line(sc(t), fill=ink, width=int(2.0 * k), joint="curve")
    fm = Image.new("L", lay.size, 0)
    ImageDraw.Draw(fm).polygon(sc(smooth(fill)), fill=255)
    hm = Image.new("L", lay.size, 0)
    for hl in holes:
        ImageDraw.Draw(hm).polygon(sc(smooth_closed(hl)), fill=255)
    return lay, fm, hm


def draw_face(page):
    """The whole pedal at SS, composited onto the page (RGB)."""
    k = SS
    Wk, Hk = W_FACE * k, HT * k
    # body: rounded die-cast box, height from its blurred mask (a bevelled edge), flake metal albedo
    body = Image.new("L", (Wk, Hk), 0)
    ImageDraw.Draw(body).rounded_rectangle([PED_X0 * k, PED_Y0 * k, (PED_X0 + PED_W) * k, (PED_Y0 + PED_H) * k],
                                           radius=22 * k, fill=255)
    bm = np.asarray(body, np.float32) / 255
    hgt = blur_arr(bm, 5 * k) * 10 * k
    alb = flake_metal(Wk, Hk, METAL, 74)
    # the grain field (orange ink), knocked out of the skull (except its holes) and around the print
    skl, fm, hm = skull_layer(k)
    field = np.asarray(grain_field(k, hm.resize((W_FACE, HT), Image.BILINEAR)), np.float32) / 255
    fmask = np.asarray(fm, np.float32) / 255
    hmask = np.asarray(hm, np.float32) / 255
    prints, title_mask = face_text_layer(k)
    pa = np.asarray(prints, np.float32)[..., 3] / 255
    keep = blur_arr(np.asarray(Image.fromarray((pa * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(int(5 * k) | 1)), np.float32) / 255, 1.5 * k)
    tm = np.asarray(title_mask, np.float32) / 255
    keep_t = blur_arr(np.asarray(Image.fromarray((tm * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(int(9 * k) | 1)), np.float32) / 255, 3 * k)
    # the knobs, LEDs, stomp and slots also keep a little metal round them
    hw = np.zeros((Hk, Wk), np.float32)
    hwm = Image.new("L", (Wk, Hk), 0)
    hd = ImageDraw.Draw(hwm)
    for cx in KX:
        for cy in KY:
            hd.ellipse([(cx - 36) * k, (cy - 36) * k, (cx + 36) * k, (cy + 36) * k], fill=255)
    for (lx, ly) in (CLIP_LED, EYE_LED):
        hd.ellipse([(lx - 10) * k, (ly - 10) * k, (lx + 10) * k, (ly + 10) * k], fill=255)
    hd.regular_polygon((STOMP[0] * k, STOMP[1] * k, (NUT / 2 + 5) * k), 6, rotation=0, fill=255)
    for cx, sy in ((x, SLOT_Y[r]) for r in (0, 1) for x in KX):
        hd.rounded_rectangle([(cx - SLOT_W / 2 - 3) * k, (sy - 3) * k, (cx + SLOT_W / 2 + 3) * k, (sy + VAL_H + 3) * k], radius=8 * k, fill=255)
    hw = blur_arr(np.asarray(hwm, np.float32) / 255, 1.2 * k)
    ink_a = field * (1 - fmask * (1 - hmask)) * (1 - np.maximum(keep, keep_t)) * (1 - hw) * bm * 0.96
    alb = alb * (1 - ink_a[..., None]) + np.array(ORANGE, np.float32) * ink_a[..., None]
    rgb = lit(hgt, alb, amb=0.62, diff=0.48, spec=0.10, shin=20.0)
    # the edge: a faint dark outline and a highlight along the top left
    face = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), bm * 255]).astype(np.uint8), "RGBA")
    sh = Image.new("RGBA", (Wk, Hk), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([(PED_X0 + 3) * k, (PED_Y0 + 7) * k, (PED_X0 + PED_W + 3) * k, (PED_Y0 + PED_H + 5) * k],
                                         radius=22 * k, fill=(0, 0, 0, 170))
    canvas = Image.new("RGBA", (Wk, Hk), (0, 0, 0, 0))
    canvas = Image.alpha_composite(canvas, sh.filter(ImageFilter.GaussianBlur(8 * k)))
    # jacks (behind the box)
    jk = jack(26, 44)
    jl = jk.transpose(Image.FLIP_LEFT_RIGHT)
    for (jx, jy, img) in ((PED_X0 + PED_W - 4, 304, jk), (PED_X0 + PED_W - 4, 430, jk), (PED_X0 - 22, 430, jl)):
        canvas.alpha_composite(img.resize((img.width * k, img.height * k), Image.LANCZOS), (jx * k, (jy - 22) * k))
    canvas = Image.alpha_composite(canvas, face)
    ol = Image.new("RGBA", (Wk, Hk), (0, 0, 0, 0))
    od = ImageDraw.Draw(ol)
    od.rounded_rectangle([PED_X0 * k, PED_Y0 * k, (PED_X0 + PED_W) * k, (PED_Y0 + PED_H) * k], radius=22 * k,
                         outline=(70, 66, 58, 220), width=int(1.4 * k))
    od.arc([(PED_X0 + 2) * k, (PED_Y0 + 2) * k, (PED_X0 + 46) * k, (PED_Y0 + 46) * k], 180, 270, fill=(236, 230, 214, 120), width=int(1.4 * k))
    od.line([((PED_X0 + 24) * k, (PED_Y0 + 2) * k), ((PED_X0 + PED_W - 24) * k, (PED_Y0 + 2) * k)], fill=(236, 230, 214, 90), width=int(1.2 * k))
    canvas = Image.alpha_composite(canvas, ol)
    # print: skull first, the print over it (the title knocks the skull lines out under itself)
    sk = np.asarray(skl, np.float32)
    sk[..., 3] *= (1 - keep_t)
    canvas = Image.alpha_composite(canvas, Image.fromarray(sk.astype(np.uint8), "RGBA"))
    canvas = Image.alpha_composite(canvas, prints)
    # engraved value slots
    sl = Image.new("RGBA", (Wk, Hk), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sl)
    for r in (0, 1):
        for cx in KX:
            x0, y0 = (cx - SLOT_W / 2) * k, SLOT_Y[r] * k
            x1, y1 = (cx + SLOT_W / 2) * k, (SLOT_Y[r] + VAL_H) * k
            sd.rounded_rectangle([x0, y0, x1, y1], radius=VAL_H * k / 2, fill=rgba(SLOT_FILL, 235))
            sd.rounded_rectangle([x0, y0, x1, y1], radius=VAL_H * k / 2, outline=(36, 34, 30, 200), width=int(1.2 * k))
            sd.arc([x0 + 2 * k, y0 + 1 * k, x1 - 2 * k, y1 + 1 * k], 20, 160, fill=(214, 208, 192, 150), width=int(1.0 * k))
    canvas = Image.alpha_composite(canvas, sl)
    small = downsample(canvas, W_FACE, HT)
    comp(page, small, (0, 0))


# ------------------------------------------------------------------------------------------------------------------
# Plates (the outboard panel and the EXP page): the pedal's taupe metal, calmer, with sky-blue print
# ------------------------------------------------------------------------------------------------------------------
def plate(page, x, y, w, h, seed, base=(136, 130, 117)):
    k = 2
    sh = Image.new("RGBA", page.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x + 4, y + 8, x + w + 4, y + h + 6], radius=18, fill=(0, 0, 0, 150))
    comp(page, sh.filter(ImageFilter.GaussianBlur(9)))
    bm = np.asarray(rr_mask(w, h, 18, k), np.float32) / 255
    hgt = blur_arr(bm, 4 * k) * 8 * k
    alb = flake_metal(w * k, h * k, base, seed, flake=0.006, grain=3.0)
    rgb = lit(hgt, alb, amb=0.62, diff=0.48, spec=0.08, shin=20.0)
    im = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), bm * 255]).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=18 * k, outline=(70, 66, 58, 220), width=k + 1)
    comp(page, downsample(im, w, h), (x, y))
    sc = screw(18)
    for (sx, sy) in ((x + 14, y + 14), (x + w - 32, y + 14), (x + 14, y + h - 32), (x + w - 32, y + h - 32)):
        comp(page, sc, (sx, sy))


def slot(page, cx, y, w, h=VAL_H, fill=SLOT_FILL):
    k = SS
    im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=h * k / 2, fill=rgba(fill, 240), outline=(36, 34, 30, 210), width=int(1.2 * k))
    d.arc([2 * k, 1 * k, w * k - 2 * k, h * k + k], 20, 160, fill=(214, 208, 192, 150), width=k)
    comp(page, downsample(im, w, h), (int(cx - w / 2), int(y)))


def ticks(d, cx, cy, rad, fracs, col, width=2, ln=5):
    for f in fracs:
        a = frac_to_angle(f)
        d.line([(cx + math.cos(a) * rad, cy + math.sin(a) * rad), (cx + math.cos(a) * (rad + ln), cy + math.sin(a) * (rad + ln))],
               fill=col, width=width)


def grain_corner(page, ox, oy, rmin, rmax, box, alpha=200):
    """A quarter of the face's groove-grain record, as a calm signature motif on our plates."""
    k = 2
    x0, y0, x1, y1 = box
    lay = Image.new("RGBA", ((x1 - x0) * k, (y1 - y0) * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    th, r, lam, ds = 0.0, rmin, 8.0, 8.0
    while r < rmax:
        x, y = ox + r * math.cos(th), oy + r * math.sin(th)
        if x0 + 6 < x < x1 - 6 and y0 + 6 < y < y1 - 6:
            g = 0.5 + 0.5 * math.sin(2 * math.pi * r / 46.0 + 1.5 * math.sin(3 * th + r / 55.0))
            fade = min(1.0, (r - rmin) / 40) * min(1.0, (rmax - r) / 60)
            s = (0.15 + 0.85 * g) * fade - 0.12
            if s > 0.05:
                ang = th + math.pi / 2
                ux, uy = math.cos(ang), math.sin(ang)
                a = (1.0 + 4.0 * s) * k
                wd = max(1, int((0.8 + 1.4 * s) * k))
                px, py = (x - x0) * k, (y - y0) * k
                d.line([(px - ux * a, py - uy * a), (px + ux * a, py + uy * a)], fill=rgba(ORANGE, alpha), width=wd)
                d.line([(px + uy * a * 0.55, py - ux * a * 0.55), (px - uy * a * 0.55, py + ux * a * 0.55)], fill=rgba(ORANGE, alpha), width=wd)
        th += ds / r
        r = rmin + lam * th / (2 * math.pi)
    comp(page, downsample(lay, x1 - x0, y1 - y0), (x0, y0))


def draw_outboard(page):
    plate(page, OB_X, OB_Y, OB_W, OB_H, 21)
    grain_corner(page, OB_X + OB_W - 30, OB_Y + OB_H - 20, 60, 330, (OB_X + OB_W - 200, OB_Y + OB_H - 300, OB_X + OB_W - 2, OB_Y + OB_H - 2), 170)
    d = ImageDraw.Draw(page, "RGBA")
    ink, soft = rgba(BLUE), rgba(mix(BLUE, METAL, 0.30))
    # header: OURS (the one orange accent) and the line that says so
    d.rounded_rectangle([OB_X + 40, 22, OB_X + 104, 46], radius=12, fill=rgba(ORANGE))
    tracked(d, (OB_X + 72, 34), "OURS", jura(17), rgba(INK_DARK), track=2)
    tracked(d, (OB_X + 118, 34), "THIS BOX IS OURS, NOT ON THE PEDAL", jura(16), ink, track=2.0, anchor="lm")
    d.line([(OB_X + 28, 54), (OB_X + OB_W - 28, 54)], fill=rgba(BLUE, 90), width=1)
    # column D: names above, ticks, slots
    names = ("GRAIN", "REVERSE", "SPREAD", "EXPRESSION")
    for top, nm in zip(D_TOP, names):
        fit_label(page, (DX, top + 11), nm, jura(16), ink, 92, track=1.2)
        cy = top + LABEL_PAD + OBK // 2
        ticks(d, DX, cy, 32, (0.0, 0.5, 1.0), ink, 2, 5)
        slot(page, DX, top + LABEL_PAD + OBK + 6, 74)
    # the PERFORM keys and LEVEL
    tracked(d, (KEY_HOLD[0], 92), "PERFORM", jura(16), soft, track=2.4, anchor="lm")
    tracked(d, (CAPTURE[0], CAPTURE[1] + CAPTURE[2] // 2 + 16), "CAPTURE", jura(16), ink, track=1.6)
    tracked(d, (KEY_HOLD[0], KEY_HOLD[1] + KEY_HOLD[3] + 16), "keeps the playing repeat", font(FONT_MED, 15), soft, track=0.4, anchor="lm")
    tracked(d, (TRAILS_XY[0], TRAILS_XY[1] + KEY_SMALL[1] + 16), "repeat rings on", font(FONT_MED, 15), soft, track=0.4, anchor="lm")
    tracked(d, (TRAILS_XY[0], TRAILS_XY[1] + KEY_SMALL[1] + 34), "after bypass", font(FONT_MED, 15), soft, track=0.4, anchor="lm")
    tracked(d, (SYNC_XY[0], SYNC_XY[1] + KEY_SMALL[1] + 16), "size + duration", font(FONT_MED, 15), soft, track=0.4, anchor="lm")
    tracked(d, (SYNC_XY[0], SYNC_XY[1] + KEY_SMALL[1] + 34), "to the MPC tempo", font(FONT_MED, 15), soft, track=0.4, anchor="lm")
    lx, ltop = LEVEL_XY
    fit_label(page, (lx, ltop + 11), "LEVEL", jura(16), ink, 92, track=1.2)
    ticks(d, lx, ltop + LABEL_PAD + OBK // 2, 32, (0.0, 0.5, 1.0), ink, 2, 5)
    slot(page, lx, ltop + LABEL_PAD + OBK + 6, 74)
    # how it works, in plain words
    body = font(FONT_MED, 17)
    lines = ("THRESH turns the pedal's capture: CC grabs a new grain at",
             "the end of every DURATION, the middle waits for a note",
             "louder than the threshold, MAN TRIG fires on each stomp.",
             "GRAIN is the crossfade: 2 % stutters, 50 % washes.",
             "REVERSE is the chance a repeat plays backwards.")
    for i, t in enumerate(lines):
        d.text((KEY_HOLD[0], 420 + i * 25), t, font=body, fill=rgba(mix(BLUE, (255, 255, 255), 0.15)))
    # signature
    gc_mark.stamp(page, KEY_HOLD[0], 560, MARK_W, rgba(mix(BLUE, METAL, 0.12), 235))   # the Greasy.wtf mark
    tracked(d, (KEY_HOLD[0] + 186, 585), "CRATE-DUG FILTH  •  MADE FOR MPC", font(FONT_SEMI, 15), soft, track=1.6, anchor="lm")


def draw_pedal_tab():
    im = linear(W, HT, BG_TOP, BG_BOT, 90)
    draw_face(im)
    draw_outboard(im)
    return im


def draw_exp_tab():
    im = linear(W, HT, BG_TOP, BG_BOT, 90)
    plate(im, 6, 6, W - 12, HT - 12, 33)
    grain_corner(im, W - 40, HT - 30, 60, 360, (W - 190, HT - 280, W - 8, HT - 8), 160)
    d = ImageDraw.Draw(im, "RGBA")
    ink, soft = rgba(BLUE), rgba(mix(BLUE, METAL, 0.30))
    tracked(d, (40, 34), "EXP / CV", jura(19), ink, track=2.4, anchor="lm")
    tracked(d, (150, 34), "THE PEDAL'S HIDDEN ASSIGNMENT, MADE VISIBLE", jura(16), soft, track=1.8, anchor="lm")
    d.line([(34, 54), (W - 34, 54)], fill=rgba(BLUE, 90), width=1)
    # A: the treadle
    tracked(d, (EA_X, E_TOP[0] + 11), "EXPRESSION", jura(16), ink, track=1.4)
    ty = E_TOP[0] + LABEL_PAD + 40
    tracked(d, (EA_X - TREADLE_W // 2 + 18, ty + TREADLE_H + 6), "HEEL", jura(15), soft, track=1.4)
    tracked(d, (EA_X + TREADLE_W // 2 - 26, ty + TREADLE_H + 6), "TOE", jura(15), soft, track=1.4)
    slot(im, EA_X, ty + TREADLE_H + 24, 74)
    # B: the four depth knobs, bipolar: a centre detent, - and + at the ends
    for top, nm in zip(E_TOP, ("EXP SIZE", "EXP DURATION", "EXP PITCH", "EXP THRESH")):
        fit_label(im, (EB_X, top + 11), nm, jura(16), ink, 100, track=1.2)
        cy = top + LABEL_PAD + OBK // 2
        ticks(d, EB_X, cy, 30, (0.5,), ink, 3, 6)
        ticks(d, EB_X, cy, 32, (0.0, 1.0), ink, 2, 5)
        for f, t in ((0.0, "-"), (1.0, "+")):
            a = frac_to_angle(f)
            tracked(d, (EB_X + math.cos(a) * 44, cy + math.sin(a) * 44), t, jura(18), ink, track=0)
        slot(im, EB_X, top + LABEL_PAD + OBK + 6, 74)
    # C: filter type, tone, reso
    for top, nm in zip(E_TOP[1:3], ("TONE", "RESO")):
        fit_label(im, (EC_X, top + 11), nm, jura(16), ink, 100, track=1.2)
        cy = top + LABEL_PAD + OBK // 2
        ticks(d, EC_X, cy, 32, (0.0, 0.5, 1.0), ink, 2, 5)
        slot(im, EC_X, top + LABEL_PAD + OBK + 6, 74)
    tracked(d, (EC_X, E_TOP[0] + LABEL_PAD + SEG_H + 16), "FILTER", jura(16), ink, track=1.4)
    tracked(d, (EC_X, E_TOP[0] + LABEL_PAD + SEG_H + 35), "on the repeats only", font(FONT_MED, 15), soft, track=0.4)
    # the explanation
    body = font(FONT_MED, 17)
    x0 = 900
    lines = ("On the pedal you hold the stomp and turn",
             "a knob to point the EXP/CV jack at it.",
             "Here each target has its own depth knob:",
             "",
             "noon = not assigned",
             "right of noon = the pedal sweeps it up",
             "left of noon = the pedal sweeps it down",
             "",
             "Rock the treadle (or a Q-Link) to sweep.")
    for i, t in enumerate(lines):
        d.text((x0, 84 + i * 26), t, font=body, fill=rgba(mix(BLUE, (255, 255, 255), 0.15)))
    gc_mark.stamp(im, x0, 560, MARK_W, rgba(mix(BLUE, METAL, 0.12), 235))              # the Greasy.wtf mark
    return im


# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
def pedal_widgets():
    wg = []
    face = (("Size", 0, 0, "knob_face.png", 127), ("Duration", 1, 0, "knob_face.png", 127), ("Pitch Mode", 2, 0, "knob_pitch.png", 5),
            ("Preamp", 0, 1, "knob_face.png", 127), ("Mix", 1, 1, "knob_face.png", 127), ("Threshold", 2, 1, "knob_face.png", 127))
    for p, c, r, strip, fr in face:
        wg.append(dict(kind="knob", param=p, cx=KX[c], cy=KY[r], size=KNOB, strip=strip, frames=fr, top=TOP_PAD if r == 0 else 0,
                       gap=SLOT_Y[r] - (KY[r] + KNOB // 2), cw=CELL_W, pw=SLOT_W, vcol=BLUE_HI, col="ABC"[c]))
    wg.append(dict(kind="led", param="Preamp", cx=CLIP_LED[0], cy=CLIP_LED[1], size=LED, strip="led_clip.png", frames=127, col=""))
    wg.append(dict(kind="led", param="Stomp", cx=EYE_LED[0], cy=EYE_LED[1], size=LED, strip="led_eye.png", frames=2, col=""))
    s = NUT + 14
    wg.append(dict(kind="key", param="Stomp", x=STOMP[0] - s // 2, y=STOMP[1] - s // 2, w=s, h=s, img="stomp", col=""))
    for r, p in enumerate(("Grain", "Reverse", "Spread", "Expression")):
        wg.append(dict(kind="knob", param=p, cx=DX, cy=D_TOP[r] + LABEL_PAD + OBK // 2, size=OBK, strip="knob_ob.png", frames=127,
                       top=LABEL_PAD, gap=6, cw=88, pw=74, vcol=BLUE_HI, col="D"))
    wg.append(dict(kind="key", param="Hold", x=KEY_HOLD[0], y=KEY_HOLD[1], w=KEY_HOLD[2], h=KEY_HOLD[3], img="key_hold", col=""))
    cs = CAPTURE[2]
    wg.append(dict(kind="key", param="Capture", x=CAPTURE[0] - cs // 2, y=CAPTURE[1] - cs // 2, w=cs, h=cs, img="capture", col=""))
    wg.append(dict(kind="key", param="Trails", x=TRAILS_XY[0], y=TRAILS_XY[1], w=KEY_SMALL[0], h=KEY_SMALL[1], img="key_trails", col=""))
    wg.append(dict(kind="key", param="Sync", x=SYNC_XY[0], y=SYNC_XY[1], w=KEY_SMALL[0], h=KEY_SMALL[1], img="key_sync", col=""))
    lx, ltop = LEVEL_XY
    wg.append(dict(kind="knob", param="Level", cx=lx, cy=ltop + LABEL_PAD + OBK // 2, size=OBK, strip="knob_ob.png", frames=127,
                   top=LABEL_PAD, gap=6, cw=88, pw=74, vcol=BLUE_HI, col="", qlink=False))
    return wg


def exp_widgets():
    wg = []
    ty = E_TOP[0] + LABEL_PAD + 40
    wg.append(dict(kind="knob", param="Expression", cx=EA_X, cy=ty + TREADLE_H // 2, size=TREADLE_W, hsize=TREADLE_H,
                   strip="treadle.png", frames=TREADLE_FR, top=LABEL_PAD + 40, gap=24, cw=TREADLE_W + 10, pw=74, vcol=BLUE_HI, col="A"))
    for r, p in enumerate(("Exp Size", "Exp Duration", "Exp Pitch", "Exp Thresh")):
        wg.append(dict(kind="knob", param=p, cx=EB_X, cy=E_TOP[r] + LABEL_PAD + OBK // 2, size=OBK, strip="knob_exp.png", frames=127,
                       top=LABEL_PAD, gap=6, cw=104, pw=74, vcol=BLUE_HI, col="B", bipolar=True))
    sw = 4 * SEG_W + 3 * SEG_GAP
    for i, t in enumerate(CHOICES["Filter"]):
        wg.append(dict(kind="seg", param="Filter", idx=i, n=4, x=EC_X - sw // 2 + i * (SEG_W + SEG_GAP), y=E_TOP[0] + LABEL_PAD,
                       w=SEG_W, h=SEG_H, img="seg_filter_%d" % i, text=t.upper(), col="C"))
    for r, p in ((1, "Tone"), (2, "Reso")):
        wg.append(dict(kind="knob", param=p, cx=EC_X, cy=E_TOP[r] + LABEL_PAD + OBK // 2, size=OBK, strip="knob_ob.png", frames=127,
                       top=LABEL_PAD, gap=6, cw=104, pw=74, vcol=BLUE_HI, col="C"))
    return wg


FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def knob_dims(wd):
    kh = wd.get("hsize", wd["size"])
    return wd["cw"], wd["top"] + kh + wd["gap"] + VAL_H, kh


def cell_name(wd):
    return "cell_%s_%d_%d_%d_%d_%s%s" % (wd["strip"].split(".")[0], wd["cw"], wd["top"], wd["gap"], wd["pw"],
                                          "b" if wd.get("bipolar") else "u", "q" if wd.get("qlink", True) else "t")


def knob_cell_def(wd):
    """Knob + value readout. The cell is the knob (with the room its printed legends need above it) and its value slot
    below; the names and scales are in the background."""
    w, h, kh = knob_dims(wd)
    kx = (w - wd["size"]) // 2
    pw = wd["pw"]
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], wd["frames"]), "%d %d %d %d" % (kx, wd["top"], wd["size"], kh),
                      "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(wd["vcol"]), 15.0),
                      "%d %d %d %d" % ((w - pw) // 2, wd["top"] + kh + wd["gap"], pw, VAL_H), "No", "Show", "Always")]
    ov = "knob overlay bi" if wd.get("bipolar") else "knob overlay"
    return component_definition(acts(ov, qlink=wd.get("qlink", True)), children, "00000000"), w, h


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        w, h, kh = knob_dims(wd)
        return wd["cx"] - w // 2, wd["cy"] - kh // 2 - wd["top"], w, h
    if k == "led":
        s = wd["size"]
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    return wd["x"], wd["y"], wd["w"], wd["h"]


def check_touch(tab, widgets):
    """Every touch target on a tab must stand alone: two that overlap means the later one swallows the earlier one's
    touches (Choirz 0.1.0 shipped controls buried this way; copied from Choruz 0.2.0). LED pictures may overlap."""
    boxes = [(wd["param"] + ("" if "idx" not in wd else " %d" % wd["idx"]), widget_box(wd)) for wd in widgets if wd["kind"] != "led"]
    bad = []
    for i, (na, (ax, ay, aw, ah)) in enumerate(boxes):
        for nb, (bx, by, bw, bh) in boxes[i + 1:]:
            if min(ax + aw, bx + bw) > max(ax, bx) and min(ay + ah, by + bh) > max(ay, by):
                bad.append("%s / %s" % (na, nb))
        if ax < 0 or ay < 0 or ax + aw > W or ay + ah > HT:
            bad.append("%s off the screen" % na)
    if bad:
        sys.exit("make_skin: touch areas overlap on %s: %s" % (tab, "; ".join(bad)))


def column_qrect(widgets, col, gap=8):
    boxes = [widget_box(wd) for wd in widgets if wd.get("col") == col]
    l = min(b[0] for b in boxes) - gap
    t = min(b[1] for b in boxes) - gap
    r = max(b[0] + b[2] for b in boxes) + gap
    btm = max(b[1] + b[3] for b in boxes) + gap
    return "%d %d %d %d" % (l, t, r - l, btm - t)


def pedal_qrects():
    wg = pedal_widgets()
    return [column_qrect(wg, c) for c in "ABCD"]


def exp_qrects():
    wg = exp_widgets()
    return [column_qrect(wg, c, 10) for c in "ABC"]


def tui_children(widgets, cell_defs):
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        if k == "knob":
            name = cell_name(wd)
            x, y, w, h = widget_box(wd)
            ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")), "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always",
                            remap=remap))
        elif k == "key":
            ch.append(entry(p + " key", "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "seg":
            ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", wd["idx"], wd["n"]),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "led":
            s = wd["size"]
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["frames"]), ("handleName", "Data"))
            ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always",
                            remap=remap))
    # pictures first, so a control drawn later takes the touch
    return [c for c, wd in zip(ch, widgets) if wd["kind"] == "led"] + [c for c, wd in zip(ch, widgets) if wd["kind"] != "led"]


def build_tui(cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff121110"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("knob overlay bi", overlay_component("KnobOverlay", knob_overlay_data(True), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs = [obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], tui_children(pedal_widgets(), cell_defs), bgc, bg_image="bg_pedal.png")),
                ("qlinkBoundsData", pedal_qrects())),
            obj(("version", 1), ("tabName", "EXP"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], tui_children(exp_widgets(), cell_defs), bgc, bg_image="bg_exp.png")),
                ("qlinkBoundsData", exp_qrects())),
            obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 2), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                ("qlinkBoundsData", brects))]
    replacements = []
    for n, c in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(c))))
    if THRESH_CHOICES:
        replacements.append(obj(("key", H("Threshold")), ("value", ["CC"] + list(THRESH_CHOICES[1:]))))
    for n in BOOLS:
        replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def qmap(groups):
    m = {}
    for c, params in enumerate(groups):
        for r, p in enumerate(params):
            if p:
                m[13 + c - 4 * r] = P[p]
    return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))


PEDAL_COLS = [["Size", "Preamp", None, None], ["Duration", "Mix", None, None], ["Pitch Mode", "Threshold", None, None],
              ["Grain", "Reverse", "Spread", "Expression"]]
EXP_COLS = [["Expression", None, None, None], ["Exp Size", "Exp Duration", "Exp Pitch", "Exp Thresh"], ["Filter", "Tone", "Reso", None],
            [None] * 4]
PROGRAM_COLS = [["Size", "Preamp", "Hold", "Sync"], ["Duration", "Mix", "Stomp", "Level"], ["Pitch Mode", "Threshold", "Capture", "Trails"],
                ["Grain", "Reverse", "Spread", "Expression"]]


def build_qlinks():
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(PEDAL_COLS))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(EXP_COLS))),
               obj(("Tab", 3), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap(bent_spec.qlink_columns(bent_spec.SPEC))))]
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", qmap(PROGRAM_COLS)))


def check_qlinks():
    """Every Q-Linked control on a page must sit inside its column's frame (and nothing else may)."""
    for tab, wg, cols, rects in (("PEDAL", pedal_widgets(), PEDAL_COLS, pedal_qrects()), ("EXP", exp_widgets(), EXP_COLS, exp_qrects())):
        for c, params in enumerate(cols):
            for p in params:
                if not p:
                    continue
                boxes = [widget_box(wd) for wd in wg if wd["param"] == p and wd["kind"] != "led"]
                x, y, w, h = map(int, rects[c].split())
                for (bx, by, bw, bh) in boxes:
                    if bx < x or by < y or bx + bw > x + w or by + bh > y + h:
                        sys.exit("make_skin: %s on %s is outside its Q-Link frame" % (p, tab))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Level": 0.47, "Size": 0.5, "Preamp": 0.5, "Duration": 0.5, "Mix": 0.44, "Pitch Mode": 0.0, "Threshold": 0.39, "Stomp": 1,
        "Expression": 0.35, "Exp Size": 0.75, "Exp Duration": 0.5, "Exp Pitch": 0.25, "Exp Thresh": 0.5, "Filter": 1, "Tone": 0.71,
        "Reso": 0.16, "Hold": 1, "Capture": 0, "Trails": 1, "Reverse": 0.0, "Spread": 0.24, "Grain": 0.31, "Sync": 0}
DEMO_TEXT = {"Level": "-3.0 dB", "Size": "358 ms", "Preamp": "+0.0 dB", "Duration": "1.14 s", "Mix": "44 %", "Pitch Mode": "ST",
             "Threshold": "-39 dB", "Expression": "35 %", "Exp Size": "+50 %", "Exp Duration": "Off", "Exp Pitch": "-50 %",
             "Exp Thresh": "Off", "Tone": "3.4 kHz", "Reso": "16 %", "Reverse": "0 %", "Spread": "24 %", "Grain": "11 %"}


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrects=None):
    im = bg.convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 15)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        v = DEMO.get(p, 0)
        if k == "knob":
            fr = wd["frames"]
            fi = int(round(v * (fr - 1)))
            w, h, kh = knob_dims(wd)
            x, y, _, _ = widget_box(wd)
            comp(im, frame(assets[wd["strip"]], fi, fr), (wd["cx"] - wd["size"] // 2, y + wd["top"]))
            d.text((wd["cx"], y + wd["top"] + kh + wd["gap"] + VAL_H / 2), DEMO_TEXT.get(p, ""), font=vf, fill=rgba(wd["vcol"]), anchor="mm")
        elif k == "key":
            comp(im, assets[wd["img"] + ("_on.png" if v >= 0.5 else "_off.png")], (wd["x"], wd["y"]))
        elif k == "seg":
            comp(im, assets[wd["img"] + ("_on.png" if int(v) == wd["idx"] else "_off.png")], (wd["x"], wd["y"]))
        elif k == "led":
            s = wd["size"]
            fr = wd["frames"]
            comp(im, frame(assets[wd["strip"]], int(round(v * (fr - 1))), fr), (wd["cx"] - s // 2, wd["cy"] - s // 2))
    for q in (qrects or []):
        x, y, w, h = map(int, q.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))
        if p["name"] == "Threshold":
            THRESH_CHOICES[:] = p.get("choices") or []
    if THRESH_CHOICES and (len(THRESH_CHOICES) != 57 or THRESH_CHOICES[-1] != "Manual"):
        sys.exit("make_skin: Threshold choices changed (%d): update the skin" % len(THRESH_CHOICES))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    check_touch("PEDAL", pedal_widgets())
    check_touch("EXP", exp_widgets())
    check_qlinks()
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_face.png", knob_strip(KNOB))
    save("knob_pitch.png", knob_strip(KNOB, 5, positions=[0.0, 0.25, 0.5, 0.75, 1.0]))
    save("knob_ob.png", knob_strip(OBK, ring="uni"))
    save("knob_exp.png", knob_strip(OBK, ring="bi"))
    save("treadle.png", treadle_strip())
    save("led_clip.png", lamp_led(LED, LED_RED, [i >= 84 for i in range(127)]))
    save("led_eye.png", lamp_led(LED, LED_RED, [False, True]))
    st = stomp_image()
    for on in (True, False):
        sfx = "_on.png" if on else "_off.png"
        save("stomp" + sfx, st)
        save("key_hold" + sfx, key_cap(KEY_HOLD[2], KEY_HOLD[3], "HOLD", on, lamp=ORANGE, size=20))
        save("capture" + sfx, capture_button(CAPTURE[2]))
        save("key_trails" + sfx, key_cap(KEY_SMALL[0], KEY_SMALL[1], "TRAILS", on, lamp=BLUE, size=16))
        save("key_sync" + sfx, key_cap(KEY_SMALL[0], KEY_SMALL[1], "SYNC", on, lamp=BLUE, size=16))
        for i, t in enumerate(CHOICES["Filter"]):
            save("seg_filter_%d%s" % (i, sfx), seg_key(t.upper(), on))

    bg = draw_pedal_tab()
    bg.save(os.path.join(a.out, "bg_pedal.png"), optimize=True)
    bg_exp = draw_exp_tab()
    bg_exp.save(os.path.join(a.out, "bg_exp.png"), optimize=True)
    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {}
    for wd in pedal_widgets() + exp_widgets():
        if wd["kind"] == "knob":
            name = cell_name(wd)
            if name not in cell_defs:
                cell_defs[name] = knob_cell_def(wd)[0]
    tui = build_tui(cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for fn in os.listdir(a.preview):
            if fn.startswith("Foxhole - ") and fn.endswith(".png"):
                os.remove(os.path.join(a.preview, fn))
        render_preview(bg, pedal_widgets(), assets, pedal_qrects()).save(os.path.join(a.preview, "Foxhole - PEDAL.png"))
        render_preview(bg, pedal_widgets(), assets, None).save(os.path.join(a.preview, "Foxhole - PEDAL (clean).png"))
        render_preview(bg_exp, exp_widgets(), assets, exp_qrects()).save(os.path.join(a.preview, "Foxhole - EXP.png"))
        render_preview(bg_exp, exp_widgets(), assets, None).save(os.path.join(a.preview, "Foxhole - EXP (clean).png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Foxhole - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
