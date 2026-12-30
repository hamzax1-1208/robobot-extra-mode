"""Outlines around letters as in the official pictures: white line, coloured stroke whose colour depends on the distance
to its outer edge and on the direction of that edge, shadow below.
Rim(masks, pictures).fit() learns widths, colours and shadow ; Rim.draw(mask) -> picture (letters white)"""

import numpy as np

import style as S

N = 4


def edt(b, R):
    """distance of every pixel to the nearest True of b (exact, at most R)"""
    h, w = b.shape
    R = int(R)
    far = np.float32(R + 1)
    g = np.where(b, np.float32(0), far)
    for y in range(1, h):
        np.minimum(g[y], g[y - 1] + 1, out=g[y])
    for y in range(h - 2, -1, -1):
        np.minimum(g[y], g[y + 1] + 1, out=g[y])
    g *= g
    o = g.copy()
    for d in range(1, R + 1):
        np.minimum(o[:, d:], g[:, :-d] + d * d, out=o[:, d:])
        np.minimum(o[:, :-d], g[:, d:] + d * d, out=o[:, :-d])
    return np.minimum(np.sqrt(o), R)


def fine(m, n=N, pad=0):
    """hard mask with n x n points per pixel"""
    m = np.pad(m, pad)
    h, w = m.shape
    y, x = np.mgrid[0 : h * n, 0 : w * n]
    return S.sample(m, (x + 0.5) / n - 0.5, (y + 0.5) / n - 0.5) > 0.5


