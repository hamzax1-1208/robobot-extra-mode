"""Signs of the 3D Rumble (MelonStep/MainUpLang) in Turkish: HAZIR?, SAVAŞ!, SÜRE DOLDU, ZAFER!, OYUN BİTTİ, İMDAT!, TEHLİKE!"""

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import arcs
import geo
import paths
import serif as F
import style as S
import trbank as T
import trpics as Q
from rim import N, down, edt, fine

FA = F.F
GOW = 9.0
OVG = 0.5
crop = lambda m: (lambda y, x: m[max(0, y.min() - 1) : y.max() + 2, max(0, x.min() - 1) : x.max() + 2])(*np.nonzero(m > 0.3))


def cut(kind, l, **o):
    return S.letters(F.mask(kind, F.pic_(kind, l)), F.WORDS[kind][l], **o)


def times(c, H, top, cap, w, r=0, font="timesbd.ttf", n=8, pad=4):
    f = ImageFont.truetype(paths.FONTS + "/" + font, 600)
    im = Image.new("L", (1200, 1100), 0)
    ImageDraw.Draw(im).text((200, 150), c, font=f, fill=255)
    a = np.asarray(im, float) / 255
    y, x = np.nonzero(a > 0.5)
    y0, y1, x0, x1 = y.min(), y.max() + 1, x.min(), x.max() + 1
    W = int(np.ceil(w)) + 2 * pad
    yy, xx = np.mgrid[0 : H * n, 0 : W * n]
    m = S.sample(a, x0 + ((xx + 0.5) / n - pad) * (x1 - x0) / w - 0.5, y0 + ((yy + 0.5) / n - top) * (y1 - y0) / cap - 0.5)
    g = S.Glyph(m.reshape(H, n, W, n).mean((1, 3)), 0)
    return Q.grow(g, r) if r else g


def fitto(m, H, top, cap, w=None, kx=None, pad=4, sharp=1.5, soft=0.0):
    """letter mask -> glyph whose rows top..top+cap it fills, w pixels wide (or kx: factor)"""
    m = S.blur(np.pad(m, 4), soft) if soft else m
    y, x = np.nonzero(m > 0.5)
    y0, y1, x0, x1 = y.min(), y.max() + 1, x.min(), x.max() + 1
    w = w or (x1 - x0) * (kx or cap / (y1 - y0))
    W = int(np.ceil(w)) + 2 * pad
    n = 6
    yy, xx = np.mgrid[0 : H * n, 0 : W * n]
    q = S.sample(m, x0 + ((xx + 0.5) / n - pad) * (x1 - x0) / w - 0.5, y0 + ((yy + 0.5) / n - top) * (y1 - y0) / cap - 0.5)
    q = np.clip((q - 0.5) * sharp + 0.5, 0, 1)
    return S.Glyph(q.reshape(H, n, W, n).mean((1, 3)), 0)


def solo(m):
    """only the largest connected part with its soft edge"""
    L, n = S.parts(m, 0.5)
    k = max(range(1, n + 1), key=lambda i: (L == i).sum())
    z = np.pad(L == k, 1)
    near = sum(z[a : a + m.shape[0], b : b + m.shape[1]] for a in (0, 1, 2) for b in (0, 1, 2)) > 0
    return np.where(near, m, 0)


def rowfill(a, m, p, q, deep=2.1, ch=3):
    """inside the letters every row gets the typical colour of the official picture p (letters q)"""
    i0, i1 = (S.distance(1 - v, 5) > deep for v in (q, m))
    a = a.copy()
    last = None
    e = np.pad(i1, ((0, 0), (1, 1)))
    e = e[:, :-2] & e[:, 1:-1] & e[:, 2:]
    e = np.pad(e, ((0, 0), (1, 1)))
    i1 = e[:, :-2] | e[:, 1:-1] | e[:, 2:]  # no single pixels
    for y in range(m.shape[0]):
        if i0[y].sum() > 3:
            last = np.median(p[y][i0[y]][:, :ch], 0)
        if last is not None and i1[y].any():
            a[y][i1[y], :ch] = last
    return a


