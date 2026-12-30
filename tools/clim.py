"""Pictures inside the game's 2D layouts (.bclim): size, format, decode"""

import struct

import bch

TO = {
    0: 7,
    1: 8,
    2: 9,
    3: 5,
    4: 6,
    5: 3,
    6: 1,
    7: 2,
    8: 4,
    9: 0,
    10: 12,
    11: 13,
    12: 10,
    13: 11,
}  # bclim format number -> texture format number in bch.py


def p2(n):
    k = 8
    while k < n:
        k *= 2
    return k


def info(v):
    """-> width, height, format (as in bch.FMT), stored width, stored height"""
    assert v[-0x28:-0x24] == b"CLIM"
    w, h, f = struct.unpack_from("<HHI", v, len(v) - 0xC)
    return w, h, TO[f], p2(w), p2(h)


def decode(v):
    w, h, f, W, H = info(v)
    assert len(v) - 0x28 >= W * H * bch.FMT[f][1] // 8, (w, h, f, len(v))
    return [r[:w] for r in bch.decode(v, 0, W, H, f)[:h]]
