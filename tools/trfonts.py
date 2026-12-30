"""Add the Turkish letters (small/capital: soft g, dotless i, dotted I, s with cedilla) to the game's letter fonts,
built from parts of the font's own letters.
build() -> {path: packed font}; every font keeps all old letters untouched."""

import os
import struct

import numpy as np

import bcfnt
import lz
import pic
from fontlook import cell, sheets
from kpr import lz11

NEW = "ıİğĞşŞ"
FONTS = [
    "CommonStd",
    "CommonStd_OL",
    "SubCCommonStd",
    "UIStdL",
    "SubCUIStdL_OL",
    "UIStdBold_OL",
    "SubCUIHeadline_OL",
    "UIHeadline_OL",
    "UIPauseHeadline_OL",
    "UIStaffCredit_OL",
    "UIBossMessage_OL",
    "UIBossMessage2_OL",
    "UICockpit",
]


class Edit(bcfnt.Font):
    def __init__(s, b):
        super().__init__(b)
        s.S = sheets(s)
        s.ol = s.fmt == pic.LA4
        s.new = []

    def g(s, c):
        """fill and cover of a letter as floats 0..1 (plain fonts: cover = fill)"""
        k, y, x = cell(s, s.cmap[ord(c)])
        a = s.S[k][y : y + s.cellh, x : x + s.cellw].astype(float) / 255
        return (a[..., 0] * (a[..., 3] > 0), a[..., 3]) if s.ol else (a[..., 3].copy(), a[..., 3].copy())

    def wd(s, c):
        return s.cwdh[s.cmap[ord(c)]]

    def add(s, c, F, A, w):
        s.new.append((c, F, A, w))

    def save(s):
        """whole font file again: old sheets with the new letters in free cells (more sheets if needed), new width and
        letter tables behind the old ones"""
        n = max(max(s.cwdh), max(s.cmap.values())) + 1
        per = s.cols * s.rows
        S = [x.copy() for x in s.S]
        free = lambda g: (
            not S[g // per][
                slice(*(lambda y: (y, y + s.cellh))(cell(s, g)[1])), slice(*(lambda x: (x, x + s.cellw))(cell(s, g)[2])), 3
            ].any()
        )
        first = n
        add = []
        for i, (c, F, A, w) in enumerate(sorted(s.new)):
            g = first + i
            while g // per >= len(S):
                S.append(np.zeros_like(S[0]))
                S[-1][..., :3] = S[0][0, 0, :3]
            assert free(g), (c, g, "cell in use")
            k, y, x = cell(s, g)
            T = S[k]
            q = lambda v: np.clip(np.round(v * 255), 0, 255).astype(np.uint8)
            if s.ol:
                T[y : y + s.cellh, x : x + s.cellw, :3] = q(F)[..., None]
            T[y : y + s.cellh, x : x + s.cellw, 3] = q(A)
            add.append((ord(c), g, w))
        b = s.b
        al = lambda d, a: d + bytes(-len(d) % a)
        fi = [x for x in s.blocks if x[0] == b"FINF"][0]
        tg = [x for x in s.blocks if x[0] == b"TGLP"][0]
        sheet = b"".join(
            s.b[s.psheet + i * s.sheetsize : s.psheet + (i + 1) * s.sheetsize]
            if i < len(s.S) and (S[i] == s.S[i]).all()
            else pic.pack(S[i], s.fmt)
            for i in range(len(S))
        )
        assert len(sheet) == len(S) * s.sheetsize
        o = bytearray(b[: tg[1]])
        pt = len(o)
        o += b[pt : pt + 0x20]
        ps = (len(o) + 0x7F) & ~0x7F
        o += bytes(ps - len(o))
        o += sheet
        struct.pack_into("<I", o, pt + 4, len(o) - pt)
        struct.pack_into("<H", o, pt + 8 + 8, len(S))
        struct.pack_into("<I", o, pt + 8 + 0x14, ps)

        def chain(first, mark, extra, skip=0):
            """copies the linked blocks one after the other (without the last ones: skip), puts the extra ones at the
            end -> position of the first"""
            L = []
            p = first
            while p:
                z = struct.unpack_from("<I", b, p - 4)[0]
                nx = struct.unpack_from("<I", b, p + (4 if mark == b"CWDH" else 8))[0]
                L.append(b[p - 8 : p - 8 + z])
                p = nx
            L = L[: len(L) - skip] + extra
            r = None
            last = None
            for d in L:
                p = len(o)
                o.extend(d)
                if last is not None:
                    struct.pack_into("<I", o, last, p + 8)
                last = p + 8 + (4 if mark == b"CWDH" else 8)
                struct.pack_into("<I", o, last, 0)
                r = r or p + 8
            return r, len(L)

        w = al(struct.pack("<HHI", add[0][1], add[-1][1], 0) + b"".join(struct.pack("<bBb", *x[2]) for x in add), 4)
        w = b"CWDH" + struct.pack("<I", len(w) + 8) + w
        p = s.pcmap  # the last table covers every code: the new letters must go into it, sorted
        while struct.unpack_from("<I", b, p + 8)[0]:
            p = struct.unpack_from("<I", b, p + 8)[0]
        assert struct.unpack_from("<HHH", b, p) == (0, 0xFFFF, 2)
        L = sorted(
            [struct.unpack_from("<HH", b, p + 14 + 4 * i) for i in range(struct.unpack_from("<H", b, p + 12)[0])] + [x[:2] for x in add]
        )
        m = al(struct.pack("<HHHHI", 0, 0xFFFF, 2, 0, 0) + struct.pack("<H", len(L)) + b"".join(struct.pack("<HH", *x) for x in L), 4)
        m = b"CMAP" + struct.pack("<I", len(m) + 8) + m
        pw, nw = chain(s.pcwdh, b"CWDH", [w])
        pm, nm = chain(s.pcmap, b"CMAP", [m], 1)
        struct.pack_into("<3I", o, fi[1] + 8 + 8, pt + 8, pw, pm)
        struct.pack_into("<I", o, 12, len(o))
        struct.pack_into("<I", o, 16, 2 + nw + nm)
        return bytes(o)


