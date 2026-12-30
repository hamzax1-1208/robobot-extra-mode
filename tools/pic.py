"""Pictures of the 2D layouts (.bclim) as numpy arrays: dec(bytes) -> (h,w,4) uint8 ; enc(old bytes, array) -> new bytes
(same size and format, also ETC1/ETC1A4)"""

import numpy as np

import bch
import clim

RGBA8, RGB8, RGBA5551, RGB565, RGBA4, LA8, HILO8, L8, A8, LA4, L4, A4, ETC1, ETC1A4 = range(14)
_M = np.array([bch.morton(i) for i in range(64)])  # i -> x,y inside an 8x8 tile


def _order(W, H):
    """stored pixel number -> x,y"""
    ty, tx = np.mgrid[0 : H // 8, 0 : W // 8]
    x = (tx.reshape(-1, 1) * 8 + _M[:, 0]).reshape(-1)
    y = (ty.reshape(-1, 1) * 8 + _M[:, 1]).reshape(-1)
    return x, y


def _blocks(W, H):
    """stored 4x4 block number -> x,y of its corner"""
    ty, tx = np.mgrid[0 : H // 8, 0 : W // 8]
    k = np.arange(4)
    return (tx.reshape(-1, 1) * 8 + (k & 1) * 4).reshape(-1), (ty.reshape(-1, 1) * 8 + (k >> 1) * 4).reshape(-1)


MOD = np.array(bch.MOD)
PX, PY = np.repeat(np.arange(4), 4), np.tile(np.arange(4), 4)  # pixel number in a block: x*4+y


def raw(d, W, H, f):
    out = np.zeros((H, W, 4), np.uint8)
    n = W * H * bch.FMT[f][1] // 8
    b = np.frombuffer(d[:n], np.uint8)
    if f in (ETC1, ETC1A4):
        X, Y = _blocks(W, H)
        q = np.frombuffer(d[:n], "<u8")
        if f == ETC1A4:
            al, q = q[0::2], q[1::2]
        v = q[:, None]
        g = lambda s, m: (q >> np.uint64(s)).astype(np.int64) & m
        flip, diff = g(32, 1) == 1, g(33, 1) == 1
        t2, t1 = g(34, 7), g(37, 7)
        hi = np.stack([g(59, 31), g(51, 31), g(43, 31)], 1)
        dl = np.stack([g(56, 7), g(48, 7), g(40, 7)], 1)
        dl = np.where(dl > 3, dl - 8, dl)
        lo = (hi + dl) & 31
        a1 = np.stack([g(60, 15), g(52, 15), g(44, 15)], 1) * 17
        a2 = np.stack([g(56, 15), g(48, 15), g(40, 15)], 1) * 17
        c1 = np.where(diff[:, None], hi << 3 | hi >> 2, a1)
        c2 = np.where(diff[:, None], lo << 3 | lo >> 2, a2)
        for i in range(16):
            x, y = PX[i], PY[i]
            sec = np.where(flip, y >= 2, x >= 2)
            m = MOD[np.where(sec, t2, t1), g(i, 1)]
            m = np.where(g(16 + i, 1) == 1, -m, m)
            c = np.where(sec[:, None], c2, c1) + m[:, None]
            out[Y + y, X + x, :3] = np.clip(c, 0, 255)
            out[Y + y, X + x, 3] = ((al >> np.uint64(4 * i)).astype(np.int64) & 15) * 17 if f == ETC1A4 else 255
        return out
    X, Y = _order(W, H)
    if f == RGBA8:
        p = b.reshape(-1, 4)[:, ::-1]
    elif f in (L4, A4):
        v = np.empty(W * H, np.uint8)
        v[0::2] = (b & 15) * 17
        v[1::2] = (b >> 4) * 17
        o = np.full(W * H, 255, np.uint8)
        p = np.stack([v, v, v, o] if f == L4 else [o, o, o, v], 1)
    elif f in (L8, A8):
        o = np.full(W * H, 255, np.uint8)
        p = np.stack([b, b, b, o] if f == L8 else [o, o, o, b], 1)
    elif f == LA4:
        a, l = (b & 15) * 17, (b >> 4) * 17
        p = np.stack([l, l, l, a], 1)
    elif f == LA8:
        q = b.reshape(-1, 2)
        p = np.stack([q[:, 1], q[:, 1], q[:, 1], q[:, 0]], 1)
    else:
        v = np.frombuffer(d[:n], "<u2").astype(np.int64)
        if f == RGB565:
            p = np.stack([(v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31, v * 0 + 255], 1)
        elif f == RGBA4:
            p = np.stack([(v >> 12) * 17, (v >> 8 & 15) * 17, (v >> 4 & 15) * 17, (v & 15) * 17], 1)
        elif f == RGBA5551:
            p = np.stack([(v >> 11) * 255 // 31, (v >> 6 & 31) * 255 // 31, (v >> 1 & 31) * 255 // 31, (v & 1) * 255], 1)
        else:
            raise ValueError(f)
    out[Y, X] = p
    return out


def _etc(rgb, weight):
    """rgb (n,16,3) floats, weight (n,16) -> (n,) uint64: best of both halvings, both colour modes, 8 tables, base
    colours around the average"""
    n = len(rgb)
    best = np.full(n, np.inf)
    code = np.zeros(n, np.uint64)
    w = weight + 1e-3
    L = np.array([0.299, 0.587, 0.114])
    S = np.stack([np.stack([MOD[:, 0], MOD[:, 1], -MOD[:, 0], -MOD[:, 1]], 1)])[0]  # table -> 4 steps; index bits: 0:+a 1:+b 2:-a 3:-b

    def half(px, ww, levels):
        """best base (levels: 16 or 32 steps) for 8 pixels -> error, base, table, choice; tries the average and its neighbours"""
        av = (px * ww[..., None]).sum(1) / ww.sum(1)[:, None]
        k = (levels - 1) / 255
        b0 = np.clip(np.round(av * k), 0, levels - 1)
        E = np.full(n, np.inf)
        B = np.zeros((n, 3))
        T = np.zeros(n, int)
        C = np.zeros((n, 8), int)
        lum = np.stack([np.full(3, d) for d in (0, -1, 1, -2, 2)])
        one = np.concatenate([np.eye(3), -np.eye(3)])
        for d in np.concatenate([lum, one]):
            b = np.clip(b0 + d, 0, levels - 1).astype(int)
            c = b * 17 if levels == 16 else b << 3 | b >> 2
            for t in range(8):
                q = np.clip(c[:, None, None, :] + S[t][None, None, :, None], 0, 255)
                e = (((q - px[:, :, None, :]) ** 2) * L).sum(3) * ww[:, :, None]
                ch = e.argmin(2)
                s = np.take_along_axis(e, ch[..., None], 2)[..., 0].sum(1)
                m = s < E
                E[m] = s[m]
                B[m] = b[m]
                T[m] = t
                C[m] = ch[m]
        return E, B.astype(int), T, C

    for flip in (0, 1):
        sec = (PY >= 2) if flip else (PX >= 2)
        I1, I2 = np.where(~sec)[0], np.where(sec)[0]
        for diff in (1, 0):
            lv = 32 if diff else 16
            e1, b1, t1, c1 = half(rgb[:, I1], w[:, I1], lv)
            e2, b2, t2, c2 = half(rgb[:, I2], w[:, I2], lv)
            e = e1 + e2
            if diff:
                dd = b2 - b1
                e = np.where(((dd < -4) | (dd > 3)).any(1), np.inf, e)
            v = np.zeros(n, np.uint64)
            u = lambda a, s: a.astype(np.uint64) << np.uint64(s)
            if diff:
                v |= u(b1[:, 0], 59) | u(dd[:, 0] & 7, 56) | u(b1[:, 1], 51) | u(dd[:, 1] & 7, 48) | u(b1[:, 2], 43) | u(dd[:, 2] & 7, 40)
            else:
                v |= u(b1[:, 0], 60) | u(b2[:, 0], 56) | u(b1[:, 1], 52) | u(b2[:, 1], 48) | u(b1[:, 2], 44) | u(b2[:, 2], 40)
            v |= u(t1, 37) | u(t2, 34) | np.uint64(diff << 33 | flip << 32)
            for I, c in ((I1, c1), (I2, c2)):
                for j, i in enumerate(I):
                    v |= u(c[:, j] & 1, i) | u(c[:, j] >> 1, 16 + i)
            m = e < best
            best[m] = e[m]
            code[m] = v[m]
    return code


def pack(a, f):
    """whole stored picture (H,W,4) -> bytes"""
    H, W = a.shape[:2]
    a = a.astype(np.int64)
    if f in (ETC1, ETC1A4):
        X, Y = _blocks(W, H)
        B = np.stack([a[Y + PY[i], X + PX[i]] for i in range(16)], 1)
        al = B[..., 3] if f == ETC1A4 else np.full(B.shape[:2], 255)
        # colours behind fully transparent pixels do not matter: they only follow the visible ones
        c = _etc(B[..., :3].astype(float), al / 255.0)
        if f == ETC1:
            return c.astype("<u8").tobytes()
        A = np.zeros(len(c), np.uint64)
        for i in range(16):
            A |= ((al[:, i] + 8) // 17).astype(np.uint64) << np.uint64(4 * i)
        return np.stack([A, c], 1).astype("<u8").tobytes()
    X, Y = _order(W, H)
    p = a[Y, X]
    r, g, b, A = p.T
    q = lambda v, n: (v * n + 127) // 255
    if f == RGBA8:
        return p[:, ::-1].astype(np.uint8).tobytes()
    if f == L8:
        return r.astype(np.uint8).tobytes()
    if f == A8:
        return A.astype(np.uint8).tobytes()
    if f == LA8:
        return np.stack([A, r], 1).astype(np.uint8).tobytes()
    if f == LA4:
        return (q(r, 15) << 4 | q(A, 15)).astype(np.uint8).tobytes()
    if f in (L4, A4):
        v = q(r if f == L4 else A, 15)
        return (v[0::2] | v[1::2] << 4).astype(np.uint8).tobytes()
    if f == RGB565:
        v = q(r, 31) << 11 | q(g, 63) << 5 | q(b, 31)
    elif f == RGBA4:
        v = q(r, 15) << 12 | q(g, 15) << 8 | q(b, 15) << 4 | q(A, 15)
    elif f == RGBA5551:
        v = q(r, 31) << 11 | q(g, 31) << 6 | q(b, 31) << 1 | (A > 127)
    else:
        raise ValueError(f)
    return v.astype("<u2").tobytes()


def dec(v):
    w, h, f, W, H = clim.info(v)
    return raw(v, W, H, f)[:h, :w].copy()


def enc(v, a):
    """a new picture in the place of v; the unused margin keeps its old content"""
    w, h, f, W, H = clim.info(v)
    assert a.shape == (h, w, 4), (a.shape, w, h)
    full = raw(v, W, H, f)
    full[:h, :w] = a
    b = pack(full, f)
    n = W * H * bch.FMT[f][1] // 8
    assert len(b) == n
    return b + v[n:]


def over(a, bg=(96, 96, 112)):
    """on a plain background, for looking at it"""
    a = np.asarray(a, float)
    k = a[..., 3:] / 255
    return np.concatenate([a[..., :3] * k + np.array(bg) * (1 - k), np.full(a.shape[:2] + (1,), 255.0)], 2).astype(np.uint8)
