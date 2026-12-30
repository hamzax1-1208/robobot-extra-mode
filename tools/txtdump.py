"""Dump the texts of one language folder: one line per text, control codes as {..}."""

import glob
import os

import msbt


def show(b):
    """text bytes -> readable string; control codes 0e group type size data -> {g.t:hex}, 0f -> {/g.t}"""
    u = [int.from_bytes(b[i : i + 2], "little") for i in range(0, len(b), 2)]
    o = ""
    i = 0
    while i < len(u):
        c = u[i]
        if c == 0x0E:
            g, t, z = u[i + 1 : i + 4]
            d = b[2 * (i + 4) : 2 * (i + 4) + z]
            o += "{%d.%d%s}" % (g, t, ":" + d.hex() if z else "")
            i += 4 + z // 2
            assert z % 2 == 0, (z,)
        elif c == 0x0F:
            g, t = u[i + 1 : i + 3]
            o += "{/%d.%d}" % (g, t)
            i += 3
        elif c == 0:
            i += 1
            assert i == len(u), "text after the end"
        else:
            o += chr(c)
            i += 1
    return o


def folder(l):
    r = {}
    for f in sorted(glob.glob("msg/%s/*.msbt" % l)):
        q = msbt.parse(open(f, "rb").read())
        r[os.path.basename(f)[:-5]] = {n: show(q["text"][i]) for n, i in sorted(msbt.labels(q).items(), key=lambda x: x[1])}
    return r
