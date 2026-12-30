"""Signs whose picture depends on geometry only: distance to the letters (d), depth below the outer edge (e; the outer
edge runs at the distance W around the letters), direction of that edge (nx,ny) and height (v).
Geo(masks, pictures, W, vvs).paint(mask, v) -> picture ; width(masks, coverages) finds W"""

import numpy as np

import style as S
from rim import N, down, edt, fine, parts

PAD = 14


def width(masks, cover, Ws=np.arange(8.0, 15.0, 0.25), rows=None):
    """outer edge: distance to the letters at which the picture ends (cover: how much of every pixel is covered, 0..1)"""
    D = []
    for m in masks:
        d = edt(fine(m), int((max(Ws) + 2) * N)) / N
        D.append(np.where(d > 0, d - 0.5 / N, 0))
    return min(
        (np.mean([np.abs(down((d < W).astype(float)) - c)[slice(None) if rows is None else rows].mean() for d, c in zip(D, cover)]), W)
        for W in Ws
    )


def shadow(masks, pics, W, m, maps=((0.8, 2.0), (1.0, 4.0), (1.4, 6.0), (2.0, 8.0)), k=25):
    """soft shadow (transparency 0..1) of the shape d<W around the letters of m, learned from the official pictures outside of their rims"""

    def shape(m, w):
        d = edt(fine(np.pad(m, PAD)), int((W + 4) * N)) / N
        d = np.where(d > 0, d - 0.5 / N, 0)
        return down((d < w).astype(float))

    def look(u):
        return np.stack([S.sample(S.blur(u, sg), *np.meshgrid(np.arange(u.shape[1]), np.arange(u.shape[0]) - dy)) for sg, dy in maps], 2)

    X = []
    C = []
    for q, p in zip(masks, pics):
        z = shape(q, W + 1.0) < 0.01
        X.append(look(shape(q, W))[z])
        C.append(np.pad(p[..., 3] / 255.0, PAD)[z])
    X = np.concatenate(X).astype(np.float32)
    C = np.concatenate(C)
    on = X.max(1) > 0.004
    X, C = X[on], C[on]
    F = look(shape(m, W))
    o = np.zeros(F.shape[:2])
    z = F.max(2) > 0.004
    f = F[z].astype(np.float32)
    n2 = (X**2).sum(1)
    r = np.zeros(len(f))
    for a in range(0, len(f), 256):
        D = n2[None] - 2 * f[a : a + 256] @ X.T
        r[a : a + 256] = C[np.argpartition(D, k, 1)[:, :k]].mean(1)
    o[z] = r
    return o[PAD:-PAD, PAD:-PAD]


