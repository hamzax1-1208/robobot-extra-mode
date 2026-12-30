"""Serif letters of the 3D Rumble messages (MelonStep/MainUpLang), one typeface in all of them. letters(kind) ->
{(character, language): mask}; kinds Ready, Go, TimeUp, Win"""

import numpy as np

import rim
import style as S
import trbank as T

F = "MelonStep/MainUpLang"
ramp = T.ramp
WORDS = {
    "Ready": {
        "ENG": "READY?",
        "EU_FRA": "PRÊTS?",
        "EU_GER": "FERTIG?",
        "EU_ITA": "PRONTI...",
        "EU_SPA": "¿LISTOS?",
        "US_FRA": "PRÊT?",
        "-": "READY",
    },
    "Go": {"ENG": "FIGHT!", "EU_GER": "LOS!", "EU_ITA": "VIA!", "EU_SPA": "¡YA!", "US_SPA": "¡AHORA!", "-": "GO!", "EU_FRA": "C'ESTPARTI!"},
    "TimeUp": {
        "ENG": "TIME'SUP",
        "EU_FRA": "TEMPSÉCOULÉ",
        "EU_GER": "ZEITABGELAUFEN!",
        "EU_ITA": "TEMPOSCADUTO",
        "EU_SPA": "¡SEACABÓ!",
        "-": "TIMEUP!",
    },
    "Over": {"ENG": "GAMEOVER", "EU_FRA": "PARTIETERMINÉE", "EU_SPA": "FINDELAPARTIDA", "US_SPA": "FINDELJUEGO"},
    "Win": {
        "EU_FRA": "VICTOIRE!",
        "EU_GER": "GEWONNEN!",
        "EU_ITA": "VITTORIA!",
        "EU_SPA": "¡VICTORIA!",
        "US_FRA": "VICTOIRE!",
        "-": "WIN!",
    },
}
PIC = {"Ready": "ReadyMain", "Go": "GoMain", "TimeUp": "TimeUpText", "Win": "WinText", "Over": "GameOver"}


def pic_(kind, l):
    a = T.arr(F, PIC[kind], l)
    return np.dstack([a, T.arr(F, "GoMask", l)[..., 3]]) if kind == "Go" else a


def mask(kind, a):
    """gold letters inside their dark (Go: dark red) outline"""
    a = a.astype(float)
    r, g, b, al = [a[..., i] for i in range(4)]
    if kind == "Ready":
        m = ramp(r, 70, 200) * (al > 0)
        return T.solid(m, 5, 3)
    if kind == "Go":  # parts that are bright and transparent in GoMask, not at the outer edge; soft edge towards the dark red line
        near = lambda q, f: f(
            [
                np.pad(q, 1, constant_values=False)[1 + y : 1 + y + q.shape[0], 1 + x : 1 + x + q.shape[1]]
                for y in (-1, 0, 1)
                for x in (-1, 0, 1)
            ],
            0,
        )
        c = (ramp(g, 60, 104) > 0.5) & (b <= g + 7) & (al > 200)
        L, n = S.parts(c.astype(float))
        out = near(al < 200, np.max)
        k = np.zeros(c.shape, bool)
        for i in range(1, n + 1):
            z = L == i
            if z.sum() >= 25 and not out[z].any() and np.percentile(a[..., 4][z], 20) < 244:
                k |= z
        deep = near(k, np.min)
        return np.where(deep, 1, np.where(near(k, np.max) & (b <= g + 7) & (r - g < 105), ramp(g, 30, 185), 0))
    near = lambda q, n=1: np.max(
        [np.pad(q, n)[n + y : n + y + q.shape[0], n + x : n + x + q.shape[1]] for y in range(-n, n + 1) for x in range(-n, n + 1)], 0
    )
    if kind == "TimeUp":  # cream rings around holes: weak colour
        m = ramp(r, 70, 190) * (al > 200)
        dark = np.clip((110 - r) / 40, 0, 1)
        m = T.solid(T.inner(m, dark), 6, 3)
        L, n = S.parts(m)
        sat = (r - b) / np.maximum(r, 1)
        k = np.zeros(m.shape, bool)
        for i in range(1, n + 1):
            z = L == i
            if z.sum() >= 10 and np.percentile(sat[z], 75) > 0.45:
                k |= z
        return np.where(near(k), m, 0)
    if kind == "Over":  # orange letters on blue stone (its sparkles have more blue than red)
        m = ramp(r, 100, 200) * (r > b + 8) * (al > 250)
        L, n = S.parts(m)
        k = np.zeros(m.shape, bool)
        for i in range(1, n + 1):
            z = L == i
            if z.sum() >= 10:
                k |= z
        return np.where(near(k), m, 0)
    m = ramp(g, 150, 205) * (al > 200)
    hard = m > 0.5
    L, n = rim.parts(~hard)  # Win: closed bright yellow border, gold inside; holes of the letters have dark pixels
    for i in range(1, n + 1):
        z = L == i
        if not (z[0].any() or z[-1].any()) and np.percentile(r[z], 10) >= 165 and np.median(g[z] / r[z]) > 0.6:
            m[z] = 1
            hard |= z
    L, n = S.parts(hard.astype(float))
    k = np.zeros(hard.shape, bool)
    for i in range(1, n + 1):
        z = L == i
        if z.sum() >= 9 and np.ptp(np.nonzero(z)[0]) >= 2:
            k |= z
    return np.where(near(~k) < 0.5, 1, np.where(near(k), m, 0))
