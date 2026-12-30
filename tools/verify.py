"""Independent check of the finished mod against the original game files. verify.py [folder of the mod]; exit 0 = everything as intended"""

import collections
import os
import re
import struct
import sys
from multiprocessing import Pool

import paths
from kpr import load, lz11, objects, u32

BUILD = paths.MOD


def newenemies(f, o, E, old):
    """added enemies of Extra Mode: each one is a copy of an enemy of the same room (other place and number only),
    stands on flat floor with room above or floats in open air or water,
    is not close to another enemy or to the place where Kirby starts, and has a number nothing else in the stage uses"""
    import glob

    err = []
    g = u32(o, u32(o, 0x14 + 8))
    W, H = u32(o, g), u32(o, g + 4)
    cell = lambda c, r: o[g + 8 + 4 * (r * W + c) : g + 12 + 4 * (r * W + c)] if 0 <= c < W and 0 <= r < H else None
    nums = set()
    src = f.replace("StpX", "Step", 1)

    def ints(v):
        return (
            set()
            if isinstance(v, bool)
            else {v}
            if isinstance(v, int)
            else set().union(*[ints(k) for k in (v.values() if isinstance(v, dict) else v)])
            if isinstance(v, (dict, list)) and v
            else set()
        )

    for x in glob.glob(os.path.dirname(src) + "/*.dat"):
        for _, _, y in objects(load(x)):
            nums |= ints(y)
    key = lambda y: {k: v for k, v in y.items() if k not in ("x", "y", "wuid")}
    kinds = [key(y) for _, y in old]
    start = [y for q, _, y in objects(o) if q == 5 and y["kind"] == "StartPortal"]
    if len(E) > 4 or len({y["wuid"] for _, y in E}) != len(E):
        err.append("too many or the same number twice")
    for i, (b, y) in enumerate(E):
        c, r = y["x"] // 16, y["y"] // 16
        k = cell(c, r)
        up = [cell(c, r + j) for j in range(3)]
        around = [cell(c + a, r + j) for a in range(-2, 3) for j in range(-2, 3)]
        floor = (
            y["y"] % 16 == 0
            and set(up) == {k}
            and all(
                cell(c + a, r - 1)[1::2] == b"\0\0" and cell(c + a, r - 1)[2] in (1, 0x1A, 0x27) and cell(c + a, r) == k
                for a in (-2, -1, 0, 1, 2)
            )
        )
        z = u32(o, 0x14) + 8
        full = [
            (c + a, r + j)
            for a in range(-4, 5)
            for j in range(-4, 5)
            if 0 <= c + a < W and 0 <= r + j < H and o[z + 2 * ((r + j) * W + c + a) :][:2] != b"\xff\xff"
        ]  # breakable blocks near it
        if full:
            err.append("blocks near %r" % ((y["kind"], y["x"], y["y"], full[:3]),))
        if key(y) not in kinds:
            err.append("not a copy of an enemy of this room: %r" % y)
        if k not in (bytes(4), bytes((8, 0, 0, 0))) or not (floor or set(around) == {k}):
            err.append("bad place %r" % ((y["kind"], y["x"], y["y"]),))
        if y["wuid"] in nums or not 99 < y["wuid"] < 1322:
            err.append("number already used: %d" % y["wuid"])
        if any(max(abs(z["x"] - y["x"]), abs(z["y"] - y["y"]) * 1.5) < 47 for j, (_, z) in enumerate(old + E) if j != len(old) + i):
            err.append("too close to another enemy %r" % ((y["kind"], y["x"], y["y"]),))
        if any(abs(z["x"] - y["x"]) < 112 and abs(z["y"] - y["y"]) < 80 for z in start):
            err.append("too close to the entrance")
    return err


FREEZE = {("Poppybrosjr", "Wait"), ("Poppybrosjr", "LaneWait"), ("Gabon", "Wait")}


