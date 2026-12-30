"""Turkish pictures with writing. Every job redraws the pictures of one layout family in the style of the official
language versions (see style.py): letters come from those versions, missing ones are built from strokes.
build() -> {English file: new unpacked contents}"""

import os

import numpy as np
from PIL import Image, ImageDraw

import paths
import style as S
import trbank as T

G = S.Glyph
ramp = T.ramp
arr = T.arr


def shape(h, w, *items, n=8):
    """strokes -> mask. (x0,y0,x1,y1) rectangle, [(x,y),..] polygon; a string 'cut' before an item removes it instead"""
    im = Image.new("L", (w * n, h * n), 0)
    d = ImageDraw.Draw(im)
    v = 255
    for i in items:
        if i == "cut":
            v = 0
            continue
        if isinstance(i, tuple):
            d.rectangle([round(i[0] * n), round(i[1] * n), round(i[2] * n) - 1, round(i[3] * n) - 1], fill=v)
        else:
            d.polygon([(x * n, y * n) for x, y in i], fill=v)
        v = 255
    return np.asarray(im, float).reshape(h, n, w, n).mean((1, 3)) / 255


def glyph(h, w, *items, top=0):
    return G(shape(h, w, *items), top)


def wide(g, k):
    """a letter k times as wide"""
    return G(S.scaled(g.m, k, 1.0), g.top)


def over(g, m):
    """letter plus extra strokes m (same size)"""
    return G(np.maximum(g.m, m), g.top)


def lift(a, d, h=None):
    """picture or mask moved down by d rows (up if negative), height h; new rows repeat the border row"""
    H = h or a.shape[0]
    return a[np.clip(np.arange(H) - d, 0, a.shape[0] - 1)]


def at(g, d):
    return G(g.m, g.top + d)


def twice(n, x, dx):
    """n -> m: everything right of column x once more, dx to the right"""
    m = np.pad(n.m, ((0, 0), (0, dx)))
    q = np.zeros_like(m)
    q[:, x + dx :] = n.m[:, x:]
    return G(np.maximum(m, q), n.top)


def under(g, y0):
    m = g.m.copy()
    m[:y0] = 0
    return G(m, g.top)


def span(m):
    c = np.nonzero(m.max(0) >= 0.5)[0]
    return c[-1] + 1 - c[0]


def fit(m, w):
    """word mask made narrower if it is wider than w"""
    return S.scaled(m, w / span(m), 1.0, 1.6) if span(m) > w else m


def clean(a, m, t=60, low=0.15):
    """single odd pixels beside the letters take the middle value of their neighbours"""
    h, w = m.shape
    p = np.pad(a.astype(float), ((1, 1), (1, 1), (0, 0)), "edge")
    q = np.pad(np.where(m < low, 1.0, np.nan), 1, constant_values=np.nan)
    N = np.stack(
        [p[1 + y : 1 + y + h, 1 + x : 1 + x + w] * q[1 + y : 1 + y + h, 1 + x : 1 + x + w, None] for y in (-1, 0, 1) for x in (-1, 0, 1)]
    )
    n = (~np.isnan(N[..., 0])).sum(0)
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        M = np.nanmedian(N, 0)
    odd = (m < low) & (n >= 5) & (np.abs(a - M).max(2) > t)
    return np.where(odd[..., None], np.round(M), a).astype(np.uint8)


def fillholes(a):
    """transparent spots that are enclosed by the picture take the colour around them"""
    a = a.astype(float)
    hole = (a[..., 3] < 250) & ~T.outside(np.where(a[..., 3] < 250, 0.0, 1.0))
    h, w = hole.shape
    while hole.any():
        p = np.pad(a, ((1, 1), (1, 1), (0, 0)))
        ok = np.pad(~hole & (a[..., 3] >= 250), 1).astype(float)
        n = sum(ok[1 + y : 1 + y + h, 1 + x : 1 + x + w] for y in (-1, 0, 1) for x in (-1, 0, 1))
        v = sum(
            p[1 + y : 1 + y + h, 1 + x : 1 + x + w] * ok[1 + y : 1 + y + h, 1 + x : 1 + x + w, None] for y in (-1, 0, 1) for x in (-1, 0, 1)
        )
        d = hole & (n > 0)
        if not d.any():
            break
        a[d] = v[d] / n[d][:, None]
        hole &= ~d
    return np.round(a).astype(np.uint8)


def repaint(masks, pics, word, despeck=60, empty=None, second={}, glow=None, **o):
    """masks, pics {language: ..} -> picture for the mask word. second {language: malus}: examples that only count where
    nothing better fits; empty: farther than this from every letter the picture is transparent"""
    L = list(masks)
    q = dict(rows=2, k=3)
    q.update(o)
    if second:
        q["bias"] = [second.get(l, 0.0) for l in L]
    a = S.Painter([masks[l] for l in L], [pics[l] for l in L], **q).paint(word)
    a = clean(a, word, despeck) if despeck else a
    if glow:  # soft light far from the letters: no speckles
        d = S.distance(word, glow + 3)
        f = a.astype(float)
        k = f[..., 3:] / 255
        n = S.blur(k[..., 0], 1.0)
        v = np.stack([S.blur(f[..., i] * k[..., 0], 1.0) / np.maximum(n, 1e-6) for i in range(3)] + [n * 255], 2)
        a = np.where((d > glow)[..., None], np.clip(np.round(v), 0, 255), a).astype(np.uint8)
    if empty:
        a = np.where((S.distance(word, empty + 2) > empty)[..., None], np.append(a[0, 0, :3].astype(int), 0), a).astype(np.uint8)
    return a


JOBS = {}


def job(fam):
    def f(g):
        JOBS[fam] = g
        return g

    return f


# ---------- Step/IcCubeLang: message for a found Code Cube (square letters)
def square(h=52):
    """letters missing in the square style; x-height rows 19-36, capitals from row 13"""
    B = lambda *i, w=22: glyph(h, w, *i)
    return dict(
        n=B((2, 19, 16, 22), (2, 19, 6, 36.4), (13, 20, 17, 36.4), (12, 21, 14, 23)),
        i=B((2, 13, 6, 17), (2, 18.6, 6, 36)),
        l=B((2, 13, 6, 36)),
        ı=B((2, 18.6, 6, 36)),
        r=B((2, 19, 15, 22), (2, 19, 6, 36.4), (12, 20, 16, 25), (11, 21, 13, 23)),
        p=B((2, 19, 16, 22), (2, 19, 6, 41), (13, 20, 17, 34), (2, 32.5, 16, 35.5)),
        m=B((2, 19, 22, 22), (2, 19, 6, 36.4), (10.5, 19, 14.5, 36.4), (19, 20, 23, 36.4), (18, 21, 20, 23), w=27),
        B=B((2, 13, 17, 16.4), (2, 13, 6, 36), (15, 14, 19, 23), (2, 22.6, 19, 26), (16, 25, 20, 35), (2, 32.6, 19, 36), w=24),
        K=B(
            (2, 13, 6, 36),
            (5, 22.4, 10, 26.2),
            [(8, 24), (15.2, 13), (20, 13), (12.6, 24.4)],
            [(8.4, 24.4), (12.6, 23.6), (20.6, 36), (15.8, 36)],
            w=25,
        ),
        T=B((2, 13, 20, 16.4), (9, 13, 13, 36)),
    )


@job("Step/IcCubeLang")
def cube():
    F, p = "Step/IcCubeLang", "IcCubeText"
    X = {
        "ENG": "You got a Code Cube!",
        "EU_FRA": "Vous avez obtenu un Cubacode!",
        "EU_GER": "Du hast einen Roboblock gefunden!",
        "EU_ITA": "Hai trovato un cubo codice!",
        "SPA": "¡Has conseguido un cibercubo!",
    }
    P = {l: arr(F, p, l) for l in X}
    M = {l: T.light(P[l], 1, 118, 170) for l in X}
    b = dict(square())
    b.update(T.cutall({"ENG": M["ENG"]}, {"ENG": X["ENG"]})["ENG"])
    b["ü"] = over(b["u"], shape(52, b["u"].m.shape[1], (3, 13, 7, 16.6), (12, 13, 16, 16.6)))
    w = S.setword(b, "Bir Kod Küpü Buldun!", 3, 13)
    m = S.place(w, *P["ENG"].shape[:2])
    return {p: (repaint(M, P, m), m)}


# ---------- heavy letters with cut corners: gold (WMap/IcCubeCompleteLang) and yellow with red border (Step/MainLang)
def gold(a):
    R, Gr, B = [a[..., i].astype(float) for i in range(3)]
    op = a[..., 3] == 255
    ok = op & (R - B > 30) & (R > 140)
    hi = T.rowtop(R, ok)
    hi = np.where(np.isnan(hi), 255, hi)
    m = np.clip((R - 85) / (hi[:, None] * 0.95 - 85), 0, 1) * op
    dark = np.clip((160 - (R + Gr) / 2) / 50, 0, 1) * op
    top = next(y for y in range(a.shape[0]) if (op[y] & (R[y] > 240) & (R[y] - B[y] > 30)).sum() >= 30)
    m[:top] = 0
    return T.solid(T.inner(m, dark))


@job("WMap/IcCubeCompleteLang")
def allcubes():
    F, p = "WMap/IcCubeCompleteLang", "IcCubeCompleteText"
    X = {"ENG": "All Code Cubes Collected!", "EU_GER": "Alle Roboblocks gefunden!", "EU_ITA": "Hai trovato tutti i cubi codice!"}
    up = {"ENG": -4, "EU_FRA": -4, "EU_GER": 0, "EU_ITA": -4, "SPA": 0}
    P = {l: lift(arr(F, p, l), up[l]) for l in up}
    M = {l: lift(gold(arr(F, p, l)), up[l]) for l in up}
    B = T.cutall({l: M[l] for l in X}, X)
    b = dict(B["ENG"])
    q = lambda *i, w=24: glyph(54, w, *i)
    n = wide(B["EU_GER"]["n"], 1.14)
    u = b["u"]
    W = u.m.shape[1]
    b.update(
        n=n,
        m=twice(n, n.a + 7, 7),
        a=wide(B["EU_ITA"]["a"], 1.2),
        r=wide(B["EU_ITA"]["r"], 1.15),
        i=q((2, 15, 8.7, 19.4), (2, 21, 8.7, 38)),
        ı=q((2, 21, 8.7, 38)),
        ü=over(u, shape(54, W, (3.2, 15, 7, 18.8), (10, 15, 14, 18.8))),
        T=q((2, 15, 17, 18.4), (6, 15, 13, 38)),
        K=q((2, 15, 8.8, 38), [(8, 27.6), (13.2, 15), (17.2, 15), (10.6, 28.6)], [(8.2, 25.4), (11.4, 24.6), (18.6, 38), (14.6, 38)]),
    )
    d = under(b["b"], 21).m
    b["p"] = G(np.maximum(d, shape(54, d.shape[1], (b["b"].a, 36, b["b"].a + 6.4, 43.4))), 0)
    m = S.place(
        fit(S.setword(b, "Tüm Kod Küpleri Toplandı!", 2, 9, kern={"To": -3, "Ko": -1, "Kü": -1, " T": -3}), 345), *P["ENG"].shape[:2]
    )
    return {p: (repaint(M, P, m), m)}


