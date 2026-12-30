"""Fifth medal for the file screen: "Extra Mode finished". Made from the platinum medal: Kirby glows from orange over
ruby to violet, with a golden EX badge.
below: two new parts in lyt/TitleMenu/MainLang*.arc (picture + animation that shows it), above: one new model file.
build() -> {new file: contents}"""

import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import bch
import clim
import darc
import gold
import lz
import paths
from kpr import lz11

MODEL = "gfx/TitleMenu/FileMedal/PlatinumModel.bch.cmp"
NEWMODEL = "gfx/TitleMenu/FileMedal/ExtraWonModel.bch.cmp"
LAYOUTS = ["lyt/TitleMenu/MainLang%s.arc.cmp" % x for x in ("", ".ENG", ".EU_GER", ".EU_ITA", ".FRA", ".SPA")]
PIC = ("root/timg/KirbyIconPlatinum.bclim", "root/timg/KirbyIconExtraWon.bclim")
ANIM = ("root/anim/FileBtn_Platinum.bclan", "root/anim/FileBtn_ExtraWon.bclan")
SKY = [(0, (255, 176, 64)), (0.30, (255, 84, 70)), (0.58, (224, 32, 120)), (1, (104, 36, 214))]  # top -> bottom


def mix(t, L):
    t = max(0, min(1, t))
    for (a, p), (b, q) in zip(L, L[1:]):
        if t <= b:
            k = (t - a) / (b - a)
            return tuple(p[i] + (q[i] - p[i]) * k for i in range(3))
    return L[-1][1]


def badge(size, k=16):
    """the letters EX: cream to gold with a dark red edge, drawn large and made small -> RGBA picture as big as the medal"""
    W = size * k
    f = ImageFont.truetype(os.path.join(paths.FONTS, "ariblk.ttf"), int(W * 0.262))
    m = Image.new("L", (W, W), 0)
    d = ImageDraw.Draw(m)
    w = [d.textlength(c, font=f) * 1.0 for c in "EX"]
    gap = -W * 0.012
    X = (W - sum(w) - gap) / 2
    for c, v in zip("EX", w):
        d.text((X, W * 0.782), c, font=f, fill=255, anchor="lm")
        X += v + gap
    r = int(W * 0.026) | 1
    edge = m
    for _ in range(2):
        edge = edge.filter(ImageFilter.MaxFilter(r))
    b = m.getbbox()
    g = Image.new("RGB", (W, W))
    for y in range(W):
        g.paste(
            tuple(
                round(c)
                for c in mix(
                    (y - b[1]) / (b[3] - b[1]), [(0, (255, 252, 224)), (0.45, (255, 226, 96)), (0.55, (255, 190, 24)), (1, (255, 150, 0))]
                )
            ),
            (0, y, W, y + 1),
        )
    o = Image.new("RGBA", (W, W), (86, 4, 30, 0))
    o.putalpha(edge)
    g.putalpha(m)
    o = Image.alpha_composite(o, g)
    return o.resize((size, size), Image.BOX)


def paint(P, face):
    """P = rows of (r,g,b,a): the platinum medal; face = (middle x, y, radius of the round picture inside the rim, eyes
    (x left, x right, y, rx, ry), cheeks (the same))"""
    h, w = len(P), len(P[0])
    B = badge(w).load()
    out = []
    cx, cy, R, eyes, cheeks = face

    def spot(x, y, e):  # 1 inside one of the two ovals, soft edge
        return max(max(0, min(1, (1 - math.hypot((x + 0.5 - X) / e[3], (y + 0.5 - e[2]) / e[4])) * min(e[3:]) + 0.5)) for X in e[:2])

    for y in range(h):
        row = []
        for x in range(w):
            c = P[y][x]
            r, g, b = c[:3]
            d = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
            q = (r, g, b)
            lay = lambda q, n, t: tuple(a + (e - a) * t for a, e in zip(q, n))
            if d < R + 1:
                L = (0.3 * r + 0.59 * g + 0.11 * b) / 255
                shine = max(0, 1 - math.hypot((x + 0.5 - cx) / R + 0.05, (y + 0.5 - cy) / R + 0.62) / 0.62)
                dark = max(0, d / R - 0.72) * 0.9
                n = tuple(min(255, (v + (255 - v) * 0.45 * shine) * (1 - dark)) for v in mix((y + 0.5 - cy + R) / (2 * R), SKY))
                n = lay(n, (255, 150, 176), 0.75 * spot(x, y, cheeks))
                n = lay((r * 0.62, g * 0.45, b * 0.75), n, max(0, min(1, (L - 0.42) / 0.22))) if not spot(x, y, cheeks) else n
                n = lay(n, (r, g, b), spot(x, y, eyes))
                q = lay(q, n, max(0, min(1, R + 0.5 - d)))
            q = lay(q, B[x, y][:3], B[x, y][3] / 255)
            row.append(tuple(round(v) for v in q) + (c[3],))
        out.append(row)
    return out


