"""Extra Mode: crystal Point Stars with glowing tips (the blue one with gold metal), golden 1-Ups, and golden frames in
the staff credits. Shapes, sizes and animations stay the same.
The program patch opens the copies ('gfx/..' -> 'gfe/..', 'lyt/..' -> 'lye/..') only while Extra Mode is on. build() ->
{new file: contents}"""

import colorsys
import math
import struct

import bch
import clim
import darc
import gold
import lz
import verts
from kpr import lz11

FILES = ["gfx/Step/Item/PointStar.bch.cmp"] + [
    "gfx/Step/Item/OneUp%s.bch.cmp" % x
    for x in ("", ".EU_ENG", ".EU_FRA", ".EU_GER", ".EU_ITA", ".EU_SPA", ".US_ENG", ".US_FRA", ".US_SPA")
]
TURK = "gfx/Step/Item/OneUp.US_ENG.bch.cmp"  # its Turkish twin gets a golden copy too (turkish.py)
CREDITS = "lyt/StaffCredit/Main.arc.cmp"
PATTERNS = ["gfx/Step/Item/PointStar.", "gfx/Step/Item/OneUp.", "lyt/StaffCredit/Main."]
hexc = lambda h: tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))
# distance from the middle (0..1) -> colour; per star: blue, green, red, yellow (order of the models in the file). The
# front of the core is at 0, the corners between the tips at about 0.4-0.5
LOOK = [
    [(0, "4fa8ff"), (0.18, "2a50ff"), (0.45, "1a0c9c"), (0.70, "2f5cff"), (0.88, "6cb4ff"), (1, "c8ecff")],
    [(0, "90ff40"), (0.18, "00b040"), (0.45, "004a3a"), (0.70, "00b84a"), (0.88, "70e840"), (1, "d4ff8c")],
    [(0, "ff7a48"), (0.18, "e00c3c"), (0.45, "5c0038"), (0.70, "e8143c"), (0.88, "ff5048"), (1, "ffb49a")],
    [(0, "ffe850"), (0.18, "ffb000"), (0.45, "b03800"), (0.70, "ffa800"), (0.88, "ffd41c"), (1, "fff59a")],
]
METAL = [
    (0, "5a3000"),
    (0.55, "b87010"),
    (0.75, "e8a820"),
    (0.88, "ffd85a"),
    (1, "fff4bc"),
]  # grey of the blue star's frame: brightness -> gold


def ramp(t, L):
    return tuple(max(0, min(255, round(gold.lerp(t, [(x, hexc(h)[c]) for x, h in L])))) for c in range(3))


def star(d):
    m = bch.Bch(d)
    M = verts.meshes(m)
    assert len(M) == 4
    for a, look in zip(M, LOOK):
        V = [a["at"] + j * a["stride"] for j in range(a["n"])]
        P = [struct.unpack_from("<3f", m.d, o) for o in V]
        C = [tuple(m.d[o + a["color"] : o + a["color"] + 4]) for o in V]
        grey = [max(c[:3]) - min(c[:3]) < 12 for c in C]
        my = (min(p[1] for p in P) + max(p[1] for p in P)) / 2
        far = max(math.hypot(x, y - my) for (x, y, z), g in zip(P, grey) if not g)
        for o, (x, y, z), c, g in zip(V, P, C, grey):
            m.d[o + a["color"] : o + a["color"] + 3] = bytes(ramp(c[0] / 255, METAL) if g else ramp(math.hypot(x, y - my) / far, look))
    t = [t for t in m.textures() if t["name"] == "StarRef"][0]
    w, h, o = t["w"], t["h"], t["off"]

    def shine(c, x, y):  # the shine is added to the colour: warm gold instead of brown
        v = max(c[:3]) / 255
        return tuple(round(255 * z) for z in colorsys.hsv_to_rgb((44 - 10 * (1 - v)) / 360, 0.42, min(1, v * 1.12))) + tuple(c[3:])

    for k in range(t["mips"]):
        gold.recolour(m.d, o, w, h, t["fmt"], shine)
        o += w * h * bch.FMT[t["fmt"]][1] // 8
        w //= 2
        h //= 2
    return bytes(m.d)


