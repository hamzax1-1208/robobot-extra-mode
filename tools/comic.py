"""Chunky comic lettering of Team Kirby Clash (READY?, GAME OVER, GO!, Clear!): body with a glossy upper part, bevel,
white line, coloured rim, shadow and small stars.
Style(name) learns from the official words: letter bodies, the lower edge of the gloss in every letter, colours without
the stars. Style.paint(mask, gloss) -> picture ; Style.stars(..) puts stars on it."""

import numpy as np

import style as S
import trbank as T

ramp = T.ramp


def two(F, p, q, l):
    a = T.arr(F, p, l)
    return a if q is None else np.concatenate([a[..., :3], T.arr(F, q, l)[..., 3:]], 2)


F = "Confetti/MainLang"
WORDS = {
    "Ready": {
        ("Ready", "ReadyAlpha", "ENG"): "READY?",
        ("Ready", "ReadyAlpha", "EU_FRA"): "PRÊTS?",
        ("Ready", "ReadyAlpha", "EU_GER"): "FERTIG?",
        ("Ready", "ReadyAlpha", "EU_ITA"): "PRONTI...",
        ("Ready", "ReadyAlpha", "EU_SPA"): "¿LISTOS?",
    },
    "GameOver": {
        ("GameOver1", "GameOverMask1", "ENG"): "GAME",
        ("GameOver2", "GameOverMask2", "ENG"): "OVER",
        ("GameOver1", "GameOverMask1", "EU_FRA"): "PARTIE",
        ("GameOver2", "GameOverMask2", "EU_FRA"): "TERMINÉE",
        ("GameOver1", "GameOverMask1", "US_SPA"): "FIN",
        ("GameOver2", "GameOverMask2", "US_SPA"): "DEL",
        ("GameOver3", "GameOverMask3", "US_SPA"): "JUEGO",
        ("GameOver4", "GameOverMask4", "EU_SPA"): "PARTIDA",
    },
    "Go": {
        ("Go", None, "ENG"): "GO!",
        ("Go", None, "EU_GER"): "LOS!",
        ("Go", None, "EU_ITA"): "VIA!",
        ("Go", None, "EU_SPA"): "¡YA!",
        ("Go", None, "US_SPA"): "¡AHORA!",
    },
    "Clear": {
        ("Clear", "ClearMask", "US_FRA"): "BRAVO!",
        ("Clear", "ClearMask", "ENG"): "Clear!",
        ("Clear", "ClearMask", "EU_GER"): "Gut!",
    },
}


def body(kind, a):
    """how much of every pixel is letter body"""
    a = a.astype(float)
    r, g, b, al = [a[..., i] for i in range(4)]
    if kind == "Ready":
        wall = (r > 205) & (al > 240)
        m = ramp(r, 225, 150)
    elif kind == "GameOver":
        wall = (g > 185) & (al > 240)
        m = ramp(g, 215, 150)
    elif kind == "Go":
        wall = (b > 215) & (al > 240)
        m = ramp(b, 240, 190)
    else:
        wall = ((b > r + 15) | (r < 95)) & (al > 240)
        m = ramp(r - b * 0.35, 60, 140)
    o = T.outside(wall.astype(float), 0.5)
    m = np.where(o | (al < 240), 0, m)
    L, n = S.parts(m, 0.9 if kind == "Go" else 0.5)
    keep = np.zeros(m.shape, bool)
    for i in range(1, n + 1):
        z = L == i
        k = z.sum()
        if k < 14:
            continue
        if kind == "Go" and not ((r[z] < 225) & (r[z] > 150) & (g[z] < 14) & (b[z] < 14)).sum() >= max(3, k * 0.012):
            continue  # counters have no dark red bevel
        if kind == "GameOver" and np.median(b[z]) < 120:
            continue  # red counters
        keep |= z
    L, n = S.parts(keep.astype(float), 0.5)
    B = []
    hole = np.zeros(m.shape, bool)
    grown = lambda k: sum(np.pad(k, 1)[x : x + m.shape[0], y : y + m.shape[1]] for x in (0, 1, 2) for y in (0, 1, 2)) > 0
    for i in range(1, n + 1):
        y, x = np.nonzero(L == i)
        B.append((x.min(), x.max(), y.min(), y.max()))
    for i, (x0, x1, y0, y1) in enumerate(B):  # counters lie inside the box of another letter
        if any(j != i and p < x0 and x1 < q and u < y0 and y1 < v for j, (p, q, u, v) in enumerate(B)):
            hole |= L == i + 1
    keep &= ~hole
    near = grown(keep)
    m = np.where(near & ~hole, m, 0)
    return np.where(grown(hole) & near, np.minimum(m, 0.5), m)


