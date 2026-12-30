"""LZ11 compressor for the game's .cmp files. pack(data) -> bytes (like the game's own files it never copies from distance 1)"""

import hashlib
import os

import paths

STORE = os.path.join(paths.CACHE, "lz")


def pack(d):
    """packed data; every result is kept in work/cache/lz (named after its contents), so a second build is quick"""
    d = bytes(d)
    f = os.path.join(STORE, hashlib.sha1(d).hexdigest() + ".lz")
    if os.path.exists(f):
        return open(f, "rb").read()
    c = squeeze(d)
    os.makedirs(STORE, exist_ok=True)
    t = "%s.%d" % (f, os.getpid())
    open(t, "wb").write(c)
    os.replace(t, f)
    return c


def squeeze(d, chain=24):
    n = len(d)
    o = bytearray([0x11]) + n.to_bytes(3, "little")
    H = {}
    p = 0
    get = H.get
    nxt = [0] * n
    fl = 0
    k = 0
    buf = bytearray()
    while p < n:
        best = 2
        q = 0
        if p + 3 <= n:
            c = get(d[p : p + 3], -1)
            t = chain
            lim = p - 4096
            mx = min(n - p, 0x1000)
            while c >= 0 and c >= lim and t:
                if p - c > 1 and p + best < n and d[c + best] == d[p + best] and d[c : c + best] == d[p : p + best]:
                    l = best + 1
                    while l + 16 <= mx and d[c + l : c + l + 16] == d[p + l : p + l + 16]:
                        l += 16
                    while l < mx and d[c + l] == d[p + l]:
                        l += 1
                    if l > best:
                        best = l
                        q = p - c
                        if l >= mx:
                            break
                c = nxt[c]
                t -= 1
        if q:
            l, x = best, q - 1
            fl |= 0x80 >> k
            if l <= 16:
                buf += bytes(((l - 1) << 4 | x >> 8, x & 255))
            elif l <= 272:
                v = l - 17
                buf += bytes((v >> 4, (v & 15) << 4 | x >> 8, x & 255))
            else:
                v = l - 273
                buf += bytes((0x10 | v >> 12, v >> 4 & 255, (v & 15) << 4 | x >> 8, x & 255))
        else:
            l = 1
            buf.append(d[p])
        for i in range(p, min(p + l, n - 2)):
            key = d[i : i + 3]
            nxt[i] = get(key, -1)
            H[key] = i
        p += l
        k += 1
        if k == 8:
            o.append(fl)
            o += buf
            fl = k = 0
            buf = bytearray()
    if k:
        o.append(fl)
        o += buf
    return bytes(o)