@job("Step/MainLang")
def cubeparts():
    F = "Step/MainLang"
    X = {
        "ENG": ("All", "Code Cubes", "Collected"),
        "EU_GER": ("Alle", "Roboblocks", "in Level"),
        "EU_ITA": ("Hai trovato", "tutti", "i cubi codice"),
        "EU_SPA": ("¡Has conseguido", "todos", "los cibercubos"),
        "FRA": ("Vous avez tous", "les Cubacodes", "de l'etape"),
    }
    base = {
        "ENG 1": 22,
        "ENG 2": 22,
        "ENG 3": 22,
        "EU_GER 1": 21,
        "EU_GER 2": 21,
        "EU_GER 3": 21,
        "EU_ITA 1": 18,
        "EU_ITA 2": 18,
        "EU_ITA 3": 18,
        "FRA 3": 18,
    }  # last row of the letters
    P = {}
    M = {}
    W = {}
    for k in base:
        l, i = k.split()
        a = arr(F, "IcCubeComp_" + i, l)
        P[k] = lift(a, 18 - base[k], 28)
        M[k] = lift(T.solid(T.light(a, 1, 105, 195), 5, 2), 18 - base[k], 28)
        W[k] = X[l][int(i) - 1]
    B = T.cutall(M, W)
    q = lambda *i, w=18: glyph(28, w, *i)
    n = B["EU_GER 3"]["n"]
    u = B["ENG 2"]["u"]
    b = dict(B["ENG 2"])
    b.update({c: B["ENG 3"][c] for c in "le"})
    b.update(
        r=B["EU_ITA 1"]["r"],
        p=B["FRA 3"]["p"],
        a=B["FRA 3"]["a"],
        n=n,
        m=q((2, 9, 15.8, 11.4), (2, 9, 7, 19), (9.2, 10, 12, 19), (14.2, 10, 17, 19), w=19),
        i=q((2, 5, 7, 8.4), (2, 9.4, 7, 19)),
        ı=q((2, 9, 7, 19)),
        ü=over(u, shape(28, u.m.shape[1], (2, 5, 5, 8), (7.6, 5, 11, 8))),
        T=q((2, 5, 14, 8), (5.4, 5, 10.4, 19)),
        K=q((2, 5, 7, 19), [(6.4, 13), (10.2, 5), (13.4, 5), (8.6, 13.6)], [(6.6, 11.4), (9.2, 10.8), (14.4, 19), (11.2, 19)]),
    )
    R = {}
    for i, (t, w) in enumerate((("Tüm", 52), ("Kod Küpleri", 128), ("Toplandı", 112))):
        m = S.place(S.setword(b, t, 2, 7, kern={"To": -2}), 28, w)
        R["IcCubeComp_%d" % (i + 1)] = (repaint(M, P, m), m)
    # order of the first line: number, then "Tüm"; the letters sit 4 rows higher in their pictures than in the English ones
    R["IcCubeComplete.bclyt"] = {
        "EU_ENG1": dict(org=4, pos=(19.5, -3), size=(52, 28)),
        "Number": dict(pos=(-16.5, 0)),
        "EU_ENG2": dict(pos=(0, -21)),
        "EU_ENG3": dict(pos=(-5.5, -40)),
        "Excla": dict(pos=(21, -39)),
    }
    return R


# ---------- letters of a game font as masks
_F = {}


def fontglyph(font, c, h, top, k=1.0, kx=None, pad=3, cap=None):
    """letter c of a game font, made k times as high (kx times as wide), in a picture of height h; top = row where a
    capital letter starts"""
    import fontlook as L

    f = _F.get(font) or _F.setdefault(font, L.load(font))
    g = L.glyph(f, f.cmap[ord(c)])
    m = g[..., 3] / 255.0 * (g[..., 0] / 255.0 if font.endswith("_OL") else 1.0)
    H = L.glyph(f, f.cmap[ord("H")])
    H = H[..., 3] / 255.0 * (H[..., 0] / 255.0 if font.endswith("_OL") else 1.0)
    r = np.nonzero(H.max(1) > 0.5)[0]
    t0 = r[0] if cap is None else cap
    kx = kx or k
    n = 6
    W = int(np.ceil(m.shape[1] * kx)) + 2 * pad
    yy, xx = np.mgrid[0 : h * n, 0 : W * n]
    v = S.sample(m, ((xx + 0.5) / n - pad) / kx - 0.5, ((yy + 0.5) / n - top) / k + t0 - 0.5)
    v = np.clip((v - 0.5) * 1.6 + 0.5, 0, 1)
    return G(v.reshape(h, n, W, n).mean((1, 3)), 0)


def fontcap(font):
    import fontlook as L

    f = _F.get(font) or _F.setdefault(font, L.load(font))
    H = L.glyph(f, f.cmap[ord("H")])[..., 3]
    r = np.nonzero(H.max(1) > 127)[0]
    return len(r)


# ---------- area names (three places with the same pictures), "Dosya 1", "Programdaki Zihin"
AREAS = {
    "ENG": [
        "Area 1 Patched Plains",
        "Area 2 Resolution Road",
        "Area 3 Overload Ocean",
        "Area 4 Gigabyte Grounds",
        "Area 5 Rhythm Route",
        "Area 6 Access Ark",
    ],
    "EU_GER": [
        "Welt 1 Ruhe auf dem Radar",
        "Welt 2 Orte der Ordnung",
        "Welt 3 Bildschöne Brandung",
        "Welt 4 Oasen-Odyssee",
        "Welt 5 Boulevard der Beats",
        "Welt 6 Orbitale Offensive",
    ],
    "EU_ITA": [
        "Area 1 Sentiero Processore",
        "Area 2 Incrocio Risoluzione",
        "Area 3 Spiaggia Ottica",
        "Area 4 Terreno Gigabyte",
        "Area 5 Edifici Ritmici",
        "Area 6 Mondo Access",
    ],
    "FRA": [
        "Zone 1 Plaine Pixel",
        "Zone 2 Route Réseau",
        "Zone 3 Océan Optique",
        "Zone 4 Générateur Giga",
        "Zone 5 Rodéo Rythmique",
        "Zone 6 Accès Analogique",
    ],
    "SPA": [
        "Área 1 Pradera Periférica",
        "Área 2 Región Rúter",
        "Área 3 Océano Octal",
        "Área 4 Central Circuito",
        "Área 5 Espacio Eufónico",
        "Área 6 Sistema Servidor",
    ],
}
NAMES = [
    "Bölge 1  Yamalı Ovalar",
    "Bölge 2  Çözünürlük Yolu",
    "Bölge 3  Aşırı Yük Okyanusu",
    "Bölge 4  Gigabayt Toprakları",
    "Bölge 5  Ritim Rotası",
    "Bölge 6  Erişim Gemisi",
]


def sticker(c, al):
    """coloured letters with a white outline (al: transparency) -> mask"""
    al = al.astype(float)
    d = 255 - c[..., :3].astype(float).min(2)
    ins = ~T.outside(np.where((al > 250) & (d < 90), 1.0, 0.0))
    ins &= al > 200
    hi = T.rowtop(d, ins & (d > 60), 85, 4)
    hi = np.where(np.isnan(hi), 255, hi)
    return T.solid(np.where(ins, np.clip(d / (hi[:, None] * 0.93), 0, 1), 0), 4, 2)


def cedilla(g, base, cx=None, k=1.0):
    """hook below a letter; base = first row under the letters"""
    m = np.pad(g.m, ((0, 0), (1, 1)))
    q = G(m, g.top)
    x = (q.a + q.b) / 2 if cx is None else q.a + cx
    h = shape(
        m.shape[0],
        m.shape[1],
        (x - 1 * k, base - 0.6, x + 1 * k, base + 1.2 * k),
        (x - 1 * k, base + 0.8 * k, x + 2 * k, base + 1.6 * k),
        (x + 0.4 * k, base + 1 * k, x + 2.4 * k, base + 3 * k),
        (x - 2 * k, base + 2.2 * k, x + 1.8 * k, base + 3.8 * k),
    )
    return G(np.maximum(m, h), g.top)


_A = {}


def areabank():
    if not _A:
        F = "WMap/MainLvLang"
        P = {}
        M = {}
        W = {}
        for l in AREAS:
            for i in range(6):
                c, a = arr(F, "Lv%dName" % (i + 1), l), arr(F, "Lv%dNameA" % (i + 1), l)
                k = "%s %d" % (l, i + 1)
                P[k] = np.concatenate([c[..., :3], a[..., :1]], 2)
                M[k] = sticker(c, a[..., 0])
                W[k] = AREAS[l][i]
        B = T.cutall(M, W)
        b = {}
        for k in ["ENG %d" % i for i in range(1, 7)] + list(B):
            for c, g in B[k].items():
                b.setdefault(c, g)
        k = 12 / fontcap("UICockpit")
        b["Y"] = under(fontglyph("UICockpit", "Y", 30, 8, k), 8)
        ı = b["i"].m.copy()
        ı[:11] = 0
        b["ı"] = G(ı, 0)
        o, u = b["ö"], b["u"]
        d = o.m.copy()
        d[11:] = 0
        q = np.zeros_like(u.m)
        w = min(q.shape[1], d.shape[1])
        s = round((u.a + u.b) / 2 - (o.a + o.b) / 2)
        q[:, max(0, s) : max(0, s) + w] = d[:, max(0, -s) : max(0, -s) + w][:, : q.shape[1] - max(0, s)]
        b["ü"] = over(u, q)
        b["ş"] = cedilla(b["s"], 20)
        b["Ç"] = cedilla(b["C"], 20)
        _A.update(b=b, P=P, M=M)
    return _A


def edgecolor(p):
    c = [tuple(int(v) for v in x[:3]) for x in p[22] if x[3] >= 250 and 765 - x[:3].astype(int).sum() > 250]
    return np.array(max(set(c), key=c.count), float)


def recolor(p, m, old, om, new, nm):
    """picture p (letters m) in the colours of another one: letter colour row by row, colour of the lower edge; white and shadow stay"""
    SH = np.array((0x29, 0x38, 0x5A), float)
    e0, e1 = edgecolor(old), edgecolor(new)
    W = np.array((255.0,) * 3)
    q = p[..., :3].astype(float)
    A = np.stack([W - SH, e0 - SH], 1)
    w = np.clip((q - SH) @ np.linalg.pinv(A).T, 0, 1)
    t = np.maximum(w.sum(2, keepdims=True), 1)
    w = w / t
    o = w[..., :1] * W + w[..., 1:] * e1 + (1 - w.sum(2, keepdims=True)) * SH
    f = np.zeros((p.shape[0], 3))
    good = []
    for y in range(8, 20):  # rows of the capital letters; below them the gradient goes on
        k = nm[y] > 0.97
        if k.sum() >= 4:
            f[y] = np.median(new[y][k][:, :3], 0)
            good.append(y)
    a, z = good[0], good[-1]
    for y in range(p.shape[0]):
        if y < a:
            f[y] = f[a]
        elif y > z:
            f[y] = np.clip(f[z] + (f[z] - f[z - 4]) / 4 * 0.55 * (y - z), 0, 255)
        elif y not in good:
            f[y] = f[min(good, key=lambda g: abs(g - y))]
    o = np.where(m[..., None] > 0.04, m[..., None] * f[:, None] + (1 - m[..., None]) * 255, o)
    return np.concatenate([np.clip(np.round(o), 0, 255), p[..., 3:]], 2).astype(np.uint8)


MORE = ["ENG 4", "EU_ITA 4", "FRA 5", "FRA 3", "EU_ITA 3"]  # names with g, y, p, q


