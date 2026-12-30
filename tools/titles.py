"""Extra Mode: "EX" in the titles.
- pause screen: "Stage 1" -> "Stage 1 EX" (texts, 9 languages)
- area map, world map, Code Cube list: "Area 1  Patched Plains" -> "Area 1 EX  Patched Plains" (pictures, 6 language versions, 3 places)
Makes changed copies of the game's own files; like the gold cubes they are only opened while Extra Mode is on (see patch_code.py)."""

import glob
import re
import struct

import bch
import clim
import darc
import lz
import msbt
import paths
from kpr import lz11

FAMILIES = ["lyt/WMap/MainLvLang", "lyt/WMap/MainWorldLang", "lyt/IcCubeList/MainLang"]
PATTERNS = [f + "." for f in FAMILIES] + ["msg/*/PauseMenu."]  # what the program patch looks for ('*' = any folder)
W, H = 256, 30
TOP, END = 8, 20  # picture size; rows of a capital letter


# ---------- pictures as two layers: colour rows and transparency rows
def get(v, m):
    return [[c[:3] for c in r] for r in clim.decode(v)], [[c[0] for c in r] for r in clim.decode(m)]


def put(v, rows, f):
    """write rows (colours, or numbers for the transparency) into a copy of the picture v"""
    w, h, fm, PW, PH = clim.info(v)
    assert (w, h, fm) == (W, H, f) and PW == W
    d = bytearray(v)
    p = 0
    for ty in range(0, PH, 8):
        for tx in range(0, PW, 8):
            for i in range(64):
                x, y = bch.morton(i)
                x += tx
                y += ty
                if y < H:
                    c = rows[y][x]
                    if f == 3:
                        struct.pack_into(
                            "<H", d, p + 2 * i, round(c[0] * 31 / 255) << 11 | round(c[1] * 63 / 255) << 5 | round(c[2] * 31 / 255)
                        )
                    else:
                        d[p + i] = c
            p += 128 if f == 3 else 64
    return bytes(d)


# ---------- the two letters: how much of each pixel is covered by the letter (0..1)
S = 8


def letter_e():
    """the real E of 'Espacio' in the Spanish title of area 5: 10 columns from x=88"""
    A = darc.read(lz11(open("lyt/WMap/MainLvLang.SPA.arc.cmp", "rb").read()))
    v = {k.split("/")[-1]: x for k, x in A.items()}
    N, _ = get(v["Lv5Name_US_SPA.bclim"], v["Lv5NameA_US_SPA.bclim"])
    full = [max(255 - N[y][x][1] for x in range(88, 92)) for y in range(H)]
    return [[max(0, min(1, (255 - N[y][x][1]) / full[y])) if TOP <= y < END else 0 for x in range(88, 98)] for y in range(H)]


