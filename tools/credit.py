"""The maker of the mod, in every language:
- title screens: a second, smaller line under the notice "(C)2016 HAL Laboratory, Inc. / Nintendo" (that line itself stays as it is)
- staff credits: an entry of its own at the beginning (only the name, without the year), in front of the game's own
  staff (nobody is moved out of the list or renamed)
build() -> {relative path: bytes}; one(file, data, language) does one text file (also used for the Turkish ones)"""

import glob
import os
import struct

import msbt
import xyml
from kpr import lz11

NAME, YEAR = "KasumiZX1", "2027"
LINE = "Mod \xa9%s %s" % (YEAR, NAME)
SMALL = 85  # second line of the notice, letter size in %
TITLE = {
    "English": "MOD CREATOR",
    "French": "CRÉATION DU MOD",
    "German": "MOD-ERSTELLUNG",
    "Italian": "CREAZIONE DELLA MOD",
    "Spanish": "CREACIÓN DEL MOD",
    "Japanese": "MODクリエイター",
    "Turkish": "MOD YAPIMCISI",
}
LABEL = "ModCreator"
ICON = "ProgramDirector"  # icon: Kirby at the computer, with the star of the directors
UP, CLOSE = 6.5, -5.0  # the notice moves up by this many points and its lines stand closer together, so that both fit above the lower edge
size = lambda n: "\x0e\x00\x02\x02" + chr(n)
LIST = "yaml/Scn/StaffCredit/NameList.bin.cmp"
PLACE = {"lyt/Common/TitleRights.arc.cmp": "Main", "lyt/Confetti/Title.arc.cmp": "BaseUp", "lyt/MelonMenu/Title.arc.cmp": "BaseUp"}
FILES = ("Title", "CommonUI", "StaffCredit")


def one(f, old, lang):
    r = msbt.parse(old)
    L = msbt.labels(r)
    if f in ("Title", "CommonUI"):
        t = msbt.text(r, "TitleRights")
        assert t == "\xa92016 HAL Laboratory, Inc. / Nintendo\0", t
        r["text"][L["TitleRights"]] = (t[:-1] + "\n" + size(SMALL) + LINE + size(100) + "\0").encode("utf-16le")
    else:
        msbt.add(r, LABEL, TITLE[lang], "GeneralDirector")
        msbt.add(r, LABEL + "_00", NAME, "GeneralDirector_00")
    b = msbt.build(r)
    assert msbt.build(msbt.parse(b)) == b
    return b


def names(old):
    v = xyml.parse(old)
    S = v["root"]["child"]
    assert len(S) == 1 and S[0]["label"] == "Staff"
    S[0]["child"].insert(0, {"name": "Mod", "child": [{"label": LABEL, "iconName": ICON}]})
    return xyml.build(v)


def place(old, name):
    import clyt
    import darc

    a = darc.read(old)
    k = "root/blyt/%s.bclyt" % name
    T = lambda z: [
        (x["pos"][1], struct.unpack_from("<f", darc.read(z)[k], x["at"] + 0x70)[0])
        for x in clyt.panes(darc.read(z)[k])
        if x["name"] == "Text"
    ]
    p = [x for x in clyt.panes(a[k]) if x["name"] == "Text"][0]
    at = old.find(a[k]) + p["at"]
    assert T(old) == [(-104, 0)] and old.count(a[k]) == 1
    d = bytearray(old)
    struct.pack_into("<f", d, at + 0x28, UP - 104)
    struct.pack_into("<f", d, at + 0x70, CLOSE)
    d = bytes(d)
    assert T(d) == [(UP - 104, CLOSE)]
    return d


def build(verbose=False):
    import lz

    out = {}
    for d in sorted(glob.glob("msg/*_*")):
        l = os.path.basename(d)
        for f in FILES:
            p = "msg/%s/%s.msbt" % (l, f)
            out[p] = one(f, open(p, "rb").read(), l.split("_")[1])
    for p in (LIST, *PLACE):
        d = lz11(open(p, "rb").read())
        d = names(d) if p == LIST else place(d, PLACE[p])
        c = lz.pack(d)
        assert lz11(c) == d
        out[p] = c
    assert len(out) == 31
    print("maker of the mod: %s %s in %d files" % (NAME, YEAR, len(out)))
    return out