def gloss(a, m, least=38):
    """lower edge of the glossy part: for every letter a line y = p + q*x -> list of (x0, x1, p, q, label mask)"""
    g = a[..., 1].astype(float)
    ins = S.distance(1 - m, 5) >= 1.3
    L, n = S.parts(m, 0.5)
    R = []
    for i in range(1, n + 1):
        z = L == i
        ys, xs = np.nonzero(z)
        h = ys.max() - ys.min()
        P = []
        for x in range(xs.min(), xs.max() + 1):
            best = (least, None)
            for y in range(ys.min() + 2, ys.min() + int(h * 0.78)):
                if ins[y - 1, x] and ins[y + 1, x] and z[y, x]:
                    d = g[y - 1, x] - g[y + 1, x]
                    if d > best[0]:
                        best = (d, y)
            if best[1]:
                P.append((x, best[1]))
        P = np.array(P, float)
        line = None
        if len(P) >= 4:  # straight line through most of the points
            for q in np.arange(-0.25, 0.26, 0.02):
                c = P[:, 1] - q * P[:, 0]
                m0 = np.median(c)
                s = (np.abs(c - m0) < 1.1).sum()
                line = max(line or (-1,), (s, -abs(q), m0 + 0.5, q))
        R.append((xs.min(), xs.max() + 1, z, (line[2], line[3]) if line and line[0] >= max(4, 0.45 * len(P)) else None))
    return R