@job("WMap/MainLvLang")
def areas():
    A = areabank()
    R = {}
    for i, t in enumerate(NAMES):
        b = A["b"]
        n, name = t.split("  ")
        w = S.setword(b, n, 2, 7)
        v = S.setword(b, name, 2, 7)
        c = lambda m: np.nonzero(m.max(0) >= 0.5)[0]
        x = c(w)[-1] + 1 + 13 - c(v)[0]
        m = np.zeros((30, x + v.shape[1]))
        m[:, : w.shape[1]] = w
        m[:, x:] = np.maximum(m[:, x:], v)
        m = S.place(fit(m, 246), 30, 256)
        L = ["%s %d" % (l, i + 1) for l in AREAS]
        X = {k: recolor(A["P"][k], A["M"][k], A["P"][k], A["M"][k], A["P"][L[0]], A["M"][L[0]]) for k in MORE if int(k[-1]) != i + 1}
        a = repaint({l: A["M"][l] for l in L + list(X)}, {l: X.get(l, A["P"][l]) for l in L + list(X)}, m)
        q = np.full(a.shape, 255, np.uint8)
        q[..., :3] = a[..., 3:]
        c = a.copy()
        c[..., 3] = 255
        R["Lv%dName" % (i + 1)] = (c, m)
        R["Lv%dNameA" % (i + 1)] = (q, None)
        print(t, span(m), end="; ")
    print()
    return R


@job("Step/LastLvNameLang")
def area7():
    F = "Step/LastLvNameLang"
    X = {
        "Lv7NameT": {"ENG": "Area 7", "EU_GER": "Welt 7", "FRA": "Zone 7", "SPA": "Área 7"},
        "Lv7NameBL": {
            "ENG": "Mind in the Program",
            "EU_GER": "Terminierung des Programms",
            "EU_ITA": "Arresto Mancato del Programma",
            "FRA": "<Machine> <Contrôle> <Programme>",
            "SPA": "Objetivo: Eliminar el Programa",
        },
    }

    def mask(a):
        g = a[..., 1].astype(float)
        ins = ~T.outside(np.where((a[..., 3] > 250) & (g > 130), 1.0, 0.0)) & (a[..., 3] > 200)
        return T.solid(np.where(ins, ramp(g, 178, 60), 0), 4, 2)

    P = {}
    M = {}
    W = {}
    for p in X:
        for l in X[p]:
            k = p + " " + l
            P[k] = arr(F, p, l) if p == "Lv7NameT" or l == "ENG" else np.concatenate([arr(F, p, l), arr(F, "Lv7NameBR", l)], 1)
            M[k] = mask(P[k])
            W[k] = X[p][l]  # longer names consist of two pictures
    B = T.cutall({k: M[k] for k in M if k != "Lv7NameBL FRA"}, {k: W[k] for k in M if k != "Lv7NameBL FRA"})
    b = {}
    for k in ("Lv7NameBL ENG", "Lv7NameT ENG", "Lv7NameT FRA", "Lv7NameT EU_GER", "Lv7NameBL EU_GER"):
        for c, g in B.get(k, {}).items():
            b.setdefault(c, g)
    for c in "Bök":
        b[c] = fontglyph("UICockpit", c, 32, 5)
    R = {}
    for p, t, x in (("Lv7NameT", "Bölge 7", None), ("Lv7NameBL", "Programdaki Zihin", None)):
        h, w = P[p + " ENG"].shape[:2]
        e = np.nonzero(M[p + " ENG"].max(0) > 0.5)[0]
        f = S.setword(b, t, 2, 7)
        m = S.place(fit(f, w - 12), h, w, cx=(e[0] + e[-1] + 1) / 2)
        R[p] = (repaint(M, P, m), m)
        print(t, span(f), "official", e[0], e[-1], end="; ")
    print()
    return R


@job("TitleMenu/MainLang")
def files():
    F = "TitleMenu/MainLang"
    X = {"ENG": "File", "EU_GER": "Datei", "FRA": "Fichier", "SPA": "Archivo"}
    P = {}
    M = {}
    for l in X:
        for i in (1, 2, 3):
            k = "%s %d" % (l, i)
            P[k] = arr(F, "FileNum%d" % i, l)
            M[k] = ramp(P[k][..., 0], 40, 208) * (P[k][..., 3] > 250)
    B = T.cutall(M, {k: X[k[:-2]] + k[-1] for k in M})
    b = {}
    for k in B:
        for c, g in B[k].items():
            b.setdefault(c, g)
    A = areabank()["b"]
    b.update({c: at(A[c], 3) for c in "sy"})
    R = {}
    for i in (1, 2, 3):
        e = np.nonzero(M["ENG %d" % i].max(0) > 0.5)[0]
        m = S.place(S.setword(b, "Dosya %d" % i, 2, 5), 30, 96, cx=(e[0] + e[-1] + 1) / 2)
        L = [k for k in M if k[-1] == str(i)]
        R["FileNum%d" % i] = (repaint({k: M[k] for k in L}, {k: P[k] for k in L}, m), m)
    return R


# ---------- square capital letters from strokes: t, b first row and row after the last one, v and h thickness of
# vertical and horizontal strokes, c how much the corners are cut
def box(x0, y0, x1, y1, c=0, tl=1, tr=1, br=1, bl=1):
    P = []
    for x, y, on, d in (
        (x0, y0, tl, ((0, 1), (1, 0))),
        (x1, y0, tr, ((-1, 0), (0, 1))),
        (x1, y1, br, ((0, -1), (-1, 0))),
        (x0, y1, bl, ((1, 0), (0, -1))),
    ):
        P += [(x + c * u, y + c * q) for u, q in d] if on and c else [(x, y)]
    return P


def sq(ch, H, w, t, b, v, h, c=1.5, dot=None, pad=3):
    q = pad
    e = q + w
    m = (t + b) / 2
    i = max(0.01, c - min(v, h) * 0.45)
    I = []
    if ch == "O":
        I = [box(q, t, e, b, c), "cut", box(q + v, t + h, e - v, b - h, i)]
    elif ch == "D":
        I = [box(q, t, e, b, c, tl=0, bl=0), "cut", box(q + v, t + h, e - v, b - h, i, tl=0, bl=0)]
    elif ch == "U":
        I = [box(q, t, e, b, c, tl=0, tr=0), "cut", box(q + v, t - 1, e - v, b - h, i, tl=0, tr=0)]
    elif ch == "N":
        I = [(q, t, q + v, b), (e - v, t, e, b), [(q, t), (q + v * 1.15, t), (e, b), (e - v * 1.15, b)]]
    elif ch == "T":
        I = [(q, t, e, t + h), (q + w / 2 - v / 2, t, q + w / 2 + v / 2, b)]
    elif ch in "Iİ":
        w = v
        I = [(q, t, q + v, b)]
        if ch == "İ":
            d = dot or (t - h * 2.2, t - h * 1.1)
            I.append((q, d[0], q + v, d[1]))
    elif ch == "Y":
        k = v * 1.22
        g = t + (b - t) * 0.56
        I = [
            [
                (q, t),
                (q + k, t),
                (q + w / 2, g - h * 0.75),
                (e - k, t),
                (e, t),
                (q + w / 2 + v / 2, g + h * 0.35),
                (q + w / 2 + v / 2, b),
                (q + w / 2 - v / 2, b),
                (q + w / 2 - v / 2, g + h * 0.35),
            ]
        ]
    elif ch == "B":
        I = [
            box(q, t, e - w * 0.05, m + h * 0.5, c, tl=0, bl=0),
            box(q, m - h * 0.5, e, b, c, tl=0, bl=0),
            "cut",
            box(q + v, t + h, e - w * 0.05 - v, m - h * 0.5, i, tl=0, bl=0),
            "cut",
            box(q + v, m + h * 0.5, e - v, b - h, i, tl=0, bl=0),
        ]
    elif ch == "S":
        I = [
            box(q, t, e, m + h * 0.5, c, tr=0),
            "cut",
            (q + v, t + h, e + 1, m - h * 0.5),
            box(q, m - h * 0.5, e, b, c, bl=0, tl=0),
            "cut",
            (q - 1, m + h * 0.5, e - v, b - h),
        ]
    elif ch == "R":
        I = [
            box(q, t, e - w * 0.03, m + h * 0.7, c, tl=0, bl=0),
            "cut",
            box(q + v, t + h, e - w * 0.03 - v, m - h * 0.3, i, tl=0, bl=0),
            (q, t, q + v, b),
            [(q + w * 0.42, m), (q + w * 0.42 + v * 1.15, m), (e, b), (e - v * 1.2, b)],
        ]
    elif ch == "K":
        I = [
            (q, t, q + v, b),
            [(q + v * 0.7, m + h * 0.9), (q + v * 0.7, m - h * 0.9), (e - v * 1.35, t), (e - v * 0.1, t)],
            [(q + w * 0.3, m - h * 0.2), (q + w * 0.3 + v * 0.95, m - h * 0.95), (e, b), (e - v * 1.3, b)],
        ]
    elif ch == "Z":
        I = [
            (q, t, e, t + h),
            (q, b - h, e, b),
            [(e - v * 1.3, t + h * 0.8), (e, t + h * 0.8), (q + v * 1.3, b - h * 0.8), (q, b - h * 0.8)],
        ]
    elif ch == "A":
        k = v * 1.15
        I = [
            [(q + w / 2 - k * 0.62, t), (q + w / 2 + k * 0.62, t), (e, b), (e - k, b), (q + w / 2, t + h * 1.6), (q + k, b), (q, b)],
            (q + w * 0.24, b - h * 2.4, e - w * 0.24, b - h * 1.35),
        ]
    elif ch == "H":
        I = [(q, t, q + v, b), (e - v, t, e, b), (q, m - h / 2, e, m + h / 2)]
    elif ch == "E":
        I = [(q, t, q + v, b), (q, t, e, t + h), (q, m - h / 2, e - w * 0.06, m + h / 2), (q, b - h, e, b)]
    elif ch == "L":
        I = [(q, t, q + v, b), (q, b - h, e, b)]
    else:
        raise KeyError(ch)
    W = int(np.ceil(w)) + 2 * pad
    return G(shape(H, W, *I), 0)


def rowmask(v, ok, lo, q=92):
    """how bright compared with the brightest pixels of the row"""
    hi = T.rowtop(v, ok, q)
    g = np.nonzero(~np.isnan(hi))[0]
    hi = np.array([hi[min(g, key=lambda k: abs(k - y))] for y in range(len(hi))])
    return np.clip((v - lo) / (hi[:, None] * 0.96 - lo), 0, 1)


def dots(a, m, rows, color, ground=None):
    """the dots of capital İ: rows (y0,y1) of the picture a (letters m) are filled with the letter colour; their soft
    edges mix with the colour around them"""
    a = a.astype(float)
    y0, y1 = rows
    z = slice(y0, y1)
    k = m[z][..., None]
    c = np.array(color, float)
    g = a[z].copy() if ground is None else np.broadcast_to(np.array(ground, float), a[z].shape)
    a[z] = np.where(k > 0.03, k * c + (1 - k) * g, a[z])
    return np.clip(np.round(a), 0, 255).astype(np.uint8)


