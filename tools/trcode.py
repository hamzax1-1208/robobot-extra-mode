"""Short, readable form of the control codes in the game's texts, and back.
{/} {o} {r} {R} {y} {Y} {q} = text colour (back to normal, orange, red, ...), {%85} = size 85 %, {1.4} etc. = button
pictures and inserted words (unchanged)"""

import re
import struct

COL = {"000000ff": "/", "fe9a10ff": "o", "ff4b32ff": "r", "ff4600ff": "R", "ffde00ff": "y", "fff972ff": "Y", "ff6400ff": "q"}
BACK = {v: k for k, v in COL.items()}


def short(s):
    def f(m):
        t = m[1]
        if t.startswith("0.3:") and t[4:] in COL:
            return "{%s}" % COL[t[4:]]
        if t.startswith("0.2:") and len(t) == 8:
            return "{%%%d}" % int.from_bytes(bytes.fromhex(t[4:]), "little")
        return m[0]

    return re.sub(r"\{([^}]*)\}", f, s)


def tobytes(s):
    """short or long form -> the bytes stored in the file (with the closing zero)"""
    o = b""
    for p in re.split(r"(\{[^}]*\})", s):
        if p[:1] != "{":
            o += p.encode("utf-16le")
            continue
        t = p[1:-1]
        if t in BACK:
            t = "0.3:" + BACK[t]
        elif t[:1] == "%":
            t = "0.2:" + int(t[1:]).to_bytes(2, "little").hex()
        if t[0] == "/":
            a, b = t[1:].split(".")
            o += struct.pack("<3H", 0x0F, int(a), int(b))
            continue
        g, _, d = t.partition(":")
        a, b = g.split(".")
        d = bytes.fromhex(d)
        o += struct.pack("<4H", 0x0E, int(a), int(b), len(d)) + d
    return o + b"\0\0"


def codes(s):
    return re.findall(r"\{[^}]*\}", s)
