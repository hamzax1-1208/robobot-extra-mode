"""Extra Mode: gold Code Cubes, coloured like the ones Star Dream throws in its EX fight (gold with red circuit lines).
Makes recoloured copies of the game's own files; shapes, sizes and animations stay exactly the same.
The program patch opens the copies ('gfx/..' -> 'gfe/..', 'lyt/..' -> 'lye/..', 'ptcl/..' -> 'ptel/..') only while Extra Mode is on."""

import colorsys
import struct

import bch
import clim
import darc
import lz
from kpr import lz11

FILES = [
    "gfx/Step/Item/IcCube.bch.cmp",
    "gfx/LvMap/Common/IcCubeDemo.bch.cmp",
    "gfx/LvMap/Common/SecurityWall.bch.cmp",
    "lyt/Common/IcCube.arc.cmp",
    "lyt/WMap/LoScreenCommon.arc.cmp",
    "lyt/WMap/MainLv.arc.cmp",
    "lyt/IcCubeList/Main.arc.cmp",
    "lyt/Step/IcCube.arc.cmp",
    "ptcl/Step/Item/PtIcCube.ptcl.cmp",
]


def newname(f):
    return f[:2] + "e" + f[3:]


# ---------- colours
def lerp(t, P):
    """P = [(x,y),...] piecewise linear"""
    if t <= P[0][0]:
        return P[0][1]
    for (a, b), (c, d) in zip(P, P[1:]):
        if t <= c:
            return b + (d - b) * (t - a) / (c - a)
    return P[-1][1]


HUE = [
    (0, 4),
    (38, 4),
    (62, 4),
    (75, 50),
    (120, 52),
    (170, 50),
    (195, 46),
    (215, 43),
    (240, 38),
    (262, 30),
    (285, 24),
    (320, 14),
    (360, 4),
]  # old hue -> new hue (degrees): yellow lines -> red, cyan -> bright gold, blue -> gold, violet -> bronze
REF = [
    (0, 40),
    (60, 50),
    (130, 50),
    (195, 46),
    (215, 42),
    (240, 38),
    (270, 31),
    (300, 24),
    (330, 30),
    (360, 40),
]  # same for the reflection: its yellow ring stays yellow
DARK = [(150, 0.03), (195, 0.04), (220, 0.09), (245, 0.18), (270, 0.28), (300, 0.18), (320, 0.06)]  # how much darker a full colour gets
SPARK = [
    (0, 22),
    (60, 48),
    (110, 52),
    (185, 44),
    (240, 38),
    (300, 28),
    (330, 24),
    (360, 22),
]  # sparkles: everything between orange and yellow


def gold(c, H=HUE):
    r, g, b = c[:3]
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    h *= 360
    n = lerp(h, H)
    if 25 < h < 75 and H is HUE:
        n += (1 - s) * 26  # the glow of the lights: red -> orange -> cream
    if n > 30 and v < 0.7:
        n -= min(10, (0.7 - v) * 22)  # dark gold is brownish, not olive
    k = lerp(h, DARK) * s if 150 < h < 320 else 0.05 * s
    q = s**0.72
    o = colorsys.hsv_to_rgb(n / 360, q, v * (1 - k))
    if s < 0.2:
        t = s / 0.2
        w = (v, v * 0.965, v * 0.86)
        o = tuple(x * t + y * (1 - t) for x, y in zip(o, w))  # nearly white or grey: only a little warmer
    return tuple(max(0, min(255, round(255 * x))) for x in o) + tuple(c[3:])