@job("StaffCredit/MainLang")
def theend():
    F = "StaffCredit/MainLang"
    R = {}
    for p, t, lo in (("Andmore", "SON?", 60), ("TheEnd", "SON", 118)):
        L = [l for l in T.V(F, p) if l != "-"]
        P = {l: arr(F, p, l) for l in L}
        M = {}
        for l in L:
            r = P[l][..., 0].astype(float)
            M[l] = T.solid(rowmask(r, (P[l][..., 3] == 255) & (r > 140), lo) * (P[l][..., 3] == 255), 6, 3)
        if p == "Andmore":
            b = T.cutall({"ENG": M["ENG"]}, {"ENG": "THE END?"})["ENG"]  # the same letters in both pictures
        b["S"] = sq("S", 44, 12.6, 13.4, 34.2, 3.8, 3.4, 1.4)
        b["O"] = sq("O", 44, 14.2, 13.4, 34.2, 3.8, 3.4, 1.6)
        m = S.place(S.setword(b, t, 2, 8), 44, 128, cx=64)
        R[p] = (repaint(M, P, m, dist=0.3), m)
    return R


@job("GameOver/MainLang")
def gameover():
    F = "GameOver/MainLang"
    P = {l: arr(F, "GameOver", l) for l in ("FRA", "ENG", "US_SPA", "EU_SPA")}
    M = {}
    for l in P:
        g = P[l][..., 1].astype(float)
        ok = (P[l][..., 3] == 255) & (g > 135)
        M[l] = T.solid(rowmask(g, ok, 60) * (P[l][..., 3] == 255), 12, 5)
    up = {"FRA": 0, "ENG": 2, "US_SPA": 2, "EU_SPA": 2}
    P = {l: lift(P[l], up[l]) for l in P}
    M = {l: lift(M[l], up[l]) for l in M}
    f = lambda c, w: sq(c, 46, w, 14, 39.4, 5.4, 4.4, 2, dot=(5.6, 10.4))
    b = {"O": f("O", 27), "Y": f("Y", 27), "U": f("U", 26), "N": f("N", 25), "B": f("B", 26), "İ": f("İ", 6), "T": f("T", 22)}
    m = S.place(S.setword(b, "OYUN BİTTİ", 5, 18, kern={"OY": -1, "YU": -1}), 46, 290, cx=145)
    a = repaint(M, P, m, dist=0.35, empty=11, second={"ENG": 0.5, "US_SPA": 0.6, "EU_SPA": 0.6})
    return {"GameOver": (dots(fillholes(a), m, (4, 12), (255, 255, 255, 255), (119, 0, 193, 255)), m)}


def grow(g, r, n=4):
    """letter made thicker by r pixels on all sides"""
    m = np.pad(g.m, ((0, 0), (4, 4)))
    h, w = m.shape
    yy, xx = np.mgrid[0 : h * n, 0 : w * n]
    v = S.sample(m, (xx + 0.5) / n - 0.5, (yy + 0.5) / n - 0.5)
    d = S.distance(np.where(v > 0.5, 1.0, 0.0), r * n + 2)
    return G((d <= r * n).astype(float).reshape(h, n, w, n).mean((1, 3)), g.top)


def ringdot(a, x0, y0, x1, y1, fill, rings, n=6, c=0.0, keep=None):
    """a dot (x0,y0,x1,y1) with outlines: rings [(width, colour rgba), ..] from inside to outside, put under what is
    already there (pixels where keep is true stay). fill: colour, or function of the row"""
    a = a.astype(float)
    h, w = a.shape[:2]
    pad = 8
    im = Image.new("L", (w * n, (h + 2 * pad) * n), 0)
    ImageDraw.Draw(im).polygon([(x * n, (y + pad) * n) for x, y in box(x0, y0, x1, y1, c)], fill=255)
    d = S.distance(np.asarray(im, float) / 255, sum(r for r, _ in rings) * n + 2) / n
    out = np.zeros(d.shape + (4,))
    yy = (np.arange(d.shape[0]) + 0.5) / n - pad
    f = np.array([fill(y) if callable(fill) else fill for y in yy], float)
    out[:] = 0
    r = sum(q for q, _ in rings)
    for q, cc in reversed(rings):
        out[d <= r] = cc
        r -= q
    ins = d <= 0
    out[ins] = np.broadcast_to(f[:, None], out.shape)[ins]
    al = out[..., 3:] / 255
    pre = np.concatenate([out[..., :3] * al, al], 2).reshape(h + 2 * pad, n, w, n, 4).mean((1, 3))[pad : pad + h]
    k = pre[..., 3:]
    rgb = pre[..., :3] / np.maximum(k, 1e-6)
    ba = a[..., 3:] / 255
    under = np.zeros((h, w), bool) if keep is None else keep
    oa = k + ba * (1 - k)
    mix = (rgb * k + a[..., :3] * ba * (1 - k)) / np.maximum(oa, 1e-6)
    new = np.concatenate([mix, oa * 255], 2)
    use = (k[..., 0] > 0.004) & ~under
    return np.clip(np.round(np.where(use[..., None], new, a)), 0, 255).astype(np.uint8)


def widest(c, H, rows, kx, font="UICockpit", extra=()):
    """font letter that covers the rows (first, after last); kx: width factor"""
    k = (rows[1] - rows[0]) / fontcap(font)
    g = fontglyph(font, c, H, rows[0], k, kx)
    return g


@job("MetaGo/GameOverLang")
def metaover():
    F = "MetaGo/GameOverLang"
    P = {
        "FRA": arr(F, "GameOverLogo", "FRA"),
        "EU_SPA": arr(F, "GameOverLogo", "EU_SPA"),
        "US_SPA": arr(F, "GameOverLogo", "US_SPA"),
        "1": arr(F, "GameOverLogo00", "ENG"),
        "2": arr(F, "GameOverLogo01", "ENG"),
    }
    M = {l: T.solid(ramp(P[l][..., 2], 140, 205) * ramp(P[l][..., 0], 186, 130) * (P[l][..., 3] > 200), 6, 3) for l in P}
    f = lambda c: widest(c, 38, (10, 31.6), 1.84)
    b = {c: f(c) for c in "OYUNBTI"}
    i = b["I"]
    b["İ"] = G(i.m.copy(), 0)
    R = {}
    for p, t in (("GameOverLogo00", "OYUN"), ("GameOverLogo01", "BİTTİ")):
        w = S.setword(b, t, 6, 9)
        m = S.place(fit(w, 114), 38, 128)
        a = repaint(M, P, m, dist=0.4, empty=7, k=4, tie=0.15, second={"EU_SPA": 0.6, "US_SPA": 0.6, "1": 0.6, "2": 0.6})
        if "İ" in t:  # dots: the two parts that are as narrow as an I
            c = m[20:28].min(0) > 0.5
            e = np.nonzero(np.diff(np.concatenate([[0], c.astype(int), [0]])))[0].reshape(-1, 2)
            e = [(x, y) for x, y in e if m[10:13, max(0, x - 4) : x - 1].max() < 0.3 and m[10:13, y + 1 : y + 5].max() < 0.3]
            assert len(e) == 2, e
            for x, y in e:
                a = ringdot(
                    a,
                    x - 0.4,
                    2.9,
                    y + 0.4,
                    6.3,
                    (118, 104, 255, 255),
                    [(1.9, (228, 226, 255, 255)), (2.3, (17, 9, 99, 255))],
                    keep=(m > 0.02) | ((a[..., 2] > 150) & (a[..., 3] > 200)),
                )
        R[p] = (a, m)
    return R


@job("SoundRoom/MainLang")
def track():
    F = "SoundRoom/MainLang"
    X = {"ENG": "Track", "EU_FRA": "Piste", "EU_GER": "Lied", "EU_ITA": "Brano", "SPA": "Tema:", "US_FRA": "Musique", "-": "MUSIC"}
    P = {l: arr(F, "MUSIC", l) for l in X}
    M = {l: ramp(P[l][..., 1], 122, 178) for l in X}
    for m in M.values():
        m[:5] = 0
    B = T.cutall(M, X)
    b = {}
    for l in B:
        for c, g in B[l].items():
            b.setdefault(c, g)
    c = b["c"]
    W = c.m.shape[1]
    x = (c.a + c.b) / 2
    b["ç"] = over(
        c, shape(32, W, (x - 1.4, 25, x + 1.4, 27.4), (x - 1.4, 26.4, x + 2.6, 28), (x + 0.6, 27, x + 2.6, 30), (x - 2.4, 29, x + 2, 31))
    )
    m = S.place(S.setword(b, "Parça", 2, 8), 32, 106)
    A = {l: arr(F, "MUSICAlpha", l) for l in X}
    return {"MUSIC": (repaint(M, P, m), m), "MUSICAlpha": (repaint(M, A, m), None)}


# ---------- "YENİ" in small white badges
def art(*rows):
    return np.array([[1.0 if c == "#" else 0.0 if c == "." else int(c) / 10 for c in r] for r in rows])


def badge(a, letters, ink, clear):
    """clear: rectangle that becomes white; letters: [(mask, x, y)] in the colour ink"""
    a = a.astype(float)
    x0, y0, x1, y1 = clear
    a[y0:y1, x0:x1, :3] = 255
    for m, x, y in letters:
        h, w = m.shape
        k = m[..., None]
        a[y : y + h, x : x + w, :3] = a[y : y + h, x : x + w, :3] * (1 - k) + np.array(ink, float) * k
    return np.round(a).astype(np.uint8)


def ink(a, x0, y0, x1, y1):
    return 1 - a[y0:y1, x0:x1, 0] / 255.0


Y8 = art("##.##", "##.##", "8###8", ".###.", ".6#6.", ".6#6.", ".6#6.", ".6#6.")
E8 = art("####", "####", "##..", "###7", "###7", "##..", "####", "####")
DOT = np.ones((2, 2))


def smallnew(F):
    def f():
        a = arr(F, "NewIcon", "ENG")
        n = ink(a, 6, 8, 12, 16)
        t = 9
        return {
            "NewIcon": (
                badge(a, [(Y8, 6, t), (E8, 12, t), (n, 17, t), (np.ones((8, 2)), 24, t), (DOT, 24, t - 3)], (0, 0, 0), (5, 6, 27, 18)),
                None,
            )
        }

    return f


JOBS["Arena/ResultLang"] = smallnew("Arena/ResultLang")
JOBS["MetaGo/LevelResultLang"] = smallnew("MetaGo/LevelResultLang")


@job("StickerRoom/MainLang")
def stickernew():
    a = arr("StickerRoom/MainLang", "NewIcon", "ENG")
    a[4:11, 5:20] = (255, 255, 255, 255)
    a = np.concatenate([a[1:8], a[7:8], a[7:8], a[8:14]])
    L = [
        (art("#.#", "#.#", ".#.", ".#.", ".#."), 5),
        (art("####", "#...", "####", "#...", "####"), 9),
        (art("#..#", "##.#", "####", "#.##", "#..#"), 14),
        (art("#", "#", "#", "#", "#"), 19),
    ]  # two rows higher than the English one: room for the dot
    return {"NewIcon": (badge(a, [(m, x, 6) for m, x in L] + [(np.ones((1, 1)), 19, 4)], (255, 51, 204), (0, 0, 0, 0)), None)}


