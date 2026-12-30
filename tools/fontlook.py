"""The pictures of single letters in the fonts of the game (.bcfnt)."""

import bcfnt
import pic
from kpr import lz11


def load(n, d="font/ALL"):
    return bcfnt.Font(lz11(open("%s/%s.bcfnt.cmp" % (d, n), "rb").read()))


def sheets(f):
    z = f.sheetsize
    return [pic.raw(f.b[f.psheet + i * z : f.psheet + (i + 1) * z], f.sw, f.sh, f.fmt) for i in range(f.nsheet)]


def cell(f, g):
    per = f.cols * f.rows
    k = g % per
    return g // per, (k // f.cols) * (f.cellh + 1) + 1, (k % f.cols) * (f.cellw + 1) + 1


def glyph(f, g):
    if not hasattr(f, "S"):
        f.S = sheets(f)
    s, y, x = cell(f, g)
    return f.S[s][y : y + f.cellh, x : x + f.cellw]