def letter_x(w=12):
    """same style as the x of 'Pixel': thick stroke from top left to bottom right, thin one across"""
    h = END - TOP
    R = [[0] * w for _ in range(H)]
    for y in range(h * S):
        t = (y + 0.5) / (h * S)
        for x in range(w * S):
            q = (x + 0.5) / S
            if 0.1 + t * (w - 4.9) <= q <= 4.8 + t * (w - 4.9) or (w - 2.9) - t * (w - 3.4) <= q <= (w - 0.4) - t * (w - 3.4):
                R[TOP + y // S][x // S] += 1 / S / S
    return R


def word():
    """'EX' -> (letter, outline, lower edge, shadow): coverage of every pixel; 2 empty columns on both sides belong to the outline"""
    e, x = letter_e(), letter_x()
    w = 2 + 10 + 2 + 12 + 2
    F = [[0, 0] + e[y] + [0] * 2 + x[y] + [0, 0] for y in range(H)]
    pts = [
        (cx + (i + 0.5) / 4, cy + (j + 0.5) / 4)
        for cy in range(H)
        for cx in range(w)
        for i in range(4)
        for j in range(4)
        if F[cy][cx] >= 0.5
    ]

    def cover(dy0, dy1):
        """part of each pixel closer than 2 to a letter that is moved down by dy0..dy1"""
        R = [[0] * w for _ in range(H)]
        for y in range(4, H):
            for q in range(w):
                n = 0
                for a in range(4):
                    for b in range(4):
                        px, py = q + (a + 0.5) / 4, y + (b + 0.5) / 4
                        if any((px - u) ** 2 + max(0, v + dy0 - py, py - v - dy1) ** 2 < 4.3 for u, v in near[q]):
                            n += 1
                R[y][q] = n / 16
        return R

    near = [[p for p in pts if abs(p[0] - q - 0.5) < 3] for q in range(w)]
    O = cover(0, 0)
    B = cover(0, 1.9)
    D = []
    solid = [(q, y) for y in range(H) for q in range(w) if B[y][q] > 0.5]
    fall = [(1, 96), (1.42, 66), (2, 30), (3, 16), (4, 10), (5, 5), (6, 2), (7, 0)]
    for y in range(H):
        r = []
        for q in range(-6, w + 6):
            d = min(((q - a) ** 2 + (y - b) ** 2) ** 0.5 for a, b in solid)
            r.append(
                255
                if d == 0
                else next((v0 + (v1 - v0) * (d - d0) / (d1 - d0) for (d0, v0), (d1, v1) in zip(fall, fall[1:]) if d0 <= d <= d1), 0)
            )
        D.append(r)
    return w, F, O, B, D


def gradient(N, M):
    """plain letter colour of each row: pixels from the middle of the strokes (neighbours on all four sides nearly the
    same, so no edge is mixed in), with a smooth curve through them"""
    near = lambda p, q, d: all(abs(p[i] - q[i]) <= d for i in range(3))
    P = [
        (y, N[y][x])
        for y in range(TOP + 1, END - 1)
        for x in range(1, W - 1)
        if M[y][x] == 255
        and min(N[y][x]) < 200
        and all(near(N[y][x], N[y][q], 10) for q in (x - 1, x + 1))
        and all(near(N[y][x], N[q][x], 26) for q in (y - 1, y + 1))
    ]
    assert len(P) >= 20 and len({y for y, _ in P}) >= 6, (len(P), sorted({y for y, _ in P}))
    out = []
    for i in range(3):
        D = [(y - 13.5, c[i]) for y, c in P]
        for _ in range(4):
            A = [
                [sum(t ** (r + c) for t, _ in D) for c in range(3)] + [sum(v * t**r for t, v in D)] for r in range(3)
            ]  # least squares: v = k0+k1*t+k2*t*t
            for r in range(3):
                h = max(range(r, 3), key=lambda q: abs(A[q][r]))
                A[r], A[h] = A[h], A[r]
                for q in range(3):
                    if q != r:
                        f = A[q][r] / A[r][r]
                        A[q] = [u - f * v for u, v in zip(A[q], A[r])]
            k = [A[r][3] / A[r][r] for r in range(3)]
            curve = lambda t: k[0] + k[1] * t + k[2] * t * t
            D = [(t, v) for t, v in D if abs(v - curve(t)) <= 10] or D
        out.append([max(0, min(255, curve(y - 13.5))) for y in range(TOP, END)])
    return {y: tuple(out[i][y - TOP] for i in range(3)) for y in range(TOP, END)}


WORD = []


def paint(N, M):
    """'EX' in the colours of this title -> colour rows, transparency rows (6 columns of shadow on both sides)"""
    if not WORD:
        WORD.append(word())
    w, F, O, B, D = WORD[0]
    away = lambda c: sum(255 - v for v in c)
    fill = gradient(N, M)
    rim = lambda y, q: tuple(
        v * (1 - 0.1 * min(2, sum(F[y + j][q + i] < 0.3 for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))))) for v in fill[y]
    )  # the game's letters are a little darker along their edges
    c = [N[22][x] for x in range(W) if M[22][x] >= 250 and away(N[22][x]) > 250]
    edge = max(set(c), key=c.count)
    C = []
    A = []
    mix = lambda a, b, t: tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
    for y in range(H):
        cr = []
        ar = []
        for q in range(-6, w + 6):
            inn = 0 <= q < w
            k = (0x29, 0x38, 0x5A)
            a = D[y][q + 6]
            if inn:
                k = mix(k, edge, min(1, B[y][q] * 1.3))
                k = mix(k, (255, 255, 255), O[y][q])
                k = mix(k, rim(y, q), F[y][q]) if F[y][q] else k
                a = max(a if a < 255 else 0, 255 * B[y][q])
            cr.append(k)
            ar.append(a)
        C.append(cr)
        A.append(ar)
    return C, A


