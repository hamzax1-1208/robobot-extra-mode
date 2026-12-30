"""The two "Story Mode" buttons of the title menu (TitleMenu/MainLang MainBtn01, MainBtn02) in Turkish: "Hikâye / Modu",
built from the pixels of the official versions"""

import numpy as np

import rim
import style as S
import trbank as T

FA = "TitleMenu/MainLang"
pic_ = lambda l, p="MainBtn01": T.arr(FA, p, l)[..., :3].astype(int)


def lettermask(a):
    """letters: warm or white parts that are enclosed by navy"""
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    navy = (r < 48) & (g < 48) & (b < 95)
    warm = (r >= b - 6) & (r > 75)
    L, n = rim.parts(warm)
    k = np.zeros(warm.shape, bool)
    B = []
    p = np.pad(navy, 1)
    for i in range(1, n + 1):
        z = L == i
        s = z.sum()
        if s < 9 or s > 700:
            continue
        q = np.pad(z, 1)
        ring = np.zeros(q.shape, bool)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            ring |= np.roll(q, (dy, dx), (0, 1))
        ring &= ~q
        if p[ring].mean() > 0.45:
            y, x = np.nonzero(z)
            k |= z
            B.append((int(x.min()), int(x.max()) + 1, int(y.min()), int(y.max()) + 1, int(s)))
    return k, sorted(B)


LANGS = ("ENG", "EU_GER", "EU_ITA", "FRA", "SPA", "-")


def zones(l, p="MainBtn01", sign=8.6, shade=5.0, halo=4.0):
    """what hides the background in one version: sign with its shadow, gears with their light rim"""
    a = pic_(l, p)
    k, _ = lettermask(a)
    d = S.distance(k.astype(float), 16)
    low = np.zeros(k.shape, bool)
    low[3:] = k[:-3]
    s = (d <= sign) | (S.distance(low.astype(float), 16) <= sign + shade - 1.4)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    gear = (b > 150) & (b - r > 90) & (r < 75) & (g > 75) & (g < 140) & ~(d <= sign)
    gear[:, :96] = False
    L, n = rim.parts(gear)  # (left of column 96: eyes and goggles)
    for i in range(1, n + 1):
        if (L == i).sum() < 12:
            gear[L == i] = False
    return a, k, d, s, gear, S.distance(gear.astype(float), 8) <= halo


def background(p="MainBtn01", **o):
    """button without sign and gears -> picture, hidden pixels"""
    A = []
    K = []
    for l in LANGS:
        if l == "FRA":
            continue  # this version is slightly noisy
        a, k, d, s, g, h = zones(l, p, **o)
        A.append(a)
        K.append(~(s | h))
    A, K = np.stack(A).astype(float), np.stack(K)
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bg = np.nanmedian(np.where(K[..., None], A, np.nan), 0)
    return bg, ~K.any(0)


def smooth(a, hidden, n=1500):
    """hidden pixels: smoothest continuation of the known ones around them"""
    a = a.copy()
    h, w = hidden.shape
    y, x = np.nonzero(~hidden)
    for r in range(h):  # start: nearest known pixel of the row
        o = np.nonzero(~hidden[r])[0]
        z = np.nonzero(hidden[r])[0]
        if len(z) and len(o):
            a[r, z] = np.stack([np.interp(z, o, a[r, o, c]) for c in range(a.shape[2])], 1)
    y, x = np.nonzero(hidden)
    col = (y + x) % 2
    for k in range(n):
        for c in (0, 1):
            Y, X = y[col == c], x[col == c]
            u, d, l, r = np.maximum(Y - 1, 0), np.minimum(Y + 1, h - 1), np.maximum(X - 1, 0), np.minimum(X + 1, w - 1)
            v = (a[u, X] + a[d, X] + a[Y, l] + a[Y, r]) / 4
            a[Y, X] += 1.8 * (v - a[Y, X]) if k > 3 else v - a[Y, X]
    return a