def ready():
    L = ("ENG", "EU_FRA", "EU_GER", "EU_ITA", "EU_SPA", "US_FRA", "-")
    M = {l: F.mask("Ready", F.pic_("Ready", l)) for l in L}
    up = {}
    P = {}
    for l in L:
        r = np.nonzero((M[l] > 0.5).sum(1) >= 12)[0]
        up[l] = int(r[-1])
        print(l, "rows", r[0], r[-1], end="; ")
    print()
    base = up["ENG"]
    for l in L:
        P[l] = Q.lift(np.concatenate([T.arr(FA, "ReadyMain", l), T.arr(FA, "ReadyBase", l)], 2), base - up[l])
        M[l] = Q.lift(M[l], base - up[l])
    ger = cut("Ready", "EU_GER")
    go = cut("Go", "ENG")
    via = cut("Go", "EU_ITA")
    H = 64
    top = base - 35
    cap = 36
    b = {
        "H": fitto(solo(go["H"].m), H, top, cap, 36.0),
        "A": fitto(solo(via["A"].m), H, top - 1, cap + 1, 37.0),
        "Z": times("Z", H, top, cap, 29.0, 0.35),
        "I": S.Glyph(Q.lift(ger["I"].m, base - up["EU_GER"]), 0),
        "R": S.Glyph(Q.lift(ger["R"].m, base - up["EU_GER"]), 0),
        "?": S.Glyph(Q.lift(ger["?"].m, base - up["EU_GER"]), 0),
    }
    e = np.nonzero(M["ENG"].max(0) > 0.5)[0]
    w = S.setword(b, "HAZIR?", 2, 10, kern={"HA": -1, "AZ": -1, "R?": 0})
    m = S.place(w, H, 256, cx=(e[0] + e[-1] + 1) / 2)
    print("width", Q.span(m), "official", e[-1] + 1 - e[0])
    a = S.Painter([M[l] for l in L], [P[l][..., :4] for l in L], rows=1.2, k=2, tie=0.03, dist=0.3, wy=0.6).paint(m)
    a = rowfill(a, m, P["ENG"], M["ENG"])
    a[..., 3] = np.where(a[..., 3] > 127, 255, 0)
    c = S.Painter([M[l] for l in L], [P[l][..., 4:] for l in L], rows=1.6, k=6, tie=0.25, dist=0.7, wy=0.45, wx=0.004, near=0.8).paint(m)
    c = Q.clean(c, np.zeros(m.shape), 34)
    return m, np.concatenate([a, c], 2), P


def cedilla(b, x, base, k, H, W, n=8):
    """hook under a serif S: stem at x, first row under the letter = base, size k"""
    im = Image.new("L", (W * n, H * n), 0)
    d = ImageDraw.Draw(im)
    q = [
        (-0.10, -0.15),
        (0.12, -0.15),
        (0.08, 0.16),
        (0.36, 0.26),
        (0.52, 0.50),
        (0.44, 0.80),
        (0.10, 0.98),
        (-0.34, 0.97),
        (-0.50, 0.84),
        (-0.44, 0.66),
        (-0.22, 0.72),
        (0.02, 0.70),
        (0.12, 0.54),
        (0.02, 0.42),
        (-0.20, 0.38),
    ]
    d.polygon([((x + a * k) * n, (base + c * k) * n) for a, c in q], fill=255)
    m = S.blur(np.asarray(im, float) / 255, n * 0.7)
    return np.clip((m - 0.5) * 5 + 0.5, 0, 1).reshape(H, n, W, n).mean((1, 3))