def rows(v, t=0.35):
    r = np.where(v.max(1) > t)[0]
    return r


def runs(r):
    """[3,4,7,8] -> [(3,4),(7,8)]"""
    o = []
    for x in r:
        if o and x == o[-1][1] + 1:
            o[-1] = (o[-1][0], x)
        else:
            o.append((x, x))
    return o


def center(v):
    w = v.sum(0)
    return (w * np.arange(len(w))).sum() / w.sum()


def shift(v, dx, dy=0):
    """move by a possibly fractional number of columns and whole rows"""
    o = np.zeros_like(v)
    i = int(np.floor(dx))
    f = dx - i
    H, W = v.shape

    def put(k, m):
        a, b = max(0, k), min(W, W + k)
        c, d = max(0, dy), min(H, H + dy)
        if a < b and c < d:
            o[c:d, a:b] += m * v[c - dy : d - dy, a - k : b - k]

    put(i, 1 - f)
    if f > 1e-6:
        put(i + 1, f)
    return o


def far(F, n=6):
    """distance of every pixel to the filled shape (worked out on a finer grid)"""
    H, W = F.shape
    ys = (np.arange(H * n) + 0.5) / n - 0.5
    xs = (np.arange(W * n) + 0.5) / n - 0.5

    def bil(v, y, x):
        y0 = np.clip(np.floor(y).astype(int), 0, H - 2)
        x0 = np.clip(np.floor(x).astype(int), 0, W - 2)
        fy = np.clip(y - y0, 0, 1)[:, None]
        fx = np.clip(x - x0, 0, 1)[None]
        return (v[y0][:, x0] * (1 - fy) + v[y0 + 1][:, x0] * fy) * (1 - fx) + (v[y0][:, x0 + 1] * (1 - fy) + v[y0 + 1][:, x0 + 1] * fy) * fx

    P = np.argwhere(bil(F, ys, xs) > 0.5) / n
    if not len(P):
        return np.full(F.shape, 99.0)
    Y, X = np.mgrid[0:H, 0:W]
    c = np.stack([Y.reshape(-1) + 0.5 - 0.5 / n, X.reshape(-1) + 0.5 - 0.5 / n], 1)
    return np.sqrt((((c[:, None] - P[None]) ** 2).sum(2)).min(1)).reshape(H, W)


