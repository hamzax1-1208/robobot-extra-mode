"""Maxim Tomatoes for Extra Mode: one before every boss door, one in the Star Dream Soul OS fight,
and the energy drinks inside the stages become Maxim Tomatoes. Only Extra Mode's own maps get them;
the models are loaded through the game's own ':EXFlag:' condition, which is off in the story and in Meta Knightmare."""

import glob
import os
import struct

from kpr import load, objects, s, u32

SPOTS = {
    "map/Step/Level1/Stage5/Step01.dat": (168, 138),
    "map/Step/Level2/Stage5/Step01.dat": (576, 1210),
    "map/Step/Level3/Stage6/Step01.dat": (784, 746),
    "map/Step/Level4/Stage6/Step01.dat": (368, 138),
    "map/Step/Level5/Stage6/Step01.dat": (896, 1498),
    "map/Step/Level6/Stage6/Step01.dat": (1000, 266),
    "map/Step/Etc/ArenaEx/Boss10.dat": (120, 138),
    "map/Step/Etc/ArenaEx/Boss11.dat": (120, 138),
    "map/Step/Etc/ArenaEx/Boss12.dat": (120, 138),  # the extra fights of Area 6: one screen wide (x 98-350), Kirby starts at 168
    "map/Step/Etc/ArenaEx/Boss15.dat": (301, 138),
}  # ring arena: Kirby runs on a circle of 8.2 blocks around x=432, so items must be at 432-131 or 432+131
MODEL, DRINK = "gfx/Step/Item/MaxTomato.bch.cmp", "gfx/Step/Item/GenkiDrink.bch.cmp"
ADD = ":EXFlag:" + MODEL + ":"  # nothing is ever taken away: map 0xf2 (Level6/Stage5/Step09) counts as EX in the original story too


def template():
    d = load("map/Step/Level1/Stage1/Step04.dat")
    for s_, b, x in objects(d):
        if s_ == 6 and x["kind"] == "MTomato" and x["itemAppearKind"] == "All":
            return d[b : b + u32(d, b + 8)]


def setint(o, b, key, v):
    for i in range(u32(o, b + 28)):
        if s(o, b + u32(o, b + 32 + 8 * i)) == key:
            p = b + u32(o, b + 36 + 8 * i)
            assert u32(o, p) == 1
            struct.pack_into("<i", o, p + 4, v)
            return
    raise KeyError(key)


def add_item(d, x, y, wuid):
    """append one Maxim Tomato (new item list + object at the end of the file, the rest stays where it is)"""
    o = bytearray(template())
    setint(o, 0, "x", x)
    setint(o, 0, "y", y)
    setint(o, 0, "wuid", wuid)
    t = u32(d, 0x14 + 24)
    L = [u32(d, t + 4 + 4 * i) for i in range(u32(d, t))]
    r = bytearray(d)
    assert u32(d, 8) == len(d)
    while len(r) % 4:
        r.append(0)
    a = len(r)
    r += struct.pack("<%dI" % (len(L) + 2), len(L) + 1, *L, a + 4 * (len(L) + 2)) + o
    struct.pack_into("<I", r, 0x14 + 24, a)
    struct.pack_into("<I", r, 8, len(r))
    return bytes(r)


def drinks(x, sec):
    return sec == 6 and x["kind"] == "GenkiDrink" and x.get("itemAppearKind") in ("All", "Story")


def free_wuid(f):
    m = 0
    for g in glob.glob(os.path.dirname(f) + "/*.dat"):
        for _, _, x in objects(load(g)):
            m = max(m, x.get("wuid", 0))
    return m + 50


def node_name(f):
    return "StepMapData" + f[len("map/Step/") : -4].replace("/", "") + ".dn"


def archive(drink_maps):
    """fdg/Archive.dat with one new conditional entry: the tomato model is added, the drink model always stays"""
    import fdg

    old = open(fdg.P, "rb").read()
    r = fdg.parse(old)
    assert fdg.build(r) == old
    n = len(r["F"])
    r["F"] += [ADD]
    g = r["F"].index(DRINK)
    m = r["F"].index(MODEL)
    add = {node_name(f) for f in SPOTS}
    sw = {node_name(f) for f in drink_maps}
    done = 0
    N = []
    for a, c, f in r["N"]:
        if a in add:
            assert m not in f
            f = f + [n]
            done += 1
        elif a in sw:
            assert g in f, a
            f = f if m in f else f + [n]
            done += 1
        N.append((a, c, f))
    assert done == len(add) + len(sw) and not add & sw
    r["N"] = N
    b = fdg.build(r)
    assert fdg.parse(b)["N"] == N and fdg.parse(b)["F"] == r["F"]
    return b
