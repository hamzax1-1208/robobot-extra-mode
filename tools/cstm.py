"""Reads the header of the game's music files (BCSTM): info(data) -> dict"""

import struct


def info(d):
    assert d[:4] == b"CSTM" and d[4:6] == b"\xff\xfe", d[:8]
    hs, ver, size, n = struct.unpack_from("<HIIH", d, 6)
    sec = {}
    for i in range(n):
        t, _, o, s = struct.unpack_from("<HHII", d, 0x14 + 12 * i)
        sec[t] = (o, s)
    I = sec[0x4000][0]
    assert d[I : I + 4] == b"INFO"
    b = I + 8
    r = [struct.unpack_from("<HHi", d, b + 8 * i) for i in range(3)]
    s = b + r[0][2]
    codec, loop, ch, reg = d[s : s + 4]
    v = struct.unpack_from("<12I", d, s + 4)
    k = ("rate", "start", "end", "blocks", "bsize", "bsamp", "lsize", "lsamp", "lpad", "seeksize", "seekint")
    out = dict(zip(k, v))
    out.update(
        codec=codec,
        loop=loop,
        ch=ch,
        reg=reg,
        ver=hex(ver),
        size=size,
        sec=sec,
        refs=r,
        sinfo=s,
        dataref=struct.unpack_from("<HHi", d, s + 4 + 44),
        raw=v,
    )
    return out