def tiles(bg, hidden, x0=168, x1=227, y0=10, y1=92, more=None, learn=None):
    """fills the tiled part of the button right of Robobot: smooth colours first, then the grid lines (every 32 pixels,
    with a star where they cross) from places where they are visible"""
    c = np.nan_to_num(bg[y0:y1, x0:x1]).copy()
    h = hidden[y0:y1, x0:x1].copy()
    yy, xx = np.mgrid[y0:y1, x0:x1]
    blue = (c[..., 2] > c[..., 0] * 0.55) & (c[..., 0] < 200) & (xx > 186) & ~h
    h |= S.distance(blue.astype(float), 4) <= 2
    u, v = (xx - 176 + 16) % 32 - 16, (yy - 20 + 16) % 32 - 16
    au, av = np.abs(u - 0.5), np.abs(v - 0.5)
    line = (au < 2.6) | (av < 2.6) | (au + av < 9.6)
    foot = (xx < 186) & (yy > y1 - 28)
    near = S.distance(h.astype(float), 4) <= 3
    h |= line & near & ~foot
    for y in range(h.shape[0]):  # light rim of a gear left over in one version
        o = ~h[y] & ~line[y] & ~foot[y] & (xx[y] < 218)
        if o.sum() > 5:
            z = o & (np.abs(c[y] - np.median(c[y][o], 0)).max(1) > 26)
            h[y] |= z
    plain = smooth(np.where((h | line)[..., None], 0, c), (h | line))
    see = line & ~h & ~foot & ~near & (xx < 220)
    E = {}
    at = lambda y: y / float(y1 - y0)
    star = {
        (1.5, 1.5): 1,
        (1.5, 2.5): 1,
        (1.5, 3.5): 0.78,
        (1.5, 4.5): 0.27,
        (1.5, 5.5): 0.05,
        (2.5, 2.5): 0.47,
    }  # how much line colour lies around a crossing (from the crossing at 208,84)

    def cover(p, q):
        i, j = sorted((abs(p - 0.5), abs(q - 0.5)))
        return 1.0 if i < 1 else star.get((i, j), 0.0)

    for y, x in zip(*np.nonzero(see)):
        if cover(int(u[y, x]), int(v[y, x])) == 1:
            E.setdefault("line", []).append((at(y), (c[y, x] + 1) / (plain[y, x] + 1), plain[y, x, 2] > 25))
    if learn is not None:
        learn.update(E)
    if more:
        E["line"] = E.get("line", []) + more["line"]
    R = np.ones(c.shape)
    Q = {}
    for y, x in zip(*np.nonzero(line & h)):
        if y not in Q:
            q = sorted(E["line"], key=lambda s: abs(s[0] - at(y)))
            r = np.median([s[1] for s in q[:15]], 0)
            z = [s[1][2] for s in q if s[2]][:15]
            r[2] = np.median(z) if z else 0.15
            Q[y] = r
        R[y, x] = 1 + (Q[y] - 1) * cover(int(u[y, x]), int(v[y, x]))
    o = bg.copy()
    f = np.clip((plain + 1) * R - 1, 0, 255)
    o[y0:y1, x0:x1] = np.where(h[..., None], f, c)
    inside = np.zeros(hidden.shape, bool)
    inside[y0:y1, x0:x1] = True
    return o, hidden & ~inside