def go():
    """SAVAS! with hook: gold letters, red rim, white outline + transparency (weaker inside the letters)"""
    L = ("ENG", "US_SPA", "EU_GER", "EU_ITA", "-")
    M = {l: F.mask("Go", F.pic_("Go", l)) for l in L}
    P = {l: F.pic_("Go", l) for l in L}
    box = {}
    V = {}
    for l in L:
        r = np.nonzero((M[l] > 0.5).sum(1) >= 26)[0]
        box[l] = (int(r[0]), int(r[-1]) + 1)
    print(box)
    H, W = 128, 256
    y = np.arange(H, dtype=float)[:, None]

    def level(top, bot):
        z = y - top
        h = bot - top
        return np.broadcast_to(np.where(z < 4, z, np.where(z > h - 4, 50 + z - h, 4 + (z - 4) * 42 / (h - 8))), (H, W)).astype(
            float
        )  # rows of a letter 50 high

    for l in L:
        V[l] = level(*box[l])
    los = cut("Go", "EU_GER")
    via = cut("Go", "EU_ITA")
    eng = cut("Go", "ENG")
    top, cap = 34, 50
    k = 0.625
    s = fitto(solo(los["S"].m), H, top - 1, cap + 2, 51 * k)
    b = {
        "S": s,
        "A": fitto(solo(via["A"].m), H, top - 1, cap + 1, 72 * k),
        "V": fitto(solo(via["V"].m), H, top, cap + 1, 72 * k),
        "!": S.Glyph(Q.lift(eng["!"].m, top - box["ENG"][0]), 0),
        "Z": s,
    }
    w = S.setword(b, "SAVAZ!", 2, 10, kern={"AV": -9, "VA": -9, "SA": 0, "AZ": 0, "Z!": 3})
    m = S.place(w, H, W, cx=128)
    c = np.nonzero((m > 0.5).any(0))[0]
    print("width", c[0], c[-1])
    L_, n = S.parts(m)
    B = sorted((np.nonzero(L_ == i)[1].min(), np.nonzero(L_ == i)[1].max()) for i in range(1, n + 1))
    print(B)
    x = (B[4][0] + B[4][1] + 1) / 2 + 0.5
    base = top + cap + 1
    ce = cedilla(None, x, base, 14.5, H, W)
    bot = int(np.nonzero((ce > 0.5).any(1))[0][-1]) + 1
    o = m
    m = np.maximum(m, ce)
    v = np.array(level(top, top + cap))
    below = np.zeros((H, W))
    n_ = np.zeros(W)
    for r in range(H - 1, -1, -1):
        n_ = np.where(m[r] > 0.5, n_ + 1, 0)
        below[r] = n_
    reg = (np.arange(H)[:, None] >= base - 3) & (S.distance(ce, 16) < S.distance(np.where(np.arange(H)[:, None] < base - 1, o, 0), 16))
    v = np.where(
        reg, np.where(m > 0.3, np.maximum(50 - np.maximum(below, 1) + 1, 44), 50 + np.clip(np.arange(H)[:, None] - bot, -5, 30)), v
    )
    ms = [M[l] for l in L]
    ps = [P[l] for l in L]
    vs = [V[l] for l in L]
    a = S.Painter(ms, ps, vvs=vs, bias=[0, 0, 0.9, 0.9, 0.9], rows=1.3, k=3, tie=0.04, dist=0.45, wy=0.5, wx=0.004).paint(m, vv=v)
    c = geo.Geo(ms, ps, GOW, vs).paint(m, v, plain=True)
    a = np.where((S.distance(m, 4) > 2.2)[..., None], c, a)
    a[..., 3] = np.where(a[..., 3] > 127, 255, 0)
    up = top - box["ENG"][0]
    a = rowfill(a, o, Q.lift(P["ENG"], up), Q.lift(M["ENG"], up), 2.6, 5)
    return m, a, P


# ---------- time up, victory
ROWS = {
    "TimeUp": {"ENG": (16, 31), "EU_FRA": (20, 27), "EU_GER": (21, 24.5), "EU_ITA": (20, 27), "EU_SPA": (21, 25), "-": (16, 31)},
    "Win": {"EU_FRA": (16, 28), "EU_GER": (16, 28), "EU_ITA": (14, 31), "EU_SPA": (14, 28), "US_FRA": (16, 28)},
}


def lev(top, cap, H=64, W=256):
    return np.broadcast_to((np.arange(H, dtype=float)[:, None] - top) * 30 / cap, (H, W))


def disc(H, W, x, y, rx, ry, n=8):
    yy, xx = np.mgrid[0 : H * n, 0 : W * n]
    return ((((xx + 0.5) / n - x) / rx) ** 2 + (((yy + 0.5) / n - y) / ry) ** 2 < 1).reshape(H, n, W, n).mean((1, 3))


def runs(r):
    z = np.nonzero(np.diff(np.concatenate([[0], (r > 0.5).astype(int), [0]])))[0].reshape(-1, 2)
    return [(int(a), int(b)) for a, b in z]


def eff(e, i, at=0.62):
    """F = upper part of E on the foot of I (both of the same version)"""
    e, i = crop(solo(e)), crop(solo(i))
    h = min(e.shape[0], i.shape[0])
    y = int(h * at)
    a = runs(e[y])[0]
    b = runs(i[y])[0]
    W = max(e.shape[1], i.shape[1]) + 8
    o = np.zeros((h, W))
    o[:y, 4 : 4 + e.shape[1]] = e[:y]
    x = 4 + a[0] - b[0]
    o[y:h, x : x + i.shape[1]] = np.maximum(o[y:h, x : x + i.shape[1]], i[y:h])
    return o


