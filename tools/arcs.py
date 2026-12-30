"""Lettering on an arc: the centre is (cx, cy), text line = radius. flat(a, c, r0, h, w) -> straight picture (row 0 =
radius r0+h.. top) ; bent(m, c, r0, h, w) -> back.
fitcircle(m) finds the circle on which the letters stand (sharpest upper and lower edges after straightening)."""

import numpy as np

import style as S


def flat(a, c, top, h, w, up=1):
    """straight picture h x w: its middle column is the vertical through the centre; row 0 lies `top` pixels from the
    centre; up=1: arch, -1: hanging arch"""
    cx, cy = c
    y, x = np.mgrid[0:h, 0:w].astype(float)
    r = top - up * (y + 0.5)
    t = (x + 0.5 - w / 2) / (top - up * h / 2)
    X = cx + r * np.sin(t)
    Y = cy - up * r * np.cos(t)
    return S.sample(a.astype(float), X - 0.5, Y - 0.5)


def coords(c, top, h, shape, w, up=1):
    """for every pixel of the bent picture: its column and row in the straight one"""
    cx, cy = c
    y, x = np.mgrid[0 : shape[0], 0 : shape[1]].astype(float)
    dx, dy = x + 0.5 - cx, up * (cy - (y + 0.5))
    r = np.hypot(dx, dy)
    t = np.arctan2(dx, dy)
    return t * (top - up * h / 2) + w / 2, up * (top - r)


def bent(m, c, top, h, shape, up=1, n=4):
    """straight mask (h x w) -> bent picture of the given shape, edges anti-aliased"""
    H, W = shape
    w = m.shape[1]
    cx, cy = c
    y, x = np.mgrid[0 : H * n, 0 : W * n].astype(float)
    x = (x + 0.5) / n
    y = (y + 0.5) / n
    dx, dy = x - cx, up * (cy - y)
    r = np.hypot(dx, dy)
    t = np.arctan2(dx, dy)
    return S.sample(m, t * (top - up * h / 2) + w / 2 - 0.5, up * (top - r) - 0.5).reshape(H, n, W, n).mean((1, 3))


def fitcircle(m, rads, cxs, up=1, h=None):
    """rads: radii of the upper letter edge to try, cxs: centres; the arch touches the top of the letters at the middle"""
    best = (-1,)
    ys = np.nonzero(m.max(1) > 0.5)[0]
    h = h or m.shape[0] + 10
    for R in rads:
        for cx in cxs:
            y0 = (ys[0] - 4) if up > 0 else (ys[-1] + 5)
            c = (cx, y0 + up * R)
            f = flat(m, c, R, h, m.shape[1] + 30, up)
            p = f.sum(1)
            s = (np.diff(p) ** 2).sum()
            if s > best[0]:
                best = (s, R, cx, c)
    return best
