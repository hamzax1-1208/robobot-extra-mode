"""Reader/writer for fdg/Archive.dat: which resource files are loaded for what.
parse(bytes) -> {'N':[(name,[child nodes],[file numbers])],'F':[file names],'A':[node order]}; build(dict) -> bytes"""

import os
import struct

import paths

P = os.path.join(paths.ORIGINAL, "fdg", "Archive.dat")


def parse(d):
    u = lambda o: struct.unpack_from("<I", d, o)[0]
    s = lambda o: d[o + 4 : o + 4 + u(o)].decode("latin1")
    l = lambda o: list(struct.unpack_from("<%dI" % u(o), d, o + 4))
    A, B, C = u(0x18), u(0x1C), u(0x20)
    return {
        "head": d[:0x24],
        "A": l(A),
        "N": [(s(u(B + 4 + 12 * i)), l(u(B + 8 + 12 * i)), l(u(B + 12 + 12 * i))) for i in range(u(B))],
        "F": [s(u(C + 4 + 4 * i)) for i in range(u(C))],
    }


def st(x):
    b = x.encode("latin1")
    return struct.pack("<I", len(b)) + b + bytes(4 + -len(b) % 4)


def li(v):
    return struct.pack("<%dI" % (len(v) + 1), len(v), *v)


def build(r):
    o = bytearray(r["head"])
    a = len(o)
    o += li(r["A"])
    b = len(o)
    t = len(r["N"])
    o += struct.pack("<I", t)
    p = b + 4 + 12 * t
    T = b""
    D = b""
    for n, c, f in r["N"]:
        x, y, z = st(n), li(c), li(f)
        q = p + len(D)
        T += struct.pack("<3I", q, q + len(x), q + len(x) + len(y))
        D += x + y + z
    o += T + D
    c = len(o)
    k = len(r["F"])
    o += struct.pack("<I", k)
    p = c + 4 + 4 * k
    T = b""
    D = b""
    for f in r["F"]:
        T += struct.pack("<I", p + len(D))
        D += st(f)
    o += T + D
    struct.pack_into("<3I", o, 0x18, a, b, c)
    struct.pack_into("<I", o, 8, len(o))
    return bytes(o)