@job("Common/StickerGetLang")
def stickerget():
    a = arr("Common/StickerGetLang", "NewIcon", "ENG")
    n = ink(a, 14, 26, 24, 39)
    e = np.delete(ink(a, 26, 26, 36, 39), 6, 1)
    Y = sq("Y", 13, 10.4, 0.3, 12.6, 3.8, 3, pad=0).m
    x = 13
    t = 27
    return {
        "NewIcon": (
            badge(
                a,
                [
                    (Y, x, t),
                    (e, x + 11, t),
                    (n, x + 22, t),
                    (shape(13, 4, (0, 0.3, 3.6, 12.6)), x + 34, t),
                    (shape(4, 4, (0, 0.3, 3.6, 3)), x + 34, t - 4),
                ],
                (0, 0, 0),
                (13, 22, 52, 42),
            ),
            None,
        )
    }


@job("TheaterRoom/MainLang")
def theater():
    a = arr("TheaterRoom/MainLang", "NewIcon", "ENG")
    n = ink(a, 8, 9, 16, 18)
    e = ink(a, 17, 9, 24, 18)
    Y = sq("Y", 9, 7, 0, 9, 2.2, 2, pad=0).m
    x = 8
    t = 10
    return {
        "NewIcon": (
            badge(
                a, [(Y, x, t), (e, x + 7, t), (n, x + 15, t), (np.ones((9, 2)), x + 24, t), (DOT, x + 24, t - 3)], (0, 0, 0), (7, 7, 35, 20)
            ),
            None,
        )
    }


# ---------- Arena: "K.O. Raunt" (the number follows at the right), results of a duel
def lost(F, ch):
    def f():
        p = "LoseFont"
        X = {
            "ENG": "KO'd in Round",
            "EU_GER": "K.O. in Runde",
            "EU_ITA": "KO al round",
            "FRA": "K.O. au tour",
            "SPA": "Derrota en el combate",
        }
        P = {l: arr(F, p, l) for l in X}
        M = {l: T.solid(ramp(P[l][..., ch], 215, 165) * (P[l][..., 3] > 240), 6, 3) for l in X}
        B = T.cutall(M, X)
        b = {}
        for l in ("FRA", "ENG", "EU_ITA", "EU_GER"):
            for c, g in B[l].items():
                b.setdefault(c, g)
        w = S.setword(b, "K.O. Raunt", 4, 18, kern={"K.": -2})
        e = np.nonzero(M["ENG"].max(0) > 0.5)[0]
        x1 = e[-1] + 1
        m = S.place(w, 64, 288, x=x1 - span(w))
        print("K.O.", span(w), "official", e[0], e[-1])
        return {p: (repaint(M, P, m, dist=0.6, k=4, tie=0.15, glow=6.5), m)}

    return f


JOBS["Arena/LoseLang"] = lost("Arena/LoseLang", 1)
JOBS["Arena/LoseLangExtra"] = lost("Arena/LoseLangExtra", 0)


def impact(ch, H, cap, base, w, xh=None, n=8, pad=3):
    """letter of the Windows font Impact (the duel results are written in it): capitals cover the rows cap..base, small
    letters reach up to row xh, w pixels wide"""
    from PIL import ImageFont

    f = ImageFont.truetype(os.path.join(paths.FONTS, "impact.ttf"), 800)
    y0, y1 = f.getbbox("H")[1::2]
    yx = f.getbbox("x")[1]
    im = Image.new("L", (900, 1300), 0)
    ImageDraw.Draw(im).text((100, 0), ch, font=f, fill=255)
    q = np.asarray(im, float) / 255
    c = np.nonzero(q.max(0) > 0.5)[0]
    k = w / (c[-1] + 1 - c[0])
    W = int(np.ceil(w)) + 2 * pad
    yy, xx = np.mgrid[0 : H * n, 0 : W * n]
    y = (yy + 0.5) / n
    X = c[0] + ((xx + 0.5) / n - pad) / k - 0.5
    Y = (
        y1 + (y - base) * (y1 - y0) / (base - cap)
        if xh is None
        else np.where(y >= xh, y1 + (y - base) * (y1 - yx) / (base - xh), y0 + (y - cap) * (yx - y0) / (xh - cap))
    )
    return G(S.sample(q, X, Y - 0.5).reshape(H, n, W, n).mean((1, 3)), 0)


_D = {}


def duelbank():
    if not _D:
        F = "Arena/RankingLang"
        X = {
            ("Draw", "ENG"): "Draw",
            ("Draw", "EU_FRA"): "Égalité !",
            ("Draw", "EU_GER"): "Unentschieden",
            ("Draw", "EU_ITA"): "Pareggio",
            ("Draw", "SPA"): "Empate",
            ("Draw", "US_FRA"): "Égalité",
            ("Lose", "ENG"): "Defeat",
            ("Lose", "EU_FRA"): "Dommage...",
            ("Lose", "EU_GER"): "Verloren!",
            ("Lose", "EU_ITA"): "Sconfitta...",
            ("Lose", "SPA"): "Lástima...",
            ("Lose", "-"): "Lose",
            ("Win", "ENG"): "Victory!",
            ("Win", "EU_FRA"): "Victoire !",
            ("Win", "EU_GER"): "Gewonnen!",
            ("Win", "EU_ITA"): "Vittoria!",
            ("Win", "SPA"): "¡Victoria!",
            ("Win", "US_FRA"): "Victoire!",
            ("Win", "-"): "Win!",
        }
        P = {}
        M = {}
        for (p, l), t in X.items():
            a = arr(F, p, l)
            m = sticker(a[..., :3], a[..., 3])
            k = p + " " + l
            c = 0
            c = {"Draw EU_FRA": -3, "Draw EU_ITA": -4, "Draw SPA": -4, "Draw US_FRA": -3, "Win SPA": -4}.get(k, 0)
            P[k] = lift(a, c, 40)
            M[k] = lift(m, c, 40)
        B = T.cutall(
            {k: M[k] for k in ("Draw EU_ITA", "Draw SPA", "Lose ENG", "Lose EU_GER", "Lose EU_ITA", "Win EU_FRA")},
            {
                "Draw EU_ITA": "Pareggio",
                "Draw SPA": "Empate",
                "Lose ENG": "Defeat",
                "Lose EU_GER": "Verloren!",
                "Lose EU_ITA": "Sconfitta...",
                "Win EU_FRA": "Victoire !",
            },
            **{"Lose ENG": dict(cuts=(25, 42, 54, 71, 87))},
        )
        _D.update(P=P, M=M, B=B)
    return _D


def duel(only=None):
    D = duelbank()
    B = D["B"]
    I, E, V, Df = B["Draw EU_ITA"], B["Draw SPA"], B["Lose EU_GER"], B["Lose ENG"]
    R = {}
    L = {
        "Draw": (
            "Berabere",
            108,
            1,
            dict(B=impact("B", 40, 9, 32, 13.4), e=I["e"], r=I["r"], a=I["a"], b=impact("b", 40, 9, 32, 12.2, 14.6)),
        ),
        "Lose": (
            "Yenilgi",
            104,
            1,
            dict(
                Y=impact("Y", 40, 9, 32, 17.4),
                e=E["e"],
                n=wide(V["n"], 1.3),
                i=wide(I["i"], 1.2),
                l=wide(V["l"], 1.2),
                g=wide(I["g"], 1.27),
            ),
        ),
        "Win": (
            "Zafer!",
            104,
            1,
            dict(
                Z=impact("Z", 40, 9, 32, 16.4),
                a=wide(E["a"], 1.18),
                f=Df["f"],
                e=wide(E["e"], 1.14),
                r=wide(I["r"], 1.35),
                **{"!": wide(V["!"], 1.35)},
            ),
        ),
    }
    for p, (t, W, gap, b) in L.items():
        m = S.place(S.setword(b, t, gap, 8), 40, W)
        k = [x for x in D["P"] if x.startswith(p)]
        print(t, span(m), end="; ")
        R[p] = (repaint({x: D["M"][x] for x in k}, {x: D["P"][x] for x in k}, m), m)
    R["DuelInfo.bclyt"] = {"DrawPic": dict(size=(108, 40))}
    print()
    return R


JOBS["Arena/RankingLang"] = duel
JOBS["MetaGo/BestTimeLang"] = duel
# ---------- Arena/ResultLang: lamp sign "ZAFER!". Frame, lamps and glow are the Italian ones; the letters stand between
# two rising lines: x stays, the height grows
VT, VB = (90.75, -0.461), (113.4, -0.296)
vtop = lambda x: VT[0] + VT[1] * x
vbase = lambda x: VB[0] + VB[1] * x


def raised(P, h, w, n=8, slant=1.3):
    """polygons [(x, v)], v 0 top line .. 1 base line -> mask; 'cut' before a polygon removes it"""
    im = Image.new("L", (w * n, h * n), 0)
    d = ImageDraw.Draw(im)
    v = 255
    for p in P:
        if isinstance(p, str):
            v = 0
            continue
        q = []
        for (x0, v0), (x1, v1) in zip(p, p[1:] + p[:1]):
            for t in np.arange(0, 1, 0.1):
                a, b = x0 + (x1 - x0) * t, v0 + (v1 - v0) * t
                a += slant * (1 - b)
                q.append((a * n, (vtop(a) + (vbase(a) - vtop(a)) * b) * n))
        d.polygon(q, fill=v)
        v = 255
    return np.asarray(im, float).reshape(h, n, w, n).mean((1, 3)) / 255


def arc(cx, cv, rx, rv, a0, a1):
    return [(cx + rx * np.cos(np.radians(a)), cv + rv * np.sin(np.radians(a))) for a in np.linspace(a0, a1, 7)]


def zafer(xs):
    """the five letters as polygons; xs: left edges"""
    R = []
    mv = lambda x, *P: [p if isinstance(p, str) else [(a + x, b) for a, b in p] for p in P]
    w = 26
    R += mv(
        xs[0],
        [(-2, 0), (w, 0), (w, 0.235), (13.2, 0.755), (w, 0.755), (w, 1)]
        + arc(3, 1 - 0.09, 3, 0.09, 90, 180)
        + [(0, 0.755), (w - 13.2, 0.235), (-2, 0.235)],
    )
    w = 32
    R += mv(
        xs[1],
        [(0, 1), (7.6, 0)] + arc(w - 13.6, 0.13, 5, 0.13, -90, -10) + [(w, 1), (w - 11.2, 1), (w - 12.2, 0.735), (12, 0.735), (11, 1)],
        "cut",
        [(15.9, 0.225), (19.4, 0.55), (12.8, 0.55)],
    )
    w = 27
    R += mv(
        xs[2],
        [(0, 0), (w, 0), (w, 0.215), (10.6, 0.215), (10.6, 0.405), (w - 1.5, 0.405), (w - 1.5, 0.61), (10.6, 0.61), (10.6, 1), (0, 1)],
    )
    w = 28.5
    R += mv(
        xs[3],
        [(0, 0), (w, 0), (w, 0.2), (10.6, 0.2), (10.6, 0.395), (w, 0.395), (w, 0.59), (10.6, 0.59), (10.6, 0.77), (w, 0.77), (w, 1)]
        + arc(3.4, 1 - 0.11, 3.4, 0.11, 90, 180),
    )
    w = 32
    R += mv(
        xs[4],
        [(0, 0), (w - 1.2, 0), (w - 1.2, 0.44)]
        + arc(w - 6.2, 0.45, 5, 0.115, 0, 70)
        + [
            (w - 8, 0.6),
            (w - 6.6, 0.69),
            (w - 3.4, 0.76),
            (w, 0.785),
            (w + 0.4, 1),
            (w - 8, 1),
            (w - 11, 0.94),
            (w - 16.4, 0.6),
            (10.4, 0.6),
            (10.4, 1),
            (0, 1),
        ],
        "cut",
        [(10.4, 0.205), (w - 9.4, 0.205), (w - 9.4, 0.36)] + arc(w - 11.4, 0.36, 2, 0.05, 0, 90) + [(10.4, 0.41)],
    )
    return R