def gearsprite(turn, n=23):
    """complete gear (blue part, light rim) seen from its centre, turned by `turn` degrees; from the two versions with a
    gear at the upper right (centre 204,28.6), hidden parts by its fourfold symmetry"""
    src = []
    for l in ("ENG", "-"):
        a, k, d, s, g, h = zones(l)
        a = a.astype(float)
        ok = d > 9.6
        blue = np.clip((250 - a[..., 0]) / (250 - 32.0), 0, 1)
        w = np.clip((a[..., 2] - 213 * blue) / np.maximum(255 * (1 - blue), 25), 0, 1)
        src.append((blue, w, ok.astype(float)))
    yy, xx = np.mgrid[-n : n + 1, -n : n + 1].astype(float)
    B = np.zeros((8 * 2,) + yy.shape)
    W = B.copy()
    K = B.copy()
    j = 0
    for m in (1, -1):
        for q in range(4):
            t = np.radians(q * 90 + turn)
            X = xx * np.cos(t) + yy * np.sin(t)
            Y = -xx * np.sin(t) + yy * np.cos(t)
            X = X * m
            for blue, w, ok in src:
                p = S.sample(ok, X + GC[0], Y + GC[1])
                B[j] = S.sample(blue, X + GC[0], Y + GC[1])
                W[j] = S.sample(w, X + GC[0], Y + GC[1])
                K[j] = np.where(p > 0.98, 1, 0)
                j += 1
    r = np.hypot(xx, yy)
    n_ = K.sum(0)
    b = (B * K).sum(0) / np.maximum(n_, 1)
    w = (W * K).sum(0) / np.maximum(n_, 1)
    b = np.where((n_ < 1) & (r < 8), 1, b)
    w = np.where((n_ < 1) & (r < 8), 0, w)
    print("gear: pixels without example", int(((n_ < 1) & (r >= 6.5) & (r < 21)).sum()))
    b = np.clip((b - 0.5) * 1.5 + 0.5, 0, 1)
    return b * (r < 21.5), w * (r < 22)


GC = (204.0, 28.6)
# ---------- letters: 13 pixels wide, 15 high (tall ones 22), white upper edges, brown lower edges
NAVY = np.array([0, 0, 49.0])
WHITE = np.array([255, 255, 255.0])


def cutout(l, x0, x1, y0, y1):
    """letter of an official version: colours, coverage (soft edges of slanted lines against the navy ground)"""
    a = pic_(l)
    k, _ = lettermask(a)
    q = np.zeros(k.shape, bool)
    q[y0:y1, x0:x1] = k[y0:y1, x0:x1]
    return a[y0:y1, x0:x1].astype(float), q[y0:y1, x0:x1].astype(float)


def without(s, rows=(), cols=()):
    c, m = s
    r = [i for i in range(m.shape[0]) if i not in rows]
    k = [i for i in range(m.shape[1]) if i not in cols]
    return c[r][:, k], m[r][:, k]


def solidtext(H, rel, S_):
    """tiled gold for every row (rel: 0 = upper edge of the small letters) from the insides of official letters"""
    R = [[] for _ in range(H)]
    for (c, m), top in S_:
        ins = m.astype(bool).copy()
        p = np.pad(m, 1) > 0.5
        for dy in (-1, 1):
            ins &= p[1 + dy : 1 + dy + m.shape[0], 1:-1]
        for y in range(m.shape[0]):
            r = y + top - rel
            if 0 <= r < H:
                R[r] += [c[y, x] for x in range(m.shape[1]) if ins[y, x] and c[y, x, 0] > 240 and c[y, x, 2] < 90 and c[y, x, 1] < 230]
    return R


