"""Reader for the game's 3DS model files (BCH): lists textures and decodes them to RGBA."""

import struct

from kpr import lz11

FMT = {
    0: ("RGBA8", 32),
    1: ("RGB8", 24),
    2: ("RGBA5551", 16),
    3: ("RGB565", 16),
    4: ("RGBA4", 16),
    5: ("LA8", 16),
    6: ("HILO8", 16),
    7: ("L8", 8),
    8: ("A8", 8),
    9: ("LA4", 8),
    10: ("L4", 4),
    11: ("A4", 4),
    12: ("ETC1", 4),
    13: ("ETC1A4", 8),
}
SEC = ("contents", "strings", "commands", "commands2", "raw", "rawtex", "rawvtx", "rawidx16", "rawidx8")


class Bch:
    def __init__(s, d):
        s.d = bytearray(lz11(d) if d[0] == 0x11 else d)
        assert s.d[:4] == b"BCH\0"
        u = lambda o: struct.unpack_from("<I", s.d, o)[0]
        s.main, s.strs, s.cmds, s.raw, s.ext, s.rel = [u(8 + 4 * i) for i in range(6)]
        s.lens = [u(0x20 + 4 * i) for i in range(6)]
        base = {0: s.main, 1: s.strs, 2: s.cmds, 3: s.cmds, 4: s.raw, 5: s.raw, 6: s.raw, 7: s.raw, 8: s.raw, 9: s.ext, 10: s.ext}
        s.R = {}
        s.kinds = {}
        for o in range(s.rel, s.rel + s.lens[5], 4):
            v = u(o)
            a = v & 0x1FFFFFF
            t = v >> 25 & 15
            src = v >> 29
            if t != 1:
                a *= 4
            p = base.get(src, s.main) + a
            s.R[p] = base.get(t, 0)
            s.kinds[(src, t)] = s.kinds.get((src, t), 0) + 1

    def u(s, o):
        return struct.unpack_from("<I", s.d, o)[0]

    def ptr(s, o):
        return s.u(o) + s.R[o] if o in s.R else None

    def st(s, p):
        e = s.d.index(0, p)
        return s.d[p:e].decode()

    def table(s, i):
        """entries of content list i (0 models, 1 materials, 3 textures, ...)"""
        o = s.main + 12 * i
        p, n = s.ptr(o), s.u(o + 4)
        return [s.ptr(p + 4 * k) for k in range(n)] if p else []

    def cmdlist(s, p, n):
        """GPU commands -> {register: value}"""
        r = {}
        at = {}
        o = p
        e = p + 4 * n
        while o + 8 <= e:
            v, h = s.u(o), s.u(o + 4)
            reg = h & 0xFFFF
            cnt = h >> 20 & 0x7FF
            seq = h >> 31
            r[reg] = v
            at[reg] = o
            o += 8
            for k in range(cnt):
                q = reg + (k + 1 if seq else 0)
                r[q] = s.u(o)
                at[q] = o
                o += 4
            if (o - p) % 8:
                o += 4
        return r, at

    def textures(s):
        R = []
        for t in s.table(3):
            c, n = s.ptr(t), s.u(t + 4)
            r, at = s.cmdlist(c, n)
            reg = 0x82
            h, w = r[reg] & 0x7FF, r[reg] >> 16 & 0x7FF
            a = at[reg + 3]
            data = s.u(a) + s.R.get(a, s.raw)
            f = s.d[t + 0x18]
            mip = s.d[t + 0x19]
            R.append(dict(name=s.st(s.ptr(t + 0x1C)), w=w, h=h, fmt=f, mips=mip, off=data, size=w * h * FMT[f][1] // 8))
        return R


def morton(i):
    return (i & 1) | (i >> 1 & 2) | (i >> 2 & 4), (i >> 1 & 1) | (i >> 2 & 2) | (i >> 3 & 4)


MOD = ((2, 8), (5, 17), (9, 29), (13, 42), (18, 60), (24, 80), (33, 106), (47, 183))


def etcblock(v):
    """8 bytes (as little-endian number) -> 16 colours, index x*4+y"""
    flip = v >> 32 & 1
    diff = v >> 33 & 1
    t2 = v >> 34 & 7
    t1 = v >> 37 & 7
    if diff:
        r = [v >> 59 & 31, v >> 51 & 31, v >> 43 & 31]
        d = [v >> 56 & 7, v >> 48 & 7, v >> 40 & 7]
        d = [x - 8 if x & 4 else x for x in d]
        b = [(x + y) & 31 for x, y in zip(r, d)]
        c1 = [x << 3 | x >> 2 for x in r]
        c2 = [x << 3 | x >> 2 for x in b]
    else:
        c1 = [(v >> k & 15) * 17 for k in (60, 52, 44)]
        c2 = [(v >> k & 15) * 17 for k in (56, 48, 40)]
    o = []
    for x in range(4):
        for y in range(4):
            i = x * 4 + y
            second = (y >= 2) if flip else (x >= 2)
            c = c2 if second else c1
            m = MOD[t2 if second else t1][v >> i & 1]
            m = -m if v >> (16 + i) & 1 else m
            o.append(tuple(max(0, min(255, q + m)) for q in c))
    return o


def decode(d, off, w, h, f):
    """-> rows of (r,g,b,a), top row first in memory order"""
    P = [[None] * w for _ in range(h)]
    bpp = FMT[f][1]
    p = off
    if f in (12, 13):
        for ty in range(0, h, 8):
            for tx in range(0, w, 8):
                for k in range(4):
                    bx, by = tx + (k & 1) * 4, ty + (k >> 1) * 4
                    al = None
                    if f == 13:
                        al = int.from_bytes(d[p : p + 8], "little")
                        p += 8
                    c = etcblock(int.from_bytes(d[p : p + 8], "little"))
                    p += 8
                    for x in range(4):
                        for y in range(4):
                            P[by + y][bx + x] = c[x * 4 + y] + ((al >> 4 * (x * 4 + y) & 15) * 17 if al is not None else 255,)
        return P
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            for i in range(64):
                x, y = morton(i)
                n = i * bpp // 8
                q = p + n
                if f == 0:
                    a, b, g, r = d[q : q + 4]
                elif f == 1:
                    b, g, r = d[q : q + 3]
                    a = 255
                elif f == 2:
                    v = d[q] | d[q + 1] << 8
                    r, g, b = [(v >> k & 31) * 255 // 31 for k in (11, 6, 1)]
                    a = (v & 1) * 255
                elif f == 3:
                    v = d[q] | d[q + 1] << 8
                    r, g, b = (v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31
                    a = 255
                elif f == 4:
                    v = d[q] | d[q + 1] << 8
                    r, g, b, a = [(v >> k & 15) * 17 for k in (12, 8, 4, 0)]
                elif f == 5:
                    a = d[q]
                    r = g = b = d[q + 1]
                elif f == 6:
                    g = d[q]
                    r = d[q + 1]
                    b = 0
                    a = 255
                elif f == 7:
                    r = g = b = d[q]
                    a = 255
                elif f == 8:
                    r = g = b = 255
                    a = d[q]
                elif f == 9:
                    a = (d[q] & 15) * 17
                    r = g = b = (d[q] >> 4) * 17
                else:
                    v = (d[q] >> (4 if i & 1 else 0) & 15) * 17
                    if f == 10:
                        r = g = b = v
                        a = 255
                    else:
                        r = g = b = 255
                        a = v
                P[ty + y][tx + x] = (r, g, b, a)
            p += 8 * bpp
    return P
