#!/usr/bin/env python3
"""Foxhole skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

0.2.0: the pedal as a 3D object (handbook references/pedal-3d-process.md and desk-and-margins.md). tools/chassis/pedal.png
is a path-traced plate of our own model (tools/render_pedal.py, Blender; the print is tools/face_paint.py): a portrait
die-cast box in flake taupe with six black fluted knobs, a chrome footswitch, two red lamps and three side jacks, lying
on a butcher-block desk (chassis/desk.png, tools/desk_wood.py). The plate, the desk, the deck knob and anchors.json are
checked in, so this script needs only Pillow and numpy.

PEDAL  Left: the pedal. Live on it: the six knob pointers (film strips drawn in the plate's perspective from the
       anchors), the CLIP lamp, the lamp in the fox's eye and the footswitch. Right: the control deck, a sheet of the
       same flake metal lying on the desk, with the Q-Link columns: A Size / Preamp, B Duration / Mix, C Pitch Mode /
       Threshold (the pedal's own knobs again, with their values), D Grain / Reverse / Spread / Expression (ours), then
       HOLD / CAPTURE / TRAILS / SYNC and LEVEL (touch).
EXP    The pedal's hidden EXP/CV assignment, made visible: the expression treadle (A), one bipolar depth knob per
       target (B), the filter type, tone and reso (C). The same desk and sheet.
BENT   The circuit-bent buffer board (tools/bent_board.py, shared by the family; tools/bent_spec.py). Unchanged.

Q-Links (vertical columns, house rule): a frame is one rectangle per column, on the deck. The pedal's own knobs, the
footswitch, the keys and Level are touch controls on the PEDAL page. Program Mode Q-Links carry all 16 in the brief's
map (A Size, Preamp, Hold, Sync / B Duration, Mix, Stomp, Level / C Pitch, Threshold, Capture, Trails / D Grain,
Reverse, Spread, Expression). Q-Links.json is byte-identical to 0.1.2.

No maker name, logo, product name or copied artwork anywhere. The family logo is the Greasy.wtf mark (gc_mark).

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
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
import gc_mark  # noqa: E402  the Greasy.wtf mark (tools/brand/greasy-wtf.svg), the family logo since 2026-12-12
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402
import face_geom as G  # noqa: E402
from face_paint import (FONT_SEMI, FONT_MED, METAL, FLAKE, BLUE, BLUE_HI, ORANGE, LED_RED, SLOT_FILL,  # noqa: E402
                        INK_DARK, W, HT, SS, SWEEP, font, jura, rgba, argb, mix, tracked, fit_label, comp,
                        downsample, linear, blur_arr, frac_to_angle, flake_metal)

CHASSIS = os.path.join(HERE, "chassis")
with open(os.path.join(CHASSIS, "anchors.json"), encoding="utf-8") as _f:
    ANCH = json.load(_f)

MARK_W = 120     # px; the mark stops reading under about 90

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
# Geometry: the pedal comes from the plate; the deck hangs off the pedal's right-most pixel
# ------------------------------------------------------------------------------------------------------------------
MARGIN = 26                                  # wood showing round the deck
GAP = 22                                     # wood between the pedal and the deck


def _pedal_right():
    """The pedal's right-most solid pixel on the screen (its side jacks), read off the plate."""
    a = np.asarray(Image.open(os.path.join(CHASSIS, "pedal.png")).convert("RGBA"))[..., 3]
    return int(np.where((a > 200).any(axis=0))[0].max())


PX = _pedal_right() + GAP
PY = MARGIN
PW, PH = W - MARGIN - PX, HT - 2 * MARGIN

