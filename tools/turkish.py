"""Turkish texts: turkish/NAME.txt (lines  label|text  with the short codes of trcode.py) -> msg/TR_Turkish/NAME.msbt.
A label that is missing takes the translation of a label with the same English text (same file first, then any file).
turkish.py [NAME ...] checks: every text translated, codes equal to the English ones, letters known, not more lines and
not wider than the official western versions."""

import collections
import glob
import os
import re
import sys

import bcfnt
import msbt
import paths
import trcode
import txtdump
from kpr import lz11

TR = "TR_Turkish"  # folder of the Turkish texts; pictures and models: ..ENG.. -> ..TUR.. (see "turkish:" in patch_code.py)
EN = "US_English"
WEST = ["US_English", "US_French", "US_Spanish", "EU_English", "EU_French", "EU_German", "EU_Italian", "EU_Spanish"]
SIZE = re.compile(r"\{%(\d+)\}")
CODE = re.compile(r"\{[^}]*\}")
LIKE = dict(zip("ğĞıİşŞ", "gGiIsS"))


def source(name):
    R = {}
    p = os.path.join(paths.TEXTS, name + ".txt")
    if not os.path.exists(p):
        return R
    for i, l in enumerate(open(p, encoding="utf-8").read().split("\n")):
        if not l.strip() or l.startswith("#"):
            continue
        k, s, t = l.partition("|")
        assert s and k not in R, (name, i + 1, l)
        R[k] = t.replace("\\n", "\n")
    return R


def short(folder):
    return {f: {k: trcode.short(v) for k, v in d.items()} for f, d in txtdump.folder(folder).items()}


def texts(en=None):
    """{file:{label:Turkish or None}}"""
    en = en or short(EN)
    src = {f: source(f) for f in en}
    same = {}
    own = {}
    keep = {}
    for f in en:
        for k in [k for k in src[f] if k.endswith("*") and k != "*"]:
            t = src[f].pop(k)
            m = re.fullmatch(r"(.*?)((?:\{%\d+\})?)", t, re.S)
            for l in en[f]:
                n = re.fullmatch(re.escape(k[:-1]) + r"(\d+)", l)
                if n and l not in src[f]:
                    src[f][l] = t if n[1] == "0" else m[1] + " " + n[1] + m[2]
        keep[f] = src[f].pop("*", None) == "="  # line '*|=': everything else stays as in the English file
        bad = [k for k in src[f] if k not in en[f]]
        assert not bad, (f, "unknown labels", bad[:5])
        own[f] = {}
        for k, t in src[f].items():
            own[f].setdefault(en[f][k], t)
            same.setdefault(en[f][k], t)

    def one(f, k, v):
        if k in src[f]:
            return src[f][k]
        if keep[f]:
            return v
        if v in own[f]:
            return own[f][v]
        if not re.search(r"[A-Za-zÀ-ÿ]", CODE.sub("", v)):
            return v
        return same.get(v)

    return {f: {k: one(f, k, v) for k, v in d.items()} for f, d in en.items()}


class Width:
    def __init__(s, font="CommonStd"):
        s.f = bcfnt.Font(
            lz11(open("font/ALL/%s.bcfnt.cmp" % font, "rb").read())
            if os.path.exists("font/ALL/%s.bcfnt.cmp" % font)
            else open("font/ALL/%s.bcfnt" % font, "rb").read()
        )

    def ch(s, c):
        g = s.f.cmap.get(ord(LIKE.get(c, c)))
        return s.f.cwdh[g][2] if g is not None and g in s.f.cwdh else s.f.cellw

    def lines(s, t):
        z = 100
        o = []
        for l in t.replace("{0.4}", "\n").split("\n"):
            w = 0
            for p in re.split(r"(\{[^}]*\})", l):
                m = SIZE.fullmatch(p)
                if m:
                    z = int(m[1])
                elif p[:1] == "{":
                    w += 0 if p[1:-1] in trcode.COL.values() else s.f.cellw * z / 100
                else:
                    w += sum(s.ch(c) for c in p) * z / 100
            o.append(w)
        return o


def codes(t):
    return collections.Counter(c for c in CODE.findall(t) if not SIZE.fullmatch(c))


def pages(t):
    return [p.count("\n") + 1 for p in t.rstrip("\n").split("{0.4}")]