def arr_(p, r, at=0.5):
    """R = P with the leg of a bolder R (both as wide as a letter R, stems at the same place)"""
    p, r = crop(solo(p)), crop(solo(r))
    h = p.shape[0]
    r = fitto(r, h, 1, h - 2, kx=(h - 2) / (r.shape[0] - 2)).m
    y = int(h * 0.75)
    a = runs(p[y])[0]
    b = runs(r[y])[0]
    x = a[1] - b[1]
    W = max(p.shape[1], r.shape[1]) + 12
    o = np.zeros((h, W))
    o[:, 6 : 6 + p.shape[1]] = p
    q = np.zeros((h, W))
    q[:, 6 + x : 6 + x + r.shape[1]] = r
    k = np.zeros((h, W))
    k[int(h * at) :, 6 + a[1] + 1 :] = 1
    return np.maximum(o, q * k)


def timeup():
    H = 64
    top, cap = 20, 27
    en, it, fr, wi = cut("TimeUp", "ENG"), cut("TimeUp", "EU_ITA"), cut("TimeUp", "EU_FRA"), cut("Win", "EU_ITA")
    f = lambda g, w, **o: fitto(solo(g.m), H, top, cap, w, **o)
    b = {
        "S": f(en["S"], 15.0),
        "U": f(en["U"], 24.0),
        "R": fitto(arr_(en["P"].m, wi["R"].m), H, top, cap, 21.5),
        "E": f(en["E"], 20.0),
        "D": f(it["D"], 24.0),
        "O": f(fr["O"], 25.5),
        "L": f(fr["L"], 19.0),
    }
    u = b["U"].m
    c = (b["U"].a + b["U"].b) / 2
    b["Ü"] = S.Glyph(
        np.maximum(u, np.maximum(disc(H, u.shape[1], c - 5.6, top - 5.6, 2.9, 2.9), disc(H, u.shape[1], c + 4.4, top - 5.6, 2.9, 2.9))), 0
    )
    w = S.setword(b, "SÜRE DOLDU", 2, 11, kern={"LD": -1})
    m = S.place(w, H, 256, cx=128)
    c = np.nonzero(m.max(0) > 0.5)[0]
    print("TimeUp width", c[0], c[-1] + 1)
    return m, top, cap


def win():
    H = 64
    top, cap = 13, 35
    fr, it, ge = cut("Win", "EU_FRA"), cut("Win", "EU_ITA"), cut("TimeUp", "EU_GER")
    f = lambda g, w, **o: fitto(g, H, top, cap, w, sharp=2.5, soft=0.7, **o)
    b = {
        "Z": fitto(ge["Z"].m, H, top, cap, 29.0, sharp=2.2, soft=0.45),
        "A": fitto(solo(it["A"].m), H, top - 1, cap + 1, 30.0, sharp=2.5, soft=0.7),
        "F": f(eff(fr["E"].m, fr["I"].m), 26.0),
        "E": f(solo(fr["E"].m), 27.0),
        "R": f(solo(fr["R"].m), 31.0),
        "!": fitto(fr["!"].m, H, top + 1, cap, 9.0, sharp=2.5, soft=0.7),
    }
    w = S.setword(b, "ZAFER!", 3, 10, kern={"ZA": -2, "AF": 0})
    m = S.place(w, H, 256, cx=128)
    c = np.nonzero(m.max(0) > 0.5)[0]
    print("Win width", c[0], c[-1] + 1)
    return m, top, cap


def levelfill(a, m, v, P, M, V, deep=1.9, ch=3):
    """inside of the letters: smooth typical colour of every level (0 top of the letters, 30 base line)"""
    z = S.distance(1 - M, 5) > deep
    y, c = V[z], P[z][:, :ch].astype(float)
    r = np.arange(-9, 33.1, 0.5)
    T = np.array([np.median(c[np.argsort(abs(y - q))[:14]], 0) for q in r])
    k = np.exp(-0.5 * (np.arange(-3, 4) / 1.1) ** 2)
    k /= k.sum()
    T = np.stack([np.convolve(np.pad(T[:, i], 3, "edge"), k, "valid") for i in range(ch)], 1)
    d = S.distance(1 - m, 5)
    g = np.clip((d - deep + 0.7) / 0.7, 0, 1)[..., None]
    q = np.stack([np.interp(v, r, T[:, i]) for i in range(ch)], 2)
    a = a.astype(float)
    a[..., :ch] = a[..., :ch] * (1 - g) + q * g
    return np.clip(np.round(a), 0, 255).astype(np.uint8)


