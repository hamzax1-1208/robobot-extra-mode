"""Reader/writer for the game's small data trees (XBIN+YAML). parse(bytes) -> value (dict/list/int/float/bool/str);
build(value) -> bytes; show(value)."""

import struct


class F(float):
    """a float that keeps its four bytes"""

    def __new__(c, raw):
        v = float.__new__(c, struct.unpack("<f", raw)[0])
        v.raw = raw
        return v


u = lambda b, o: struct.unpack_from("<I", b, o)[0]


def st(b, o):
    n = u(b, o)
    return b[o + 4 : o + 4 + n].decode("utf-8")


def node(b, o):
    t = u(b, o)
    if t == 1:
        return struct.unpack_from("<i", b, o + 4)[0]
    if t == 2:
        return F(b[o + 4 : o + 8])
    if t == 3:
        return bool(u(b, o + 4))
    if t == 4:
        return st(b, u(b, o + 4))
    if t == 5:
        return {st(b, u(b, o + 8 + 8 * i)): node(b, u(b, o + 12 + 8 * i)) for i in range(u(b, o + 4))}
    if t == 6:
        return [node(b, u(b, o + 8 + 4 * i)) for i in range(u(b, o + 4))]
    raise ValueError((hex(o), t))


def parse(b):
    assert b[:4] == b"XBIN" and b[16:20] == b"YAML" and u(b, 8) == len(b)
    return node(b, 24)


def build(v, head=b"XBIN4\x12\x02\x00", code=0xFDE9, ver=2):
    out = bytearray()
    fix = []  # every string is stored on its own, in the order of use

    def ref(s):
        fix.append((len(out), s))
        out.extend(bytes(4))

    def put(x):
        a = len(out) + 24
        if isinstance(x, bool):
            out.extend(struct.pack("<2I", 3, x))
        elif isinstance(x, int):
            out.extend(struct.pack("<Ii", 1, x))
        elif isinstance(x, float):
            out.extend(struct.pack("<I", 2) + (x.raw if isinstance(x, F) else struct.pack("<f", x)))
        elif isinstance(x, str):
            out.extend(struct.pack("<I", 4))
            ref(x)
        elif isinstance(x, dict):
            out.extend(struct.pack("<2I", 5, len(x)))
            p = []
            for k in x:
                ref(k)
                p.append(len(out))
                out.extend(bytes(4))
            for q, k in zip(p, x):
                struct.pack_into("<I", out, q, put(x[k]))
        elif isinstance(x, list):
            out.extend(struct.pack("<2I", 6, len(x)))
            p = len(out)
            out.extend(bytes(4 * len(x)))
            for i, y in enumerate(x):
                struct.pack_into("<I", out, p + 4 * i, put(y))
        else:
            raise TypeError(type(x))
        return a

    put(v)
    for o, s in fix:
        out.extend(bytes(-len(out) % 4))
        struct.pack_into("<I", out, o, len(out) + 24)
        e = s.encode("utf-8")
        out.extend(struct.pack("<I", len(e)) + e + bytes(4))
    return head + struct.pack("<2I", 24 + len(out), code) + b"YAML" + struct.pack("<I", ver) + bytes(out)


def show(v, d=0):
    p = "  " * d
    for k, x in v.items() if isinstance(v, dict) else [("-", x) for x in v]:
        k = k + (":" if isinstance(v, dict) else "")
        if isinstance(x, (dict, list)):
            print(p + k)
            show(x, d + 1)
        else:
            print(p + k, repr(x))