down = lambda a, n=N: a.reshape(a.shape[0] // n, n, a.shape[1] // n, n, *a.shape[2:]).mean((1, 3))


class Field:
    """distances around the letters of a mask: d to the letters, U the whole shape (d<W), e depth below its outer edge,
    nx,ny direction of that edge (ny -1 up, 1 down). fill: holes that are hardly deeper than the width are closed"""

    def __init__(s, m, W, R=12, pad=0, d=None, fill=0.0):
        if d is None:
            b = fine(m, pad=pad)
            d = edt(b, int((W + 4) * N)) / N
            d = np.where(d > 0, d - 0.5 / N, 0)
        s.d = d
        s.U = d < W
        L, n = parts(~s.U)
        full = s.U.copy()  # the gradient counts from the outer contour only: holes are filled for it
        for i in range(1, n + 1):
            z = L == i
            if z[0].any() or z[-1].any() or z[:, 0].any() or z[:, -1].any():
                continue
            full |= z
            if fill and d[z].max() < W + fill:
                s.U |= z
        s.e = np.maximum(edt(~full, R * N) / N - 0.5 / N, 0)
        q = S.blur(s.e, N * 0.8)
        gy, gx = np.gradient(q)
        l = np.hypot(gx, gy) + 1e-6
        s.nx, s.ny = -gx / l, -gy / l


def parts(b):
    """connected parts of a boolean picture (4 neighbours), by runs of rows"""
    h, w = b.shape
    L = np.zeros((h, w), int)
    up = [0]
    n = 0

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    last = []
    for y in range(h):
        z = np.nonzero(np.diff(np.concatenate([[0], b[y].astype(np.int8), [0]])))[0].reshape(-1, 2)
        now = []
        for a, c in z:
            r = 0
            for p, q, k in last:
                if p < c and a < q:
                    k = root(k)
                    if r and r != k:
                        up[max(r, k)] = min(r, k)
                        r = min(r, k)
                    else:
                        r = k
            if not r:
                n += 1
                up.append(n)
                r = n
            L[y, a:c] = r
            now.append((a, c, r))
        last = now
    T = np.array([root(i) for i in range(n + 1)])
    u = np.unique(T[1:]) if n else np.array([], int)
    M = np.zeros(n + 1, int)
    M[u] = np.arange(1, len(u) + 1)
    return M[T[L]], len(u)


class Rim:
    def __init__(s, masks, pics, fill=0.0, line=(255, 255, 255), fine_=0.28, skip=None):
        s.M = masks
        s.A = pics
        s.fill = fill
        s.line = np.array(line, float)
        s.sig = fine_
        s.skip = skip or [None] * len(masks)  # line: colour directly around the letters; skip: pixels that must not be learned from

    def fit(s, Ws, whites=np.arange(1.5, 3.3, 0.1), show=False, depth=8.0):
        A = [a.astype(float) for a in s.A]
        D = []
        for m in s.M:
            d = edt(fine(m), int((max(Ws) + 4) * N)) / N
            D.append(np.where(d > 0, d - 0.5 / N, 0))
        top = [int(np.nonzero(m.max(1) > 0.5)[0][0]) + 2 for m in s.M]
        s.W = min(
            (sum(np.abs(down((d[: t * N] < W).astype(float)) - a[:t, :, 3] / 255).mean() for d, a, t in zip(D, A, top)), W) for W in Ws
        )[1]  # width: transparency above the letters, where no shadow lies
        s.F = [Field(m, s.W, d=d, fill=s.fill) for m, d in zip(s.M, D)]
        best = (1e9,)  # shadow: strength, shift, softness
        Q = [(down(f.U.astype(float)), a[..., 3] / 255) for f, a in zip(s.F, A)]
        for sg in (0.6, 0.9, 1.2, 1.6, 2.0):
            B = [S.blur(np.pad(u, 8), sg) for u, _ in Q]
            for dy in np.arange(2, 6.1, 0.5):
                for dx in (0, 0.5):
                    q = np.concatenate(
                        [
                            S.sample(b, *np.meshgrid(np.arange(u.shape[1]) + 8 - dx, np.arange(u.shape[0]) + 8 - dy))[u < 0.01]
                            for b, (u, _) in zip(B, Q)
                        ]
                    )
                    v = np.concatenate([a[u < 0.01] for u, a in Q])
                    k = (q * v).sum() / (q * q).sum()
                    best = min(best, (((k * q - v) ** 2).mean(), dy, dx, sg, k))
        s.shadow = best[1:]
        X = []
        C = []  # colours of the stroke
        for f, a, sk in zip(s.F, A, s.skip):
            e, nx, ny, d = (down(v) for v in (f.e, f.nx, f.ny, f.d))
            z = (d > max(whites) + 0.5) & (down(f.U.astype(float)) > 0.98) & (a[..., 3] > 200) & (True if sk is None else ~sk)
            X.append(np.stack([e[z], nx[z], ny[z]], 1))
            C.append(a[z][:, :3])
        s.X = np.concatenate(X)
        s.C = np.concatenate(C)
        s.E = np.arange(0, s.W + 6, 0.5)
        s.H = np.arange(16) * np.pi / 8
        T = np.zeros((len(s.E), 16, 3))
        for i, e in enumerate(s.E):
            for j, h in enumerate(s.H):
                fade = max(0.0, 1 - e / depth)
                r = lambda k: np.exp(
                    -0.5 * ((s.X[:, 0] - e) / (s.sig * k)) ** 2
                    - 0.5 * ((s.X[:, 1] - np.cos(h)) ** 2 + (s.X[:, 2] - np.sin(h)) ** 2) * (fade / (0.25 * k)) ** 2
                )
                k = 1
                w = r(k)
                while w.sum() < 2.5 and k < 7:
                    k *= 1.35
                    w = r(k)
                T[i, j] = (w[:, None] * s.C).sum(0) / w.sum() if w.sum() > 1e-9 else T[i - 1, j]
        s.T = T
        best = (1e9,)  # white line: as wide as in the pictures
        for w in whites:
            t = n = 0
            for f, a in zip(s.F, A):
                z = down((f.d > 1.2) & (f.d < 4.2) & f.U) > 0.999
                k = down(np.clip((w - f.d) * N + 0.5, 0, 1))[z][:, None]
                c = s.stroke(down(f.e)[z], down(f.nx)[z], down(f.ny)[z])
                t += np.abs(s.line * k + c * (1 - k) - a[z][:, :3]).sum()
                n += z.sum()
            best = min(best, (t / n, w))
        s.white = best[1]
        if show:
            print(
                "width %.2f white %.2f (error %.1f) shadow dy %.1f dx %.1f soft %.1f strength %.2f"
                % ((s.W, s.white, best[0]) + tuple(s.shadow)),
                "samples",
                len(s.X),
            )
        return s

    def stroke(s, e, nx, ny):
        p = np.clip(e / 0.5, 0, len(s.E) - 1.001)
        q = (np.arctan2(ny, nx) * 8 / np.pi) % 16
        i, j = p.astype(int), q.astype(int) % 16
        k = (j + 1) % 16
        u, v = (p - i)[..., None], (q - np.floor(q))[..., None]
        return (s.T[i, j] * (1 - u) + s.T[i + 1, j] * u) * (1 - v) + (s.T[i, k] * (1 - u) + s.T[i + 1, k] * u) * v

    def draw(s, m, pad=14):
        """picture of the mask m with all lines; the letters themselves have the colour of the inner line"""
        f = Field(m, s.W, pad=pad, fill=s.fill)
        u = f.U.astype(float)
        al = down(u)
        n = np.maximum(al, 1e-6)
        q = lambda v: down(v * u) / n
        c = s.stroke(q(f.e), q(f.nx), q(f.ny))
        w = q((f.d < s.white).astype(float))[..., None]
        rgb = c * (1 - w) + s.line * w
        al = al[..., None]
        dy, dx, sg, k = s.shadow
        q = al[..., 0]
        z = k * np.clip(S.sample(S.blur(q, sg), *np.meshgrid(np.arange(q.shape[1]) - dx, np.arange(q.shape[0]) - dy)), 0, 1)[..., None]
        A = al + z * (1 - al)
        o = np.where(A > 1e-3, rgb * al / np.maximum(A, 1e-6), 255.0)
        o = np.concatenate([o, A * 255], 2)
        return np.clip(np.round(o), 0, 255).astype(np.uint8)[pad:-pad, pad:-pad]


def over(a, b):
    """picture b on top of picture a"""
    a, b = a.astype(float), b.astype(float)
    p, q = a[..., 3:] / 255, b[..., 3:] / 255
    r = q + p * (1 - q)
    c = (b[..., :3] * q + a[..., :3] * p * (1 - q)) / np.maximum(r, 1e-6)
    return np.clip(np.round(np.concatenate([np.where(r > 0, c, a[..., :3]), r * 255], 2)), 0, 255).astype(np.uint8)