def grow(F, r):
    """cover of the black border: everything nearer than r to the filled shape, with a soft edge"""
    return np.clip(r + 0.5 - far(F), 0, 1)


def border(f):
    """border radius of this font, found on its own letters"""
    G = [(far(F), A) for F, A in map(f.g, "oâcI")]
    return min(np.arange(1, 4.6, 0.25), key=lambda r: sum(((np.clip(r + 0.5 - d, 0, 1) - A) ** 2).sum() for d, A in G))


def arc(H, W, cx, top, bot, half, th, n=8):
    """breve: a bowl from (cx-half,top) over (cx,bot) to (cx+half,top), stroke th, soft edges"""
    ys = (np.arange(H * n) + 0.5) / n
    xs = (np.arange(W * n) + 0.5) / n
    Y, X = np.meshgrid(ys, xs, indexing="ij")
    h = bot - top
    xo, xi = half, half - th * 1.0
    yo, yi = h, h - th
    u = np.abs(X - cx)
    v = Y - top
    inside = (v >= 0) & ((u / xo) ** 2 + (v / yo) ** 2 <= 1) & ~((u / xi) ** 2 + (np.maximum(v, 0) / yi) ** 2 < 1)
    return inside.reshape(H, n, W, n).mean((1, 3))


def letters(f):
    H, W = f.cellh, f.cellw
    r = border(f) if f.ol else 0
    mx = np.maximum
    # dotless i: the stem alone, its upper end is the mirrored lower end
    F, A = f.g("i")
    R = next((q for q in (runs(rows(F, t)) for t in (0.35, 0.5, 0.65, 0.8, 0.9)) if len(q) >= 2), None)
    assert R, ("i has no gap", F.max(1).round(2))
    top, bot = R[-1]
    bot = rows(F)[-1]
    while F[top - 1].max() > 0.1 and top - 1 > R[-2][1] + 1:
        top -= 1

    def stem(v):
        o = v.copy()
        o[:top] = 0
        for k in range(1, top + 1):
            if bot + k < H and f.ol:
                o[top - k] = v[bot + k]
        return o

    f.add(
        "ı",
        stem(F) if not f.ol else np.where(np.arange(H)[:, None] >= top, F, 0),
        stem(A) if f.ol else np.where(np.arange(H)[:, None] >= top, F, 0),
        f.wd("i"),
    )
    # dotted capital I: the dot of the small i above the capital I
    d0, d1 = R[0]
    dot = np.where((np.arange(H)[:, None] >= d0 - 1) & (np.arange(H)[:, None] <= d1 + 1) & (np.arange(H)[:, None] < top), F, 0)
    gap = top - d1 - 1
    FI, AI = f.g("I")
    ti = rows(FI)[0]
    hi = rows(f.g("Ö")[0])[0]
    to = max(ti - max(gap, 1) - (d1 - d0 + 1), hi)
    dy = to - d0
    dx = center(FI) - center(dot)
    D = shift(dot, dx, dy)
    if to + (d1 - d0 + 1) > ti - 1:
        k = ti - 1 - to
        D[ti - 1 :] = 0  # not enough room: a flatter dot
    f.add("İ", mx(FI, D), mx(AI, grow(D, r)) if f.ol else mx(AI, D), f.wd("I"))
    # s with cedilla: what hangs below the line in c with cedilla
    for a, b, c in (("ş", "s", "ç"), ("Ş", "S", "Ç")):
        base = rows(f.g(c.translate({231: 99, 199: 67}))[0])[-1]
        FS, AS = f.g(b)
        FC, AC = f.g(c)
        dx = center(FS) - center(f.g("c" if c == "ç" else "C")[0])
        lo = np.arange(H)[:, None] > base
        dyb = rows(FS)[-1] - base
        f.add(a, mx(FS, shift(np.where(lo, FC, 0), round(dx), dyb)), mx(AS, shift(np.where(lo, AC, 0), round(dx), dyb)), f.wd(b))
    # soft g: a bowl as high and nearly as wide as the roof of a/O with circumflex
    for a, b, c, o in (("ğ", "g", "ô", "o"), ("Ğ", "G", "Ô", "O")):
        FG, AG = f.g(b)
        FC = f.g(c)[0]
        body = rows(f.g(o)[0])[0]
        hat = FC.copy()
        hat[body - 0 :] = 0
        hr = np.where(hat.max(1) > 0.2)[0]
        t0, t1 = hr[0], hr[-1] + 1
        cols = np.where(hat.max(0) > 0.2)[0]
        half = (cols[-1] - cols[0] + 1) / 2 * 0.98
        low = rows(FG)[0]
        t1 = min(t1, low - 0.6 if f.ol else low - 0.8)
        t0 = max(0 if not f.ol else 1.0, min(t0, t1 - 2.6))
        th = max(1.5, half * 0.46)
        B = arc(
            H,
            W,
            center(FG) + 0.5 if a == "Ğ" else center(f.g("o")[0]) - center(f.g("o")[0]) + center(FG[: rows(FG)[-1] + 1]) + 0.5,
            t0,
            t1,
            half,
            th,
        )
        k = hat.max()
        f.add(a, mx(FG, B * k), mx(AG, grow(B, r)) if f.ol else mx(AG, B * k), f.wd(b))