def oneup(c, x, y, h):
    r, g, b = c[:3]
    H, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    H *= 360
    if y < h // 2:  # lettering: white to light blue -> cream to gold, dark edge -> dark red
        L = (0.3 * r + 0.59 * g + 0.11 * b) / 255
        o = ramp(L, [(0, "5a0a00"), (0.35, "a02800"), (0.62, "f09010"), (0.82, "ffc83c"), (0.93, "ffe88c"), (1, "fffbe0")])
        return o + tuple(c[3:])
    if (H >= 325 or H <= 8) and 0.08 < s < 0.74 and v > 0.55:  # Kirby's pink -> gold; the cheeks -> orange; red shoes stay
        q = min(1, max(0, (s - 0.30) / 0.42))
        o = colorsys.hsv_to_rgb((49 - 23 * q) / 360, min(1, 0.42 + 0.62 * s), min(1, v * 1.02))
        return tuple(round(255 * z) for z in o) + tuple(c[3:])
    return tuple(c)


def one(d):
    m = bch.Bch(d)
    T = [t for t in m.textures() if "OneUp" in t["name"]]
    assert len(T) == 1
    t = T[0]
    w, h, o = t["w"], t["h"], t["off"]
    for k in range(t["mips"]):
        gold.recolour(m.d, o, w, h, t["fmt"], lambda c, x, y, h=h: oneup(c, x, y, h))
        o += w * h * bch.FMT[t["fmt"]][1] // 8
        w //= 2
        h //= 2
    return bytes(m.d)


FRAME = ("Monitor.bclim", "StickerL.bclim", "StickerR.bclim")
# colours in the layouts: the bright ring of the frame and the little cog wheels -> (layout, material, number of the colour, old, new)
TINT = [("BaseUp", "Line", 2, "00fff2ff", "ff7000ff")] + [
    (l, m, 0, "6e78a000", "a8740c00") for l, m in (("BaseUp", "Deco01"), ("BaseUp", "Deco02"), ("BaseUp", "Deco03"), ("BaseLo", "Deco04"))
]


def tintplace(v, mat, k):
    """where colour k of a material is stored in a layout"""
    i = v.find(b"mat1")
    n = struct.unpack_from("<I", v, i + 8)[0]
    o = [i + struct.unpack_from("<I", v, i + 12 + 4 * j)[0] for j in range(n)]
    o = [x for x in o if v[x : x + 20].split(b"\0")[0].decode() == mat]
    assert len(o) == 1
    return o[0] + 20 + 4 * k


def frames(d):
    """round picture frame with its cog rim, and the two medals below: silver and turquoise -> gold"""
    o = bytes(d)
    d = bytearray(d)
    A = darc.read(o)
    for k, v in A.items():
        b = k.split("/")[-1]
        if b in FRAME:
            at = o.find(v)
            assert o.count(v) == 1
            w, h, f, W, H = clim.info(v)
            cx, cy = (W, H) if b == "Monitor.bclim" else (w / 2, h / 2)

            def fn(c, x, y):
                r, g, q = c[:3]
                hu, s, V = colorsys.rgb_to_hsv(r / 255, g / 255, q / 255)
                hu *= 360
                if 150 < hu < 215 and s > 0.2:
                    o = colorsys.hsv_to_rgb((44 - 4 * s) / 360, 0.66, min(1, V * 1.22))
                    return tuple(round(255 * z) for z in o) + (c[3],)  # turquoise plate -> gold
                if s < 0.2:  # silver -> gold, with the light and dark bands of polished metal
                    a = math.atan2(y + 0.5 - cy, x + 0.5 - cx)
                    t = V * (0.80 + 0.20 * math.cos(4 * a + 0.5)) if c[3] > 200 else V * 0.92
                    return ramp(t, METAL) + (c[3],)
                return tuple(c)

            gold.recolour(d, at, W, H, f, fn)
    for l, m, k, old, new in TINT:
        v = A["root/blyt/%s.bclyt" % l]
        assert o.count(v) == 1
        at = o.find(v) + tintplace(v, m, k)
        assert d[at : at + 4].hex() == old, (l, m, d[at : at + 4].hex())
        d[at : at + 4] = bytes.fromhex(new)
    return bytes(d)


def build():
    r = {}
    for f in FILES + [CREDITS]:  # the Turkish 1-Up comes from turkish.py
        old = lz11(open(f, "rb").read())
        new = (star if "PointStar" in f else frames if f == CREDITS else one)(old)
        assert len(new) == len(old) and new != old
        c = lz.pack(new)
        assert lz11(c) == new
        r[gold.newname(f)] = c
    return r