# the 3D cube in the stages, tuned to the measured colours of Star Dream's cubes (hue about 42, saturation 0.6, nearly full brightness).
# The game shows min(1, reflection + a) * body + a * light, where a (the transparency of the body picture) is 0 on plain
# parts and 1 on the lights.
PLATE = (45 / 360, 0.50, 1.0)  # the big plain parts, white before: there the cube showed nothing but its colourful reflection
GROOVE = [
    (0, 46, 0.34),
    (0.47, 45, 0.44),
    (0.62, 43, 0.58),
    (0.85, 40, 0.70),
    (1, 39, 0.74),
]  # blue before; the paler, the closer to a light: old saturation -> hue, saturation
SHINE = [(0, 0.03), (0.3, 0.17), (0.6, 0.28), (1, 0.37)]  # the reflection is pale and bright, or the faces turn dark orange


def body(c):
    r, g, b = c[:3]
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    h *= 360
    a = c[3]
    if a == 0 and v > 0.8 and s < 0.3:
        o = colorsys.hsv_to_rgb(PLATE[0], PLATE[1], v * PLATE[2])
    elif 150 < h < 320:
        o = colorsys.hsv_to_rgb(lerp(s, [(x, y) for x, y, _ in GROOVE]) / 360, lerp(s, [(x, z) for x, _, z in GROOVE]), v**0.8 * 0.98)
    else:
        return gold(c)  # circuit lines and lights
    return tuple(round(255 * x) for x in o) + (a,)


def shine(c):
    r, g, b = c[:3]
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    o = colorsys.hsv_to_rgb(lerp(h * 360, REF) / 360, lerp(s, SHINE), v**0.55)
    return tuple(round(255 * x) for x in o) + tuple(c[3:])


def spark(c):
    """colour of a sparkle (three numbers 0..1)"""
    h, s, v = colorsys.rgb_to_hsv(*c)
    return c if s < 0.03 else colorsys.hsv_to_rgb(lerp(h * 360, SPARK) / 360, min(1, 0.30 + 0.6 * s), v)


# ---------- writing pictures back in the same format
def etc_half(px, cand):
    """best table + pixel choice for 8 pixels and one base colour -> (error, table, [choice])"""
    best = None
    for t, (a, b) in enumerate(bch.MOD):
        e = 0
        ch = []
        for p in px:
            m = None
            for k, d in enumerate((a, b, -a, -b)):
                x = 0
                for q, z in zip(cand, p):
                    y = q + d
                    y = 0 if y < 0 else 255 if y > 255 else y
                    x += (y - z) * (y - z)
                if m is None or x < m[0]:
                    m = (x, k)
            e += m[0]
            ch.append(m[1])
            if best and e >= best[0]:
                break
        else:
            best = (e, t, ch)
    return best


def etc_block(P):
    """16 colours (index x*4+y) -> 8 bytes"""
    best = None
    for flip in (0, 1):
        I = [[i for i in range(16) if ((i & 3) >= 2 if flip else i >= 8) == bool(k)] for k in (0, 1)]
        av = [[sum(P[i][c] for i in q) / 8 for c in range(3)] for q in I]
        opt = []
        for diff in (1, 0):
            n, up = (31, lambda x: x << 3 | x >> 2) if diff else (15, lambda x: x * 17)
            R = []
            for k in (0, 1):
                b = [round(x * n / 255) for x in av[k]]
                L = []
                for d in (0, -1, 1):
                    q = tuple(max(0, min(n, x + d)) for x in b)
                    if q not in [z[0] for z in L]:
                        L.append((q, etc_half([P[i][:3] for i in I[k]], [up(x) for x in q])))
                R.append(sorted(L, key=lambda z: z[1][0]))
            for q1, h1 in R[0]:
                for q2, h2 in R[1]:
                    if diff and not all(-4 <= y - x <= 3 for x, y in zip(q1, q2)):
                        continue
                    opt.append((h1[0] + h2[0], diff, q1, q2, h1, h2))
        m = min(opt, key=lambda z: z[0])
        if best is None or m[0] < best[0]:
            best = m + (flip, I)
    e, diff, q1, q2, h1, h2, flip, I = best
    v = flip << 32 | diff << 33 | h2[1] << 34 | h1[1] << 37
    if diff:
        for x, y, s in zip(q1, q2, (59, 51, 43)):
            v |= x << s | ((y - x) & 7) << (s - 3)
    else:
        for x, y, s in zip(q1, q2, (60, 52, 44)):
            v |= x << s | y << (s - 4)
    for q, h in zip(I, (h1, h2)):
        for i, k in zip(q, h[2]):
            v |= (k & 1) << i | (k >> 1) << (16 + i)
    return v.to_bytes(8, "little")