def straight_T():
    """T of PARTIE (touches R): cut out by columns from the straightened sign"""
    m = F.mask("Over", F.pic_("Over", "EU_FRA"))
    R, cx = ARC["EU_FRA"][:2]
    f = arcs.flat(m, (cx, 6 - R), R, 52, 286, -1)
    L, n = S.parts(f)
    c = [(np.nonzero(L == i)[1].min(), np.nonzero(L == i)[1].max() + 1) for i in range(1, n + 1)]
    c = sorted(c)
    x0, x1 = c[3]
    return solo(np.where(np.isin(L, [i for i in range(1, n + 1) if np.nonzero(L == i)[1].min() == x0]), f, 0)[:, x0 - 3 : x1 + 3])


# ---------- game over: letters on a hanging arc (radius, centre column, top row, letter height)
ARC = {"ENG": (880, 128, 15.5, 25.5), "EU_FRA": (940, 130, 14.5, 24.5), "EU_SPA": (940, 128, 16.0, 23.0), "US_SPA": (930, 130, 14.0, 24.5)}


def level(R, cx, top, cap):
    return (arcs.coords((cx, 6 - R), R, 52, (64, 256), 286, -1)[1] - 0.5 - top) * 30 / cap


def over():
    """OYUN BITTI on the hanging arc of GAME OVER -> mask, level of every pixel"""
    H = 52
    top, cap = 17, 24
    en, sp, fr, wg = cut("TimeUp", "ENG"), cut("TimeUp", "EU_SPA"), cut("TimeUp", "EU_FRA"), cut("Win", "EU_GER")
    f = lambda g, w, r=0, **o: Q.grow(fitto(solo(g.m), H, top, cap, w, **o), r) if r else fitto(solo(g.m), H, top, cap, w, **o)
    g = OVG
    OT = straight_T()
    b = {
        "O": f(fr["O"], 25.0, g),
        "Y": times("Y", H, top, cap, 25.0, 0.5),
        "U": f(en["U"], 23.5, g),
        "N": f(wg["N"], 24.0),
        "B": f(sp["B"], 20.0, g),
        "I": f(en["I"], 10.0, g),
        "T": fitto(np.pad(OT, 4), H, top - 1, cap + 1, 22.0),
    }
    i = b["I"].m
    c = (b["I"].a + b["I"].b) / 2
    b["İ"] = S.Glyph(np.maximum(i, disc(H, i.shape[1], c, top - 5.2, 3.1, 3.1)), 0)
    w = S.setword(b, "OYUN BİTTİ", 2, 11, kern={"OY": -2, "YU": -2, "TT": 0})
    w = S.place(w, H, 286, cx=143)
    c = np.nonzero(w.max(0) > 0.5)[0]
    print("Over width", c[0] - 15, c[-1] - 14)
    R, cx = 930, 129
    m = arcs.bent(w, (cx, 6 - R), R, H, (64, 256), -1)
    return m, level(R, cx, top, cap), w


def overpaint(m, v, **o):
    L = list(ARC)
    P = [F.pic_("Over", l) for l in L]
    M = [F.mask("Over", p) for p in P]
    V = [level(*ARC[l]) for l in L]
    a = S.Painter(M, P, vvs=V, rows=1.5, k=3, tie=0.05, dist=0.35, wy=0.4).paint(m, vv=v)
    a = levelfill(a, m, v, P[1], M[1], V[1])
    c = geo.Geo(M, P, 6.0, V, k=7, out=4.5, emax=6.0, wv=0.08, wl=2.0, dmax=5.0, dl=6.0, deep=0.2, fill=2.5).paint(m, v)
    return np.where((S.distance(m, 4) > 1.4)[..., None], c, a), P, M


