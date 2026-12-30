"""Reader for the game's Mint 1.1.3 scripts."""

import struct


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def s(d, o):
    n = u32(d, o)
    return d[o + 4 : o + 4 + n].decode("utf-8", "replace")


def parse(b):
    """script -> {sdata, xref[list of hash bytes], classes[{name,hash,vars,funcs,consts}]}"""
    nm, sd, xr, cl = struct.unpack_from("<4I", b, 0x10)
    r = {"sdata": b[sd + 4 : sd + 4 + u32(b, sd)], "xref": [b[xr + 4 + 4 * i : xr + 8 + 4 * i] for i in range(u32(b, xr))], "classes": []}
    for i in range(u32(b, cl)):
        c = u32(b, cl + 4 + 4 * i)
        n, h, v, f, k = struct.unpack_from("<I4s3I", b, c)
        C = {"name": s(b, n), "hash": h, "vars": [], "funcs": [], "consts": {}}
        for j in range(u32(b, v)):
            p = u32(b, v + 4 + 4 * j)
            C["vars"].append((s(b, u32(b, p)), b[p + 4 : p + 8], s(b, u32(b, p + 8))))
        ps = [u32(b, f + 4 + 4 * j) for j in range(u32(b, f))]
        for p in ps:
            q = u32(b, p + 8)
            C["funcs"].append((s(b, u32(b, p)), b[p + 4 : p + 8], q))
        for j in range(u32(b, k)):
            e = u32(b, k + 4 + 4 * j)
            C["consts"][s(b, u32(b, e))] = u32(b, e + 4)
        r["classes"].append(C)
    return r