def victory():
    F = "Arena/ResultLang"
    L = ("EU_ITA", "US_FRA")
    P = {l: arr(F, "Victory", l) for l in L}
    body = lambda a: np.clip((a[..., :3].astype(float).max(2) - 34) / 171, 0, 1) * (a[..., 3] > 150)
    M = {l: body(P[l]) for l in L}
    h, w = 120, 184
    m = raised(zafer((9, 37.6, 72.8, 102.8, 134.6)), h, w)
    m[:, 168:] = 0
    e = M["EU_ITA"].copy()
    e[:, :168] = 0
    m = np.maximum(m, e)
    y, x = np.mgrid[0:h, 0:w].astype(float)
    vv = (y + 0.5 - vtop(x)) / (vbase(x) - vtop(x)) * 40
    a = S.Painter([M[l] for l in L], [P[l] for l in L], rows=3, k=3, tie=0.05, vvs=[vv, vv], wx=0.045, wy=0.3).paint(m, vv=vv)
    a[S.distance(m) > 3, 3] = 0
    a = clean(a, 1 - m, 45)
    near = S.distance(np.where(x < 168, m, 0)) > 5
    a[:, 168:] = np.where(((x >= 168) & near)[..., None], P["EU_ITA"], a)[:, 168:]
    return a, m, M


def spread(a, known):
    """fill the pixels that are not known smoothly from their surroundings"""
    a = np.where(known[..., None], a, 0.0)
    k = known.astype(float)
    s = 1.0
    out = a.copy()
    done = known.copy()
    while not done.all():
        n = S.blur(k, s)
        v = np.stack([S.blur(a[..., i], s) for i in range(a.shape[2])], 2)
        new = ~done & (n > 0.02)
        out[new] = v[new] / n[new][:, None]
        done |= new
        s *= 1.5
        if s > 60:
            break
    return out


def victorybase(m, M):
    """the board of the Italian sign with the shadow of the new letters: 2 px to the right, 1 px down, about 3 px wider"""
    F = "Arena/ResultLang"
    put = lambda q: np.pad(q, ((33, 176 - 33 - 120), (26, 240 - 26 - 184)))
    D = {l: S.distance(put(M[l]), 9) for l in M}
    P = {l: arr(F, "VictoryBase", l).astype(float) for l in M}
    b = P["EU_ITA"]
    dark = np.array((102.0, 17.0, 0.0))
    free = (b[..., 1] < 105) & (b[..., 0] < 246) & (b[..., 3] > 250)
    inside = np.zeros(free.shape, bool)
    inside[D["EU_ITA"] < 1] = 1
    while 1:  # the board: everything that hangs together with the letters inside the bright frame line
        n = inside.copy()
        n[1:] |= inside[:-1]
        n[:-1] |= inside[1:]
        n[:, 1:] |= inside[:, :-1]
        n[:, :-1] |= inside[:, 1:]
        n &= free | inside
        if (n == inside).all():
            break
        inside = n
    know = {l: (D[l] > 4.6) & inside for l in M}
    tot = sum(k.astype(float) for k in know.values())
    board = sum(P[l][..., :3] * know[l][..., None] for l in M) / np.maximum(tot, 1)[..., None]
    board = spread(board, tot > 0)
    n = S.blur(inside.astype(float), 1.1)
    soft = np.stack([S.blur(board[..., i] * inside, 1.1) / np.maximum(n, 1e-6) for i in range(3)], 2)
    step = lambda d: (lambda t: t * t * (3 - 2 * t))(np.clip((4.6 - d) / 3.4, 0, 1))
    k = step(S.distance(put(m), 9))[..., None]
    old = step(D["EU_ITA"])
    new = soft * (1 - k) + dark * k
    o = b.copy()
    ch = inside & ((k[..., 0] > 0.01) | (old > 0.01))
    o[ch, :3] = new[ch]
    return np.clip(np.round(o), 0, 255).astype(np.uint8), board


def results():
    R = smallnew("Arena/ResultLang")()
    a, m, M = victory()
    R.update(Victory=(a, m), VictoryBase=(victorybase(m, M)[0], None), source="EU_ITA")
    R["NewIcon.bclyt"] = {"NewIconPic": dict(pos=(0, 0), size=(32, 24)), "NewIconLightPic": dict(pos=(0, 0), size=(40, 32))}
    return R  # the icon is made like the English one: its place and size too


JOBS["Arena/ResultLang"] = results


# ---------- lettering on an arch (arcs.py): straightened, set anew and bent back
def curvemask(v, ok, lo, rows, first, last, q=92, f=0.95):
    """like rowmask, but the rows follow the arch: rows = row of every pixel in the straight picture; letters stand in rows first..last"""
    k = np.floor(rows).astype(int)
    hi = np.full(last + 2, np.nan)
    for r in range(first, last + 1):
        t = ok & (k == r)
        if t.sum() >= 6:
            hi[r] = np.percentile(v[t], q)
    g = np.nonzero(~np.isnan(hi))[0]
    hi = np.array([hi[min(g, key=lambda j: abs(j - r))] for r in range(len(hi))])
    H = hi[np.clip(k, 0, last + 1)]
    return np.where((rows >= first - 0.5) & (rows < last + 1.5), np.clip((v - lo) / (H * f - lo), 0, 1), 0)


def goldlight(a):
    return a[..., 0] * 0.5 + a[..., 1] * 0.5


@job("Complete/MainLang")
def hundred():
    import arcs

    F = "Complete/MainLang"
    R = {}
    n = 3
    h, w = 46, 200
    p = "100PercentClear"
    O = {"EU_ITA": (90.5, 185.0), "EU_FRA": (91.5, 197.5)}
    P = {l: arr(F, p, l) for l in O}
    C = {}
    M = {}
    V = {}
    for l, (cx, r) in O.items():
        ys = np.nonzero((goldlight(P[l].astype(float)) > 150).max(1))[0][0]
        c = (cx, ys - 4 + r)
        X, Y = arcs.coords(c, r, h, (46, 180), w)
        C[l] = (c, r)
        V[l] = Y
        b = goldlight(P[l].astype(float))
        M[l] = T.solid(curvemask(b, (P[l][..., 3] > 250) & (b > 105), 92, Y, 4, 25), 6, 3)
    c, r = C["EU_ITA"]
    y, x = np.mgrid[0 : h * n, 0 : w * n].astype(float)
    y = (y + 0.5) / n
    x = (x + 0.5) / n
    q = r - y
    t = (x - w / 2) / (r - h / 2)
    big = S.sample(M["EU_ITA"], c[0] + q * np.sin(t) - 0.5, c[1] - q * np.cos(t) - 0.5)
    big = np.clip((big - 0.5) * 1.5 + 0.5, 0, 1)
    g = S.letters(big, "100%", small=30)
    word = S.setword({**g}, "%100", 4 * n, 0)
    e = np.zeros((h * n, w * n))
    a0 = np.nonzero(word.max(0) > 0.5)[0]
    d = round((w * n - (a0[0] + a0[-1] + 1)) / 2)
    e[:, d : d + word.shape[1]] = word[:, : w * n - d]
    yy, xx = np.mgrid[0 : 46 * 4, 0 : 180 * 4].astype(float)
    xx = (xx + 0.5) / 4 - c[0]
    yy = c[1] - (yy + 0.5) / 4
    rr = np.hypot(xx, yy)
    tt = np.arctan2(xx, yy)
    m = S.sample(e, (tt * (r - h / 2) + w / 2) * n - 0.5, (r - rr) * n - 0.5).reshape(46, 4, 180, 4).mean((1, 3))
    a = S.Painter([M[l] for l in O], [P[l] for l in O], rows=1.5, k=3, vvs=[V[l] for l in O], dist=0.3).paint(m, vv=V["EU_ITA"])
    R[p] = (a, m)
    p = "Congratulations"
    X = {
        "ENG": "Congratulations!",
        "EU_GER": "Glückwunsch!",
        "EU_SPA": "¡Enhorabuena!",
        "EU_ITA": "Congratulazioni!",
        "US_FRA": "Félicitations!",
        "US_SPA": "¡Felicidades!",
    }
    P = {l: arr(F, p, l) for l in X}
    M = {}
    up = {}
    for l in X:
        b = goldlight(P[l].astype(float))
        r = np.nonzero(((b > 200) & (P[l][..., 3] > 250)).sum(1) >= 6)[0]
        up[l] = int(r[0])
        M[l] = T.solid(rowmask(b, (P[l][..., 3] > 250) & (b > 105), 92) * (P[l][..., 3] > 250), 4, 2)
        M[l][: r[0]] = 0
    B = T.cutall({l: np.where(M[l] > 0.5, M[l], 0) for l in M}, X)
    b = dict(B["EU_SPA"])
    b.update(k=B["EU_GER"]["k"], i=B["EU_ITA"]["i"], l=B["EU_ITA"]["l"], T=G(shape(28, 15, (2, 5.5, 13, 8), (6, 5.5, 9, 19)), 0))
    m = S.place(S.setword(b, "Tebrikler!", 4, 9), 28, 210)
    R[p] = (repaint(M, P, m, dist=0.3), m)
    return R


# ---------- banners in the game font UIStdL on a gentle arch: colour, transparency and flash layer
# (Confetti/LevelSelectLang, MelonMenu/ResultLang)
def fontbank(text, H, top, cap, kx, r, font="UIStdL"):
    """letters of a game font: capitals `cap` pixels high from row `top`, kx: width factor, r: bolder by r on all sides;
    dots of ü ö i keep a clear gap"""
    k = (cap - 2 * r) / fontcap(font)
    b = {}
    for c in set(text) - {" "}:
        g = fontglyph(font, c, H, top + r, k, k * kx)
        L, n = S.parts(g.m, 0.35)
        if c in "öüÖÜİi" and n > 1:
            y = np.nonzero((g.m > 0.35).any(1))[0]
            cut = next(j for j in range(y[0], y[-1]) if not (g.m[j] > 0.35).any())
            d = g.m.copy()
            d[: cut + 1] = 0
            e = grow(G(d, 0), r)
            mid = (e.a + e.b) / 2
            q = cap * 0.215
            t = np.nonzero(e.m.max(1) > 0.5)[0][0]
            y1 = t - cap * (0.125 if c in "öüÖÜ" else 0.088)
            o = [
                box(x, y1 - q, x + q * 1.04, y1, q * 0.22) for x in ([mid - q * 1.33, mid + q * 0.29] if c in "öüÖÜ" else [mid - q * 0.52])
            ]
            b[c] = G(np.maximum(e.m, shape(H, e.m.shape[1], *o)), 0)
        else:
            b[c] = grow(g, r)
    return b