FACE_S = 76                                  # a pedal knob's film strip cell (the pointer only)
OBK = 62                                     # a deck knob's film strip cell
LABEL_PAD = 26
VAL_H = 30
VAL_W = 108
CELL_W = 112
COL_X = tuple(PX + 72 + 134 * i for i in range(4))           # deck columns A..D (centres)
D_TOP = (78, 206, 334, 462)                  # cell tops: A-C use the first two, D all four
PERF_CX = PX + 552 + (PW - 564) // 2         # the PERFORM block's axis
KEY_HOLD = (PERF_CX - 100, 104, 200, 62)
CAPTURE = (PERF_CX, 236, 64)                 # centre x, centre y, size
KEY_SMALL = (120, 48)
TRAILS_XY = (PERF_CX - 130, 312)
SYNC_XY = (PERF_CX + 10, 312)
LEVEL_XY = (PERF_CX, 440)                    # level knob cell top (centre x, cell top)

# --- the EXP page ---------------------------------------------------------------------------------------------------
EM = 18                                      # wood round the EXP sheet
TREADLE_W, TREADLE_H, TREADLE_FR = 170, 150, 64
EA_X = 176
EB_X = 470
EC_X = 760
E_TOP = (72, 204, 336, 468)
SEG_W, SEG_H, SEG_GAP = 54, 48, 6


def fpos(name):
    return ANCH["knobs"][name]["c"]


# ------------------------------------------------------------------------------------------------------------------
# Hardware
# ------------------------------------------------------------------------------------------------------------------
def pointer_strip(name, frames=127, positions=None):
    """The white pointer of one pedal knob, turned in the plate's own perspective: the anchors give the knob top's
    centre and one pointer radius along x and along y on the screen. Returns (strip, x, y) of the cell."""
    a = ANCH["knobs"][name]
    c, ex, ey = (np.array(a[k], float) for k in ("c", "ex", "ey"))
    x0, y0 = int(round(c[0])) - FACE_S // 2, int(round(c[1])) - FACE_S // 2
    k = 4
    strip = Image.new("RGBA", (FACE_S, FACE_S * frames), (0, 0, 0, 0))
    pw = 4.3 * k
    for fi in range(frames):
        f = positions[fi] if positions else fi / (frames - 1)
        th = math.radians(-SWEEP / 2 + SWEEP * f)                 # clockwise from noon
        d = math.sin(th) * (ex - c) + math.cos(th) * (ey - c)
        p0 = (c + 0.20 * d - (x0, y0)) * k
        p1 = (c + 1.02 * d - (x0, y0)) * k
        im = Image.new("RGBA", (FACE_S * k, FACE_S * k), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im)
        for off, col in (((k * 0.6, k * 1.0), (0, 0, 0, 150)), ((0, 0), (244, 242, 236, 255))):
            q0, q1 = (p0[0] + off[0], p0[1] + off[1]), (p1[0] + off[0], p1[1] + off[1])
            dr.line([q0, q1], fill=col, width=int(pw))
            for x, y in (q0, q1):
                dr.ellipse([x - pw / 2, y - pw / 2, x + pw / 2, y + pw / 2], fill=col)
        strip.paste(downsample(im, FACE_S, FACE_S), (0, fi * FACE_S))
    return strip, x0, y0


def clean_render(path):
    """A Blender part on a transparent film: its soft shadow fades out before the frame's edge, so no square shows."""
    im = np.asarray(Image.open(path).convert("RGBA"), dtype=np.float32)
    al = im[..., 3:4]
    h, w = al.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot(xx - w / 2, yy - h / 2) / (w / 2)
    win = np.clip((0.98 - r) / 0.22, 0, 1)[..., None]
    solid = np.clip((al - 150.0) / 80.0, 0.0, 1.0)
    al = al * (1.0 - (1.0 - win) * (1.0 - solid))
    return Image.fromarray(np.clip(np.concatenate([im[..., :3], al], axis=2), 0, 255).astype(np.uint8), "RGBA")


# the deck knob render (render_pedal.py --knob): 300 px wide, the knob's widest diameter is 300 / 1.45 px
DK_RES = 300
DK_D = DK_RES / 1.45
_PPI = DK_D / (2 * G.KNOB_R * G.UNIT)
DK_TOP_CY = DK_RES / 2 - G.KNOB_H * 0.985 * math.sin(math.radians(12)) * _PPI
DK_MID_CY = (DK_TOP_CY + DK_RES / 2) / 2
DK_TOP_R = DK_D / 2 * 0.78