def chk(a):
    root, f = a
    o = load(f.replace("StpX", "Step", 1))
    d = open(root + "/romfs/" + f, "rb").read()
    err = []
    c = collections.Counter()
    A, B = objects(o), objects(d)
    A, B = list(A), list(B)
    E = [(b, y) for q, b, y in B if q == 8 and b >= len(o) - 3]
    B = [t for t in B if not (t[0] == 8 and t[1] >= len(o) - 3)]  # more enemies: at the end of the file
    if E:
        err += newenemies(f, o, E, [(b, y) for q, b, y in B if q == 8])
        c["new enemies"] += len(E)
        c["rooms with new enemies"] += 1
    add = len(B) - len(A)
    if add not in (0, 1):
        return f, ["%d objects more" % add], c
    if add == 0 and not E and len(o) != len(d):
        err.append("size differs")
    if add == 1:
        new = [y for q, b, y in B if b >= len(o) - 3]
        c["added " + new[0]["kind"]] += 1
        if len(new) != 1 or new[0]["kind"] != "MTomato":
            err.append("unexpected new object")
        B = [t for t in B if t[1] < len(o) - 3]
    if [(q, b) for q, b, _ in A] != [(q, b) for q, b, _ in B]:
        err.append("object places differ")
    ok = (
        set(range(8, 12)) | (set(range(0x14 + 24, 0x14 + 28)) if add else set()) | (set(range(0x14 + 32, 0x14 + 36)) if E else set())
    )  # file size, pointers to the item list and the enemy list
    for (q, b, x), (_, _, y) in zip(A, B):
        for k in x.keys() | y.keys():
            if x.get(k) != y.get(k):
                if k == "level" and (q in (7, 8) or (q == 5 and x["kind"] == "ArmorMBoss")) and y[k] > x[k]:
                    c["stronger " + ("enemy" if q == 8 else "mid-boss")] += 1
                elif k == "size" and q == 8:
                    c["size"] += 1
                elif k == "kind" and q == 6 and (x[k], y[k]) == ("GenkiDrink", "MTomato"):
                    c["drink -> tomato"] += 1
                else:
                    err.append("unexpected change %s %s: %r -> %r" % (x["kind"], k, x.get(k), y.get(k)))
        if x != y:
            ok |= set(range(b, b + u32(o, b + 8)))
    for q, b, y in objects(d):  # these scripts pause (3 - level) times: from Lv3 on they never pause and the whole game stands still
        if q == 8 and (y["kind"], y["variation"]) in FREEZE and y["level"] > "Lv2":
            err.append("the game would stand still: %s %s %s at %d,%d" % (y["kind"], y["variation"], y["level"], y["x"], y["y"]))
    if any(o[i] != d[i] and i not in ok for i in range(min(len(o), len(d)))):
        err.append("bytes changed outside the edited objects")
    return f, err, c


EXDIR = {"gfe": "gfx", "lye": "lyt", "ptel": "ptcl", "mse": "msg", "sne": "snd"}  # folders with Extra Mode copies -> original folder
ROOT = [BUILD]


def isturk(x):
    return bool(re.search(r"[._]TUR\.|/TR_Turkish/", x))


def base(x):
    """the file an Extra Mode copy was made from: the game's own one, or the mod's own Turkish one"""
    top, rest = x.split("/", 1)
    if top == "sne":
        return open("snd/" + rest, "rb").read()
    return open((ROOT[0] + "/romfs/" if isturk(x) else "") + EXDIR[top] + "/" + rest, "rb").read()