def encode(P, old, off, w, h, f):
    """write the rows P over the picture at off in old (bytearray), same format"""
    n = bch.FMT[f][1]
    p = off
    if f in (12, 13):
        for ty in range(0, h, 8):
            for tx in range(0, w, 8):
                for k in range(4):
                    bx, by = tx + (k & 1) * 4, ty + (k >> 1) * 4
                    if f == 13:
                        p += 8  # transparency stays as it is
                    old[p : p + 8] = etc_block([P[by + y][bx + x] for x in range(4) for y in range(4)])
                    p += 8
        return
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            for i in range(64):
                x, y = bch.morton(i)
                r, g, b, a = P[ty + y][tx + x]
                q = p + i * n // 8
                if f == 4:
                    v = (r + 8) // 17 << 12 | (g + 8) // 17 << 8 | (b + 8) // 17 << 4 | (a + 8) // 17
                elif f == 3:
                    v = round(r * 31 / 255) << 11 | round(g * 63 / 255) << 5 | round(b * 31 / 255)
                else:
                    raise ValueError(bch.FMT[f])
                old[q] = v & 255
                old[q + 1] = v >> 8
            p += 8 * n


def recolour(d, off, w, h, f, fn):
    P = bch.decode(d, off, w, h, f)
    Q = [[fn(c, x, y) for x, c in enumerate(r)] for y, r in enumerate(P)]
    encode(Q, d, off, w, h, f)


# ---------- the files
def constants(m, mat, new):
    """change constant colours of one material: in its description and in its GPU commands (they hold the same values)"""
    for k, c in new.items():
        o = mat + 0x6C + 4 * k
        old = bytes(m.d[o : o + 4])
        m.d[o : o + 4] = bytes(c)
        n = 0
        for a in range(mat + 0xC8, mat + 0xD4, 4):
            if m.R.get(a) == m.cmds:
                p = m.u(a) + m.cmds
                r, at = m.cmdlist(p, m.u(a + 4))
                for reg in (0xC3, 0xCB, 0xD3, 0xDB, 0xF3, 0xFB):
                    if reg in at and bytes(m.d[at[reg] : at[reg] + 4]) == old:
                        m.d[at[reg] : at[reg] + 4] = bytes(c)
                        n += 1
        assert n == 1, (hex(mat), k, old.hex(), n)


GHOST = {0: (0x40, 0x2E, 0x10, 0x80), 1: (0x7C, 0x66, 0x34, 0x80), 2: (0xF0, 0xD0, 0x88, 0xFF)}


def ghost(m, mat):
    """the see-through cube (shown when it was collected before). It takes its light and shade from the red of the
    pictures; in gold the red is bright everywhere, so use the blue instead"""
    constants(m, mat, GHOST)
    n = 0
    for a in range(mat + 0xC8, mat + 0xD4, 4):
        if m.R.get(a) == m.cmds:
            r, at = m.cmdlist(m.u(a) + m.cmds, m.u(a + 4))
            if 0xC1 in r and 0xC9 in r:
                for reg, was, new in (
                    (0xC1, 0x44, 0xCC),
                    (0xC9, 0x20040, 0x600C0),
                ):  # source part: 4 = red, 12 = blue (transparency: 2 = red, 6 = blue)
                    x = m.u(at[reg])
                    mask = was | new
                    assert x & mask == was, (hex(reg), hex(x))
                    struct.pack_into("<I", m.d, at[reg], x & ~mask | new)
                    n += 1
    assert n == 2, n