def paint(kind, m, top, cap, W, letters={}, **o):
    L = list(ROWS[kind])
    P = [F.pic_(kind, l) for l in L]
    M = [F.mask(kind, p) for p in P]
    V = [lev(*ROWS[kind][l]) for l in L]
    v = lev(top, cap)
    a = S.Painter(M, P, vvs=V, **{**dict(rows=1.3, k=3, tie=0.05, dist=0.35, wy=0.45), **letters}).paint(m, vv=v)
    c = geo.Geo(M, P, W, V, deep=0.2, **o).paint(m, v)
    if kind == "Win":  # soft shadow below, computed instead of copied
        s = geo.shadow(M, P, W, m)
        far = S.distance(m, 8) > W + 1.2
        c = np.where(far[..., None], np.dstack([np.zeros(m.shape + (3,)), np.round(s * 255)]), c).astype(np.uint8)
    return np.where((S.distance(m, 4) > 1.4)[..., None], c, a), P, M


# ---------- small ones
def poly(H, W, P, n=16, round_=0.0):
    """polygons (pixel coordinates) -> mask"""
    im = Image.new("L", (W * n, H * n), 0)
    d = ImageDraw.Draw(im)
    for p in P:
        d.polygon([(x * n, y * n) for x, y in p], fill=255)
    m = np.asarray(im, float) / 255
    if round_:
        m = np.clip((S.blur(m, round_ * n) - 0.5) * 8 + 0.5, 0, 1)
    return m.reshape(H, n, W, n).mean((1, 3))


rect = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
EDGE = [
    (25, 79, (255, 85, 34, 255)),
    (25, 81, (85, 17, 0, 221)),
    (25, 82, (85, 0, 0, 153)),
    (26, 79, (255, 85, 34, 255)),
    (26, 80, (255, 136, 102, 255)),
    (26, 81, (102, 34, 17, 225)),
    (26, 82, (85, 0, 0, 170)),
    (27, 79, (255, 60, 15, 255)),
    (27, 80, (255, 136, 102, 255)),
    (27, 81, (153, 68, 51, 238)),
    (27, 82, (85, 0, 0, 200)),
    (28, 80, (255, 102, 68, 255)),
    (28, 81, (255, 136, 102, 255)),
    (28, 82, (110, 40, 30, 238)),
    (29, 80, (255, 60, 25, 255)),
    (29, 81, (255, 110, 75, 255)),
    (29, 82, (255, 136, 102, 255)),
    (30, 81, (255, 60, 25, 255)),
    (30, 82, (255, 100, 68, 255)),
]  # outline of the burst that the ! hides in all versions