BIG = (32, 32, 22.6, (25.7, 38.3, 26.6, 3.9, 7.9), (18.3, 45.6, 35.0, 3.7, 2.3))
SMALL = (20.9, 20.6, 14.4, (17.0, 25.0, 17.2, 2.7, 5.2), (12.3, 29.7, 22.8, 2.4, 1.5))


def picture(P):
    i = Image.new("RGBA", (len(P[0]), len(P)))
    i.putdata([tuple(c) for r in P for c in r])
    return i


def icon(v):
    """the small picture on the file button (RGBA, 42 x 42)"""
    w, h, f, W, H = clim.info(v)
    assert (w, h, f) == (42, 42, 0)
    full = bch.decode(v, 0, W, H, f)
    N = paint(clim.decode(v), SMALL)
    d = bytearray(v)
    for ty in range(0, H, 8):
        for tx in range(0, W, 8):
            for i in range(64):
                x, y = bch.morton(i)
                x += tx
                y += ty
                c = N[y][x] if y < h and x < w else full[y][x]
                q = ((ty // 8) * (W // 8) + tx // 8) * 256 + i * 4
                assert bytes(d[q : q + 4]) == bytes((full[y][x][3], full[y][x][2], full[y][x][1], full[y][x][0]))
                d[q : q + 4] = bytes((c[3], c[2], c[1], c[0]))
    return bytes(d)


def show(v):
    """the animation that puts this picture on the button"""
    for a, b in ((b"KirbyIconPlatinum.bclim", b"KirbyIconExtraWon.bclim"), (b"Platinum\0", b"ExtraWon\0")):
        assert v.count(a) == 1 and len(a) == len(b)
        v = v.replace(a, b)
    return v


def layout(d):
    A = darc.read(d)
    return darc.add(d, {ANIM[1]: show(A[ANIM[0]]), PIC[1]: icon(A[PIC[0]])})


def model(d):
    """the medal on the upper screen: front picture, and the back that is seen while it turns"""
    d = bytearray(d)
    T = {t["name"]: t for t in bch.Bch(bytes(d)).textures()}
    t = T["KirbyMedalPlatinum"]
    N = paint(bch.decode(bytes(d), t["off"], 64, 64, t["fmt"]), BIG)
    gold.encode(N, d, t["off"], 64, 64, t["fmt"])

    def back(c, x, y):
        if x < 14 or math.hypot(x - 13.5, y - 15.5) > 12.2:
            return c
        s = mix((y - 3) / 25, SKY)
        L = (0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]) / 255
        k = 0.55 + 0.5 * L
        return tuple(min(255, round(v * k)) for v in s) + tuple(c[3:])

    t = T["KirbyMedalPlatinumSide"]
    gold.recolour(d, t["off"], 32, 32, t["fmt"], back)
    return bytes(d)


def pack(d):
    c = lz.pack(d)
    assert lz11(c) == d
    return c


def build():
    r = {f: pack(layout(lz11(open(f, "rb").read()))) for f in LAYOUTS}
    r[NEWMODEL] = pack(model(lz11(open(MODEL, "rb").read())))
    return r