def banner(F, parts, flash, bright, text, cap, kx, r, gap, space, langs=("ENG",), second=0, dy=0, line=175, wx=0.012, show=False):
    """parts: names of the pictures side by side [(colour, alpha or None, flash)], bright: function that tells how
    bright the letters are; text on the arch of the English version"""
    import arcs

    P = {}
    M = {}
    V_ = {}
    C = {}
    for l in langs:
        one = lambda i: np.concatenate([arr(F, p[i], l) for p in parts], 1)
        c = one(0).astype(float)
        al = one(1)[..., 3].astype(float) if parts[0][1] else c[..., 3]
        f = one(2)[..., :3].astype(float)
        c = np.where(al[..., None] > 0, c[..., :3], 255.0)
        P[l] = np.concatenate([c, al[..., None], f], 2)
        M[l] = T.solid(T.inner(bright(c), np.clip((line - f.mean(2)) / 40, 0, 1)), 6, 3)
        W = c.shape[1]
        q = arcs.fitcircle(M[l], range(300, 1700, 50), np.arange(W / 2 - 8, W / 2 + 9, 2.0))
        q = arcs.fitcircle(M[l], np.arange(q[1] - 50, q[1] + 51, 10), np.arange(q[2] - 2, q[2] + 2.1, 0.5))
        C[l] = (q[3], q[1])
        V_[l] = arcs.coords(q[3], q[1], 50, c.shape[:2], W + 30)[1]
        t = arcs.flat(M[l], q[3], q[1], 50, W + 30)
        y = np.nonzero(t.sum(1) > 8)[0]
        if show:
            print(l, "radius %d centre %.1f rows %d-%d width %d" % (q[1], q[2], y[0], y[-1] + 1, span(t)), [int(v) for v in t.sum(1)][:36])
    l = langs[0]
    c, R = C[l]
    h, W = P[l].shape[:2]
    b = fontbank(text, 50, 4 + dy, cap, kx, r)
    w = S.setword(b, text, gap, space, snap=False, kern={"i!": 1.2, "n!": 0.6})
    e = np.zeros((50, W + 30))
    k = span(w)
    x = np.nonzero(w.max(0) >= 0.5)[0][0]
    e = S.place(w, 50, W + 30, cx=(W + 30) / 2)
    m = np.clip((arcs.bent(e, c, R, 50, (h, W)) - 0.5) * 1.6 + 0.5, 0, 1)
    print(text, "width", k, "of", W)
    a = S.Painter(
        [M[l] for l in langs],
        [P[l] for l in langs],
        rows=1.2,
        k=4,
        tie=0.08,
        wy=0.6,
        vvs=[V_[l] for l in langs],
        wx=wx,
        dist=0.4,
        bias=[0] + [second] * (len(langs) - 1),
    ).paint(m, vv=arcs.coords(c, R, 50, (h, W), W + 30)[1])
    d = S.distance(M[l], 14)
    reach = np.percentile(d[P[l][..., 3] > 100], 99.9)
    a = a.astype(float)
    d = S.distance(m, 14)
    a[..., 3] *= np.clip(reach + 1 - d, 0, 1)
    a[d > reach + 1.5] = [255, 255, 255, 0, 255, 255, 255]
    a = np.round(a).astype(np.uint8)
    O = {}
    x = 0
    for p in parts:
        v = arr(F, p[0], l).shape[1]
        z = a[:, x : x + v]
        x += v
        f1 = np.full(z.shape[:2] + (1,), 255, np.uint8)
        O[p[0]] = (np.concatenate([z[..., :3], f1 if p[1] else z[..., 3:4]], 2), None)
        O[p[2]] = (np.concatenate([z[..., 4:7], f1], 2), None)
        if p[1]:
            q = np.full(z.shape[:2] + (4,), 255, np.uint8)
            q[..., 3] = z[..., 3]
            O[p[1]] = (q, None)
    return O, (P, M, a, m)


def confettibanners(show=False):
    F = "Confetti/LevelSelectLang"
    a, A = banner(
        F,
        [("AllClear", "AllClearA", "AllClearF")],
        "",
        lambda c: ramp(c[..., 0], 165, 250),
        "Tüm Bölümler Bitti!",
        20.8,
        0.86,
        0.6,
        2,
        10,
        show=show,
    )
    b, B = banner(
        F,
        [("PlatinumComplete0%d" % i, "PlatinumCompleteA0%d" % i, "PlatinumCompleteF0%d" % i) for i in (1, 2)],
        "",
        lambda c: ramp(c[..., 1], 70, 130),
        "Tüm Bölümler Platin!",
        22.6,
        0.88,
        0.42,
        2,
        9.5,
        langs=("ENG", "EU_GER"),
        second=0.8,
        show=show,
        dy=-0.1,
    )
    a.update(b)
    return (a, A, B) if show else a


JOBS["Confetti/LevelSelectLang"] = confettibanners


def melonbanners(show=False):
    F = "MelonMenu/ResultLang"
    a, A = banner(
        F,
        [("QuestAllClear", None, "QuestAllClearF")],
        "",
        lambda c: ramp(c.max(2), 150, 235),
        "Tüm Görevler Bitti!",
        17.8,
        1.03,
        0.45,
        2.5,
        11,
        show=show,
    )
    b, B = banner(
        F,
        [("PlatinumComplete", None, "PlatinumCompleteF")],
        "",
        lambda c: ramp(c[..., 1], 95, 165),
        "Tüm Görevler Platin!",
        18.4,
        0.93,
        0.35,
        2,
        9,
        show=show,
    )
    a.update(b)
    return (a, A, B) if show else a


JOBS["MelonMenu/ResultLang"] = melonbanners


# ---------- Confetti/MainLang: chunky comic letters (comic.py)
def chunk(P, w, h, n=8, r=0.8):
    """rounded polygon as a letter mask"""
    im = Image.new("L", (int((w + 8) * n), int((h + 8) * n)), 0)
    d = ImageDraw.Draw(im)
    for p in P:
        d.polygon([((x + 4) * n, (y + 4) * n) for x, y in p], fill=255)
    a = np.asarray(im, float) / 255
    a = S.blur(a, n * r)
    a = np.clip((a - 0.5) * 6 + 0.5, 0, 1)
    return a.reshape(int(h + 8), n, int(w + 8), n).mean((1, 3))


crop = lambda m: (lambda y, x: m[max(0, y[0] - 2) : y[-1] + 3, max(0, x[0] - 2) : x[-1] + 3])(
    np.nonzero(m.max(1) > 0.02)[0], np.nonzero(m.max(0) > 0.02)[0]
)


def bold(m, k, r):
    return grow(G(S.scaled(crop(m), k, k, 1.7), 0), r).m


def comicZ(w=27.0, h=34.0):
    return chunk(
        [
            [
                (1.2, 0.6),
                (w - 1.0, 0.0),
                (w - 0.4, 7.6),
                (12.2, h - 9.4),
                (w, h - 10.0),
                (w - 0.6, h - 0.2),
                (0.4, h),
                (0, h - 7.4),
                (w - 13.2, 9.4),
                (0.9, 10.0),
            ]
        ],
        w,
        h,
    )


def starred(st, m, L, rows, S_, v=None):
    """S_: stars per letter [(x, y in parts of the letter's width and height, radius, turn)]"""
    a, v = st.paint(m, L, v)
    P = [(L[i][0] + x * (L[i][1] - L[i][0]), rows[0] + y * (rows[1] - rows[0]), r, t) for i, q in enumerate(S_) for x, y, r, t in q]
    return st.stars(a, m, v, P)


def centred(m, L, x):
    """shift the word so that its middle lies at x"""
    d = round(x - (L[0][0] + L[-1][1]) / 2)
    return np.roll(m, d, 1), [(a + d, b + d, (p - q * d, q)) for a, b, (p, q) in L]


def ready(C):
    st = C.Style("Ready")
    st.learn()
    B = C.bank("Ready")
    g = C.bank("Go")
    H = bold(g["H", "US_SPA"], 32.6 / 47, 0.7)
    r = (12, 46)
    m, L, _ = st.word(
        [
            (H, (0.30, -0.03), 0, 0, 0),
            (B["A", "ENG"], (0.30, 0.02), -1, 1, 0),
            (comicZ(), (0.24, -0.05), 0, 0, -1),
            (B["I", "EU_GER"], (0.33, 0.05), -1, 1, 0),
            (B["R", "ENG"], (0.27, -0.02), 0, 0, 0),
            (B["?", "ENG"], (0.25, 0.04), 0, 0, 0),
        ],
        38,
        r,
        (64, 256),
    )
    m, L = centred(m, L, 127)
    return m, starred(
        st,
        m,
        L,
        r,
        [
            [(0.17, 0.80, 5, 10), (0.80, 0.60, 4.6, -14)],
            [(0.22, 0.76, 4.8, 20), (0.79, 0.82, 4.4, -8)],
            [(0.27, 0.86, 5, -10), (0.86, 0.90, 4.2, 16)],
            [(0.5, 0.68, 4.6, 6)],
            [(0.17, 0.66, 4.4, -16), (0.80, 0.80, 4.8, 12)],
            [(0.62, 0.88, 4.2, 20)],
        ],
    )


def go(C):
    st = C.Style("Go")
    st.learn(near=("US_SPA",))
    B = C.bank("Go")
    c = C.bank("Clear")
    s = crop(B["S", "EU_GER"])
    r = (29, 79)
    k = 50 / 78
    s = S.scaled(s, k, k, 1.7)
    l = S.scaled(crop(B["L", "EU_GER"]), k, k, 1.7)
    m, L, _ = st.word(
        [
            (bold(c["B", "US_FRA"], 48 / 42, 0.8), (0.38, -0.03), 0, 0, 0),
            (B["A", "US_SPA"], (0.36, 0.04), -1, 1, 0),
            (s, (0.40, -0.04), 0, 0, 0),
            (l, (0.37, 0.05), 0, 0, 1),
            (B["A", "US_SPA"], (0.39, -0.03), -1, 1, -1),
            (B["!", "US_SPA"], (0.36, 0.05), -4, 2, 0),
        ],
        20,
        r,
        (128, 256),
    )
    m, L = centred(m, L, 127)
    x = (L[2][0] + L[2][1]) / 2
    b = r[1]
    n = 8
    im = Image.new("L", (256 * n, 128 * n), 0)
    d = ImageDraw.Draw(im)
    P = [
        (x - 4.5, b - 3),
        (x + 4.8, b - 3),
        (x + 4.6, b + 2.2),
        (x + 8.2, b + 5.4),
        (x + 8.6, b + 10.2),
        (x + 4.6, b + 14),
        (x - 5.6, b + 14.2),
        (x - 7.4, b + 9.4),
        (x - 1.6, b + 9),
        (x - 3.8, b + 5.4),
    ]
    d.polygon([(p * n, q * n) for p, q in P], fill=255)
    h = S.blur(np.asarray(im, float) / 255, n * 1.0)
    h = np.clip((h - 0.5) * 6 + 0.5, 0, 1).reshape(128, n, 256, n).mean((1, 3))
    m = np.maximum(m, h)
    v = st.level(m.shape, L)
    vb = v[b - 1]
    col = m > 0.5
    below = np.zeros(m.shape)
    n_ = np.zeros(256)  # hook: its lower edge is painted like the lower edge of a letter
    for y in range(127, -1, -1):
        n_ = np.where(col[y], n_ + 1, 0)
        below[y] = n_
    v = np.where(np.arange(128)[:, None] > b - 3, np.maximum(vb - 2 * below + 2, vb - 11), v)
    return m, starred(
        st,
        m,
        L,
        r,
        [
            [(0.17, 0.66, 6.4, 10), (0.74, 0.84, 6.4, -12)],
            [(0.20, 0.84, 6, 24), (0.74, 0.68, 6, -6)],
            [(0.78, 0.66, 6, 14), (0.28, 0.93, 6, -10)],
            [(0.27, 0.58, 6, -14), (0.70, 0.90, 6.2, 12)],
            [(0.20, 0.86, 6, -6), (0.78, 0.80, 6.4, 20)],
            [(0.5, 0.92, 5.4, 8)],
        ],
        v,
    )


