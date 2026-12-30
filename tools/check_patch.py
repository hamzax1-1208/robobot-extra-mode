"""Independent look at the program patch: disassembles it and compares every address it uses with the source. check_patch.py [-v]
Needs one more package:  python -m pip install capstone"""

import struct
import sys

from capstone import CS_ARCH_ARM, CS_MODE_ARM, Cs

import patch_code as P

o, adr = P.build()
base, code = o[0]
md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
rev = {v: k for k, v in adr.items()}
import re

want = [int(m.group(1), 0) for m in re.finditer(r"(?m)^\s*(?:\w+:)?\s*(?:bl?|beq|bne)\s+(0x[0-9a-f]+)", P.LAST)]
got = []
TEXTDATA = {int(m, 0) for m in re.findall(r"(?m)^\.word\s+(0x[0-9a-f]+)", P.LAST)}
quiet = "-v" not in sys.argv
ext = {}
a = base + 4 * len(P.HOOKS)
bad = 0
while a < base + len(code):
    r = list(md.disasm(code[a - base : a - base + 4], a))
    if not r:
        a += 4
        continue
    i = r[0]
    t = ""
    if i.mnemonic.startswith("ldr") and "[pc" in i.op_str:
        off = int(i.op_str.split("#")[-1].rstrip("]"), 0) if "#" in i.op_str else 0
        q = a + 8 + off
        ok = base <= q <= base + len(code) - 4
        if not ok and struct.unpack_from("<I", code, a - base)[0] in TEXTDATA:
            a += 4
            continue  # letters of a file name that happen to look like an instruction
        bad += not ok
        t = "=%08x" % struct.unpack_from("<I", code, q - base)[0] if ok else "BAD LITERAL"
    if i.mnemonic in ("b", "bl", "beq", "bne"):
        q = int(i.op_str[1:], 0)
        inside = base <= q < base + len(code)
        if not inside:
            ext[q] = ext.get(q, 0) + 1
            got.append(q)
    if i.mnemonic.startswith(("add", "sub")) and ", pc, #" in i.op_str:
        off = int(i.op_str.split("#")[-1], 0)
        q = a + 8 + (off if i.mnemonic.startswith("add") else -off)
        t = "-> " + repr(code[q - base : q - base + 38])
    if not quiet:
        print("%s%08x  %-7s %s  %s" % ((rev[a] + ":\n") if a in rev else "", a, i.mnemonic, i.op_str, t))
    a += 4
# every jump and every label: one line of the source is one instruction (or one data word), so each address is known
idx = 0
lab = {}
J = []
for l in P.LAST.split("\n"):
    l = l.strip()
    while re.match(r"\w+:", l):
        k, l = l.split(":", 1)
        assert k not in lab, k
        lab[k] = base + 4 * idx
        l = l.strip()
    if l == ".ltorg":
        break
    if not l:
        continue
    m = re.match(r"(bl?)(eq|ne|hs|lo|cs|cc|hi|ls|ge|lt|gt|le|mi|pl)?\s+(\w+)$", l)
    if m:
        J.append((base + 4 * idx, m[1] + (m[2] or ""), m[3]))
    idx += 1
wrong = []
for a, k, t in J:
    i = next(md.disasm(code[a - base : a - base + 4], a), None)
    q = lab[t] if t in lab else int(t, 0)
    if i is None or i.mnemonic != k or int(i.op_str[1:], 0) != q:
        wrong.append((hex(a), k, t, i and i.mnemonic + " " + i.op_str))
print("jumps compared with the source:", len(J), "| wrong:", wrong)
bad += len(wrong)
print("outside targets", {hex(k): v for k, v in sorted(ext.items())})
print("bad literals", bad)
print("jumps out of the patch: %d, all equal to the source: %s" % (len(got), got == want))
# single changed instructions: the same jump to the same place, only unsigned became signed (hs -> ge, lo -> lt)
S = {"bhs": "bge", "blo": "blt"}
E = dict(o[2 + len(P.HOOKS) :])
assert len(E) == len(P.SINGLE) == 4
for a in E:
    x, y = (next(md.disasm(b, a)) for b in (P.CODE[a - 0x100000 : a - 0xFFFFC], E[a]))
    assert S[x.mnemonic] == y.mnemonic and x.op_str == y.op_str and len(E[a]) == 4, (hex(a), x.mnemonic, y.mnemonic)
    print("changed jump", hex(a), x.mnemonic, x.op_str, "->", y.mnemonic, y.op_str)
for (h, k, n), (ha, hb) in zip(P.HOOKS, o[2:]):
    i = next(md.disasm(hb, ha))
    assert h == ha and i.mnemonic == k and int(i.op_str[1:], 0) == adr[n], (hex(h), i.op_str)
# the list of names: every name starts at a multiple of 4, an empty one ends it; nothing else uses that area
at, data = o[1]
L = []
q = 0
while data[q]:
    e = data.index(0, q)
    L.append(data[q:e].decode())
    q = (e + 4) & ~3
assert at == P.PATTERNS and at % 4 == 0 and L == P.MAPNAMES + P.NAMES and q == len(data) - 4 and len(o) == 2 + len(P.HOOKS) + len(P.SINGLE)
print("names", len(L), "ok")


# the Soul fight number in the patch must be ArenaEx/Boss15 in the game's own map table (0x68e198, 16 bytes each)
def mapname(i):
    r = struct.unpack_from("<4I", P.CODE, 0x68E198 - 0x100000 + 16 * i)
    g = lambda a: P.CODE[a - 0x100000 : P.CODE.index(b"\0", a - 0x100000)].decode()
    return "/".join(g(v) for v in r[1:])


assert mapname(0x13C) == "Etc/ArenaEx/Boss15" and mapname(0x115) == "Level7/Stage1/Step04", (mapname(0x13C), mapname(0x115))
assert len(re.findall(r"=0x13c", P.SRC)) == 1 and "0x14a" not in P.SRC
# the extra fights: Haltmann's room (0xf9) becomes 0x136 + counter = ArenaEx/Boss10, 11, 12
assert (
    re.search(r"addne r1, r12, #0x100\s+addne r1, r1, #0x36\b", P.SRC)
    and [mapname(0x136 + i) for i in (1, 2, 3)] == ["Etc/ArenaEx/Boss%d" % (9 + i) for i in (1, 2, 3)]
    and mapname(0xF9).startswith("Level6/Stage6/")
), mapname(0xF9)
print("Soul fight map number ok")
print("hooks ok", len(P.HOOKS))
sys.exit(bad or got != want)
