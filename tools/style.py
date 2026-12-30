"""Lettering for pictures. The game's own language versions show how a style looks (borders, light, shadow, texture); a
new word is painted the same way:
  learn(masks, pictures) -> Painter ; Painter.paint(new mask) -> new picture
A mask says how much of each pixel is covered by letters (0..1). For every new pixel the pixel with the most similar
surroundings (same height in the picture) is looked up in the official versions.
  letters(mask, text) -> {character: Glyph}   cuts official words into letters
  setword(bank, text, ...) -> mask            sets a new word from such letters"""

import numpy as np


# ---------- small tools for masks
def blur(a, s):
    if s <= 0:
        return a
    r = max(1, int(3 * s + 0.5))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2)
    k /= k.sum()
    p = np.pad(a, ((r, r), (0, 0)), "edge")
    a = sum(k[i] * p[i : i + a.shape[0]] for i in range(2 * r + 1))
    p = np.pad(a, ((0, 0), (r, r)), "edge")
    return sum(k[i] * p[:, i : i + a.shape[1]] for i in range(2 * r + 1))


def sample(a, x, y):
    """values of a at the real positions x,y (pixel centres at whole numbers), 0 outside, linear"""
    h, w = a.shape[:2]
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    o = 0
    for dy, wy in ((0, 1 - fy), (1, fy)):
        for dx, wx in ((0, 1 - fx), (1, fx)):
            X, Y = x0 + dx, y0 + dy
            ok = (X >= 0) & (X < w) & (Y >= 0) & (Y < h)
            v = np.where(ok if a.ndim == 2 else ok[..., None], a[np.clip(Y, 0, h - 1), np.clip(X, 0, w - 1)], 0)
            o = o + v * (wx * wy if a.ndim == 2 else (wx * wy)[..., None])
    return o


def scaled(m, sx, sy=None, sharp=None):
    """the mask m made sx, sy times as large, edges as crisp as before"""
    sy = sy or sx
    h, w = m.shape
    H, W = max(1, int(np.ceil(h * sy))), max(1, int(np.ceil(w * sx)))
    n = 4
    y, x = np.mgrid[0 : H * n, 0 : W * n]
    v = sample(m, (x + 0.5) / n / sx - 0.5, (y + 0.5) / n / sy - 0.5)
    k = sharp or max(1.0, max(sx, sy)) * 1.0
    v = np.clip((v - 0.5) * k * 2 + 0.5, 0, 1) if k > 1.05 else v
    return v.reshape(H, n, W, n).mean((1, 3))


def parts(m, t=0.5):
    """connected parts of m>t -> label picture, number"""
    s = m > t
    L = np.zeros(m.shape, int)
    n = 0
    for y, x in zip(*np.nonzero(s)):
        if L[y, x]:
            continue
        n += 1
        st = [(y, x)]
        L[y, x] = n
        while st:
            a, b = st.pop()
            for c, d in ((a - 1, b), (a + 1, b), (a, b - 1), (a, b + 1), (a - 1, b - 1), (a - 1, b + 1), (a + 1, b - 1), (a + 1, b + 1)):
                if 0 <= c < m.shape[0] and 0 <= d < m.shape[1] and s[c, d] and not L[c, d]:
                    L[c, d] = n
                    st.append((c, d))
    return L, n


class Glyph:
    """a letter: mask m; its left/right edge inside m (a, b), row of the picture its first row had (top)"""

    def __init__(s, m, top):
        s.m = m
        s.top = top
        c = np.nonzero(m.max(0) >= 0.5)[0]
        s.a, s.b = (c[0], c[-1] + 1) if len(c) else (0, m.shape[1])