def goldfile(x, b):
    """a gold copy of a cube file: only picture data / colour values may differ, transparency must stay, and the changed
    pixels must be golden -> True or what is wrong"""
    import bch
    import clim
    import darc

    top, rest = x.split("/", 1)
    o, n = lz11(base(x)), lz11(b)
    ok = []
    pics = []
    if len(o) != len(n):
        return "size differs"
    if top == "gfe":
        m = bch.Bch(o)
        for t in m.textures():
            if t["name"] in ("IcCubeBody", "Ref", "Light", "IcCubeCapBody1", "IcCube"):
                ok.append((t["off"], t["off"] + sum(t["size"] >> 2 * k for k in range(t["mips"]))))
                pics.append((t["off"], t["w"], t["h"], t["fmt"]))
    elif top == "lye":
        for k, v in darc.read(o).items():
            if k.endswith(".bclim") and "IcCube" in k:
                at = o.find(v)
                w, h, f, W, H = clim.info(v)
                ok.append((at, at + len(v) - 0x28))
                pics.append((at, W, H, f))
    else:
        for i in range(3):
            q = 0x50 + 0x1C * i
            for k in range(u32(o, q + 8)):
                e = u32(o, u32(o, q + 12) + 8 * k) + 0x430
                ok.append((e, e + 96))
                V = struct.unpack_from("<24f", n, e)
                for j in range(0, 24, 4):  # r g b 1
                    if V[j + 3] != 1 or not 1 >= V[j] >= V[j + 1] >= V[j + 2] > 0:
                        return "sparkle colour is not warm: %r" % (V[j : j + 4],)
    out = [i for i in range(len(o)) if o[i] != n[i] and not any(a <= i < z for a, z in ok)]
    if len(out) > (24 if "Item/IcCube.bch" in x else 0):
        return "%d bytes changed outside the pictures" % len(out)  # 6 constant colours of the see-through cube
    tot = [0, 0, 0]
    c = 0
    for at, w, h, f in pics:
        for p, q in zip(bch.decode(o, at, w, h, f), bch.decode(n, at, w, h, f)):
            for i, j in zip(p, q):
                if i[3] != j[3]:
                    return "transparency changed"
                if i != j and j[3] > 100:
                    c += 1
                    tot = [r + s for r, s in zip(tot, j)]
    if (
        "Item/IcCube.bch" in x
    ):  # the cube in the stages: every plain part (transparency 0) of the body picture must be strong gold, or it looks white in the game
        t = [t for t in m.textures() if t["name"] == "IcCubeBody"][0]
        P = [i for r in bch.decode(n, t["off"], t["w"], t["h"], t["fmt"]) for i in r if i[3] == 0]
        pale = [i for i in P if not (i[0] > i[1] > i[2] and i[2] < 0.68 * i[0])]
        if len(P) < 400 or len(pale) > len(P) * 0.01:
            return "%d of %d plain points of the cube are not gold: %r" % (len(pale), len(P), pale[:3])
    if top != "ptel" and not (c and tot[0] > tot[1] > tot[2]):
        return "not golden: %s" % [t // max(c, 1) for t in tot]
    return True


def itemfile(x, b):
    """star or 1-Up of Extra Mode: only the colours of the corner points and the small picture may differ (transparency
    stays); each star keeps its own kind of colour; the 1-Up is golden"""
    import bch
    import verts

    o, n = lz11(base(x)), lz11(b)
    m = bch.Bch(o)
    ok = []
    hue = []
    if len(o) != len(n):
        return "size differs"
    for t in m.textures():
        z = t["off"] + sum(t["size"] >> 2 * k for k in range(t["mips"]))
        ok.append((t["off"], z))
        P, Q = [bch.decode(d, t["off"], t["w"], t["h"], t["fmt"]) for d in (o, n)]
        if any(i[3] != j[3] for r, s in zip(P, Q) for i, j in zip(r, s)):
            return "transparency changed"
        c = [j for r, s in zip(P, Q) for i, j in zip(r, s) if i != j and j[3] > 100]
        s = [sum(i[k] for i in c) for k in range(3)]
        if not s[0] > s[1] > s[2] > 0:
            return "not golden: %r" % s
    if "PointStar" in x:
        for a in verts.meshes(m):
            V = [a["at"] + j * a["stride"] + a["color"] for j in range(a["n"])]
            ok += [(v, v + 3) for v in V]
            C = [n[v : v + 3] for v in V if max(o[v : v + 3]) - min(o[v : v + 3]) >= 12]
            hue.append([sum(c[k] for c in C) / len(C) for k in range(3)])
        (br, bg, bb), (gr, gg, gb), (rr, rg, rb), (yr, yg, yb) = hue
        if not (bb > bg > br and gg > gr and gg > gb and rr > 2 * rg and rr > rb and yr > yg > 2 * yb):
            return "a star lost its colour: %r" % hue
    out = [i for i in range(len(o)) if o[i] != n[i] and not any(a <= i < z for a, z in ok)]
    return True if not out else "%d bytes changed elsewhere" % len(out)


ARMORPICS = {
    "Common/Body": ("BodyColor",),
    "Body/Textures": ("BodyColor",),
    "ArmorGetFirst/Armor": ("BodyColor",),
    "LvMap/Lv6": ("BodyColor",),
    "Final/Arm": ("FinalArmorMain",),
    "Gimmick/KirbyHalberd": ("KirbyArmorHead01", "KirbyHalberdMain01"),
    "Gimmick/KirbyHalberdLow": ("KirbyArmorHead01Low", "KirbyHalberdMain01Low"),
    "ChangeKirbyhalberd/Effect2": ("KirbyArmorHead01High", "KirbyHalberdMain01"),
}
ARMORDIRS = (
    "romfs/gfe/Common/Armor/",
    "romfs/gfe/Common/ArmorHighTexture/",
    "romfs/gfe/Step/Demo/ArmorGetFirst/",
    "romfs/gfe/Step/Demo/ChangeKirbyhalberd/",
    "romfs/gfe/Step/Gimmick/KirbyHalberd",
    "romfs/gfe/LvMap/Lv6.",
    "romfs/lye/Pause/AbilityImage/Armor/",
)


def armorfile(x, b):
    """white Robobot Armor of Extra Mode: only its own pictures may differ (in every size), the transparency stays, the
    pink is gone and has become a light grey or white, Kirby on the pause pictures stays as he is,
    colours that are neither pink nor cream stay the same"""
    import bch
    import clim
    import darc

    o, n = lz11(base(x)), lz11(b)
    ok = []
    pics = []
    pause = "/Pause/" in x
    if len(o) != len(n):
        return "size differs"
    if pause:
        k = [k for k in darc.read(o) if k.endswith("Image.bclim")]
        v = darc.read(o)[k[0]]
        if len(k) != 1 or o.count(v) != 1:
            return "which picture?"
        at = o.find(v)
        w, h, f, W, H = clim.info(v)
        ok.append((at, at + len(v) - 0x28))
        pics.append((at, W, H, f))
    else:
        want = ARMORPICS["/".join(x.split(".")[0].split("/")[-2:])]
        T = {t["name"]: t for t in bch.Bch(o).textures()}
        for a in want:
            t = T[a]
            q = t["off"]
            for i in range(t["mips"]):
                w, h = t["w"] >> i, t["h"] >> i
                z = w * h * bch.FMT[t["fmt"]][1] // 8
                ok.append((q, q + z))
                pics.append((q, w, h, t["fmt"]))
                q += z
    out = [i for i in range(len(o)) if o[i] != n[i] and not any(a <= i < z for a, z in ok)]
    if out:
        return "%d bytes changed outside the pictures" % len(out)
    red = lambda c: c[0] > 90 and c[1] < 0.34 * c[0] and c[2] < 0.46 * c[0]
    pink = lambda c: c[0] > c[1] + 45 and c[2] > c[1] + 12 and c[0] > 90 and not red(c)
    before = left = white = reds = kept = other = moved = kirby = same = 0
    box = (
        ((95, 19, 150, 60), (105, 30, 140, 50))
        if "ArmorNormal." in x
        else ((171, 74, 200, 103), (177, 80, 193, 97))
        if pause and "ArmorFinal." in x
        else None
    )
    within = lambda X, y, b: (
        b[0] <= X < b[2] and b[1] <= y < b[3]
    )  # Kirby in the armor on two of the pause pictures: his surroundings, and an area that shows nothing but him
    for at, w, h, f in pics:
        P, Q = bch.decode(o, at, w, h, f), bch.decode(n, at, w, h, f)
        for y, (r, s) in enumerate(zip(P, Q)):
            for X, (i, j) in enumerate(zip(r, s)):
                if i[3] != j[3]:
                    return "transparency changed"
                if pause and i[3] < 40:
                    continue
                if box and within(X, y, box[0]):
                    if within(X, y, box[1]):
                        kirby += 1
                        same += i == j
                elif pink(i):
                    before += 1
                    left += pink(j)
                    white += max(j[:3]) - min(j[:3]) < 60
                elif i[0] > 110 and i[1] < 0.14 * i[0] and i[2] < 0.3 * i[0]:
                    reds += 1
                    kept += red(j)  # pure red parts stay red
                elif i[2] >= i[0]:
                    other += 1
                    moved += (
                        sum(abs(a - b) for a, b in zip(i[:3], j[:3])) / 3
                    )  # blue, green, grey, black: only the packing in blocks of 4x4 points may move them a little
    if box and same < kirby:
        return "Kirby changed: %d of %d points" % (kirby - same, kirby)
    if left > 0.03 * before or white < 0.95 * before or before < 300:
        return "pink left %d, white %d of %d" % (left, white, before)
    if kept < 0.75 * reds:
        return "red parts lost: %d of %d" % (reds - kept, reds)
    return moved / max(other, 1) < 6 or "other colours moved by %.1f" % (moved / other)


def creditfile(x, b):
    """staff credits of Extra Mode: only the three frame pictures (transparency stays, golden) and five colours in the layouts may differ"""
    import clim
    import darc

    o, n = lz11(base(x)), lz11(b)
    A, B = darc.read(o), darc.read(n)
    ok = []
    tint = 0
    if len(o) != len(n) or list(A) != list(B):
        return "size or contents differ"
    for k in A:
        f = k.split("/")[-1]
        at = o.find(A[k])
        if f in ("Monitor.bclim", "StickerL.bclim", "StickerR.bclim"):
            ok.append((at, at + len(A[k]) - 0x28))
            C = [(i, j) for r, s in zip(clim.decode(A[k]), clim.decode(B[k])) for i, j in zip(r, s)]
            if any(i[3] != j[3] for i, j in C):
                return "transparency changed: " + f
            t = [sum(j[c] for i, j in C if j[3] > 100) for c in range(3)]
            if not t[0] > t[1] > t[2] > 0 or sum(i != j for i, j in C) < len(C) // 4:
                return "not golden: %s %r" % (f, t)
        elif f in ("BaseUp.bclyt", "BaseLo.bclyt"):
            d = [i for i in range(len(A[k])) if A[k][i] != B[k][i]]
            g = []
            for i in d:
                if not g or i > g[-1] + 3:
                    g.append(i)
            for i in g:
                c = B[k][i : i + 3]
                if not c[0] > c[1] >= c[2]:
                    return "colour is not warm: %s %s" % (f, c.hex())
                ok.append((at + i, at + i + 4))
                tint += 1
    out = [i for i in range(len(o)) if o[i] != n[i] and not any(a <= i < z for a, z in ok)]
    return (tint == 5 or "%d colours" % tint) if not out else "%d bytes changed elsewhere" % len(out)


NEWPARTS = {
    "root/anim/FileBtn_ExtraWon.bclan": "root/anim/FileBtn_Platinum.bclan",
    "root/timg/KirbyIconExtraWon.bclim": "root/timg/KirbyIconPlatinum.bclim",
}


def medalparts(B):
    """the two new parts of the file button layouts: the platinum animation with only the names changed, and a picture
    of the same kind with the same transparency -> True or what is wrong"""
    import clim

    a, p = NEWPARTS
    if a not in B or p not in B:
        return "medal is missing"
    if B[a].replace(b"KirbyIconExtraWon", b"KirbyIconPlatinum").replace(b"ExtraWon\0", b"Platinum\0") != B[NEWPARTS[a]] or len(B[a]) != len(
        B[NEWPARTS[a]]
    ):
        return "medal animation differs"
    P, Q = clim.decode(B[NEWPARTS[p]]), clim.decode(B[p])
    C = [(i, j) for r, s in zip(P, Q) for i, j in zip(r, s)]
    m = [j for i, j in C if i != j]
    return (
        clim.info(B[NEWPARTS[p]]) == clim.info(B[p])
        and all(i[3] == j[3] for i, j in C)
        and 300 < len(m) < 1000
        and sum(j[0] for j in m) > 1.5 * sum(j[2] for j in m)
        or "medal picture"
    )


def medalfile(x, b):
    """file button layout: everything of the original unchanged, plus the two parts of the medal; or the new model of
    the upper screen: only the two pictures differ from the platinum one"""
    import bch
    import darc

    if x.startswith("gfx/"):
        o, n = lz11(open(x.replace("ExtraWon", "Platinum"), "rb").read()), lz11(b)
        T = [t for t in bch.Bch(o).textures() if t["name"] != "KirbyMedalA"]
        R = [(t["off"], t["off"] + t["size"]) for t in T]
        return (
            len(o) == len(n)
            and len(T) == 2
            and all(any(a <= i < z for a, z in R) for i in range(len(o)) if o[i] != n[i])
            and o != n
            or "other parts changed"
        )
    A, B = darc.read(lz11(open(x, "rb").read())), darc.read(lz11(b))
    if set(B) - set(A) != set(NEWPARTS) or any(B[k] != v for k, v in A.items()):
        return "other parts changed"
    return medalparts(B)


def titlefile(x, b):
    """a title layout: only the 6 pictures "Area <n>  <name>" and their transparency may differ; the old lettering must
    still be there on both sides of the EX -> True or what is wrong"""
    import re

    import clim
    import darc

    o, n = lz11(base(x)), lz11(b)
    A, B = darc.read(o), darc.read(n)
    ok = []
    full = 0
    if len(o) != len(n) or list(A) != list(B):
        return "size or contents differ"
    for k in A:
        q = re.match(r".*/Lv(\d)Name(A?)_\w+\.bclim$", k)
        if not q:
            if A[k] != B[k]:
                return "other part changed: " + k
            continue
        at = o.find(A[k])
        ok.append((at, at + len(A[k]) - 0x28))
        if A[k] == B[k]:
            return "not changed: " + k
        if q[2]:
            continue
        ka = k.replace("Name_", "NameA_")
        look = lambda d: [[tuple(c[:3]) + (m[0],) for c, m in zip(r, s)] for r, s in zip(clim.decode(d[k]), clim.decode(d[ka]))]
        P, Q = look(A), look(B)
        W = len(P[0])
        col = lambda R, x: [r[x] for r in R]
        solid = lambda R: [x for x in range(W) if any(r[x][3] >= 250 for r in R)]
        p, q2 = solid(P), solid(Q)
        if q2[0] < 2 or q2[-1] > W - 3:
            return "lettering touches the edge: " + k
        if abs(q2[0] + q2[-1] - W + 1) > 3:
            return "lettering is not centred: %s %r" % (k, (q2[0], q2[-1]))
        same = lambda x, d: 0 <= x + d < W and all(u == v or u[3] < 250 for u, v in zip(col(P, x), col(Q, x + d)))
        d0, d1 = q2[0] - p[0], q2[-1] - p[-1]  # fully solid pixels: identical, only moved
        old, new = p[-1] - p[0] + 1, q2[-1] - q2[0] + 1  # EX takes 33 columns; the picture has room for 250
        if new == old + 33:
            left = [x for x in p if same(x, d0)]
            cut = next((x for x in p if not same(x, d0)), p[-1] + 1)
            if not left or not all(same(y, d1) for y in p if y >= cut) or not 20 < cut - p[0] < 90:
                return "lettering changed: " + k
            full += 1
        elif old + 33 <= 250:
            return "squeezed although there is room: " + k
        elif not 246 <= new <= 252:
            return "squeezed to the wrong width: %s %d" % (k, new)
    out = [i for i in range(len(o)) if o[i] != n[i] and not any(a <= i < z for a, z in ok)]
    if out or len(ok) != 12:
        return "%d bytes changed outside the titles, %d pictures" % (len(out), len(ok))
    SQUEEZED.append(6 - full)
    return True


SQUEEZED = []


def musicfile(x, b):
    """a boss track: same kind of file as the one it replaces (2 channels, same blocks), loops, decodes without an error
    from start to end, and is as loud as the original (1 dB)"""
    import subprocess
    import tempfile

    import cstm
    import music
    import tune

    o, n = cstm.info(base(x)), cstm.info(b)
    L = []
    if (
        any(o[k] != n[k] for k in ("codec", "ch", "bsize", "bsamp", "ver", "refs", "dataref"))
        or not n["loop"]
        or n["start"] % n["bsamp"]
        or not 0 < n["start"] < n["end"]
        or n["size"] != len(b)
    ):
        return "header: %r" % n
    with tempfile.TemporaryDirectory() as t:
        for k, d in (("o", base(x)), ("n", b)):
            open(t + "/" + k, "wb").write(d)
            p = subprocess.run([music.CONVERTER, "dec", t + "/" + k, t + "/" + k + ".wav"], capture_output=True, text=True)
            L.append(tune.lufs(*tune.load(t + "/" + k + ".wav")))
            if k == "n" and p.returncode:
                return "does not decode cleanly: " + p.stdout
    CHANGED["music"] += 1
    return bool(abs(L[0] - L[1]) < 1) or "loudness %.1f instead of %.1f" % (L[1], L[0])


def titletext(x, b):
    """pause screen texts: only "Stage 1".."Stage 8" may differ, by " EX" at the end"""
    import msbt

    n, o = msbt.parse(b), msbt.parse(base(x))
    L, M = msbt.labels(n), msbt.labels(o)
    if L != M or len(n["text"]) != len(o["text"]):
        return "labels differ"
    ch = {k for k in M if n["text"][L[k]] != o["text"][M[k]]}
    if ch != {"HeaderStage%d" % i for i in range(1, 9)}:
        return "changed texts: %r" % sorted(ch)
    t = lambda r, j: r["text"][j].decode("utf-16le")
    return all(t(n, L[k]) == t(o, M[k])[:-1] + " EX\0" and t(o, M[k])[-1] == "\0" for k in ch)


def copynames(rest, ips):
    """the names in the program patch, the Extra Mode copies in the mod and the files in the game must fit together"""
    import re

    inpatch = {m[0][:-1].decode() for m in re.finditer(rb"(?:gfx|lyt|ptcl|msg|snd)/[\w/*]+\.\0", ips)}
    G = set(open(paths.NAMES).read().split("\n")) | {x[6:] for x in rest if isturk(x) and x[6:].split("/")[0] not in EXDIR}
    want = {EXDIR[x[6:].split("/")[0]] + "/" + x[6:].split("/", 1)[1] for x in rest if x[6:].split("/")[0] in EXDIR}
    use = {q: {f for f in G if re.match(re.escape(q).replace(r"\*", "[^/]+"), f)} for q in inpatch}
    hit = set().union(*use.values())
    clash = [f for f in G if f.lower().split("/")[0] in EXDIR]
    print(
        "names in the program patch",
        len(inpatch),
        "| files in the game they stand for",
        len(hit),
        "| copies in the mod",
        len(want),
        "| names without a file",
        sum(not v for v in use.values()),
        "| folder name already used by the game:",
        len(clash),
    )
    return hit == want and all(use.values()) and not clash


# ---------- Turkish
PANES = {"IcCubeComplete": {"EU_ENG1", "Number", "EU_ENG2", "EU_ENG3", "Excla"}, "DuelInfo": {"DrawPic"}}
ITALIAN = {"NewIcon": {"NewIconPic", "NewIconLightPic"}}  # places that were moved or resized
CHANGED = collections.Counter()


def twinfile(x, b):
    """a Turkish picture or model file: made from the English one (the Arena result from the Italian one); only
    pictures, the listed places and the listed corner points may differ"""
    import bch
    import clim
    import clyt
    import darc

    e = re.sub(r"([._])TUR\.", r"\1ENG.", x)
    raw = open(e, "rb").read()
    if raw == b:
        CHANGED["files without writing (same as English)"] += 1
        return True
    it = "Arena/ResultLang" in x
    eng = lz11(raw)
    o = lz11(open(e.replace(".ENG.", ".EU_ITA."), "rb").read()) if it else eng
    n = lz11(b)
    if x.startswith("gfx/"):
        m = bch.Bch(o)
        ok = [(t["off"], t["off"] + t["size"]) for t in m.textures()]
        if len(o) != len(n):
            return "size differs"
        out = [i for i in range(len(o)) if o[i] != n[i] and not any(p <= i < q for p, q in ok)]
        if "FileLang" in x:
            g = lz11(open(e.replace(".ENG.", ".EU_GER."), "rb").read())
            out = [
                i for i in out if not (0x58C <= i < 0x9F4 and n[i] == g[i])
            ]  # word and number may stand where the German version has them
        pts = {(i - 0x9D80) // 16 for i in out} if "FileLang" in x else out
        if "FileLang" in x and not pts <= set(range(12, 24)) or "FileLang" not in x and out:
            return "changed outside the texture: %r" % sorted(pts)[:8]
        CHANGED["models"] += 1
        return True if any(o[p:q] != n[p:q] for p, q in ok) else "texture not changed"
    A, B = darc.read(o), darc.read(n)
    c = 0
    if "TitleMenu/MainLang" in x:
        B = {k: v for k, v in B.items() if k not in NEWPARTS}  # (checked by medalparts)
    if list(A) != list(B):
        return "contents differ"
    E = {re.sub(r"_(ENG|EU_ENG|US_ENG|JPN)(?=\.bclim)", "", k): v for k, v in darc.read(eng).items()}
    for k in A:
        if A[k] == B[k]:
            continue
        name = k.split("/")[-1].split(".")[0]
        if k.endswith(".bclim"):
            p, q = clim.info(A[k]), clim.info(B[k])
            if p[2:] != q[2:] or len(A[k]) != len(B[k]):
                v = E.get(re.sub(r"_EU_ITA(?=\.bclim)", "", k))
                if not it or v is None or clim.info(v) != q or len(v) != len(B[k]):
                    return "other kind of picture: %s %r %r" % (k, p, q)
            if p[:2] != q[:2]:
                CHANGED["pictures with another size: " + name] += 1
            c += 1
        elif k.endswith(".bclyt"):
            P, Q = clyt.panes(A[k]), clyt.panes(B[k])
            ok = (ITALIAN if it else PANES).get(name, ())
            for r, t in zip(P, Q):
                d = {f for f in r if r[f] != t[f]}
                if d and not (r["name"] in ok and d <= {"pos", "size", "origin"}):
                    return "place changed: %s %s %r" % (k, r["name"], d)
            z = [i for i in range(len(A[k])) if A[k][i] != B[k][i]]
            if (
                len(P) != len(Q)
                or len(A[k]) != len(B[k])
                or not all(any(r["at"] + 8 <= i < r["at"] + 76 for r in P if r["name"] in ok) for i in z)
            ):
                return "layout changed: " + k
        else:
            return "other part changed: " + k
    CHANGED["pictures"] += c
    CHANGED["files with new pictures"] += 1
    return True if c else "nothing new in it"


def fontfile(x, b):
    """a letter font: every old letter looks the same and is as wide as before; the six Turkish letters are there"""
    import numpy as np

    import bcfnt
    from fontlook import cell, sheets

    A, B = bcfnt.Font(lz11(open(x, "rb").read())), bcfnt.Font(lz11(b))
    S, T = sheets(A), sheets(B)
    g = lambda f, s, c: (lambda k, y, x_: s[k][y : y + f.cellh, x_ : x_ + f.cellw])(*cell(f, f.cmap[c]))
    new = set(B.cmap) - set(A.cmap)
    if (A.cellw, A.cellh, A.fmt) != (B.cellw, B.cellh, B.fmt) or set(A.cmap) - set(B.cmap):
        return "letters missing or other size"
    if any(A.cwdh.get(A.cmap[c]) != B.cwdh.get(B.cmap[c]) or A.cmap[c] != B.cmap[c] for c in A.cmap):
        return "widths differ"
    if any(
        not np.array_equal(S[i], T[i][...])
        and any(not np.array_equal(g(A, S, c), g(B, T, c)) for c in A.cmap if A.cmap[c] // (A.cols * A.rows) == i)
        for i in range(len(S))
    ):
        return "an old letter looks different"
    if not {ord(c) for c in "ıİğĞşŞ"} <= set(B.cmap) or not new <= {ord(c) for c in "ıİğĞşŞ"}:
        return "new letters: %r" % sorted(map(chr, new))
    if any(not g(B, T, c)[..., 3].any() or B.cwdh[B.cmap[c]][2] <= 0 for c in new):
        return "empty letter"
    CHANGED["letters added"] += len(new)
    return True


NOTICE = {
    "lyt/Common/TitleRights.arc.cmp": "Main",
    "lyt/Confetti/Title.arc.cmp": "BaseUp",
    "lyt/MelonMenu/Title.arc.cmp": "BaseUp",
}  # layouts with the notice
MAKER = "KasumiZX1", "2027"  # the maker of the mod: line under the notice of the title screens and an entry in the staff credits


def plain(r, k):
    """text without size codes; None if the letter size is not set back at the end"""
    import msbt

    t = msbt.text(r, k)[:-1]
    z = [ord(m) for m in re.findall("\x0e\0\x02\x02(.)", t, re.S)]
    return None if z and z[-1] != 100 else re.sub("\x0e\0\x02\x02.", "", t, flags=re.S)


def maker(f, n, o):
    """the game's own notice must still be there, complete and first"""
    if f == "StaffCredit":
        return plain(n, "ModCreator_00") == MAKER[0] and bool(plain(n, "ModCreator"))
    import msbt

    a, b = msbt.text(o, "TitleRights")[:-1], msbt.text(n, "TitleRights")
    return (
        a == "\xa92016 HAL Laboratory, Inc. / Nintendo"
        and b.startswith(a + "\n")
        and plain(n, "TitleRights") == a + "\nMod \xa9%s %s" % MAKER[::-1]
    )


def makerfile(x, b):
    """list of the credits: exactly one group more, at the beginning; place of the notice: only its height and the
    distance of its lines may differ"""
    import clyt
    import darc
    import xyml

    n = lz11(b)
    if x.endswith("NameList.bin.cmp"):
        o = lz11(open(x, "rb").read())
        v = xyml.parse(n)
        C = v["root"]["child"][0]["child"]
        g = C.pop(0)
        return v == xyml.parse(o) and [c["label"] for c in g["child"]] == ["ModCreator"]
    o = lz11(open(x, "rb").read())
    k = "root/blyt/%s.bclyt" % NOTICE[x]
    q = [p for p in clyt.panes(darc.read(o)[k]) if p["name"] == "Text"][0]["at"] + o.find(darc.read(o)[k])
    d = {(i - q) // 4 * 4 for i in range(len(o)) if o[i] != n[i]}
    v = lambda z: [struct.unpack_from("<f", z, q + i)[0] for i in (0x28, 0x70)]
    (h, g), (H, G) = v(o), v(n)
    return len(o) == len(n) and d == {0x28, 0x70} and (h, g) == (-104, 0) and 0 < H - h <= 8 and -6 <= G < 0


def textfile(x, b):
    """texts of the title menu: 6 new ones and one changed button; credits: the maker of the mod; Turkish files: the
    same names as in the English file"""
    import msbt

    o = msbt.parse(open(x.replace("TR_Turkish", "US_English"), "rb").read())
    n = msbt.parse(b)
    L, M = set(msbt.labels(n)), set(msbt.labels(o))
    menu = x.endswith("/TitleMenu.msbt")
    raw = lambda r, k: bytes(r["text"][msbt.labels(r)[k]])
    f = x.split("/")[-1][:-5]
    two = f == "StaffCredit"
    if f in ("StaffCredit", "Title", "CommonUI") and not maker(f, n, o):
        return "maker of the mod is wrong"
    if M - L or len(L - M) != (6 if menu else 2 if two else 0):
        return "names differ: %r" % sorted(L ^ M)[:8]
    if isturk(x):
        same = [k for k in M if raw(n, k) == raw(o, k)]
        CHANGED["Turkish texts"] += len(M) - len(same)
        CHANGED["texts equal in both languages"] += len(same)
        return True
    d = [k for k in M if raw(n, k) != raw(o, k)]
    return True if d == (["OptionShopBtnText"] if menu else [] if two else ["TitleRights"]) else "changed: %r" % d


def alltwins(rest):
    """every English file in the game has its Turkish twin in the mod (EU_ENG is never asked for: in Turkish the program
    always says region US)"""
    G = [f for f in open(paths.NAMES).read().split("\n") if re.search(r"[._]ENG\.|^msg/US_English/", f) and ".EU_ENG." not in f]
    want = {re.sub(r"([._])ENG\.", r"\1TUR.", f).replace("US_English", "TR_Turkish") for f in G}
    have = {x[6:] for x in rest if isturk(x) and x[6:].split("/")[0] not in EXDIR}
    print(
        "English files in the game",
        len(G),
        "| Turkish twins in the mod",
        len(have),
        "| missing",
        sorted(want - have)[:5],
        "| too many",
        sorted(have - want)[:5],
    )
    return want == have


def files(r):
    return sorted(os.path.relpath(os.path.join(p, x), r).replace("\\", "/") for p, _, fs in os.walk(r) for x in fs)


if __name__ == "__main__":
    root = ROOT[0] = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-v" else BUILD).replace("\\", "/")
    F = files(root)
    bad = 0
    os.chdir(paths.ORIGINAL)
    maps = [x[6:] for x in F if x.startswith("romfs/map/")]
    rest = [x for x in F if not x.startswith("romfs/map/")]
    print("files", len(F), "| maps", len(maps), "| maps that would replace an original one:", sum(os.path.exists(m) for m in maps))
    bad |= not F or any(os.path.exists(m) for m in maps)
    with Pool(3) as p:
        R = p.map(chk, [(root, m) for m in maps], chunksize=8)
    E = [(f, e) for f, e, _ in R if e]
    C = sum((c for _, _, c in R), collections.Counter())
    print("maps with problems", len(E), E[:3])
    print("changes in Extra Mode maps:", dict(C))
    bad |= bool(E)
    import fdg

    kinds = collections.Counter()
    for x in rest:
        b = open(root + "/" + x, "rb").read()
        if x.startswith("romfs/mse/"):
            g = titletext(x[6:], b)
            kinds["title texts"] += 1
        elif x.endswith(".msbt"):
            g = textfile(x[6:], b)
        elif x.startswith("romfs/font/"):
            g = fontfile(x[6:], b)
        elif x.endswith("Archive.dat"):
            n, o = fdg.parse(b), fdg.parse(open(x[6:], "rb").read())
            g = (
                n["F"][:-1] == o["F"]
                and [a[:2] for a in n["N"]] == [a[:2] for a in o["N"]]
                and all(set(p[2]) <= set(q[2]) for p, q in zip(o["N"], n["N"]))
            )
        elif x.endswith("Etc.bin.cmp"):
            import menu_script as S

            g = len(S.check(lz11(open(x[6:], "rb").read()), lz11(b))) == 6
        elif x.endswith("code.ips"):
            import patch_code as P

            g = b == P.ips(P.build()[0])
        elif x.startswith("romfs/sne/"):
            g = musicfile(x[6:], b)
            kinds["boss music"] += 1
        elif x.startswith(("romfs/gfe/Step/Item/PointStar.", "romfs/gfe/Step/Item/OneUp.")):
            g = itemfile(x[6:], b)
            kinds["stars and 1-Ups"] += 1
        elif x.startswith(ARMORDIRS):
            g = armorfile(x[6:], b)
            kinds["white armor"] += 1
        elif x.startswith("romfs/lye/StaffCredit/Main."):
            g = creditfile(x[6:], b)
            kinds["credits frames"] += 1
        elif x[6:].split("/")[0] in EXDIR:
            g = (titlefile if "Lang" in x else goldfile)(x[6:], b)
            kinds["title pictures" if "Lang" in x else "gold"] += 1
        elif x.startswith("romfs/lyt/TitleMenu/MainLang.TUR."):
            import darc

            B = darc.read(lz11(b))
            g = medalparts(B)
            g = twinfile(x[6:], b) if g is True else g
            kinds["medal"] += 1
        elif x.startswith(("romfs/lyt/TitleMenu/MainLang.", "romfs/gfx/TitleMenu/FileMedal/ExtraWon")):
            g = medalfile(x[6:], b)
            kinds["medal"] += 1
        elif isturk(x):
            g = twinfile(x[6:], b)
        elif x[6:] in ("yaml/Scn/StaffCredit/NameList.bin.cmp", *NOTICE):
            g = makerfile(x[6:], b)
        else:
            g = False
        bad |= g is not True
        if g is not True or "-v" in sys.argv:
            print(" ", x, len(b), "ok" if g is True else "PROBLEM: %r" % (g,))
    print("Extra Mode copies:", dict(kinds), "| titles that had to be squeezed:", sum(SQUEEZED), "of", 6 * len(SQUEEZED))
    print("Turkish:", dict(CHANGED))
    bad |= not alltwins(rest)
    bad |= not copynames(rest, open(root + "/exefs/code.ips", "rb").read())
    print("RESULT:", "PROBLEM" if bad else "good")
    sys.exit(bool(bad))
