"""Letter shapes cut out of the official language versions, one bank per style: {character: Glyph}. Text of each version
as it stands in the picture."""

import numpy as np

import langpics
import pic
import style as S

_V = {}


def V(fam, p):
    if fam not in _V:
        _V[fam] = langpics.versions("lyt/" + fam)
    return _V[fam][p]


def arr(fam, p, l):
    return pic.dec(V(fam, p)[l])


ramp = lambda v, a, b: np.clip((v.astype(float) - a) / (b - a), 0, 1)


def light(a, ch=1, lo=122, hi=178, alpha=True):
    """bright letters on a darker border: how bright is colour channel ch"""
    m = ramp(a[..., ch], lo, hi)
    return m * (a[..., 3] / 255.0) if alpha and a.shape[2] == 4 else m


def outside(w, t=0.5):
    """pixels that can be reached from the border of the picture through pixels with w<t"""
    h, W = w.shape
    o = np.zeros((h + 2, W + 2), bool)
    o[0] = o[-1] = 1
    o[:, 0] = o[:, -1] = 1
    f = np.pad(w < t, 1, constant_values=True)
    while 1:
        n = o.copy()
        n[1:] |= o[:-1]
        n[:-1] |= o[1:]
        n[:, 1:] |= o[:, :-1]
        n[:, :-1] |= o[:, 1:]
        n &= f
        if (n == o).all():
            return o[1:-1, 1:-1]
        o = n


def cutall(masks, texts, verbose=True, **opt):
    """{language: mask},{language: text} -> {language: {character: Glyph}}"""
    B = {}
    for l, t in texts.items():
        try:
            B[l] = S.letters(masks[l], t, **opt.get(l, {}))
        except ValueError as e:
            if verbose:
                print("  ", l, e)
    return B


def inner(m, dark, t=0.5):
    """keep of m only what is enclosed by an outline: parts that can be reached from the border of the picture through
    pixels that are not dark are removed. dark = how dark (0..1) a pixel is"""
    o = outside(dark, t)
    p = np.pad(o, 1)
    q = o.copy()
    for a in (0, 1, 2):
        for b in (0, 1, 2):
            q |= p[a : a + o.shape[0], b : b + o.shape[1]] & (m < 0.5)
    return np.where(q, 0, m)


def rowtop(v, ok, q=90, least=6):
    """typical bright value of every row (percentile q of the pixels where ok), rows without letters: nan"""
    return np.array([np.percentile(v[y][ok[y]], q) if ok[y].sum() >= least else np.nan for y in range(v.shape[0])])


def solid(m, least=8, high=3, t=0.5):
    """remove specks: connected parts with fewer than `least` pixels or less than `high` rows"""
    L, n = S.parts(m, t)
    bad = np.zeros(m.shape, bool)
    for i in range(1, n + 1):
        y, x = np.nonzero(L == i)
        if len(y) < least or y.max() - y.min() + 1 < high:
            bad |= L == i
    near = np.pad(L * ~bad > 0, 1)
    g = sum(near[a : a + m.shape[0], b : b + m.shape[1]] for a in (0, 1, 2) for b in (0, 1, 2)) > 0
    return np.where(g, m, 0)