def knob_strip(size, frames=127, sweep=SWEEP, ring="uni"):
    """Deck knob: the pedal's cap (rendered) inside a sky-blue value ring, lit from the left end ("uni") or from noon
    ("bi", the EXP depths), with the white pointer painted on it."""
    big = size * SS
    c = big / 2
    dia = size * 0.70 * SS
    s = dia / DK_D
    base = clean_render(os.path.join(CHASSIS, "deck_knob.png"))
    base = base.resize((int(round(DK_RES * s)), int(round(DK_RES * s))), Image.LANCZOS)
    ox, oy = c - DK_RES / 2 * s, c - DK_MID_CY * s
    tx, ty = ox + DK_RES / 2 * s, oy + DK_TOP_CY * s
    R = DK_TOP_R * s
    body = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    body.paste(base, (int(round(ox)), int(round(oy))), base)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    ra = big * 0.462
    rw = max(2.6 * SS, big * 0.052)
    box = [c - ra, c - ra, c + ra, c + ra]
    a_lo = -90 - sweep / 2
    pw = 2.7 * SS
    for fi in range(frames):
        f = fi / (frames - 1)
        ang = frac_to_angle(f, sweep)
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.arc(box, a_lo, a_lo + sweep, fill=(30, 30, 32, 210), width=int(rw))
        lo, hi = (a_lo, a_lo + sweep * f) if ring == "uni" else sorted((-90.0, a_lo + sweep * f))
        if hi - lo > 0.8:
            glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(glow).arc(box, lo, hi, fill=rgba(BLUE, 150), width=int(rw * 2.2))
            im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(rw * 0.6)))
            d = ImageDraw.Draw(im)
            d.arc(box, lo, hi, fill=rgba(BLUE_HI), width=int(rw))
        if ring == "bi":
            d.line([(c, c - ra - rw * 0.9), (c, c - ra + rw * 0.9)], fill=rgba(BLUE_HI), width=int(SS * 1.4))
        im.alpha_composite(body)
        d = ImageDraw.Draw(im)
        ux, uy = math.cos(ang), math.sin(ang) * math.cos(math.radians(12))
        p0, p1 = (tx + ux * R * 0.22, ty + uy * R * 0.22), (tx + ux * R * 0.96, ty + uy * R * 0.96)
        d.line([p0, p1], fill=(244, 242, 236, 255), width=int(pw))
        for x, y in (p0, p1):
            d.ellipse([x - pw / 2, y - pw / 2, x + pw / 2, y + pw / 2], fill=(244, 242, 236, 255))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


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


def rr_mask(w, h, r, k=1):
    m = Image.new("L", (w * k, h * k), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=r * k, fill=255)
    return m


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


# ------------------------------------------------------------------------------------------------------------------
# The desk and the sheets lying on it
# ------------------------------------------------------------------------------------------------------------------
def desk():
    """Behind everything: the butcher-block desk, lit like the pedal (tools/chassis/desk.png, render_pedal.py --desk)."""
    im = Image.open(os.path.join(CHASSIS, "desk.png")).convert("RGBA")
    if im.size != (W, HT):
        raise ValueError("tools/chassis/desk.png must be %dx%d" % (W, HT))
    return im