class Style:
    def __init__(s, kind, words=None):
        s.kind = kind
        s.A = {}
        s.M = {}
        s.V = {}
        s.skip = {}
        s.G = {}
        for k in words or WORDS[kind]:
            a = two(F, *k)
            m = body(kind, a)
            s.A[k] = a
            s.M[k] = m
            s.G[k] = gloss(a, m)
            s.V[k] = s.level(a.shape[:2], [(x0, x1, l) for x0, x1, _, l in s.G[k] if l])
            s.skip[k] = s.starpix(k)

    def level(s, shape, lines):
        """row relative to the gloss edge of the nearest letter; lines [(x0, x1, (p, q)), ..]"""
        y, x = np.mgrid[0 : shape[0], 0 : shape[1]].astype(float)
        D = []
        E = []
        for x0, x1, (p, q) in lines:
            D.append(np.maximum(np.maximum(x0 - x, x - (x1 - 1)), 0) + 1e-3 * np.abs(x - (x0 + x1) / 2))
            E.append(y - (p + q * np.clip(x, x0 - 3, x1 + 3)))
        i = np.argmin(np.stack(D), 0)
        return np.take_along_axis(np.stack(E), i[None], 0)[0]

    def starpix(s, k):
        """pixels of the stars: in the lower part lighter than the typical colour of their level"""
        a = s.A[k].astype(float)
        ins = S.distance(1 - s.M[k], 5) >= 1.2
        v = np.floor(s.V[k]).astype(int)
        g = a[..., 0] if s.kind == "Ready" else a[..., 1]
        o = np.zeros(v.shape, bool)
        for l in np.unique(v[ins]):
            z = ins & (v == l)
            if l < 1 or z.sum() < 6:
                continue
            t = np.percentile(g[z], 25)
            o |= z & (g > t + (28 if s.kind != "Go" else 26)) & ((a[..., 2] < 70) if s.kind == "Go" else True)
        p = np.pad(o, 1)
        near = sum(p[x : x + o.shape[0], y : y + o.shape[1]].astype(int) for x in (0, 1, 2) for y in (0, 1, 2))
        o = o & (near >= 4)
        p = np.pad(o, 1)
        return sum(p[x : x + o.shape[0], y : y + o.shape[1]] for x in (0, 1, 2) for y in (0, 1, 2)) > 0

    def letters(s, k, **o):
        n = k[2] + k[0][-1:] if s.kind == "GameOver" else k[2]
        return S.letters(s.M[k], WORDS[s.kind][k], cuts=CUTS.get(s.kind, {}).get(n, ()), **o)

    # ---- painting
    def learn(s, near=None, bias=1.2, **o):
        """near: words of the wanted size; the others are only second choice"""
        K = list(s.A)
        q = dict(rows=1.6, k=3, tie=0.06, wy=0.45, dist=0.35)
        q.update(o)
        s.P = S.Painter(
            [s.M[k] for k in K],
            [s.A[k] for k in K],
            vvs=[s.V[k] for k in K],
            bias=[0 if near is None or k[2] in near else bias for k in K],
            **q,
        )
        keep = ~np.concatenate([s.skip[k].reshape(-1) for k in K])
        s.P.F = s.P.F[keep]
        s.P.C = s.P.C[keep]
        s.P.Y = s.P.Y[keep]
        s.P.N = s.P.N[keep]
        B = {}
        Z = {}  # typical colour of body and stars at every level
        for k in K:
            if near is not None and k[2] not in near:
                continue
            ins = S.distance(1 - s.M[k], 5) >= 2
            v = np.floor(s.V[k]).astype(int)
            a = s.A[k].astype(float)
            for l in np.unique(v[ins]):
                B.setdefault(int(l), []).append(a[ins & (v == l) & ~s.skip[k]][:, :3])
                Z.setdefault(int(l), []).append(a[ins & (v == l) & s.skip[k]][:, :3])
        med = lambda D, q: {l: np.percentile(np.concatenate(x), q, 0) for l, x in D.items() if sum(map(len, x)) >= 4}
        s.body = med(B, 50)
        s.star = med({l: x for l, x in Z.items() if l > 1}, 60)
        import rim

        Ws, fill = {
            "Ready": (np.arange(4.6, 7.1, 0.1), 0.7),
            "Go": (np.arange(8.6, 11.1, 0.1), 0),
            "GameOver": (np.arange(5, 8.1, 0.1), 2.0),
            "Clear": (np.arange(4, 11, 0.1), 0),
        }[s.kind]
        s.R = rim.Rim([s.M[k] for k in K], [s.A[k] for k in K], fill).fit(Ws)

    def word(s, letters, x0, rows, shape, gap=3):
        """letters [(mask of the letter alone, (gloss fraction, slope), extra height, dy, dx)] -> mask, gloss lines,
        right end. Every letter is as high as the rows (first, after last); letters stand on whole pixels"""
        H, W = shape
        m = np.zeros(shape)
        L = []
        x = x0
        for g, (fr, q), h, dy, dx in letters:
            ys = np.nonzero(g.max(1) >= 0.5)[0]
            xs = np.nonzero(g.max(0) >= 0.5)[0]
            g = g[max(0, ys[0] - 1) : ys[-1] + 2, max(0, xs[0] - 1) : xs[-1] + 2]
            hh = ys[-1] + 1 - ys[0]
            k = (rows[1] - rows[0] + h) / hh
            t = g if abs(k - 1) < 0.02 else S.scaled(g, k, k, 1.7)
            w = (xs[-1] + 1 - xs[0]) * (1 if t is g else k)
            x += dx
            X = round(x)
            yy, xx = np.mgrid[0:H, 0:W].astype(float)
            f = 1 if t is g else k
            e = f / 2 - 0.5 if f != 1 else 0
            m = np.maximum(m, S.sample(t, xx - (X - f) - 0 * e, yy - (rows[0] + dy - f)))
            yb = rows[0] + dy + fr * (rows[1] - rows[0])
            L.append((X, X + w, (yb - q * (X + w / 2), q)))
            x = X + w + gap
        return m, L, x - gap

    def paint(s, m, lines, v=None, edge=(0.6, 1.5)):
        """letters from the most similar places of the official words, line, rim and shadow from the rim model"""
        v = s.level(m.shape, lines) if v is None else v
        a = s.P.paint(m, vv=v).astype(float)
        o = s.R.draw(m).astype(float)
        k = np.clip((S.distance(m, 4) - edge[0]) / (edge[1] - edge[0]), 0, 1)[..., None]
        p = a[..., 3:] * (1 - k) + o[..., 3:] * k
        c = (a[..., :3] * a[..., 3:] * (1 - k) + o[..., :3] * o[..., 3:] * k) / np.maximum(p, 1e-6)
        c = np.where(p > 0, c, o[..., :3])
        return np.clip(np.round(np.concatenate([c, p], 2)), 0, 255).astype(np.uint8), v

    def stars(s, a, m, v, places):
        """places [(x, y, radius, turn)] (centre in pixels): small rounded stars, a little lighter than the body; edge
        and bevel stay on top"""
        n = 6
        h, w = m.shape
        from_ = s.star
        keys = sorted(from_)
        a = a.astype(float)
        inner = np.clip(S.distance(1 - m, 4) - 0.9, 0, 1)
        from PIL import Image, ImageDraw

        im = Image.new("L", (w * n, h * n), 0)
        d = ImageDraw.Draw(im)
        for x, y, r, t in places:
            d.polygon(
                [
                    (
                        (x + (r if i % 2 == 0 else r * 0.56) * np.sin(np.radians(t + 36 * i))) * n,
                        (y - (r if i % 2 == 0 else r * 0.56) * np.cos(np.radians(t + 36 * i))) * n,
                    )
                    for i in range(10)
                ],
                fill=255,
            )
        c = np.asarray(im, float) / 255
        c = S.blur(c, n * 0.42)
        c = np.clip((c - 0.5) * 2.2 + 0.5, 0, 1).reshape(h, n, w, n).mean((1, 3)) * inner
        l = np.clip(np.floor(v).astype(int), keys[0], keys[-1])
        T_ = np.array([from_[min(keys, key=lambda j: abs(j - i))] for i in range(keys[0], keys[-1] + 1)])
        T_ = np.stack([np.convolve(np.pad(T_[:, j], 2, "edge"), np.ones(5) / 5, "valid") for j in range(3)], 1)
        col = T_[l - keys[0]]
        a[..., :3] = a[..., :3] * (1 - c[..., None]) + col * c[..., None]
        return np.clip(np.round(a), 0, 255).astype(np.uint8)


CUTS = {"Go": {"US_SPA": (154,)}, "GameOver": {"EU_FRA1": (111,)}}


def bank(kind, cuts=None, **o):
    """letters of all words of a style, alone in their picture: {(character, language): mask}"""
    R = {}
    for (p, q, l), t in WORDS[kind].items():
        m = body(kind, two(F, p, q, l))
        n = l + p[-1:] if kind == "GameOver" else l
        try:
            g = S.letters(m, t, cuts=(cuts or CUTS.get(kind, {})).get(n, ()), **o)
        except ValueError as e:
            print(kind, n, e)
            continue
        for c, x in g.items():
            R[(c, n)] = x.m
    return R