def model(f):
    m = bch.Bch(open(f, "rb").read())
    T = {t["name"]: t for t in m.textures()}

    def tex(name, fn):
        t = T[name]
        w, h, o = t["w"], t["h"], t["off"]
        for k in range(t["mips"]):
            recolour(m.d, o, w, h, t["fmt"], fn)
            o += w * h * bch.FMT[t["fmt"]][1] // 8
            w //= 2
            h //= 2

    if f.endswith("Item/IcCube.bch.cmp"):
        tex("IcCubeBody", lambda c, x, y: body(c))
        tex("Ref", lambda c, x, y: shine(c))
        tex("Light", lambda c, x, y: gold(c, [(0, 8), (360, 8)]))
        ghost(m, m.table(1)[1])
    elif f.endswith("IcCubeDemo.bch.cmp"):
        tex("IcCubeCapBody1", lambda c, x, y: gold(c))
    else:
        tex("IcCube", lambda c, x, y: gold(c))
    return bytes(m.d)


HEX = [(63.5, 20.5), (89.5, 30), (89.5, 62), (63.5, 73.5), (38.5, 62), (38.5, 30)]  # outline of the cube on the "Code Cubes" button


def inside(x, y, Q=HEX):
    x += 0.5
    y += 0.5
    return all((bx - ax) * (y - ay) - (by - ay) * (x - ax) >= 0 for (ax, ay), (bx, by) in zip(Q, Q[1:] + Q[:1]))


def layout(f):
    d = bytearray(lz11(open(f, "rb").read()))
    n = 0
    for k, v in darc.read(bytes(d)).items():
        b = k.split("/")[-1]
        if b in ("IcCube.bclim", "IcCubeStep.bclim", "IcCubeBtn.bclim") or (b == "IcCubeOff.bclim" and "Common" in f):
            o = bytes(d).find(v)
            assert o > 0 and bytes(d).count(v) == 1
            w, h, fm, W, H = clim.info(v)
            recolour(d, o, W, H, fm, (lambda c, x, y: gold(c) if inside(x, y) else c) if "Btn" in b else (lambda c, x, y: gold(c)))
            n += 1
    assert n, f
    return bytes(d)


def sparkcolours(d):
    """places of all colours in the sparkle file: 3 effects with 2-3 emitters; every emitter has 2 sets of 3 colours,
    each stored as r g b 1 -> [(places of r, g, b)]"""
    u = lambda o: struct.unpack_from("<I", d, o)[0]
    assert d[:4] == b"SPBD" and u(4) == 0x33 and u(8) == 3
    L = []
    for i in range(3):
        for k in range(u(0x58 + 0x1C * i)):
            for q in (0x430, 0x460):
                p = u(u(0x5C + 0x1C * i) + 8 * k) + q
                assert all(struct.unpack_from("<f", d, p + 12 + 16 * c)[0] == 1 for c in range(3))
                L += [tuple(p + 16 * j + 4 * c for c in range(3)) for j in range(3)]
    assert len(L) == 48
    return L


def sparks(f):
    """the glow, the lines and the little squares around a cube"""
    d = bytearray(lz11(open(f, "rb").read()))
    for at in sparkcolours(d):
        c = [struct.unpack_from("<f", d, o)[0] for o in at]
        assert all(0 <= x <= 1 for x in c)
        for o, x in zip(at, spark(c)):
            struct.pack_into("<f", d, o, x)
    return bytes(d)


def build():
    """-> {new file name: contents}"""
    r = {}
    for f in FILES:
        new = (model if f.startswith("gfx") else layout if f.startswith("lyt") else sparks)(f)
        old = lz11(open(f, "rb").read())
        assert len(new) == len(old) and new != old
        c = lz.pack(new)
        assert lz11(c) == new
        r[newname(f)] = c
    return r