def title(N, M):
    """put EX behind the number -> new colour rows, new transparency rows, how much the lettering was squeezed"""
    solid = [any(M[y][x] >= 250 for y in range(H)) for x in range(W)]
    xs = [x for x in range(W) if solid[x]]
    a, z = xs[0], xs[-1]
    gaps = []
    x = a
    while x < z:
        if not solid[x]:
            e = x
            while not solid[e]:
                e += 1
            gaps.append((e - x, x, e))
            x = e
        else:
            x += 1
    g, g0, g1 = max(gaps, key=lambda t: (t[0], -t[1]))
    assert a + 30 < g0 < a + 90 and g >= 6 and sum(t[0] >= g for t in gaps) == 1, (gaps, a, z)  # the one wide gap: between number and name
    C, A = paint(N, M)
    w = len(C[0]) - 12
    GAP = 5
    new = (z + 1 - a) + w + GAP
    T = new + 12  # new width of the solid part; canvas with 6 columns of shadow
    col = [[(0x39, 0x48, 0x6A)] * T for _ in range(H)]
    al = [[0] * T for _ in range(H)]

    def lay(cr, ar, x0, x1, at):
        for y in range(H):
            for x in range(x0, x1):
                t = at + x - x0
                if 0 <= t < T and ar[y][x] > al[y][t]:
                    al[y][t] = ar[y][x]
                    col[y][t] = cr[y][x]

    mid = (g0 + g1) // 2
    lay(N, M, max(0, a - 6), mid, 6 - min(6, a))
    lay(N, M, mid, min(W, z + 7), 6 + mid - a + w + GAP)
    lay(C, A, 0, w + 12, 6 + g0 - a + GAP - 6)
    s = min(1, (W - 6) / new)
    out = round(T * s)
    left = round((W - out) / 2)
    CN = [[(0x41, 0x4C, 0x73)] * W for _ in range(H)]
    AN = [[0] * W for _ in range(H)]
    for t in range(out):
        if not 0 <= left + t < W:
            continue
        lo, hi = t * T / out, (t + 1) * T / out
        q = int(lo)
        parts = []
        while q < hi - 1e-9:
            parts.append((q, min(hi, q + 1) - max(lo, q)))
            q += 1
        for y in range(H):
            sa = sum(k * al[y][q] for q, k in parts)
            tot = sum(k for _, k in parts)
            AN[y][left + t] = max(0, min(255, round(sa / tot)))
            if sa > 0:
                CN[y][left + t] = tuple(max(0, min(255, round(sum(k * al[y][q] * col[y][q][i] for q, k in parts) / sa))) for i in range(3))
    return CN, AN, s


# ---------- the files
def newname(f):
    return f[:2] + "e" + f[3:]


def layout(f, done={}, data=None):
    d = bytearray(data or lz11(open(f, "rb").read()))
    A = darc.read(bytes(d))
    n = 0
    for k, v in A.items():
        q = re.match(r"(.*/Lv(\d)Name)(_\w+\.bclim)$", k)
        if not q:
            continue
        m = A[q[1] + "A" + q[3]]
        key = (v, m)
        if key not in done:
            N, M, s = title(*get(v, m))
            done[key] = (put(v, N, 3), put(m, M, 7), s)
        for old, new in zip((v, m), done[key]):
            o = bytes(d).find(old)
            assert o > 0 and bytes(d).count(old) == 1 and len(old) == len(new)
            d[o : o + len(old)] = new
        n += 1
    assert n == 6, (f, n)
    return bytes(d)


def pause(f, data=None):
    r = msbt.parse(data or open(f, "rb").read())
    L = msbt.labels(r)
    for i in range(1, 9):
        j = L["HeaderStage%d" % i]
        t = r["text"][j].decode("utf-16le")
        assert t.endswith("%d\0" % i) and len(t) < 14, (f, t)
        r["text"][j] = (t[:-1] + " EX\0").encode("utf-16le")
    return msbt.build(r)


def files():
    return sorted(f.replace("\\", "/") for q in FAMILIES for f in glob.glob(q + ".*")) + sorted(
        f.replace("\\", "/") for f in glob.glob("msg/*/PauseMenu.msbt")
    )


def one(f):
    if f.startswith("msg"):
        return newname(f), pause(f)
    n = layout(f)
    c = lz.pack(n)
    assert lz11(c) == n
    return newname(f), c


def build():
    from multiprocessing import Pool

    F = files()
    assert len(F) == 27, len(F)
    with Pool(paths.WORKERS) as p:
        return dict(p.map(one, F, chunksize=1))
