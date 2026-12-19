"""The Foxhole face print (0.2.0): the flat artwork that tools/render_pedal.py lays on the 3D box.

    python tools/face_paint.py        writes tools/chassis/face.png (the box top, K px per face pixel)

The art is the 0.1.x face unchanged in layout: metallic taupe with a fine flake, the groove-grain spiral in muted
orange-red, the sky-blue fox skull, labels, legends and border, FOXHOLE, and the Greasy.wtf mark reading down the
channel at the lower left. Lighting, hardware and relief come from Blender. It also holds the palette and the small
drawing helpers make_skin.py shares. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402  the Greasy.wtf mark (tools/brand/greasy-wtf.svg), the family logo

FONT_JURA = os.path.join(HERE, "fonts", "Jura-VF.ttf")
FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
OUT = os.path.join(HERE, "chassis")
K = 5                                   # print pixels per face pixel
SS = 3
W, HT = 1280, 628
W_FACE = 400                            # the face canvas covers x 0..400 in face pixels
SWEEP = 290.0


# Palette: sampled from the photo, then muted a step (house rule 2026-12-09)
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


def frac_to_angle(f, sweep=SWEEP):
    return math.radians(-90 - sweep / 2 + sweep * f)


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
    cx = G.SKULL_X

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
    x0, y0, x1, y1 = G.BORDER[0] + 3, G.BORDER[1] + 3, G.BORDER[2] - 3, G.BORDER[3] - 3       # the ink stays inside the border
    hol = np.asarray(holes, np.uint8) if holes is not None else None
    n = 0
    while r < 470:
        n += 1
        jx = 0.9 * math.sin(n * 12.9898)
        jy = 0.9 * math.sin(n * 78.233)
        x, y = ox + r * math.cos(th) + jx, oy + r * math.sin(th) + jy
        if x0 < x < x1 and y0 < y < y1 and not (x < G.CHANNEL_X + 4 and y > G.CHANNEL_Y - 4):
            fx = (x - G.PED_X0) / G.PED_PX_W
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
    x0, y0, x1, y1 = G.BORDER
    CHANNEL_X, CHANNEL_Y = G.CHANNEL_X, G.CHANNEL_Y
    KX, KY = G.KX, G.KY
    LAB_Y = (KY[0] + 44, KY[1] + 46)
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
            p0, p1 = at(cx, cy, f, 39), at(cx, cy, f, 44)
            d.line([p0, p1], fill=ink, width=int(2.2 * k))
        tracked(d, ((cx + 36) * k, (cy + 33) * k), "R", leg, ink, track=0, stroke=0.6 * k)
    for cx, cy in ((KX[0], KY[1]), (KX[1], KY[1]), (KX[2], KY[1])):
        for f in (0.0, 1.0):
            d.line([at(cx, cy, f, 39), at(cx, cy, f, 44)], fill=ink, width=int(2.2 * k))
    # Pitch Mode: ST, up, down, both, R at the five detents
    cx, cy = KX[2], KY[0]
    for i, f in enumerate((0.0, 0.25, 0.5, 0.75, 1.0)):
        px, py = at(cx, cy, f, 46)
        if i == 0:
            tracked(d, ((cx - 37) * k, (cy + 30) * k), "ST", leg, ink, track=0.2 * k, stroke=0.6 * k)
        elif i == 4:
            tracked(d, ((cx + 37) * k, (cy + 30) * k), "R", leg, ink, track=0, stroke=0.6 * k)
        else:
            px, py = at(cx, cy, {1: 0.32, 2: 0.5, 3: 0.67}[i], {1: 49, 2: 52, 3: 49}[i])
            arrows = {1: [(-1,)], 2: [(1,)], 3: [(-1,), (1,)]}[i]
            for j, (sgn,) in enumerate(arrows):
                ax = px + (j - (len(arrows) - 1) / 2) * 7 * k
                L = 6.5 * k
                tip = (ax, py + sgn * L)
                d.line([(ax, py - sgn * L), tip], fill=ink, width=int(2.0 * k))
                d.polygon([tip, (ax - 3.6 * k, tip[1] - sgn * 4.4 * k), (ax + 3.6 * k, tip[1] - sgn * 4.4 * k)], fill=ink)
    # Threshold: CC at the start, MAN TRIG past the end
    cx, cy = KX[2], KY[1]
    tracked(d, ((cx - 39) * k, (cy + 27) * k), "CC", leg, ink, track=0.2 * k, stroke=0.6 * k)
    mt = jura(15 * k)
    tracked(d, (306 * k, 311 * k), "MAN", mt, ink, track=0.8 * k, stroke=0.6 * k)
    tracked(d, (306 * k, 326 * k), "TRIG", mt, ink, track=0.8 * k, stroke=0.6 * k)
    # jack legends on the right edge (reading upwards) and the jack arrows on the border
    draw_rot_text(lay, "EXP/CV", jura(15 * k), ink, (324 * k, 370 * k), 90, 0.8 * k, stroke=0.6 * k)
    draw_rot_text(lay, "9VDC", jura(15 * k), ink, (324 * k, 524 * k), 90, 0.8 * k, stroke=0.6 * k)
    for (tx, ty, sgn) in ((x1, 318, -1), (x1, 446, -1), (x0, 446, 1)):
        d.polygon([(tx * k, (ty - 7) * k), (tx * k, (ty + 7) * k), ((tx + sgn * 10) * k, ty * k)], fill=ink)
    # the maker's-mark channel: the Greasy.wtf mark, reading down (where the real pedal has its maker's name)
    m = gc_mark.mask(G.MARK_LEN * k).rotate(-90, expand=True)
    inkm = Image.new("RGBA", m.size, ink)
    inkm.putalpha(m)
    lay.alpha_composite(inkm, (int((x0 + CHANNEL_X) / 2 * k - m.width / 2) + k, int((CHANNEL_Y + y1) / 2 * k - m.height / 2) + 2 * k))
    d = ImageDraw.Draw(lay)
    # the title: FOXHOLE in big square sky-blue caps
    title_mask = Image.new("L", lay.size, 0)
    tf = jura(64 * k)
    tmp = Image.new("L", (int(text_width("FOXHOLE", tf, 3 * k) + 40 * k), 100 * k), 0)
    tracked(ImageDraw.Draw(tmp), (tmp.width / 2, tmp.height / 2), "FOXHOLE", tf, 255, track=3 * k)
    bb_ = tmp.getbbox()
    tmp = tmp.crop(bb_)
    tw, th = 232 * k, 42 * k          # 7 letters at the old 8-letter title's letter width
    tmp = tmp.resize((tw, th), Image.LANCZOS)
    tx, ty = int((G.SKULL_X - 6) * k - tw / 2), int(370 * k - th / 2)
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
    gl, teeth = grin(G.STOMP[0], G.STOMP[1], 56)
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

def paint():
    k = K
    Wk, Hk = W_FACE * k, HT * k
    alb = flake_metal(Wk, Hk, METAL, 74, flake=0.0022, grain=3.0)
    skl, fm, hm = skull_layer(k)
    field = np.asarray(grain_field(k, hm.resize((W_FACE, HT), Image.BILINEAR)), np.float32) / 255
    fmask = np.asarray(fm, np.float32) / 255
    hmask = np.asarray(hm, np.float32) / 255
    prints, title_mask = face_text_layer(k)

    def grow(a, size, blur):
        # dilate at face-pixel size: a big MaxFilter on the full print takes minutes
        im = Image.fromarray((a * 255).astype(np.uint8)).resize((W_FACE, HT), Image.BOX).point(lambda v: 255 if v > 40 else 0)
        im = im.filter(ImageFilter.MaxFilter(int(round(size / k)) | 1)).resize((Wk, Hk), Image.BILINEAR)
        return blur_arr(np.asarray(im, np.float32) / 255, blur)

    pa = np.asarray(prints, np.float32)[..., 3] / 255
    keep = grow(pa, 5 * k, 1.5 * k)
    keep_t = grow(np.asarray(title_mask, np.float32) / 255, 9 * k, 3 * k)
    # the knobs, LEDs and stomp also keep a little metal round them
    hwm = Image.new("L", (Wk, Hk), 0)
    hd = ImageDraw.Draw(hwm)
    for x, y in G.KNOBS.values():
        r = G.KNOB_R + 2
        hd.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=255)
    for x, y in G.LEDS.values():
        hd.ellipse([(x - 11) * k, (y - 11) * k, (x + 11) * k, (y + 11) * k], fill=255)
    hd.ellipse([(G.STOMP[0] - G.NUT_R - 3) * k, (G.STOMP[1] - G.NUT_R - 3) * k,
                (G.STOMP[0] + G.NUT_R + 3) * k, (G.STOMP[1] + G.NUT_R + 3) * k], fill=255)
    hw = blur_arr(np.asarray(hwm, np.float32) / 255, 1.2 * k)
    ink_a = field * (1 - fmask * (1 - hmask)) * (1 - np.maximum(keep, keep_t)) * (1 - hw) * 0.96
    alb = alb * (1 - ink_a[..., None]) + np.array(ORANGE, np.float32) * ink_a[..., None]
    canvas = Image.fromarray(np.clip(alb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    sk = np.asarray(skl, np.float32).copy()
    sk[..., 3] *= (1 - keep_t)
    canvas = Image.alpha_composite(canvas, Image.fromarray(sk.astype(np.uint8), "RGBA"))
    canvas = Image.alpha_composite(canvas, prints)
    return canvas.crop((G.PED_X0 * k, G.PED_Y0 * k, (G.PED_X0 + G.PED_PX_W) * k, (G.PED_Y0 + G.PED_PX_H) * k)).convert("RGB")


def main():
    os.makedirs(OUT, exist_ok=True)
    im = paint()
    im.save(os.path.join(OUT, "face.png"), optimize=True)
    print("face_paint: face.png %d x %d" % im.size)


if __name__ == "__main__":
    main()
