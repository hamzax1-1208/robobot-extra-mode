"""Reader for the game's fonts (.bcfnt). Font(bytes): .finf .tglp .cmap {char: glyph} .cwdh {glyph: (left, glyphwidth, charwidth)}"""

import struct


class Font:
    def __init__(s, b):
        s.b = b
        assert b[:4] == b"CFNT" and b[4:6] == b"\xff\xfe", b[:8]
        hs, s.ver, size, nb = struct.unpack_from("<HIIH", b, 6)[:4]
        s.size = size
        s.blocks = []
        p = hs
        while p + 8 <= len(b) and len(s.blocks) < 64:
            m, z = b[p : p + 4], struct.unpack_from("<I", b, p + 4)[0]
            if z < 8:
                break
            s.blocks.append((m, p, z))
            p += z
        f = [x for x in s.blocks if x[0] == b"FINF"][0][1]
        s.type, s.linefeed, s.alter, dl, dg, dc, s.enc, s.ptglp, s.pcwdh, s.pcmap, s.height, s.width, s.ascent = struct.unpack_from(
            "<BBHbBbBIIIBBB", b, f + 8
        )
        s.default = (dl, dg, dc)
        t = s.ptglp
        s.cellw, s.cellh, s.base, s.maxw, s.sheetsize, s.nsheet, s.fmt, s.cols, s.rows, s.sw, s.sh, s.psheet = struct.unpack_from(
            "<BBbBIHHHHHHI", b, t
        )
        s.cwdh = {}
        p = s.pcwdh
        while p:
            a, e, n = struct.unpack_from("<HHI", b, p)
            for i in range(a, e + 1):
                s.cwdh[i] = struct.unpack_from("<bBb", b, p + 8 + 3 * (i - a))
            p = n
        s.cmap = {}
        p = s.pcmap
        s.cmaps = []
        while p:
            a, e, k, _, n = struct.unpack_from("<HHHHI", b, p)
            # the first table whose range covers a code decides, like in the game (a second table for the same range is
            # never read)
            new = {}
            if k == 0:
                o = struct.unpack_from("<H", b, p + 12)[0]
                for c in range(a, e + 1):
                    new[c] = o + c - a
            elif k == 1:
                for c in range(a, e + 1):
                    g = struct.unpack_from("<H", b, p + 12 + 2 * (c - a))[0]
                    if g != 0xFFFF:
                        new[c] = g
            else:
                m = struct.unpack_from("<H", b, p + 12)[0]
                L = [struct.unpack_from("<HH", b, p + 14 + 4 * i) for i in range(m)]
                assert L == sorted(L)
                new = dict(L)  # sorted: the game searches by halving
            for c, g in new.items():
                if not any(x <= c <= y for x, y, _ in s.cmaps):
                    s.cmap[c] = g
            s.cmaps.append((a, e, k))
            p = n