def letters(m, text, t=0.5, small=3, cuts=(), join=()):
    """cut a word: text = its characters without spaces, from left to right. Parts one above the other (i, ü, !, %)
    belong together. cuts: columns where touching letters are separated, join: pairs of numbers of parts that belong
    together"""
    m = m.copy()
    keep = m.copy()
    for c in cuts:
        m[:, c] = 0
    L, n = parts(m, t)
    B = []
    for i in range(1, n + 1):
        y, x = np.nonzero(L == i)
        if len(x) >= small:
            B.append([x.min(), x.max() + 1, [i]])
    B.sort()
    G = []
    for b in B:
        if G:
            g = G[-1]
            o = min(g[1], b[1]) - max(g[0], b[0])
            if o >= 0.45 * min(g[1] - g[0], b[1] - b[0]):
                g[0] = min(g[0], b[0])
                g[1] = max(g[1], b[1])
                g[2] += b[2]
                continue
        G.append(b)
    for i, j in sorted(join, reverse=True):
        G[i][0] = min(G[i][0], G[j][0])
        G[i][1] = max(G[i][1], G[j][1])
        G[i][2] += G[j][2]
        del G[j]
    text = text.replace(" ", "")
    if len(G) == len(text) + 1 and text[-1] == "!" and not join:
        G[-2] = [min(G[-2][0], G[-1][0]), max(G[-2][1], G[-1][1]), G[-2][2] + G[-1][2]]
        del G[-1]  # slanted ! with its dot
    if len(G) != len(text):
        raise ValueError("%d parts for %d letters of %s: %s" % (len(G), len(text), text, [(int(a), int(b)) for a, b, _ in G]))
    own = np.zeros(L.shape, int)  # soft edge pixels go to the nearest letter
    for k, g in enumerate(G):
        own[np.isin(L, g[2])] = k + 1
    for _ in range(2):
        p = np.pad(own, 1)
        q = own.copy()
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            z = p[1 + dy : 1 + dy + own.shape[0], 1 + dx : 1 + dx + own.shape[1]]
            q = np.where(q == 0, z, q)
        own = np.where(keep > 0.02, q, own)
    R = {}
    for k, (g, c) in enumerate(zip(G, text)):
        x0, x1 = max(0, g[0] - 2), min(m.shape[1], g[1] + 2)
        R.setdefault(c, Glyph(np.where(own == k + 1, keep, 0)[:, x0:x1], 0))
    return R


def setword(bank, text, gap, space, h=None, kern={}, x0=0.0, snap=True):
    """letters side by side, gap pixels between their edges -> mask (its height = the height of the letter pictures), wide enough"""
    x = x0
    P = []
    H = h or max(g.m.shape[0] for g in bank.values())
    last = ""
    for c in text:
        if c == " ":
            x += space - gap
            last = " "
            continue
        g = bank[c]
        x += kern.get(last + c, 0)
        P.append((g, round(x - g.a) if snap else x - g.a))
        x += g.b - g.a + gap
        last = c
    W = int(np.ceil(x - gap)) + 4
    o = np.zeros((H, W + 4))
    yy, xx = np.mgrid[0:H, 0 : W + 4]
    for g, p in P:
        o = np.maximum(o, sample(g.m, xx - (p + 2), yy - g.top))
    return o


# ---------- the painter
OFF = [(dx, dy) for dy in range(-2, 3) for dx in range(-2, 3)]
RING = [(np.cos(a * np.pi / 4), np.sin(a * np.pi / 4)) for a in range(8)]


def distance(m, most=16.0, t=0.5):
    """distance of every pixel to the nearest letter (0 inside), at most `most`; soft edges count partly"""
    h, w = m.shape
    R = int(most) + 1
    s = np.pad(m > t, R)
    o = np.full((h, w), most)
    off = sorted((dx * dx + dy * dy, dy, dx) for dy in range(-R, R + 1) for dx in range(-R, R + 1) if dx * dx + dy * dy <= most * most)
    for d, dy, dx in reversed(off):
        o[s[R + dy : R + dy + h, R + dx : R + dx + w]] = d**0.5
    return np.where(o > 0, np.maximum(o - np.clip(m, 0, 0.5), 0), 0)


def feature(m, wy=0.35, wx=0.0, r1=4.5, r2=9.0, base=None, far=0.5, near=1.0, x0=0.0, dist=0.0, vv=None):
    """surroundings of every pixel -> (h, w, n)"""
    h, w = m.shape
    R = int(r2) + 4
    p = np.pad(m, R)
    F = [near * (1.0 if max(abs(dx), abs(dy)) < 2 else 0.7) * p[R + dy : R + dy + h, R + dx : R + dx + w] for dx, dy in OFF]
    b1, b2 = blur(p, 1.2), blur(p, 2.5)
    for b, r, k in ((b1, r1, 0.7), (b2, r2, far)):
        F += [
            k * b[R + int(round(r * dy)) : R + int(round(r * dy)) + h, R + int(round(r * dx)) : R + int(round(r * dx)) + w]
            for dx, dy in RING
        ]
    y, x = np.mgrid[0:h, 0:w].astype(float)
    y = y - (0 if base is None else base[None, :]) if vv is None else vv
    return np.stack(F + [wy * y, wx * (x + x0)] + ([dist * distance(m)] if dist else []), 2)