def sheet(w, h, seed, base=(124, 118, 106)):
    """A sheet of the pedal's flake metal with a lit top-left edge, a shaded right / bottom lip and four screws."""
    k = 2
    bm = np.asarray(rr_mask(w, h, 18, k), np.float32) / 255
    hgt = blur_arr(bm, 4 * k) * 8 * k
    alb = flake_metal(w * k, h * k, base, seed, flake=0.006, grain=3.0)
    rgb = lit(hgt, alb, amb=0.62, diff=0.48, spec=0.08, shin=20.0)
    yy = np.linspace(0, 1, h * k, dtype=np.float32)[:, None, None]
    rgb = rgb * (1.04 - 0.11 * yy)
    im = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), bm * 255]).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=18 * k, outline=(70, 66, 58, 230), width=k + 1)
    d.line([(20 * k, 2 * k), ((w - 20) * k, 2 * k)], fill=(236, 230, 214, 130), width=k)
    d.line([(2 * k, 20 * k), (2 * k, (h - 20) * k)], fill=(236, 230, 214, 90), width=k)
    im = downsample(im, w, h)
    sc = screw(14)
    for sx, sy in ((6, 6), (w - 20, 6), (6, h - 20), (w - 20, h - 20)):
        im.alpha_composite(sc, (sx, sy))
    return im


def lay_sheet(im, pan, x, y):
    """Lay a sheet on the desk: a tight contact shadow and a wider soft one, thrown right and down like the pedal's
    (the key light is up and to the left)."""
    a = pan.getchannel("A")
    for dx, dy, blur, alpha in ((2, 3, 2.5, 150), (7, 10, 13, 115)):
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.paste((18, 10, 4, alpha), (x + dx, y + dy), a)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    im.alpha_composite(pan, (x, y))


def slot(page, cx, y, w=VAL_W, h=VAL_H, fill=SLOT_FILL):
    k = SS
    im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=8 * k, fill=rgba((52, 49, 43), 250),
                        outline=(30, 28, 24, 230), width=int(1.4 * k))
    d.line([(8 * k, 3 * k), (w * k - 8 * k, 3 * k)], fill=(0, 0, 0, 150), width=2 * k)
    d.line([(8 * k, h * k - 2 * k), (w * k - 8 * k, h * k - 2 * k)], fill=(214, 208, 192, 150), width=k)
    comp(page, downsample(im, w, h), (int(cx - w / 2), int(y)))


def ticks(d, cx, cy, rad, fracs, col, width=2, ln=5):
    for f in fracs:
        a = frac_to_angle(f)
        d.line([(cx + math.cos(a) * rad, cy + math.sin(a) * rad), (cx + math.cos(a) * (rad + ln), cy + math.sin(a) * (rad + ln))],
               fill=col, width=width)


