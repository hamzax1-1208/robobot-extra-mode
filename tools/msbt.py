"""Reader/writer for the game's text files (.msbt). parse(bytes) -> dict; build(dict) -> bytes; add(bytes,label,text) -> bytes"""

import struct


def h(label, groups):
    v = 0
    for c in label.encode():
        v = (v * 0x492 + c) & 0xFFFFFFFF
    return v % groups


def parse(b):
    assert b[:8] == b"MsgStdBn" and b[8:10] == b"\xff\xfe" and b[0x0C] == 1
    n = struct.unpack_from("<H", b, 0x0E)[0]
    assert struct.unpack_from("<I", b, 0x12)[0] == len(b)
    r = {"head": b[:0x20], "sec": []}
    p = 0x20
    for i in range(n):
        m = b[p : p + 4]
        z = struct.unpack_from("<I", b, p + 4)[0]
        assert not any(b[p + 8 : p + 16])
        r["sec"].append((m, b[p + 16 : p + 16 + z]))
        q = p + 16 + z
        e = (q + 15) & ~15
        assert b[q:e] == b"\xab" * (e - q)
        p = e
    assert p == len(b)
    S = dict(r["sec"])
    L = S[b"LBL1"]
    g = struct.unpack_from("<I", L)[0]
    r["groups"] = []
    for i in range(g):
        c, o = struct.unpack_from("<2I", L, 4 + 8 * i)
        G = []
        for j in range(c):
            k = L[o]
            G.append((L[o + 1 : o + 1 + k].decode(), struct.unpack_from("<I", L, o + 1 + k)[0]))
            o += 5 + k
        r["groups"].append(G)
    T = S[b"TXT2"]
    c = struct.unpack_from("<I", T)[0]
    O = list(struct.unpack_from("<%dI" % c, T, 4)) + [len(T)]
    r["text"] = [T[O[i] : O[i + 1]] for i in range(c)]
    A = S[b"ATR1"]
    c, z = struct.unpack_from("<2I", A)
    r["attr"] = [A[8 + z * i : 8 + z * i + z] for i in range(c)]
    r["asize"] = z
    r["arest"] = A[8 + z * c :]
    return r


def build(r):
    g = len(r["groups"])
    L = struct.pack("<I", g)
    o = 4 + 8 * g
    D = b""
    for G in r["groups"]:
        L += struct.pack("<2I", len(G), o + len(D))
        for n, i in G:
            D += bytes([len(n)]) + n.encode() + struct.pack("<I", i)
    L += D
    T = struct.pack("<I", len(r["text"]))
    o = 4 + 4 * len(r["text"])
    for t in r["text"]:
        T += struct.pack("<I", o)
        o += len(t)
    T += b"".join(r["text"])
    A = struct.pack("<2I", len(r["attr"]), r["asize"]) + b"".join(r["attr"]) + r["arest"]
    S = {b"LBL1": L, b"TXT2": T, b"ATR1": A}
    b = b""
    for m, old in r["sec"]:
        d = S.get(m, old)
        b += m + struct.pack("<I", len(d)) + bytes(8) + d
        b += b"\xab" * (-len(b) % 16)
    H = bytearray(r["head"])
    struct.pack_into("<I", H, 0x12, 0x20 + len(b))
    return bytes(H) + b


def labels(r):
    return {n: i for G in r["groups"] for n, i in G}


def text(r, label):
    return r["text"][labels(r)[label]].decode("utf-16le")


def add(r, label, s, like):
    assert label not in labels(r)
    i = len(r["text"])
    r["text"].append((s + "\0").encode("utf-16le"))
    r["attr"].append(r["attr"][labels(r)[like]]) if r["attr"] else None
    r["groups"][h(label, len(r["groups"]))].append((label, i))