def check(names, en, tr, W, west):
    n = 0
    missing = []
    for f in names:
        for k, v in en[f].items():
            t = tr[f][k]
            if t is None:
                missing.append((f, k, v))
                continue
            e = []
            if codes(t) != codes(v):
                e.append("codes: missing %s, extra %s" % (dict(codes(v) - codes(t)), dict(codes(t) - codes(v))))
            bad = {c for c in CODE.sub("", t) if c != "\n" and ord(LIKE.get(c, c)) not in W.f.cmap}
            if bad - {c for c in CODE.sub("", v)}:
                e.append("unknown letters %s" % bad)
            o = [x for x in (d[f].get(k) for d in west) if x is not None]
            if max(pages(t)) > max(max(pages(x)) for x in o):
                e.append("%d lines, official at most %d" % (max(pages(t)), max(max(pages(x)) for x in o)))
            a = max(W.lines(t))
            b = max(max(W.lines(x)) for x in o)
            if a > b * 1.005 + 1:
                e.append("width %.0f, official at most %.0f (%+.0f %%)" % (a, b, 100 * a / b - 100 if b else 999))
            if e:
                n += 1
                print("%s %s: %s\n     %s" % (f, k, "; ".join(e), t.replace("\n", "\\n")))
    return n, missing


def messages():
    """the 30 text files, plus the pause screen of Extra Mode ("Bölüm 1 EX")"""
    import credit
    import menu_text
    import titles

    en = short(EN)
    tr = texts(en)
    out = {}
    for f in en:
        old = open("msg/%s/%s.msbt" % (EN, f), "rb").read()
        r = msbt.parse(old)
        L = msbt.labels(r)
        assert set(L) == set(tr[f]) and None not in tr[f].values(), f
        for k, i in L.items():
            r["text"][i] = trcode.tobytes(tr[f][k])
        b = msbt.build(r)
        n = msbt.parse(b)
        assert msbt.build(n) == b and {k: trcode.short(txtdump.show(n["text"][i])) for k, i in msbt.labels(n).items()} == tr[f], f
        out["msg/%s/%s.msbt" % (TR, f)] = (
            menu_text.one(b, "Turkish") if f == "TitleMenu" else credit.one(f, b, "Turkish") if f in credit.FILES else b
        )
    p = "msg/%s/PauseMenu.msbt" % TR
    out[titles.newname(p)] = titles.pause(p, out[p])
    return out


def twins():
    """every English picture or model file the game can ask for -> its Turkish name"""
    F = sorted(f.replace("\\", "/") for d in ("gfx", "lyt") for f in glob.glob(d + "/**/*ENG.*", recursive=True))
    F = [f for f in F if re.search(r"(\.|\.US_)ENG\.", f)]
    return {f: f.replace("ENG.", "TUR.") for f in F}


def build():
    import titles
    import trfonts

    out = messages()
    n = len(out)
    out.update(trfonts.build())
    P = {}
    try:
        import trpics

        P = trpics.build()  # redrawn pictures: {English file name: new contents, unpacked}
    except ImportError:
        pass
    from concurrent.futures import ProcessPoolExecutor

    import lz

    with ProcessPoolExecutor(paths.WORKERS) as p:
        Z = dict(zip(P, p.map(lz.pack, P.values())))
    import medal

    f = [x for x in medal.LAYOUTS if ".ENG." in x][0]
    P[f] = medal.layout(P.get(f) or lz11(open(f, "rb").read()))  # the file buttons, with the Extra medal
    Z[f] = lz.pack(P[f])
    for a, b in twins().items():
        old = open(a, "rb").read()
        if a in P:
            c = Z[a]
            assert lz11(c) == P[a]
            out[b] = c
        else:
            out[b] = old
    assert set(P) <= set(twins()), set(P) - set(twins())
    for a in titles.FAMILIES:  # Extra Mode's own copies with "EX"
        f = a + ".ENG.arc.cmp"
        d = titles.layout(f, data=P.get(f))
        c = lz.pack(d)
        assert lz11(c) == d
        out[titles.newname(f).replace("ENG.", "TUR.")] = c
    import items

    f = items.TURK
    d = items.one(P.get(f) or lz11(open(f, "rb").read()))
    c = lz.pack(d)
    assert lz11(c) == d
    out[titles.newname(f).replace("ENG.", "TUR.")] = c  # ...and its golden 1-Up
    print("Turkish:", n, "text files,", len(P), "files with new pictures,", len(out), "files in all")
    return out


if __name__ == "__main__":
    os.chdir(paths.ORIGINAL)
    sys.stdout.reconfigure(errors="replace")
    names = [a for a in sys.argv[1:] if a[0] != "-"]
    en = short(EN)
    tr = texts(en)
    names = names or list(en)
    W = Width()
    west = [short(l) for l in WEST]
    n, m = check(names, en, tr, W, west)
    for f, k, v in m[:40]:
        print("NOT TRANSLATED %s %s|%s" % (f, k, v.replace("\n", "\\n")))
    if "-same" in sys.argv:
        for f in names:
            for k, v in en[f].items():
                if tr[f][k] == v and re.search("[A-Za-z]{2}", CODE.sub("", v)):
                    print("SAME", f, k, v.replace("\n", "\\n"))
    print("%d texts in %d files, %d with remarks, %d not translated" % (sum(len(en[f]) for f in names), len(names), n, len(m)))
