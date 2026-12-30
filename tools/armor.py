"""Extra Mode: the Robobot Armor in pearl white with golden fittings, also as the Halberd and with the big drill. The
Area 6 map shows it in the scenery too. Only the pink normal form is painted; the forms with an ability keep their own
colours (that is how you recognise them). The program patch opens the copies ('gfx/..' -> 'gfe/..', 'lyt/..' ->
'lye/..') only while Extra Mode is on. build() -> {new file: contents}"""

import colorsys
import functools

import bch
import clim
import darc
import gold
import lz
from kpr import lz11

TEX = {
    "gfx/Common/Armor/Common/Body.bch.cmp": ["BodyColor"],
    "gfx/Common/ArmorHighTexture/Common/Body/Textures.bch.cmp": ["BodyColor"],
    "gfx/Step/Demo/ArmorGetFirst/Armor.bch.cmp": ["BodyColor"],
    "gfx/LvMap/Lv6.bch.cmp": ["BodyColor"],
    "gfx/Common/Armor/Final/Arm.bch.cmp": ["FinalArmorMain"],
    "gfx/Step/Gimmick/KirbyHalberd.bch.cmp": ["KirbyArmorHead01", "KirbyHalberdMain01"],
    "gfx/Step/Gimmick/KirbyHalberdLow.bch.cmp": ["KirbyArmorHead01Low", "KirbyHalberdMain01Low"],
    "gfx/Step/Demo/ChangeKirbyhalberd/Effect2.bch.cmp": ["KirbyArmorHead01High", "KirbyHalberdMain01"],
}
PAUSE = ["lyt/Pause/AbilityImage/Armor/Armor%s%s.arc.cmpbin" % (a, b) for a in ("Normal", "Final", "Halberd") for b in ("", ".JP")]
FILES = list(TEX) + PAUSE
PATTERNS = sorted({f.split(".")[0] + "." for f in FILES})
# Kirby sits in the armor on the pause pictures and stays pink: his outline there
KIRBY = {
    "Normal": [
        (98, 41),
        (101, 30),
        (105, 24),
        (114, 20.5),
        (125, 19.5),
        (134, 22),
        (141, 27),
        (146, 33),
        (149, 36),
        (149, 49.6),
        (145, 50.2),
        (141, 52),
        (134, 54.6),
        (126, 56.6),
        (119, 58.8),
        (100, 58.8),
        (95, 53),
    ],
    "Final": [
        (171.5, 88),
        (173, 79),
        (179, 75),
        (187, 74),
        (194, 78.5),
        (198.5, 84),
        (198.5, 88),
        (196.5, 93),
        (193, 98),
        (187, 101.8),
        (179, 101.8),
        (174, 98),
        (172, 92),
    ],
}
hexc = lambda h: tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def ramp(t, L):
    return tuple(max(0, min(255, round(gold.lerp(t, [(x, hexc(h)[c]) for x, h in L])))) for c in range(3))


PEARL = [
    (0, "14121e"),
    (0.25, "3a3850"),
    (0.45, "7c7c9c"),
    (0.62, "b4b8d2"),
    (0.78, "dcdfee"),
    (0.90, "f4f5fb"),
    (1, "ffffff"),
]  # brightness of the pink -> pearl white with bluish shadows
TRIM = [(0, "1e0e00"), (0.30, "6a3a00"), (0.55, "b87408"), (0.75, "eaa818"), (0.90, "ffd850"), (1, "fff2b0")]  # cream -> gold


@functools.lru_cache(None)
def paint(c, light=1.22):
    r, g, b = c[:3]
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    h *= 360
    a = tuple(c[3:])
    L = (0.3 * r + 0.59 * g + 0.11 * b) / 255
    if (h >= 305 or h <= 12) and s > 0.14:
        p = ramp(min(1, v * (1 - 0.42 * s) * light), PEARL)  # pink (v .95, s .5) -> about .92, dark pink edges -> dark
        q = (
            min(1, max(0, (s - 0.70) / 0.14)) if v > 0.35 and (h >= 345 or h <= 12) else 0
        )  # the pure red parts stay, with a soft change in between
        return tuple(round(x * (1 - q) + y * q) for x, y in zip(p, c)) + a
    if 22 < h < 70 and s > 0.16:
        return ramp(min(1, L * 1.04), TRIM) + a  # cream parts
    return tuple(c)


@functools.lru_cache(None)
def block(b):
    P = bch.etcblock(int.from_bytes(b, "little"))
    Q = [paint(c) for c in P]
    return b if Q == P else gold.etc_block(Q)  # nothing to paint: the block stays exactly as it is


def size(t):
    return sum((t["w"] >> i) * (t["h"] >> i) * bch.FMT[t["fmt"]][1] // 8 for i in range(t["mips"]))


def model(d, names):
    m = bch.Bch(d)
    T = {t["name"]: t for t in m.textures()}
    for n in names:
        t = T[n]
        o = t["off"]
        f = t["fmt"]
        z = size(t)
        assert f in (12, 13)
        for q in range(o + (8 if f == 13 else 0), o + z, 8 * (f - 11)):
            m.d[q : q + 8] = block(bytes(m.d[q : q + 8]))  # blocks of 4x4 points; the transparency before each block stays
    return bytes(m.d)


def pause(o, kind):
    A = darc.read(o)
    k = [k for k in A if k.endswith("Image.bclim")]
    assert len(k) == 1
    v = A[k[0]]
    assert o.count(v) == 1
    w, h, f, W, H = clim.info(v)
    d = bytearray(o)
    Q = KIRBY.get(kind)
    gold.recolour(d, o.find(v), W, H, f, lambda c, x, y: tuple(c) if Q and gold.inside(x + 0.5, y + 0.5, Q) else paint(tuple(c), 1.08))
    return bytes(d)


def new(f, old):
    return model(old, TEX[f]) if f in TEX else pause(old, f.split("/Armor/Armor")[1].split(".")[0])


GROUPS = [[f for f in FILES if "Effect2" in f], [f for f in FILES if "KirbyHalberd." in f]]
GROUPS.append(
    [f for f in FILES if f not in GROUPS[0] + GROUPS[1]]
)  # three parts that take about the same time (the build makes them side by side)


def build(files=FILES):
    r = {}
    same = {}
    for f in files:
        c0 = open(f, "rb").read()
        old = lz11(c0)
        if c0 not in same:
            n = new(f, old)
            assert len(n) == len(old) and n != old
            same[c0] = lz.pack(n)
            assert lz11(same[c0]) == n  # the Japanese pause pictures are the same as the others
        r[gold.newname(f)] = same[c0]
    return r