def draw_pedal_tab():
    im = desk()
    plate = Image.open(os.path.join(CHASSIS, "pedal.png")).convert("RGBA")
    if plate.size != (W, HT):
        raise ValueError("tools/chassis/pedal.png must be %dx%d" % (W, HT))
    pan = sheet(PW, PH, 21)
    grain_corner(pan, PW - 30, PH - 20, 60, 330, (PW - 190, PH - 250, PW - 4, PH - 4), 150)
    lay_sheet(im, pan, PX, PY)
    im.alpha_composite(plate)                  # last: the pedal's shadow lies across the sheet's near edge
    d = ImageDraw.Draw(im, "RGBA")
    ink, soft = rgba((214, 236, 248)), rgba(BLUE)
    # header: the pedal's knobs over A-C, ours over the rest
    tracked(d, (PX + 26, 46), "THE PEDAL'S KNOBS", jura(17), ink, track=2.0, anchor="lm")
    ox = COL_X[3] - 56
    d.rounded_rectangle([ox, 34, ox + 64, 58], radius=12, fill=rgba(ORANGE))
    tracked(d, (ox + 32, 46), "OURS", jura(17), rgba(INK_DARK), track=2)
    tracked(d, (ox + 78, 46), "NOT ON THE PEDAL", jura(16), ink, track=2.0, anchor="lm")
    d.line([(PX + 16, 66), (PX + PW - 16, 66)], fill=rgba(BLUE, 110), width=1)
    d.line([(COL_X[3] - 67, 34), (COL_X[3] - 67, 60)], fill=rgba(BLUE, 110), width=1)
    # the four columns: names above, ticks, value windows
    for cx, names in zip(COL_X, (("SIZE", "PREAMP"), ("DURATION", "MIX"), ("PITCH MODE", "THRESH"),
                                 ("GRAIN", "REVERSE", "SPREAD", "EXPRESSION"))):
        for top, nm in zip(D_TOP, names):
            fit_label(im, (cx, top + 12), nm, jura(17), ink, CELL_W - 4, track=1.0, stroke=0.5)
            cy = top + LABEL_PAD + OBK // 2
            ticks(d, cx, cy, 33, (0.0, 1.0), soft, 2, 5)
            slot(im, cx, top + LABEL_PAD + OBK + 4)
    # PERFORM and LEVEL
    tracked(d, (PERF_CX, 88), "PERFORM", jura(16), soft, track=2.6)
    med = font(FONT_MED, 16)
    tracked(d, (PERF_CX, KEY_HOLD[1] + KEY_HOLD[3] + 15), "keeps the playing repeat", med, ink, track=0.3)
    tracked(d, (CAPTURE[0], CAPTURE[1] + CAPTURE[2] // 2 + 16), "CAPTURE", jura(17), ink, track=1.6)
    for x, lines in ((TRAILS_XY[0], ("repeat rings on", "after bypass")), (SYNC_XY[0], ("size + duration", "to the MPC tempo"))):
        for i, t in enumerate(lines):
            tracked(d, (x + KEY_SMALL[0] // 2, TRAILS_XY[1] + KEY_SMALL[1] + 16 + 19 * i), t, med, ink, track=0.2)
    lx, ltop = LEVEL_XY
    fit_label(im, (lx, ltop + 12), "LEVEL", jura(17), ink, 92, track=1.2, stroke=0.5)
    ticks(d, lx, ltop + LABEL_PAD + OBK // 2, 33, (0.0, 1.0), soft, 2, 5)
    slot(im, lx, ltop + LABEL_PAD + OBK + 4)
    # how it works, in plain words, under columns A-C
    x0 = PX + 22
    d.line([(x0, 350), (x0 + 374, 350)], fill=rgba(BLUE, 80), width=1)
    tracked(d, (x0, 370), "HOW IT CAPTURES", jura(16), soft, track=2.4, anchor="lm")
    body = font(FONT_MED, 17)
    lines = ("THRESH turns the pedal's capture: CC grabs a new grain at",
             "the end of every DURATION, the middle waits for a note",
             "louder than the threshold, MAN TRIG fires on each stomp.",
             "GRAIN is the crossfade: 2 % stutters, 50 % washes.",
             "REVERSE is the chance a repeat plays backwards.")
    for i, t in enumerate(lines):
        d.text((x0, 388 + i * 25), t, font=body, fill=ink)
    gc_mark.stamp(im, x0, 532, MARK_W, rgba((206, 232, 248), 245))
    tracked(d, (x0 + 138, 558), "CRATE-DUG FILTH  •  MADE FOR MPC", font(FONT_SEMI, 15), ink, track=0.8, anchor="lm")
    return im.convert("RGB")


def draw_exp_tab():
    im = desk()
    pw, ph = W - 2 * EM, HT - 2 * EM
    pan = sheet(pw, ph, 33)
    grain_corner(pan, pw - 30, ph - 20, 60, 360, (pw - 190, ph - 280, pw - 4, ph - 4), 150)
    lay_sheet(im, pan, EM, EM)
    d = ImageDraw.Draw(im, "RGBA")
    ink, soft = rgba((214, 236, 248)), rgba(BLUE)
    tracked(d, (48, 39), "EXP / CV", jura(19), ink, track=2.4, anchor="lm")
    tracked(d, (162, 39), "THE PEDAL'S HIDDEN ASSIGNMENT, MADE VISIBLE", jura(16), soft, track=1.8, anchor="lm")
    d.line([(34, 54), (W - 34, 54)], fill=rgba(BLUE, 110), width=1)
    # A: the treadle
    tracked(d, (EA_X, E_TOP[0] + 12), "EXPRESSION", jura(17), ink, track=1.4)
    ty = E_TOP[0] + LABEL_PAD + 40
    tracked(d, (EA_X - TREADLE_W // 2 + 18, ty + TREADLE_H + 6), "HEEL", jura(15), soft, track=1.4)
    tracked(d, (EA_X + TREADLE_W // 2 - 26, ty + TREADLE_H + 6), "TOE", jura(15), soft, track=1.4)
    slot(im, EA_X, ty + TREADLE_H + 24)
    # B: the four depth knobs, bipolar: a centre detent, - and + at the ends
    for top, nm in zip(E_TOP, ("EXP SIZE", "EXP DURATION", "EXP PITCH", "EXP THRESH")):
        fit_label(im, (EB_X, top + 12), nm, jura(17), ink, 116, track=1.0, stroke=0.5)
        cy = top + LABEL_PAD + OBK // 2
        ticks(d, EB_X, cy, 32, (0.5,), soft, 3, 5)
        ticks(d, EB_X, cy, 33, (0.0, 1.0), soft, 2, 5)
        for f, t in ((0.0, "-"), (1.0, "+")):
            a = frac_to_angle(f)
            tracked(d, (EB_X + math.cos(a) * 48, cy + math.sin(a) * 46), t, jura(18), ink, track=0)
        slot(im, EB_X, top + LABEL_PAD + OBK + 4)
    # C: filter type, tone, reso
    for top, nm in zip(E_TOP[1:3], ("TONE", "RESO")):
        fit_label(im, (EC_X, top + 12), nm, jura(17), ink, 110, track=1.2, stroke=0.5)
        cy = top + LABEL_PAD + OBK // 2
        ticks(d, EC_X, cy, 33, (0.0, 0.5, 1.0), soft, 2, 5)
        slot(im, EC_X, top + LABEL_PAD + OBK + 4)
    tracked(d, (EC_X, E_TOP[0] + LABEL_PAD + SEG_H + 14), "FILTER", jura(16), ink, track=1.4)
    tracked(d, (EC_X, E_TOP[0] + LABEL_PAD + SEG_H + 32), "on the repeats only", font(FONT_MED, 15), soft, track=0.4)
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
        d.text((x0, 84 + i * 26), t, font=body, fill=ink)
    gc_mark.stamp(im, x0, 532, MARK_W, rgba((206, 232, 248), 245))                    # the Greasy.wtf mark
    return im.convert("RGB")


# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
def deck_knob(param, cx, top, col, strip="knob_ob.png", **kw):
    return dict(kind="knob", param=param, cx=cx, cy=top + LABEL_PAD + OBK // 2, size=OBK, strip=strip, frames=127,
                top=LABEL_PAD, gap=4, cw=CELL_W, pw=VAL_W, vcol=BLUE_HI, col=col, **kw)


def pedal_widgets():
    wg = []
    for name in G.KNOBS:                                    # the pedal's own six: pointers only, touch
        c = fpos(name)
        wg.append(dict(kind="face", param=name, x=int(round(c[0])) - FACE_S // 2, y=int(round(c[1])) - FACE_S // 2,
                       w=FACE_S, h=FACE_S, strip="ptr_%s.png" % name.split()[0].lower(),
                       frames=5 if name == "Pitch Mode" else 127, col=""))
    for name, param, frames in (("clip", "Preamp", 127), ("eye", "Stomp", 2)):
        c = ANCH["lamps"][name]["c"]
        wg.append(dict(kind="led", param=param, cx=int(round(c[0])), cy=int(round(c[1])), size=20,
                       strip="led_%s.png" % name, frames=frames, col=""))
    fs = ANCH["footswitch"]
    s = int(round(fs["right"][0] - fs["left"][0])) + 18
    wg.append(dict(kind="key", param="Stomp", x=int(round(fs["c"][0])) - s // 2, y=int(round(fs["c"][1])) - s // 2, w=s, h=s,
                   img="stomp", col=""))
    for col, params in zip("ABCD", (("Size", "Preamp"), ("Duration", "Mix"), ("Pitch Mode", "Threshold"),
                                    ("Grain", "Reverse", "Spread", "Expression"))):
        for r, p in enumerate(params):
            wg.append(deck_knob(p, COL_X["ABCD".index(col)], D_TOP[r], col))
    wg.append(dict(kind="key", param="Hold", x=KEY_HOLD[0], y=KEY_HOLD[1], w=KEY_HOLD[2], h=KEY_HOLD[3], img="key_hold", col=""))
    cs = CAPTURE[2]
    wg.append(dict(kind="key", param="Capture", x=CAPTURE[0] - cs // 2, y=CAPTURE[1] - cs // 2, w=cs, h=cs, img="capture", col=""))
    wg.append(dict(kind="key", param="Trails", x=TRAILS_XY[0], y=TRAILS_XY[1], w=KEY_SMALL[0], h=KEY_SMALL[1], img="key_trails", col=""))
    wg.append(dict(kind="key", param="Sync", x=SYNC_XY[0], y=SYNC_XY[1], w=KEY_SMALL[0], h=KEY_SMALL[1], img="key_sync", col=""))
    lx, ltop = LEVEL_XY
    wg.append(deck_knob("Level", lx, ltop, "", qlink=False))
    return wg


def exp_widgets():
    wg = []
    ty = E_TOP[0] + LABEL_PAD + 40
    wg.append(dict(kind="knob", param="Expression", cx=EA_X, cy=ty + TREADLE_H // 2, size=TREADLE_W, hsize=TREADLE_H,
                   strip="treadle.png", frames=TREADLE_FR, top=LABEL_PAD + 40, gap=24, cw=TREADLE_W + 10, pw=VAL_W,
                   vcol=BLUE_HI, col="A"))
    for r, p in enumerate(("Exp Size", "Exp Duration", "Exp Pitch", "Exp Thresh")):
        wg.append(deck_knob(p, EB_X, E_TOP[r], "B", strip="knob_exp.png", bipolar=True))
    sw = 4 * SEG_W + 3 * SEG_GAP
    for i, t in enumerate(CHOICES["Filter"]):
        wg.append(dict(kind="seg", param="Filter", idx=i, n=4, x=EC_X - sw // 2 + i * (SEG_W + SEG_GAP), y=E_TOP[0] + LABEL_PAD,
                       w=SEG_W, h=SEG_H, img="seg_filter_%d" % i, text=t.upper(), col="C"))
    for r, p in ((1, "Tone"), (2, "Reso")):
        wg.append(deck_knob(p, EC_X, E_TOP[r], "C"))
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
    if wd["kind"] == "face":
        return "cell_%s" % wd["strip"].split(".")[0]
    return "cell_%s_%d_%d_%d_%d_%s%s" % (wd["strip"].split(".")[0], wd["cw"], wd["top"], wd["gap"], wd["pw"],
                                          "b" if wd.get("bipolar") else "u", "q" if wd.get("qlink", True) else "t")


def knob_cell_def(wd):
    """Knob + value readout (deck), or the pointer alone (a knob on the pedal). Names and scales are in the background."""
    if wd["kind"] == "face":
        w, h = wd["w"], wd["h"]
        children = [focus_child(w, h),
                    entry("knob", "Knob", knob_filmstrip_data(wd["strip"], wd["frames"]), "0 0 %d %d" % (w, h),
                          "No", "Show", "Always")]
        return component_definition(acts("knob overlay"), children, "00000000")
    w, h, kh = knob_dims(wd)
    kx = (w - wd["size"]) // 2
    pw = wd["pw"]
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], wd["frames"]), "%d %d %d %d" % (kx, wd["top"], wd["size"], kh),
                      "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(wd["vcol"]), 22.0),
                      "%d %d %d %d" % ((w - pw) // 2, wd["top"] + kh + wd["gap"], pw, VAL_H), "No", "Show", "Always")]
    ov = "knob overlay bi" if wd.get("bipolar") else "knob overlay"
    return component_definition(acts(ov, qlink=wd.get("qlink", True)), children, "00000000")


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
    return [column_qrect(wg, c) for c in "ABC"]


def tui_children(widgets, cell_defs):
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        if k in ("knob", "face"):
            name = cell_name(wd)
            x, y, w, h = widget_box(wd)
            ch.append(entry(p + (" pointer" if k == "face" else ""), name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always", remap=remap))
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
    bgc = "ff5e4330"                   # the desk's brown, so a late image never flashes grey
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), "ff121110")))
    defs.append(("knob overlay bi", overlay_component("KnobOverlay", knob_overlay_data(True), "ff121110")))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), "ff121110")))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs = [obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], tui_children(pedal_widgets(), cell_defs), bgc, bg_image="bg_pedal.png")),
                ("qlinkBoundsData", pedal_qrects())),
            obj(("version", 1), ("tabName", "EXP"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], tui_children(exp_widgets(), cell_defs), bgc, bg_image="bg_exp.png")),
                ("qlinkBoundsData", exp_qrects())),
            obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 2), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], bchildren, "ff121110", bg_image="bg_bent.png")),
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
    """Every Q-Linked parameter's deck control must sit inside its column's frame."""
    for tab, wg, cols, rects in (("PEDAL", pedal_widgets(), PEDAL_COLS, pedal_qrects()), ("EXP", exp_widgets(), EXP_COLS, exp_qrects())):
        for c, params in enumerate(cols):
            for p in params:
                if not p:
                    continue
                boxes = [widget_box(wd) for wd in wg if wd["param"] == p and wd.get("col") == "ABCD"[c]]
                if not boxes:
                    sys.exit("make_skin: %s on %s has no control in column %s" % (p, tab, "ABCD"[c]))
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
    vf = font(FONT_SEMI, 21)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        v = DEMO.get(p, 0)
        if k in ("knob", "face"):
            fr = wd["frames"]
            fi = int(round(v * (fr - 1)))
            if k == "face":
                comp(im, frame(assets[wd["strip"]], fi, fr), (wd["x"], wd["y"]))
                continue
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

    for wd in pedal_widgets():
        if wd["kind"] == "face":
            name = [n for n in G.KNOBS if n == wd["param"]][0]
            pos = [0.0, 0.25, 0.5, 0.75, 1.0] if wd["frames"] == 5 else None
            save(wd["strip"], pointer_strip(name, wd["frames"], pos)[0])
    save("knob_ob.png", knob_strip(OBK, ring="uni"))
    save("knob_exp.png", knob_strip(OBK, ring="bi"))
    save("treadle.png", treadle_strip())
    save("led_clip.png", lamp_led(20, LED_RED, [i >= 84 for i in range(127)]))
    save("led_eye.png", lamp_led(20, LED_RED, [False, True]))
    fsw = [wd for wd in pedal_widgets() if wd.get("img") == "stomp"][0]
    clear = Image.new("RGBA", (fsw["w"], fsw["h"]), (0, 0, 0, 0))     # the footswitch is in the plate
    for on in (True, False):
        sfx = "_on.png" if on else "_off.png"
        save("stomp" + sfx, clear)
        save("key_hold" + sfx, key_cap(KEY_HOLD[2], KEY_HOLD[3], "HOLD", on, lamp=ORANGE, size=20))
        save("capture" + sfx, capture_button(CAPTURE[2]))
        save("key_trails" + sfx, key_cap(KEY_SMALL[0], KEY_SMALL[1], "TRAILS", on, lamp=BLUE, size=17))
        save("key_sync" + sfx, key_cap(KEY_SMALL[0], KEY_SMALL[1], "SYNC", on, lamp=BLUE, size=17))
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
        if wd["kind"] in ("knob", "face"):
            name = cell_name(wd)
            if name not in cell_defs:
                cell_defs[name] = knob_cell_def(wd)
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
