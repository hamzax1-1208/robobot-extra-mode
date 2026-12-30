"""How wide is a text in a box of the game? width(text, font, letter size x, spacing) in screen pixels, like the game's
own layout program does it (letter width * size / the font's normal width, spacing only BETWEEN the letters: seen in the
game with a text of 234.3 in a box of 236 and spacing -2, which broke)."""

import functools
import re

import turkish as T


@functools.lru_cache(None)
def font(n):
    return T.Width(n)


def width(t, f, sx, sp, W=None):
    W = W or font(f.replace(".bcfnt", ""))
    z = 100
    out = []
    k = sx / W.f.width
    for l in t.replace("{0.4}", "\n").split("\n"):
        w = 0
        n = 0
        for p in re.split(r"(\{[^}]*\})", l):
            m = T.SIZE.fullmatch(p)
            if m:
                z = int(m[1])
            elif p[:1] == "{":
                if p[1:-1] not in T.trcode.COL.values():
                    w += W.f.cellw * z / 100 * k
                    n += 1
            else:
                w += sum(W.ch(c) * z / 100 * k for c in p)
                n += len(p)
        out.append(w + sp * max(n - 1, 0))
    return max(out)