class Painter:
    """vvs: own vertical coordinate of every pixel instead of the row (slanted lettering). rows: how many rows
    above/below may be used; k: neighbours that are averaged (1 keeps textures); wy, wx: how much the height / the place
    in the picture counts"""

    def __init__(s, masks, pics, rows=2, k=3, bases=None, tie=0.05, bias=None, vvs=None, **o):
        s.o = o
        s.k = k
        s.rows = rows
        s.tie = tie
        F = []
        C = []
        Y = []
        for i, (m, p) in enumerate(zip(masks, pics)):
            b = None if bases is None else bases[i]
            vv = None if vvs is None else vvs[i]
            f = feature(m, base=b, vv=vv, **o)
            y = np.mgrid[0 : m.shape[0], 0 : m.shape[1]][0] - (0 if b is None else b[None, :]) if vv is None else vv
            F.append(f.reshape(-1, f.shape[2]))
            C.append(p.reshape(-1, p.shape[2]).astype(float))
            Y.append(y.reshape(-1))
        s.F = np.concatenate(F).astype(np.float32)
        s.C = np.concatenate(C)
        s.Y = np.concatenate(Y)
        s.N = (s.F**2).sum(1) + (
            np.concatenate([np.full(len(f), b**2) for f, b in zip(F, bias)]) if bias else 0
        )  # bias: pictures that are only second choice

    def paint(s, m, base=None, x0=0.0, want=False, vv=None):
        f = feature(m, base=base, x0=x0, vv=vv, **s.o).astype(np.float32)
        h, w, n = f.shape
        y = np.mgrid[0:h, 0:w][0] - (0 if base is None else base[None, :]) if vv is None else vv
        f = f.reshape(-1, n)
        y = np.round(y).reshape(-1).astype(int)
        out = np.zeros((h * w, s.C.shape[1]))
        D = np.zeros(h * w)
        for r in np.unique(y):
            q = np.nonzero(y == r)[0]
            t = np.nonzero(abs(s.Y - r) <= s.rows + 0.01)[0]
            if not len(t):
                t = np.nonzero(abs(s.Y - r) <= abs(s.Y - r).min() + s.rows)[0]
            T = s.F[t]
            N = s.N[t]
            C = s.C[t]
            for a in range(0, len(q), 256):
                g = f[q[a : a + 256]]
                d = (g**2).sum(1)[:, None] + N[None] - 2 * g @ T.T
                k = min(s.k, d.shape[1])
                i = np.argpartition(d, k - 1, 1)[:, :k]
                e = np.maximum(np.take_along_axis(d, i, 1), 0)
                W = 1 / (e + s.tie)
                W /= W.sum(1)[:, None]
                c = C[i]
                if c.shape[2] == 4:
                    al = c[..., 3:]
                    A = (al * W[..., None]).sum(1)
                    rgb = (c[..., :3] * (al + 0.5) * W[..., None]).sum(1) / ((al + 0.5) * W[..., None]).sum(1)
                    v = np.concatenate([rgb, A], 1)
                else:
                    v = (c * W[..., None]).sum(1)
                out[q[a : a + 256]] = v
                D[q[a : a + 256]] = e.min(1)
        o = np.clip(np.round(out), 0, 255).astype(np.uint8).reshape(h, w, -1)
        return (o, D.reshape(h, w)) if want else o


def place(m, h, w, cx=None, x=None, y=0.0):
    """mask m into a picture of h x w: horizontally centred at cx (or left edge of its letters at x), moved down by y"""
    c = np.nonzero(m.max(0) >= 0.5)[0]
    a, b = c[0], c[-1] + 1
    dx = (x - a) if x is not None else (w / 2 if cx is None else cx) - (a + b) / 2
    dx = round(dx) if abs(dx - round(dx)) < 0.51 and float(y).is_integer() else dx
    yy, xx = np.mgrid[0:h, 0:w]
    return sample(m, xx - dx, yy - y)