def gover(C, n):
    st = C.Style("GameOver")
    st.learn()
    B = C.bank("GameOver")
    c = C.bank("Clear")
    r = (18, 51)
    if n == 1:
        m, L, _ = st.word(
            [
                (B["O", "ENG2"], (0.30, 0.03), 0, 0, 0),
                (C.bank("Ready")["Y", "ENG"], (0.33, -0.03), 0, 0, -2),
                (B["U", "US_SPA3"], (0.28, 0.04), 0, 0, -1),
                (B["N", "US_SPA1"], (0.34, -0.04), 0, 0, 0),
            ],
            64,
            r,
            (64, 256),
        )
        m, L = centred(m, L, 134)
        T_ = [
            [(0.15, 0.68, 4.8, 10), (0.80, 0.76, 5, -10)],
            [(0.5, 0.70, 4.8, 16)],
            [(0.17, 0.58, 4.6, -8), (0.70, 0.86, 4.8, 14)],
            [(0.17, 0.80, 4.8, 8), (0.84, 0.64, 4.6, -16)],
        ]
    else:
        m, L, _ = st.word(
            [
                (crop(c["B", "US_FRA"]), (0.32, -0.03), 0, 0, 0),
                (B["I", "US_SPA1"], (0.29, 0.04), -1, 0.5, 0),
                (B["T", "EU_FRA2"], (0.35, -0.03), 0, 0, 0),
                (B["T", "EU_FRA2"], (0.30, 0.03), 0, 0, 0),
                (B["I", "US_SPA1"], (0.33, -0.04), -1, 0.5, 0),
            ],
            64,
            r,
            (64, 256),
        )
        m, L = centred(m, L, 126)
        T_ = [
            [(0.18, 0.66, 4.8, 10), (0.74, 0.82, 4.8, -12)],
            [(0.5, 0.76, 4.6, 14)],
            [(0.5, 0.64, 4.6, -10)],
            [(0.52, 0.88, 4.8, 8)],
            [(0.5, 0.58, 4.6, -14)],
        ]
        yy, xx = np.mgrid[0 : 64 * 6, 0 : 256 * 6]
        q = lambda x: (
            (((((xx + 0.5) / 6 - x) / 5.9) ** 4 + (((yy + 0.5) / 6 - 11.2) / 4.0) ** 4) < 1)
            .astype(float)
            .reshape(64, 6, 256, 6)
            .mean((1, 3))
            ** 1.0
        )
        for i in (1, 4):
            m = np.maximum(m, q((L[i][0] + L[i][1]) / 2))
        v = st.level(m.shape, L)
        v = np.where(
            np.arange(64)[:, None] < 16, np.arange(64)[:, None] - 10.0 - 3, v
        )  # dots: light above, dark edge below, like the arm of a T
        return m, starred(st, m, L, r, T_, v)
    return m, starred(st, m, L, r, T_)


def kombo(F):
    """small counter sign: K instead of C; three pictures (letters with gloss, white shape with shadow, relief)"""
    L = ("ENG", "EU_GER", "EU_SPA")
    N = ("TextCombo", "TextComboBase", "TextComboEmboss")
    A = {l: np.concatenate([arr(F, n, l)[..., [0, 3]] for n in N[:2]] + [arr(F, N[2], l)[..., :1]], 2) for l in L}
    M = {l: A[l][..., 1] / 255.0 for l in L}
    m = M["ENG"].copy()
    m[:, :18] = 0
    k = shape(
        32,
        64,
        (9, 9, 12.2, 20),
        [(11.6, 14.2), (14.2, 9), (17.9, 9), (14.4, 14.6)],
        [(11.6, 13.4), (14.0, 12.6), (18.2, 20), (14.5, 20), (11.6, 15.6)],
    )
    k[20:] = 0
    m = np.maximum(m, np.round(k * 15) / 15)
    a = S.Painter([M[l] for l in L], [A[l] for l in L], rows=0.4, k=3, dist=0.5, bias=[0, 0.3, 0.3]).paint(m)
    a[:, 19:] = A["ENG"][:, 19:]
    g = np.array([np.median(A["ENG"][y, :, 0][M["ENG"][y] > 0.5]) if (M["ENG"][y] > 0.5).any() else 255 for y in range(32)])
    a[:, :19, 0] = np.where(m[:, :19] > 0, g[:, None], 255)
    a[..., 1] = np.round(m * 255)
    full = lambda g, al: np.stack([g, g, g, al], 2).astype(np.uint8)
    return {
        N[0]: (full(a[..., 0], a[..., 1]), m),
        N[1]: (full(a[..., 2], a[..., 3]), None),
        N[2]: (full(a[..., 4], np.full(m.shape, 255)), None),
    }


@job("Confetti/MainLang")
def comics():
    import comic as C

    F = "Confetti/MainLang"
    R = {}
    two = lambda a: (
        np.dstack([a[..., :3], np.full(a.shape[:2], 255, np.uint8)]),
        np.dstack([np.full(a.shape[:2] + (3,), 255, np.uint8), a[..., 3]]),
    )
    for (p, q), f in (
        (("Ready", "ReadyAlpha"), lambda: ready(C)),
        (("GameOver1", "GameOverMask1"), lambda: gover(C, 1)),
        (("GameOver2", "GameOverMask2"), lambda: gover(C, 2)),
        (("Go", None), lambda: go(C)),
    ):
        m, a = f()
        b, c = two(a)
        R[p] = (b if q else a, m)
        if q:
            R[q] = (c, None)
    for p in ("Clear", "ClearMask"):
        R[p] = (arr(F, p, "US_FRA"), None)  # BRAVO!
    R.update(kombo(F))
    return R


# ---------- "YENİ REKOR!" (Confetti/ResultLang blue, MelonMenu/ResultLang red): two pictures side by side
def record(F, p, q, blue, gap=3.4, space=14):
    """letters of the English version, Y and K of the game font; the dot of İ is put together from the left edge of N
    and the right edge of !"""
    W = {"ENG": "NEW RECORD!", "EU_GER": "", "EU_ITA": "", "US_FRA": ""}
    W.update({} if blue else {"EU_SPA": ""})
    full = lambda l: np.concatenate([np.dstack([arr(F, p % i, l)[..., :3], arr(F, q % i, l)[..., 3]]) for i in (1, 2)], 1)

    def mask(a):
        g, b = a[..., 1], a[..., 2]
        lum = a[..., :3].astype(float).max(2)
        ok = a[..., 3] > 200
        m = T.inner(ramp(lum, 95, 175) * ok, np.clip((110 - lum) / 40, 0, 1) * ok)
        L, n = S.parts(m, 0.85)
        keep = np.zeros(m.shape, bool)
        bad = keep.copy()
        B = []
        for i in range(1, n + 1):
            z = L == i
            y, x = np.nonzero(z)
            B.append((x.min(), x.max(), y.min(), y.max(), len(x), z, (np.median(b[z]) < (60 if blue else 12)) & (np.median(g[z]) > 85)))
        for i, (x0, x1, y0, y1, k, z, orange) in enumerate(B):  # orange parts and parts inside the box of a letter are holes
            if orange or any(j != i and c[0] < x0 and x1 < c[1] and c[2] < y0 and y1 < c[3] for j, c in enumerate(B)):
                bad |= z
            elif k >= 12:
                keep |= z
        k = np.pad(keep, 1)
        near = sum(k[x : x + m.shape[0], y : y + m.shape[1]] for x in (0, 1, 2) for y in (0, 1, 2)) > 0
        return np.where(near & ~bad, m, 0)

    P = {l: full(l) for l in W}
    M = {l: mask(P[l]) for l in P}
    b = S.letters(M["ENG"], W["ENG"])
    cap, kx = (22, 1.15) if blue else (21, 1.1)
    top = int(np.nonzero((M["ENG"] > 0.5).sum(1) > 30)[0][0])
    f = fontbank("YK", 64, top, cap, kx, 0.9)
    H = 64
    x = np.nonzero(M["ENG"] > 0.5)[1]
    N0, X1 = int(x.min()), int(x.max())
    bank = {c: b[c] for c in "NERO!"}
    bank.update(Y=f["Y"], K=f["K"], I=G(shape(H, 13, (3, top, 10, top + cap)), 0))
    m = S.place(S.setword(bank, "YENI REKOR!", gap, space), H, 256, cx=128)
    c = np.nonzero((m > 0.5).any(0))[0]
    g = max((v - u, u, v) for u, v in zip(c, c[1:]))
    xr = int(g[1])
    xl = xr - 6
    a = S.Painter([M[l] for l in P], [P[l] for l in P], rows=1.2, k=2, tie=0.02, dist=0.4, wy=0.9, bias=[0] + [0.8] * (len(P) - 1)).paint(m)
    E = P["ENG"]
    i0, i1 = (S.distance(1 - v, 4) > 2.1 for v in (M["ENG"], m))  # every language has its own gradient: inside the letters the English one
    for y in range(H):
        if i0[y].sum() > 3:
            a[y][i1[y]] = np.median(E[y][i0[y]], 0)
    up = 8
    h = 6
    D = np.zeros((H, 256, 4))
    D[..., :3] = 255
    r = np.arange(H - up) + up  # dot: 6 rows, two dark rows below it
    D[: H - up, xl - 14 : xl + 4] = E[r][:, N0 - 14 : N0 + 4]
    w = min(X1 + 14, 256) - X1 + 2
    D[: H - up, xr - 2 : xr - 2 + w] = E[r][:, X1 - 2 : X1 - 2 + w]
    t = top - up
    D[t + h - 1, xl : xr + 1] = np.concatenate([E[top + cap - 1, N0 : N0 + 4], E[top + cap - 1, X1 - 2 : X1 + 1]])
    D[t + h : top, xl : xr + 1] = E[top - 1, N0 + 2]
    d = np.zeros((H, 256))
    d[t : t + h, xl : xr + 1] = 1
    a = np.where(((S.distance(d, 16) < S.distance(m, 16)) & (np.arange(H)[:, None] < top))[..., None], D, a)
    a = np.clip(np.round(a), 0, 255).astype(np.uint8)
    m = np.maximum(m, d)
    R = {}
    for i, z in ((1, np.s_[:, :128]), (2, np.s_[:, 128:])):
        k = a[z]
        o = np.full(k.shape, 255, np.uint8)
        o[..., 3] = k[..., 3]
        k = k.copy()
        k[..., 3] = 255
        R[p % i] = (k, m[z])
        R[q % i] = (o, None)
    return R


JOBS["Confetti/ResultLang"] = lambda: record("Confetti/ResultLang", "TextNewRecord0%d", "TextNewRecordMask0%d", True)
JOBS["MelonMenu/ResultLang"] = lambda: {**melonbanners(), **record("MelonMenu/ResultLang", "NewRecord0%d", "NewRecordMask0%d", False)}


@job("MelonStep/MainUpLang")
def rumble():
    import signs

    return signs.draw()


def titlemenu():
    import btn

    a = lambda p: np.dstack([p, np.full(p.shape[:2], 255, np.uint8)])
    L = btn.layers()
    return {**files(), "MainBtn01": (a(btn.button1(L)[0]), None), "MainBtn02": (a(btn.button2(L)[0]), None)}


JOBS["TitleMenu/MainLang"] = titlemenu


def build():
    import picbuild

    return picbuild.build()