def drawn(cov, top, rng, src):
    """own letter: coverage 0..1 -> colours by the rules of the official ones: gold tiles (4 pixels), white upper edge,
    brown lower edge. top: row of its first line (0 = upper edge of the small letters)"""
    H, W = cov.shape
    R = solidtext(H + 12, top - 6, src)
    c = np.zeros((H, W, 3))
    p = np.pad(cov, 1)
    up, dn = p[:-2, 1:-1], p[2:, 1:-1]
    for y in range(H):
        q = R[y + 6]
        k = 1
        while not q:
            q = R[max(0, min(len(R) - 1, y + 6 - k))] or R[max(0, min(len(R) - 1, y + 6 + k))]
            k += 1
        q = np.array(sorted(q, key=lambda v: v[1]))
        lo, mi, hi = q[int(len(q) * 0.2)], q[len(q) // 2], q[int(len(q) * 0.8)]
        for x in range(W):
            t = rng[(y // 4) % 8, (x // 4) % 8]
            c[y, x] = lo if t < 0.25 else hi if t > 0.75 else mi
    w = np.clip((cov - up) * 1.4, 0, 1) * (up < 0.5) * (cov > 0.3)
    b = np.clip((cov - dn) * 1.4, 0, 1) * (dn < 0.5) * (cov > 0.3) * (w < 0.5)
    c = c * (1 - w[..., None]) + WHITE * w[..., None]
    c = c * (1 - b[..., None]) + np.array([131, 56, 0.0]) * b[..., None]
    return c * cov[..., None] + NAVY * (1 - cov[..., None]), cov


def polygon(H, W, P, n=12):
    from PIL import Image, ImageDraw

    im = Image.new("L", (W * n, H * n), 0)
    d = ImageDraw.Draw(im)
    for p in P:
        d.polygon([(x * n, y * n - (0)) for x, y in p], fill=255)
    return (np.asarray(im, float) / 255).reshape(H, n, W, n).mean((1, 3))


def letterset():
    """{character: (colours, coverage, row of its first line relative to the upper edge of the small letters)}"""
    B = {
        "M": (cutout("SPA", 129, 150, 21, 43), -7),
        "*": (cutout("SPA", 153, 166, 28, 43), 0),
        "d": (cutout("SPA", 169, 182, 20, 43), -8),
        "a": (cutout("SPA", 201, 214, 50, 65), 0),
        "o": (cutout("SPA", 164, 177, 50, 65), 0),
        "h": (cutout("SPA", 109, 122, 43, 65), -7),
        ".": (cutout("SPA", 124, 131, 46, 54), -4),
        "i": (cutout("SPA", 125, 130, 55, 65), 5),
    }
    B["u"] = (without(cutout("EU_GER", 186, 200, 45, 60), cols=(2,)), 0)
    B["y"] = (without(cutout("EU_GER", 186, 200, 25, 43), cols=(2,)), 0)
    B["e"] = (without(cutout("ENG", 192, 206, 48, 64), rows=(10,), cols=(2,)), 0)
    src = [(B[c][0], B[c][1]) for c in "Mdaohue"]
    rng = np.random.RandomState(5).rand(8, 8)
    hs, hm = B["h"][0]
    ms, mm = B["M"][0]
    H = np.zeros((22, 14))
    H[:, :5] = 1
    H[:, 9:] = 1
    H[9:13] = 1
    c, _ = drawn(H, -7, rng, src)
    c[:, :5] = hs[:, :5]
    c[:, 9:] = ms[:, 16:21]
    c[9:13, 5:9] = hs[8:12, 6:10]
    B["H"] = ((c, H), -7)
    k = np.zeros((22, 13))
    k[:, :5] = 1
    arm = polygon(
        22,
        13,
        [
            [(8, 7), (13, 7), (13, 9.8), (9.2, 14.5), (5, 14.5), (5, 12.3), (8, 8.9)],
            [(5, 13.6), (8.4, 13.6), (13, 18.9), (13, 22), (8, 22), (8, 19.7), (5, 16.4)],
        ],
    )
    k = np.maximum(k, arm)
    c, _ = drawn(k, -7, rng[::-1], src)
    ds, dm = B["d"][0]
    c[:, :5] = ms[:, :5]
    B["k"] = ((c, k), -7)
    v = polygon(6, 13, [[(5, 0), (8, 0), (12.6, 5.6), (12.6, 6), (8.9, 6), (6.5, 3.1), (4.1, 6), (0.4, 6), (0.4, 5.6)]])
    c, _ = drawn(v, -7, rng, src)
    B["^"] = ((c, v), -7)
    return B


WORDS = (
    ("H", 115, 20),
    ("i", 133, 32),
    (".", 132, 23),
    ("k", 141, 20),
    ("a", 157, 27),
    ("^", 157, 20),
    ("y", 173, 27),
    ("e", 189, 27),
    ("M", 115, 45),
    ("*", 139, 52),
    ("d", 155, 44),
    ("u", 171, 52),
)  # letter, column, row


def lettering(shape=(128, 256), words=WORDS):
    B = letterset()
    c = np.tile(NAVY, shape + (1,))
    m = np.zeros(shape)
    for ch, x, y in words:
        (a, k), top = B[ch]
        h, w = k.shape
        s = np.s_[y : y + h, x : x + w]
        z = k > 0.02
        c[s] = np.where(z[..., None], a, c[s])
        m[s] = np.maximum(m[s], k)
    return c, m


# ---------- plate, rims and shadow of the sign
def see(pic, k, bg, hidden, d):
    """official picture -> colour and transmission of the sign: picture = colour + transmission*background; third value:
    pixels where that is known"""
    q = np.where(bg[..., 0] > 150, pic[..., 0] / np.maximum(bg[..., 0], 1), np.nan)
    solid = d <= 5.6
    q = np.where(solid, 0, q)
    q = np.where((q > 0.955) | (d > 13.5), 1, q)
    c = np.clip(pic - np.nan_to_num(q)[..., None] * np.nan_to_num(bg), 0, 255)
    c = np.where((q >= 1)[..., None], 0, c)
    return np.dstack([c, q * 255]), (solid | (~hidden & np.isfinite(q)))


def level(k):
    """height in the sign: 0 = upper edge of the first line, 44 = lower edge of the second one"""
    y = np.nonzero(k.any(1))[0]
    v = np.mgrid[0 : k.shape[0], 0 : k.shape[1]][0]
    return (v - y[0]) * 44.0 / (y[-1] - y[0])


def nearest(k, B):
    """number of the letter (box in B) that is nearest to every pixel"""
    h, w = k.shape
    yy, xx = np.mgrid[0:h, 0:w]
    best = np.full(k.shape, 1e9)
    who = np.zeros(k.shape, int)
    for i, (x0, x1, y0, y1, s) in enumerate(B):
        z = np.zeros(k.shape)
        z[y0:y1, x0:x1] = k[y0:y1, x0:x1]
        d = S.distance(z, 16)
        d = np.where(d > 15.9, 1e8, d)
        q = d < best
        best = np.where(q, d, best)
        who[q] = i
    return who


def curved(k, B):
    """pixels next to an S: its round ends have a softer edge, so their rims lie differently"""
    s = [i for i, b in enumerate(B) if b[1] - b[0] >= 13 and b[4] < 0.8 * (b[1] - b[0]) * (b[3] - b[2]) and rounded(k, b)]
    return np.isin(nearest(k, B), s) if s else np.zeros(k.shape, bool)


def rounded(k, b):
    x0, x1, y0, y1, _ = b
    q = k[y0:y1, x0:x1]
    return not q[0, 0] and not q[-1, -1] and not q[0, -1] and not q[-1, 0] and x1 - x0 > 8


def model(p="MainBtn01", langs=("ENG", "EU_GER", "EU_ITA", "SPA", "-"), W=4.0, **o):
    import geo

    bg, h = background(p)
    bg, h = tiles(bg, h) if p == "MainBtn01" else (bg, h)
    M = []
    P = []
    V = []
    K = []
    for l in langs:
        a, k, d, s, g, halo = zones(l, p)
        q, ok = see(a, k, bg, h | halo & (d > 5.6), d)
        M.append(k)
        P.append(np.nan_to_num(q))
        V.append(level(k))
        warm = (a[..., 0] > a[..., 2] + 30) & (d < 5.6)
        K.append(~ok | k | warm | curved(k, lettermask(a)[1]))
    s = dict(k=5, wd=2.0, we=1.8, wn=2.4, wv=0.12, dmax=4.5, emax=4.0, out=10.0, deep=0.2, fill=2.5, wl=1.0, dl=4.0)
    s.update(o)
    return geo.Geo([m.astype(float) for m in M], P, W, V, skip=K, **s), M, P, V, K, bg, h


def smallparts(z, n):
    L, c = rim.parts(z)
    o = np.zeros(z.shape, bool)
    for i in range(1, c + 1):
        if (L == i).sum() <= n:
            o |= L == i
    return o


def sign(G, P, k):
    """plate, rims and shadow for the letters k -> colour, transmission (0..1)"""
    v = level(k)
    m = k.astype(float)
    q = G.paint(m, v).astype(float)
    q[S.distance(m, 16) > 13.4] = (0, 0, 0, 255)
    F, _ = G.feature(m, v)
    wd, we = G.o[:2]
    d, e = F[..., 0] / wd, F[..., 1] / we
    X, C = G.X, G.C
    z = (X[:, 0] >= 2.95 * wd) & (X[:, 1] >= 1.6 * we) & (C[:, 2] > 150) & (C[:, 0] < 60)
    y, c = X[z][:, 4] / G.o[3], C[z][:, :3]
    r = np.arange(0, 45)
    T_ = np.array([np.median(c[np.argsort(abs(y - a))[:25]], 0) for a in r])  # blue plate between the lines: only the height counts
    hole = (d >= 2.95) & (e >= 1.6) & ~k
    q[hole] = np.dstack([np.interp(v[hole], r, T_[:, i]) for i in range(3)] + [np.zeros(hole.sum())])[0]
    tiny = smallparts((q[..., 2] > 75) & (q[..., 3] < 1) & (d < 3.7) & (e > 1) & ~k, 4)
    q[tiny] = (0, 8, 57, 0)
    navy = (np.abs(q[..., :3] - (0, 8, 57)).sum(2) < 30) & (q[..., 3] < 1) | k
    p = np.pad(navy, 1).astype(int)
    one = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] >= 3) & ~navy & (d < 3)
    q[one] = (0, 8, 57, 0)  # single blue pixels in the dents between two letters
    med = np.median(np.stack([np.roll(q, (dy, dx), (0, 1)) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]), 0)
    D = S.distance(m, 16)
    far = np.abs(q - med).sum(2) > 60
    z = (D > 6.6) & far & (F[..., 3] < 0.5) | (D > 8.2) & (q[..., 1] > 60) & (q[..., 3] < 225) & far
    q[z] = med[z]
    return q[..., :3], q[..., 3] / 255


def gearon(base, cx, cy, turn=60, scale=1.0):
    """complete gear on the background"""
    b, w = gearsprite(turn)
    n = 23
    H, W = base.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    X, Y = (xx + 0.5 - cx) / scale + n + 0.5, (yy + 0.5 - cy) / scale + n + 0.5
    if scale == 1.0:
        B, V = S.sample(b, X - 0.5, Y - 0.5), S.sample(w, X - 0.5, Y - 0.5)
    else:
        m = 4
        B = np.zeros((H, W))
        V = B.copy()
        for a in range(m):
            for e in range(m):
                x, y = X - 0.5 + ((a + 0.5) / m - 0.5) / scale, Y - 0.5 + ((e + 0.5) / m - 0.5) / scale
                B += S.sample(b, x, y) / m / m
                V += S.sample(w, x, y) / m / m
    near = np.hypot(xx + 0.5 - cx, yy + 0.5 - cy) < (n + 1) * scale
    B, V = B * near, V * near
    g = base * (1 - V[..., None]) + 255 * V[..., None]
    return g * (1 - B[..., None]) + np.array([24, 101, 197]) * B[..., None]


def layers():
    """the Turkish sign and the Italian one as colour (premultiplied) and transmission"""
    G, M, P, V, K, bg, h = model()
    H, W = h.shape
    c, m = lettering()
    k = m > 0.5
    col, q = sign(G, P, k)
    z = (m > 0)[..., None]
    tr = np.dstack([np.where(z, c, col), np.where(z[..., 0], 0, q)])
    i = 2
    F, z = G.feature(M[i].astype(float), V[i])
    L = G.look(F[z])
    ci = np.zeros((H, W, 4))
    ci[..., 3] = 255
    ci[z] = L
    ci[S.distance(M[i].astype(float), 16) > 13.4] = (0, 0, 0, 255)
    ci[M[i]] = np.column_stack([pic_("EU_ITA")[M[i]], np.zeros(M[i].sum())])
    ci[..., 3] /= 255
    return tr, ci, bg, h


def compose(base, hidden, layer, own, ownlayer, edge):
    """base: clean background; left of `edge` the Italian picture without its sign (its left gear stays)"""
    q = layer[..., 3]
    ok = ownlayer[..., 3] > 0.45
    rec = np.clip((own - ownlayer[..., :3]) / np.maximum(ownlayer[..., 3], 0.05)[..., None], 0, 255)
    W = base.shape[1]
    base = np.where(hidden[..., None], np.nan, base)
    left = np.arange(W)[None, :] < edge
    z = left & ok
    base[z] = rec[z]
    keep = left & (ownlayer[..., 3] > 0.995)
    base[keep] = own[keep]
    miss = np.isnan(base[..., 0])
    print("background without example:", int((miss & (q > 0.02)).sum()))
    base = smooth(np.nan_to_num(base), miss) if (miss & (q > 0.02)).any() else np.nan_to_num(base)
    return np.clip(np.round(layer[..., :3] + q[..., None] * base), 0, 255).astype(np.uint8), base


def button1(L=None):
    tr, ci, bg, h = L or layers()
    return compose(gearon(np.nan_to_num(bg), 205.6, 58.5), h, tr, pic_("EU_ITA").astype(float), ci, 112)


ITA2 = (0.86, 28.59, -4.98)
TR2 = (0.83, 32.05, -5.0)  # second button: scale, place of the point (0,0) of the first


def resized(a, t, size=(256, 128)):
    """layer scaled like the official second button (bicubic)"""
    from PIL import Image

    s, ox, oy = t
    w, h = size
    a = np.asarray(a, float)
    box = (-ox / s, -oy / s, (w - ox) / s, (h - oy) / s)
    P_ = 80
    a = np.dstack([np.pad(a[..., c], P_, constant_values=1.0 if c == 3 else 0.0) for c in range(4)])
    return np.stack(
        [
            np.asarray(Image.fromarray(a[..., c].astype(np.float32), "F").resize((w, h), Image.BICUBIC, box=tuple(v + P_ for v in box)))
            for c in range(4)
        ],
        2,
    )


def button2(L=None):
    tr, ci, bg, h = L or layers()
    E = {}
    tiles(*background(), learn=E)
    p = "MainBtn02"
    global LANGS
    o, LANGS = LANGS, ("ENG", "EU_ITA", "SPA", "-")
    b2, h2 = background(p, sign=7.6, shade=4.6, halo=3.6)
    LANGS = o
    b2, h2 = tiles(b2, h2, x0=168, x1=228, y0=6, y1=66, more=E)
    b2, h2 = tiles(b2, h2, x0=128, x1=172, y0=6, y1=16, more=E)
    t2 = resized(tr, TR2)
    t2[..., 3] = np.clip(t2[..., 3], 0, 1)
    i2 = resized(ci, ITA2)
    i2[..., 3] = np.clip(i2[..., 3], 0, 1)
    return compose(gearon(np.nan_to_num(b2), 209.87, 40.75, 0, 0.8948), h2, t2, pic_("EU_ITA", p).astype(float), i2, 124)
