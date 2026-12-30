"""Writing on 3D models in Turkish: the file screen of the title menu ("Dosya", "İlerleme") and the arrow signs of the maps ("Bölge").
read(file bytes) -> model, array ; put(file bytes, array) -> unpacked file with the new texture"""

import numpy as np

import bch
import pic
import style as S
import trbank as T
import trpics as Q
from trpics import G, shape

FILE = "gfx/TitleMenu/FileLang/Model.%s.bch.cmp"
ARROW = "gfx/LvMap/Common/ArrowSignFont.%s.bch.cmp"
LANGS = ("ENG", "EU_GER", "EU_ITA", "FRA", "SPA")


def read(d, n=0):
    b = bch.Bch(d)
    t = b.textures()[n]
    return b, t, pic.raw(bytes(b.d[t["off"] : t["off"] + t["size"]]), t["w"], t["h"], t["fmt"]).copy()


def official(p, l):
    return read(open(p % l, "rb").read())[2]


def put(d, a, n=0):
    b, t, old = read(d, n)
    q = (old == a).all(2)
    H, W = q.shape
    q = q.reshape(H // 4, 4, W // 4, 4).all((1, 3))
    new = np.frombuffer(pic.pack(a, t["fmt"]), np.uint8).copy()
    was = np.frombuffer(bytes(b.d[t["off"] : t["off"] + t["size"]]), np.uint8)
    k = len(new) // (H * W // 16)  # blocks without a change keep their bytes
    X, Y = pic._blocks(W, H)
    keep = q[Y // 4, X // 4]
    new = new.reshape(-1, k)
    new[keep] = was.reshape(-1, k)[keep]
    b.d[t["off"] : t["off"] + t["size"]] = new.tobytes()
    return bytes(b.d)


WORD1 = {"ENG": "File", "EU_GER": "Datei", "FRA": "Fichier", "SPA": "Archivo"}
WORD2 = {"ENG": "Completion", "EU_GER": "Fortschritt", "EU_ITA": "Completato", "FRA": "Progression", "SPA": "Progreso"}


def upper(a):
    m = T.ramp(a[..., 0].astype(float), 45, 150) * (a[..., 3] > 200)
    m = m.copy()
    m[49:] = 0
    m[:, :84] = 0
    return m


def lower(a):
    m = (1 - T.ramp(a[..., :3].astype(float).max(2), 100, 150)) * T.ramp(a[..., 3].astype(float), 60, 220)
    m = m.copy()
    m[:49] = 0
    m[80:] = 0
    m[:, :14] = 0
    m[:, 194:] = 0
    return m


# ---------- "Dosya": D, a, o from official words, s and y drawn after the letters of the game font of the same family (UICockpit)
def small(pts, w, y0=18, y1=39, H=56, Y=9.8):
    """polygons in font units (x 0..w, y 0 = upper edge of the small letters, Y = base line) -> glyph"""
    k = (y1 - y0) / Y
    kx = 2.02
    return G(shape(H, int(np.ceil(w * kx)) + 6, *[[(3 + x * kx, y0 + y * k) for x, y in p] for p in pts]), 0)


S_ = [
    [
        (0.35, 0.9),
        (1.6, 0.35),
        (4.4, -0.15),
        (7.2, 0.55),
        (8.9, 0.5),
        (8.9, 2.05),
        (8.0, 2.0),
        (7.0, 1.35),
        (4.9, 0.85),
        (3.95, 1.3),
        (3.95, 2.75),
        (8.95, 4.75),
        (8.95, 8.6),
        (7.7, 9.25),
        (4.9, 9.95),
        (1.2, 9.2),
        (0.0, 9.3),
        (0.0, 7.75),
        (1.6, 7.75),
        (3.4, 8.8),
        (4.9, 8.95),
        (6.05, 8.3),
        (6.05, 7.0),
        (1.1, 5.0),
        (0.35, 4.4),
    ]
]
Y_ = [[(0.4, 0), (4.15, 0), (6.35, 4.65), (8.45, 0), (9.95, 0), (4.45, 13.3), (2.75, 13.3), (4.2, 9.6)]]


def dosya(show=False):
    import geo

    P = {l: official(FILE, l) for l in WORD1}
    M = {l: upper(P[l]) for l in P}
    B = T.cutall(M, WORD1)
    b = {"D": B["EU_GER"]["D"], "a": B["EU_GER"]["a"], "o": B["SPA"]["o"], "s": small(S_, 9), "y": small(Y_, 10)}
    h = 56
    b = {c: G(np.pad(g.m, ((0, max(0, h - g.m.shape[0])), (0, 0)))[:h], g.top) for c, g in b.items()}
    m = S.place(S.setword(b, "Dosya", 4, 8, h=h, kern={"sy": -1, "ya": -3}), h, 256, cx=155)
    A = {l: P[l][:h].astype(float) for l in P}
    K = {l: M[l][:h] for l in P}
    for l in A:
        A[l][49:] = A[l][46:47]
        A[l][49:, :, 3] = 0
    g = geo.Geo(
        [K[l] for l in K],
        [A[l] for l in K],
        4.0,
        k=11,
        wd=2.0,
        we=1.8,
        wn=2.4,
        wv=0.1,
        dmax=4.0,
        emax=4.0,
        out=7.0,
        deep=0.2,
        wl=2.0,
        dl=5.0,
    )
    o = g.paint(m).astype(float)
    o[S.distance(m, 14) > 11.2] = (0, 22, 64, 0)
    E, k = A["ENG"], K["ENG"]
    r = np.array([np.median(E[y][k[y] > 0.99][:, :3], 0) if (k[y] > 0.99).sum() > 3 else (np.nan,) * 3 for y in range(h)])
    ok = np.isfinite(r[:, 0])
    y = np.arange(h)
    r = np.stack([np.interp(y, y[ok], r[ok][:, i]) for i in range(3)], 1)
    r = np.stack([np.convolve(np.pad(r[:, i], 1, "edge"), (0.25, 0.5, 0.25), "valid") for i in range(3)], 1)
    o[..., :3] = o[..., :3] * (1 - m[..., None]) + r[:, None] * m[..., None]
    o[..., 3] = np.maximum(o[..., 3], 255 * np.clip(m * 3, 0, 1))
    o = np.clip(np.round(o), 0, 255).astype(np.uint8)
    return (o, m, P) if show else o


# ---------- "İlerleme" (6 rows lower than the official words: the tail of the y and the dot of the İ need the room), "Bölge"
DOWN = 6
CUT = (52.6, 81.5)  # first and last row of its area


def ilerleme(show=False):
    P = {l: official(FILE, l) for l in WORD2}
    M = {l: lower(P[l]) for l in P}
    B = T.cutall(M, WORD2, verbose=False)
    b = {}
    for l in ("ENG", "EU_GER", "EU_ITA", "FRA", "SPA"):
        for c, g in B[l].items():
            b.setdefault(c, (l, g))
    base = {
        l: int(np.nonzero((B[l][{"ENG": "l", "EU_GER": "h", "EU_ITA": "l", "FRA": "n", "SPA": "r"}[l]].m > 0.5).any(1))[0][-1]) + 1
        for l in B
    }
    low = base["ENG"]
    Z = lambda c: G(np.roll(b[c][1].m, low - base[b[c][0]], 0), 0)  # all on the English base line
    w = {c: Z(c) for c in "lerm"}
    l_ = w["l"]
    i = l_.m.copy()
    top = np.nonzero((i > 0.5).any(1))[0][0]
    i[: top + 1] = 0
    w["İ"] = G(i, 0)  # İ: capital height, its dot is copied from the official i
    m = S.place(S.setword(w, "İlerleme", 4, 8, h=l_.m.shape[0]), 128, 256, cx=100)
    m = np.roll(m, DOWN, 0)
    K = {l: np.roll(M[l], low - base[l] + DOWN, 0) for l in M}
    A = {l: np.roll(P[l], low - base[l] + DOWN, 0).copy() for l in P}
    for l in A:
        A[l][: 49 + DOWN + low - base[l]] = (174, 207, 207, 0)
        A[l][79 + DOWN + low - base[l] :] = (174, 207, 207, 0)
    o = S.Painter([K[l] for l in K], [A[l] for l in K], rows=1, k=5).paint(m)
    far = S.distance(m, 8) > 6
    o[far] = (174, 207, 207, 0)
    y0 = int(np.nonzero((m > 0.5).any(1))[0][0]) + 1
    x0 = int(np.nonzero(m[y0 + 3] > 0.5)[0][0])
    dot = P["ENG"][52:58, 138:144]
    assert dot[1:5, 1:, 3].min() == 255
    o[y0 - 7 : y0 - 1, x0 - 1 : x0 + 5] = dot
    return (o, m, P, low) if show else o


def fileface():
    """the whole texture of the file screen"""
    a = official(FILE, "ENG").copy()
    d = dosya()
    e = ilerleme()
    a[:53] = 0
    a[:53] = (0, 22, 64, 0)
    a[:53] = d[:53]
    z = np.s_[53:81, 12:194]
    a[53:81] = (174, 207, 207, 0)
    a[z] = e[z]
    return a


def quads(d):
    """the areas of the two words in the unpacked model: "Dosya" reaches 4.4 rows lower, "İlerleme" lies 6 rows lower in
    the texture (same place on the screen)"""
    import struct

    d = bytearray(d)
    V = 0x9D80
    u = lambda k, o, f: struct.unpack_from(f, d, V + 16 * k + o)[0]
    put_ = lambda k, o, f, v: struct.pack_into(f, d, V + 16 * k + o, v)
    # percent text: 32767 stands for column 192 of 256 -> one row (1/128) is 32767/.75/128
    row = 32767 / 0.75 / 128
    old = [128 - 27109 / row, 128 - 17427 / row]
    h = 2 * 0.437 / (old[1] - old[0])
    for k, r in ((12, CUT[0]), (13, CUT[0]), (14, CUT[1]), (15, CUT[1])):
        put_(k, 14, "<h", round((128 - r) * row))
        put_(k, 4, "<f", 0.437 - (r - DOWN - old[0]) * h)
    row = 32767 / 128
    h = (0.86 + 0.742) / ((32767 - 20547) / row)
    for k in (16, 18, 20, 22):
        put_(k, 14, "<h", round(u(k, 14, "<h") - 4.4 * row))
        put_(k, 4, "<f", u(k, 4, "<f") - 4.4 * h)
    from kpr import lz11

    g = lz11(
        open(FILE % "EU_GER", "rb").read()
    )  # "Datei 1" is as wide as "Dosya 1": word and number stand where the German version has them
    for o in PLACES:
        x, y = (abs(struct.unpack_from("<f", f, o)[0]) for f in (d, g))
        assert any(abs(x - p) < 1e-3 and abs(y - q) < 1e-3 for p, q in ((8.2, 8.854), (5.6, 5.542))), (hex(o), x, y)
        d[o : o + 4] = g[o : o + 4]
    return bytes(d)


PLACES = (
    0x58C,
    0x5A4,
    0x608,
    0x654,
    0x66C,
    0x6D0,
    0x71C,
    0x734,
    0x798,
    0x8AC,
    0x8C4,
    0x928,
    0x974,
    0x98C,
    0x9F0,
)  # sideways places of the number (all three files) and of the word (3D model file screen)


def outline(m, r):
    p = np.pad(m, 8)
    return Q.grow(G(p, 0), r).m


def fitted(m, h, w):
    """grown letter picture back to the size it came from (grow adds a margin on all sides)"""
    a, b = (m.shape[0] - h) // 2, (m.shape[1] - w) // 2
    return m[a : a + h, b : b + w]


def bolge(show=False):
    """white letters, colour black around them; the transparency is the shape of the letters made RIM pixels bolder"""
    e = official(ARROW, "ENG")
    m = e[..., 0] / 255.0
    al = e[..., 3] / 255.0
    H, W = m.shape
    best = min((np.abs(fitted(outline(m, r), H, W) - al).mean(), r) for r in np.arange(4.0, 6.1, 0.25))
    r = best[1]
    b = S.letters(m, "Area")
    q = np.nonzero((b["A"].m > 0.5).any(1))[0]
    cap = q[-1] - q[0] + 1
    k = cap / Q.fontcap("UIStdL")
    w = {c: Q.fontglyph("UIStdL", c, H, int(q[0]), k, k) for c in "Bölg"}
    w["e"] = b["e"]
    c = np.nonzero(m.max(0) > 0.5)[0]
    n = S.place(S.setword(w, "Bölge", 3, 8, h=H), H, W, cx=(c[0] + c[-1] + 1) / 2)
    a = np.zeros(e.shape, np.uint8)
    a[..., :3] = np.round(np.clip(n, 0, 1) * 255)[..., None]
    a[..., 3] = np.round(np.clip(fitted(outline(n, r), H, W), 0, 1) * 255)
    if show:
        print("outline", r, "mean error against the official picture %.4f" % best[0], "capital height", cap, "font factor %.2f" % k)
    return (a, n) if show else a
