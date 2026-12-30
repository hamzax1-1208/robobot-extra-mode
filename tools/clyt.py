"""Panes of a 3DS layout (.bclyt): panes(data) -> list of dicts (name, type, pos, size, origin, material, textures, offset)"""

import struct


def panes(d):
    assert d[:4] == b"CLYT", d[:4]
    bom, hs, ver, size, n = struct.unpack_from("<HHIII", d, 4)
    p = hs
    tex = []
    mats = []
    R = []
    stack = []
    last = None
    z = lambda b: b.split(b"\0")[0].decode("latin1")
    for _ in range(n):
        k = d[p : p + 4].decode("latin1")
        l = struct.unpack_from("<I", d, p + 4)[0]
        if k == "txl1":
            c = struct.unpack_from("<I", d, p + 8)[0]
            o = [struct.unpack_from("<I", d, p + 12 + 4 * i)[0] for i in range(c)]
            tex = [z(d[p + 12 + x : p + 12 + x + 80]) for x in o]
        elif k == "mat1":
            c = struct.unpack_from("<I", d, p + 8)[0]
            for i in range(c):
                q = p + struct.unpack_from("<I", d, p + 12 + 4 * i)[0]
                nm = z(d[q : q + 20])
                fl = struct.unpack_from("<I", d, q + 20 + 4 * 7)[0]
                nt = fl & 3
                mats.append((nm, [tex[struct.unpack_from("<H", d, q + 52 + 4 * j)[0]] for j in range(nt)]))
        elif k in ("pan1", "pic1", "txt1", "wnd1", "bnd1"):
            f, org, al, _ = struct.unpack_from("<BBBB", d, p + 8)
            nm = z(d[p + 12 : p + 12 + 24])
            v = struct.unpack_from("<10f", d, p + 36)
            r = dict(
                kind=k,
                name=nm,
                flags=f,
                origin=org,
                alpha=al,
                pos=v[:3],
                rot=v[3:6],
                scale=v[6:8],
                size=v[8:10],
                at=p,
                depth=len(stack),
                mat=None,
                tex=[],
                parent=stack[-1]["name"] if stack else None,
            )
            if k == "pic1":
                m, nt = struct.unpack_from("<HH", d, p + 76 + 16)
                r["mat"], r["tex"] = mats[m]
                r["uv"] = [struct.unpack_from("<8f", d, p + 96 + 32 * i) for i in range(nt)]
            R.append(r)
            last = r
        elif k == "pas1":
            stack.append(last)
        elif k == "pae1":
            stack.pop()
        p += l
    return R
