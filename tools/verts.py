"""corner points of a .bch model with their colours: meshes(m) -> [dict(at=first point, stride, n, color=offset of the 4
colour bytes or None, pos=offset, attrs)]"""

SZ = {0: 1, 1: 1, 2: 2, 3: 4}


def meshes(m):
    out = []
    seen = set()
    for k in sorted(m.R):  # every "vertex buffer" command (register 0x200, 5 more values) in the command part
        if not (m.cmds <= k < m.raw) or k + 20 > len(m.d):
            continue
        h = m.u(k - 8) if k >= 8 else 0
        if h != 0x805F0200:
            continue
        lo, hi, c1, c2 = m.u(k - 4), m.u(k), 0, 0
    for o in range(m.cmds, m.raw - 28, 4):
        if m.u(o + 4) != 0x805F0200:
            continue
        lo, hi, off, c1, c2 = [m.u(o + 8 + 4 * i) for i in range(5)]
        na = (hi >> 28) + 1
        F = [((lo | (hi & 0xFFFF) << 32) >> 4 * i) & 15 for i in range(na)]
        buf = off + m.R.get(o + 16, m.raw)
        order = [(c1 | (c2 & 0xFFFF) << 32) >> 4 * i & 15 for i in range(c2 >> 28)]
        p = 0
        pos = col = None
        A = []
        for a in order:
            f = F[a]
            t, n = f & 3, (f >> 2) + 1
            A.append((a, "bBhf"[t] * n, p))
            if t == 1 and n == 4 and col is None:
                col = p
            if pos is None:
                pos = (p, "bBhf"[t], n)
            p += SZ[t] * n
        if buf in seen:
            continue
        seen.add(buf)
        out.append(dict(at=buf, stride=c2 >> 16 & 255, color=col, pos=pos, attrs=A, cmd=o))
    for a in out:  # number of points: up to the next buffer / index list in the raw part
        nxt = (
            [x["at"] for x in out if x["at"] > a["at"]]
            + [m.u(k) + v for k, v in m.R.items() if m.raw <= m.u(k) + v < m.raw + m.lens[3] and m.u(k) + v > a["at"]]
            + [m.raw + m.lens[3]]
        )
        a["n"] = (min(nxt) - a["at"]) // a["stride"]
    return out