def make(n):
    f = Edit(lz11(open("font/ALL/%s.bcfnt.cmp" % n, "rb").read()))
    letters(f)
    return f


def one(a):
    """builds one font, checks that nothing old changed, writes it -> report line"""
    n, out = a
    f = make(n)
    b = f.save()
    q = bcfnt.Font(b)
    old = bcfnt.Font(f.b)
    S0, S1 = sheets(old), sheets(q)
    assert (
        all(q.cmap[c] == g for c, g in old.cmap.items())
        and all(q.cwdh[g] == w for g, w in old.cwdh.items())
        and set(q.cmap) - set(old.cmap) == set(map(ord, NEW))
    ), n
    for g in old.cwdh:
        a, b1 = [
            S[cell(p, g)[0]][cell(p, g)[1] : cell(p, g)[1] + p.cellh, cell(p, g)[2] : cell(p, g)[2] + p.cellw]
            for S, p in ((S0, old), (S1, q))
        ]
        assert (a == b1).all(), (n, g)
    z = lz.pack(b)
    assert lz11(z) == b
    if out:
        open("%s/%s.bcfnt.cmp" % (out, n), "wb").write(z)
    return z, "%-20s border %.2f, sheets %d -> %d, letters %d -> %d, %d -> %d bytes, old letters unchanged" % (
        n,
        border(f) if f.ol else 0,
        old.nsheet,
        q.nsheet,
        len(old.cmap),
        len(q.cmap),
        len(f.b),
        len(b),
    )


def build(out=None, say=False):
    """{path: packed font}, several at a time"""
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(min(6, max(1, (os.cpu_count() or 2) - 2))) as ex:
        R = list(ex.map(one, [(n, out) for n in FONTS]))
    if say:
        print("\n".join(r[1] for r in R))
    return {"font/ALL/%s.bcfnt.cmp" % n: r[0] for n, r in zip(FONTS, R)}