def danger():
    """TEHLIKE! : black letters with white outline on the burst"""
    L = [l for l in T.V(FA, "VeryPinchMark2") if l != "-"]
    X = [T.arr(FA, "VeryPinchMark2", l) for l in L]
    H, W = X[0].shape[:2]
    K = []
    for a in X:
        q = a.astype(int)
        k = (q[..., :3].max(2) - q[..., :3].min(2) < 14) & (q[..., 0] < 140) & (q[..., 3] > 250)
        k[:26] = 0
        k[42:] = 0
        k[:, :8] = 0
        k[:, 89:] = 0
        K.append(S.distance(k.astype(float), 5) > 3.2)
    K = np.stack(K)
    V = np.stack(X).astype(float)
    V = np.where(K[..., None], V, np.nan)
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bg = np.nanmedian(V, 0)
    lost = np.isnan(bg[..., 0])
    print("background pixels hidden in all versions", int(lost.sum()))
    y = np.arange(H, dtype=float)
    known = [(r, np.median(bg[r, 34:62][~lost[r, 34:62]], 0)) for r in range(20, 46) if (~lost[r, 34:62]).sum() >= 4]
    red = np.stack([np.interp(y, [r for r, _ in known], [c[k] for _, c in known]) for k in range(4)], 1)
    bg = np.where(lost[..., None], red[:, None, :], bg)  # hidden parts: plain red of the row
    for y, x, c in EDGE:
        bg[y, x] = c
    s = 2.15
    t, b = 27.0, 39.0
    P = []
    x = 14.8
    g = 2.35

    def E(x, w=6.5):
        m = (t + b) / 2 - 0.1
        return [
            rect(x, t, x + s, b),
            rect(x, t, x + w, t + s - 0.2),
            rect(x, m - s / 2 + 0.1, x + w - 0.7, m + s / 2 - 0.1),
            rect(x, b - s + 0.2, x + w, b),
        ]

    P += [rect(x, t, x + 8.0, t + s - 0.1), rect(x + 4 - s / 2, t, x + 4 + s / 2, b)]
    x += 8 + g - 0.5
    P += E(x)
    x += 6.5 + g
    P += [rect(x, t, x + s, b), rect(x + 8 - s, t, x + 8, b), rect(x, (t + b) / 2 - s / 2, x + 8, (t + b) / 2 + s / 2 - 0.2)]
    x += 8 + g
    P += [rect(x, t, x + s, b), rect(x, b - s + 0.1, x + 6.3, b)]
    x += 6.3 + g - 0.3
    P += [rect(x, t, x + s, b), rect(x - 0.1, t - 3.6, x + s + 0.1, t - 1.3)]
    x += s + g + 0.1
    m = (t + b) / 2 + 0.3
    P += [
        rect(x, t, x + s, b),
        [(x + 7.6, t), (x + 7.6 - 2.7, t), (x + s - 0.4, m - 0.3), (x + s - 0.4, m + 2.4), (x + 3.2, m + 1.0)],
        [(x + 2.6, m - 0.6), (x + 4.3, m - 2.3), (x + 8.0, b), (x + 5.3, b)],
    ]
    x += 7.9 + g - 0.6
    P += E(x)
    x += 6.5 + g - 0.3
    P += [
        [(x + 2.4, t), (x + 4.7, t), (x + 3.0, b - 4.3), (x + 1.3, b - 4.3)],
        [(x + 0.7, b - 2.5), (x + 2.9, b - 2.5), (x + 2.3, b), (x + 0.1, b)],
    ]
    print("text", 14.8, round(x + 4.7, 1))
    m = poly(H, W, P, round_=0.22)
    q = np.pad(m, 8)
    d = edt(fine(q), 6 * N) / N
    w = down(np.clip((2.35 - d) * N + 0.5, 0, 1))[8:-8, 8:-8]
    o = bg.copy()
    w = w[..., None]
    al = bg[..., 3:] / 255
    A = w + al * (1 - w)
    o[..., :3] = np.where(A > 0, (255 * w + bg[..., :3] * al * (1 - w)) / np.maximum(A, 1e-6), 0)
    o[..., 3:] = A * 255
    c = m[..., None]
    o[..., :3] = o[..., :3] * (1 - c) + 8 * c
    return np.clip(np.round(o), 0, 255).astype(np.uint8), bg.astype(np.uint8), X


def helpmask(a):
    """white letters inside the black stroke"""
    v = a[..., 0] / 255.0 * (a[..., 3] > 250)
    L, n = S.parts(v)
    k = np.zeros(v.shape, bool)
    p = np.pad(a[..., 3] < 250, 1, constant_values=True)
    out = np.max([p[1 + y : 1 + y + v.shape[0], 1 + x : 1 + x + v.shape[1]] for y in (-1, 0, 1) for x in (-1, 0, 1)], 0)
    for i in range(1, n + 1):
        z = L == i
        if not out[z].any() and z.sum() < 150:
            k |= z
    q = np.pad(k, 1)
    near = np.max([q[1 + y : 1 + y + v.shape[0], 1 + x : 1 + x + v.shape[1]] for y in (-1, 0, 1) for x in (-1, 0, 1)], 0)
    return np.where(near, v, 0)


