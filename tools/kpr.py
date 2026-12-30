"""Reads the packed files of the game (LZ11) and the objects of its maps (XBIN/YAML)."""

import struct


def lz11(d):
    assert d[0] == 0x11
    n = int.from_bytes(d[1:4], "little")
    p = 4
    if n == 0:
        n = struct.unpack_from("<I", d, 4)[0]
        p = 8
    o = bytearray()
    while len(o) < n:
        fl = d[p]
        p += 1
        for b in range(7, -1, -1):
            if len(o) >= n:
                break
            if fl >> b & 1:
                t = d[p] >> 4
                if t == 0:
                    l = ((d[p] & 15) << 4 | d[p + 1] >> 4) + 0x11
                    q = (d[p + 1] & 15) << 8 | d[p + 2]
                    p += 3
                elif t == 1:
                    l = ((d[p] & 15) << 12 | d[p + 1] << 4 | d[p + 2] >> 4) + 0x111
                    q = (d[p + 2] & 15) << 8 | d[p + 3]
                    p += 4
                else:
                    l = t + 1
                    q = (d[p] & 15) << 8 | d[p + 1]
                    p += 2
                a = len(o) - q - 1
                if q >= l - 1:
                    o += o[a : a + l]
                else:
                    s_ = bytes(o[a:])
                    o += (s_ * (l // len(s_) + 1))[:l]  # overlapping copy repeats the last q+1 bytes
            else:
                o.append(d[p])
                p += 1
    return bytes(o[:n])


def load(path):
    d = open(path, "rb").read()
    return lz11(d) if d[0] == 0x11 else d


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def s(d, o):
    n = u32(d, o)
    return d[o + 4 : o + 4 + n].decode("utf-8", "replace")


def node(d, b, o):
    t = u32(d, b + o)
    if t == 1:
        return struct.unpack_from("<i", d, b + o + 4)[0]
    if t == 2:
        return round(struct.unpack_from("<f", d, b + o + 4)[0], 4)
    if t == 3:
        return bool(u32(d, b + o + 4))
    if t == 4:
        return s(d, b + u32(d, b + o + 4))
    if t == 5:
        return {s(d, b + u32(d, b + o + 8 + 8 * i)): node(d, b, u32(d, b + o + 12 + 8 * i)) for i in range(u32(d, b + o + 4))}
    if t == 6:
        return [node(d, b, u32(d, b + o + 8 + 4 * i)) for i in range(u32(d, b + o + 4))]
    return "?type%d" % t


def objects(d):
    """(section, offset, dict) for every object in a map"""
    r = []
    for sec in range(5, 9):
        o = u32(d, 0x14 + 4 * sec)
        n = u32(d, o)
        for i in range(n):
            b = u32(d, o + 4 + 4 * i)
            assert d[b : b + 4] == b"XBIN" and d[b + 16 : b + 20] == b"YAML", (sec, hex(b))
            r.append((sec, b, node(d, b, 24)))
    return r