class Geo:
    """W: edge of the coloured stroke (its bevel and the lines outside depend on the signed distance to this edge, at
    most `out` outside); holes count like the outside"""

    def __init__(
        s,
        masks,
        pics,
        W,
        vvs=None,
        wd=2.0,
        we=1.8,
        wn=2.4,
        wv=0.06,
        dmax=3.5,
        emax=8.0,
        out=5.5,
        bias=None,
        k=9,
        skip=None,
        deep=1.0,
        wl=0.0,
        dl=6.0,
        fill=0.0,
    ):
        s.o = (wd, we, wn, wv, dmax, emax, out, deep)
        s.l = (wl, dl)
        s.fill = fill
        s.W = W
        s.k = k
        X = []
        C = []
        B = []
        for i, (m, p) in enumerate(zip(masks, pics)):
            f, z = s.feature(m, None if vvs is None else vvs[i])
            z = z if skip is None or skip[i] is None else z & ~skip[i]
            X.append(f[z])
            C.append(p[z].astype(float))
            B.append(np.full(z.sum(), (bias[i] if bias else 0.0) ** 2))
        s.X = np.concatenate(X).astype(np.float32)
        s.C = np.concatenate(C)
        s.B = np.concatenate(B).astype(np.float32)
        s.I = np.concatenate([np.full(len(x), i) for i, x in enumerate(X)])

    def feature(s, m, v=None):
        wd, we, wn, wv, dmax, emax, out, deep = s.o
        p = np.pad(m, PAD)
        d = edt(fine(p), int((s.W + out + 2) * N)) / N
        d = np.where(d > 0, d - 0.5 / N, 0)
        U = d < s.W
        if s.fill:  # small holes are closed
            L, n = parts(~U)
            for i in range(1, n + 1):
                z = L == i
                if not (z[0].any() or z[-1].any()) and d[z].max() < s.W + s.fill:
                    U = U | z
        e = np.where(U, edt(~U, int(emax + 3) * N) / N - 0.5 / N, 0.5 / N - edt(U, int(out + 2) * N) / N)
        q = S.blur(e, N * 0.8)
        gy, gx = np.gradient(q)
        l = np.hypot(gx, gy) + 1e-6
        q = lambda a: down(a)[PAD:-PAD, PAD:-PAD]
        d, e, nx, ny = q(d), q(e), q(-gx / l), q(-gy / l)
        h, w = m.shape
        v = np.mgrid[0:h, 0:w][0] if v is None else v
        fade = np.clip(1 - (e - 1) / (emax - 1), 0, 1)
        F = [wd * np.minimum(d, dmax), we * np.clip(e, -out, emax), wn * fade * nx, wn * fade * ny, wv * v]
        if s.l[0]:
            q = S.blur(d, 0.7)
            gy, gx = np.gradient(q)
            l = np.hypot(gx, gy) + 1e-6
            f = s.l[0] * np.clip(1 - (d - 1) / (s.l[1] - 1), 0, 1)
            F += [f * gx / l, f * gy / l]  # direction seen from the letter: shadows of the letters
        return np.stack(F, 2), (e > -out) & (d > deep)

    def look(s, F, not_=None):
        """middle colour of the k most similar official pixels; candidates: depth at most 1 pixel different"""
        X, C, B = s.X, s.C, s.B
        if not_ is not None:
            o = s.I != not_
            X, C, B = X[o], C[o], B[o]
        r = np.argsort(X[:, 1])
        X, C, B = X[r], C[r], B[r]
        n2 = (X**2).sum(1) + B
        F = F.astype(np.float32)
        out = np.zeros((len(F), C.shape[1]))
        st = s.o[1] * 0.5
        g = np.floor(F[:, 1] / st).astype(int)
        for b in np.unique(g):
            q = np.nonzero(g == b)[0]
            i0, i1 = np.searchsorted(X[:, 1], [(b - 1.6) * st, (b + 2.6) * st])
            if i1 - i0 < 40:
                i0, i1 = max(0, i0 - 400), min(len(X), i1 + 400)
            x, c, n = X[i0:i1], C[i0:i1], n2[i0:i1]
            for a in range(0, len(q), 256):
                f = F[q[a : a + 256]]
                D = n[None] - 2 * f @ x.T
                i = np.argpartition(D, s.k - 1, 1)[:, : s.k]
                out[q[a : a + 256]] = np.median(c[i], 1)
        return out

    def plain(s, F, c):
        """deep inside the stroke only the height counts: smooth colours per row"""
        wd, we, wn, wv, dmax, emax = s.o[:6]
        z = (s.X[:, 1] >= we * (emax - 1.5)) & (s.X[:, 0] >= wd * dmax - 0.01)
        if z.sum() < 60:
            return c
        y, C = s.X[z][:, 4] / wv, s.C[z]
        r = np.arange(np.floor(y.min()), np.ceil(y.max()) + 1)
        T = np.array([np.median(C[np.argsort(abs(y - a))[:60]], 0) for a in r])
        k = np.exp(-0.5 * (np.arange(-4, 5) / 1.6) ** 2)
        k /= k.sum()
        T = np.stack([np.convolve(np.pad(T[:, i], 4, "edge"), k, "valid") for i in range(T.shape[1])], 1)
        g = np.clip((F[:, 1] / we - (emax - 3)) / 1.5, 0, 1) * np.clip((F[:, 0] / wd - dmax + 0.8) / 0.8, 0, 1)
        q = np.stack([np.interp(F[:, 4] / wv, r, T[:, i]) for i in range(T.shape[1])], 1)
        return c * (1 - g[:, None]) + q * g[:, None]

    def paint(s, m, v=None, not_=None, plain=False):
        F, z = s.feature(m, v)
        o = np.zeros(m.shape + (s.C.shape[1],))
        o[z] = s.look(F[z], not_)
        if plain:
            o[z] = s.plain(F[z], o[z])
        return np.clip(np.round(o), 0, 255).astype(np.uint8)
