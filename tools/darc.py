"""Read a 3DS 'darc' layout archive: path -> bytes (keeps the file order)."""

import struct


def read(d):
    assert d[:4] == b"darc"
    u = lambda o: struct.unpack_from("<I", d, o)[0]
    tab = u(16)
    n = u(tab + 8)
    names = tab + 12 * n
    r = {}

    def nm(i):
        o = names + (u(tab + 12 * i) & 0xFFFFFF)
        e = o
        while d[e : e + 2] != b"\0\0":
            e += 2
        return d[o:e].decode("utf-16le")

    def walk(i, end, pre):
        while i < end:
            isdir = u(tab + 12 * i) >> 24
            a, b = u(tab + 12 * i + 4), u(tab + 12 * i + 8)
            if isdir:
                walk(i + 1, b, pre + nm(i) + "/")
                i = b
            else:
                r[pre + nm(i)] = d[a : a + b]
                i += 1

    walk(1, n, "")
    return r


def add(d, new):
    """put more files into existing folders of an archive: {path: bytes}. The old files stay as they are and keep their
    order (all start at multiples of 0x80)"""
    u = lambda o: struct.unpack_from("<I", d, o)[0]
    tab, tlen, doff, n = u(0x10), u(0x14), u(0x18), u(u(0x10) + 8)
    names = bytearray(d[tab + 12 * n : tab + tlen])
    N = [list(struct.unpack_from("<3I", d, tab + 12 * i)) for i in range(n)]
    assert u(0xC) == len(d) and doff % 0x80 == 0

    def text(x):
        o = e = x[0] & 0xFFFFFF
        while names[e : e + 2] != b"\0\0":
            e += 2
        return bytes(names[o:e]).decode("utf-16le")

    E = []  # (place in the list, name, contents)
    for path, data in new.items():
        *dirs, f = path.split("/")
        i, end = 0, N[0][2]
        for q in dirs:
            j = i + 1
            while j < end and not (N[j][0] >> 24 and text(N[j]) == q):
                j = N[j][2] if N[j][0] >> 24 else j + 1
            assert j < end, path
            i, end = j, N[j][2]
        assert all(text(N[j]) != f for j in range(i + 1, end))
        E.append((i, end, f, data))
    body = bytearray(d[doff:])
    add = []
    for i, end, f, data in E:
        while len(body) % 0x80:
            body.append(0)
        o = len(names)
        names += f.encode("utf-16le") + b"\0\0"
        add.append((end, i, [o, len(body), len(data)]))
        body += data
    P = sorted(add, key=lambda a: a[0])
    out = []
    place = lambda j: j + sum(e <= j for e, _, _ in P)  # new place of an old entry
    for j in range(n + 1):
        out += [(x, True) for e, _, x in P if e == j]
        if j < n:
            x = N[j]
            out.append(
                ([x[0], place(x[1]) if j else 0, x[2] + sum(e <= x[2] for e, _, _ in P)], False)
                if x[0] >> 24
                else ([x[0], x[1] - doff, x[2]], True)
            )
    size = 12 * len(out) + len(names)
    new_off = (tab + size + 0x7F) & ~0x7F
    t = b"".join(struct.pack("<3I", x[0], x[1] + (new_off if file else 0), x[2]) for x, file in out)
    r = bytearray(d[:tab]) + t + names
    r += bytes(new_off - len(r)) + body
    struct.pack_into("<I", r, 0xC, len(r))
    struct.pack_into("<2I", r, 0x14, size, new_off)
    r = bytes(r)
    A, B = read(d), read(r)
    assert (
        {k: v for k, v in B.items() if k not in new} == A and all(B[k] == bytes(v) for k, v in new.items()) and len(B) == len(A) + len(new)
    )
    return r