def helpsign():
    """IMDAT! : white slab letters, black stroke, white outline"""
    L = [l for l in T.V(FA, "Help")]
    X = [T.arr(FA, "Help", l)[..., [0, 3]] for l in L]
    M = [helpmask(T.arr(FA, "Help", l)) for l in L]
    H, W = 32, 64
    t, b = 11.6, 22.6
    s = 2.2
    h = 1.9
    P = []
    x = 6.6
    P += [
        rect(x + 1.2, t, x + 1.2 + s, b),
        rect(x, t, x + 4.6, t + h),
        rect(x, b - h, x + 4.6, b),
        rect(x + 1.05, t - 3.9, x + 3.55, t - 1.5),
    ]
    x += 4.6 + 1.0
    P += [
        rect(x + 1.0, t, x + 1.0 + s - 0.2, b),
        rect(x + 9.0, t, x + 9.0 + s, b),
        rect(x, b - h, x + 4.0, b),
        rect(x + 8.0, b - h, x + 12.2, b),
        rect(x, t, x + 3.2, t + h),
        rect(x + 9.0, t, x + 12.2, t + h),
        [(x + 1.6, t), (x + 4.2, t), (x + 7.2, b - 3.4), (x + 5.1, b - 3.4)],
        [(x + 10.6, t), (x + 8.1, t), (x + 5.1, b - 3.4), (x + 7.2, b - 3.4)],
    ]
    x += 12.2 + 1.0
    D = [
        (x + 3.0, t),
        (x + 5.2, t),
        (x + 7.3, t + 0.9),
        (x + 8.6, t + 2.8),
        (x + 8.9, (t + b) / 2),
        (x + 8.6, b - 2.8),
        (x + 7.3, b - 0.9),
        (x + 5.2, b),
        (x + 3.0, b),
        (x + 3.0, b - h),
        (x + 4.8, b - h),
        (x + 6.0, b - h - 0.9),
        (x + 6.7, (t + b) / 2),
        (x + 6.0, t + h + 0.9),
        (x + 4.8, t + h),
        (x + 3.0, t + h),
    ]
    P += [rect(x + 1.0, t, x + 1.0 + s, b), rect(x, t, x + 4.0, t + h), rect(x, b - h, x + 4.0, b), D]
    x += 8.9 + 0.6
    P += [
        [(x + 3.6, t), (x + 6.4, t), (x + 9.0, b - h), (x + 6.9, b - h), (x + 5.0, t + 2.6), (x + 3.1, b - h), (x + 1.0, b - h)],
        rect(x, b - h, x + 4.1, b),
        rect(x + 5.9, b - h, x + 10.0, b),
        rect(x + 2.8, b - 4.5, x + 7.2, b - 2.8),
    ]
    x += 10 + 0.5
    P += [
        rect(x, t, x + 9.0, t + h),
        rect(x, t, x + 1.6, t + 3.4),
        rect(x + 7.4, t, x + 9.0, t + 3.4),
        rect(x + 4.5 - s / 2, t, x + 4.5 + s / 2, b),
        rect(x + 2.4, b - h, x + 6.6, b),
    ]
    x += 9.0 + 1.2
    P += [rect(x, t, x + s, b - 3.6), rect(x, b - 2.0, x + s, b)]
    print("help", 6.6, round(x + s, 1))
    m = poly(H, W, P, round_=0.1)
    g = geo.Geo(M, X, 3.1, [np.zeros((H, W))] * len(L), k=5, out=4.0, emax=3.0, wd=1.0, dmax=1.0, deep=0.6, wn=0.2, wl=0.0)
    a = g.paint(m, np.zeros((H, W))).astype(float)
    near = S.distance(m, 4) < 1.2
    a[near] = (0, 255)
    c = m[..., None]
    o = a.copy()
    o[..., :1] = a[..., :1] * (1 - c) + 255 * c
    o[(o[..., 1] < 1)] = (255, 0)
    o = np.clip(np.round(o), 0, 255).astype(np.uint8)
    return o, m, X, M


def draw(names=("Ready", "Go", "TimeUp", "Win", "Over", "Help", "Danger")):
    """{picture: (array, letter mask)}"""
    R = {}
    if "Ready" in names:
        m, a, _ = ready()
        R["ReadyMain"] = (a[..., :4], m)
        R["ReadyBase"] = (a[..., 4:], m)
    if "Go" in names:
        m, a, _ = go()
        R["GoMain"] = (a[..., :4], m)
        R["GoMask"] = (np.dstack([a[..., 4] * 0] * 3 + [a[..., 4]]), m)
    if "TimeUp" in names:
        m, top, cap = timeup()
        R["TimeUpText"] = (
            paint("TimeUp", m, top, cap, 6.0, k=5, wl=2.5, dmax=6.0, dl=7.0, out=6.5, emax=7.0, wv=0.12)[0].astype(np.uint8),
            m,
        )
    if "Win" in names:
        m, top, cap = win()
        R["WinText"] = (paint("Win", m, top, cap, 3.5, k=5, wl=2.0, dmax=4.0, out=6.5, emax=7.0, wv=0.12)[0].astype(np.uint8), m)
    if "Over" in names:
        m, v, _ = over()
        R["GameOver"] = (overpaint(m, v)[0].astype(np.uint8), m)
    if "Help" in names:
        o, m, _, _ = helpsign()
        R["Help"] = (np.dstack([o[..., 0]] * 3 + [o[..., 1]]), m)
    if "Danger" in names:
        R["VeryPinchMark2"] = (danger()[0], None)
    return R
