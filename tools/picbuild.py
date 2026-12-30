"""Puts the Turkish pictures into the layout archives and models. Every job of trpics.py (and the two of models.py) is
drawn in its own process; results are kept in work/cache/pictures and drawn again when a script changed.
picbuild.py [NAME ...] : draw what is new and list what goes where ; build() -> {English file: new contents, unpacked}"""

import os
import sys

import paths

H_ = os.path.dirname(os.path.abspath(__file__))
import hashlib
import json
import struct
import subprocess

import numpy as np

STORE = os.path.join(paths.CACHE, "pictures")
SCRIPTS = "trpics style trbank rim geo signs serif arcs comic btn models pic clim bch bcfnt fontlook langpics".split()
ONLY = {
    "models": lambda n: n.startswith("model/"),
    "btn": lambda n: n.startswith(("model/", "TitleMenu/")),
}  # scripts that matter for some jobs only


def stamp(n):
    h = hashlib.sha1()
    [h.update(open(os.path.join(H_, s + ".py"), "rb").read()) for s in SCRIPTS if ONLY.get(s, lambda n: True)(n)]
    return h.hexdigest()


def names():
    import trpics

    return list(trpics.JOBS) + ["model/File", "model/Arrow"]


def store(n):
    return os.path.join(STORE, n.replace("/", "_") + ".npz")


def fresh(n):
    try:
        return str(np.load(store(n))["stamp"]) == stamp(n)
    except (OSError, KeyError, ValueError):
        return False


def draw(n):
    """one job -> file with pictures (pic:NAME) and the other wishes (panes, source) as text"""
    s = stamp(n)
    A = {}
    X = {}
    if n.startswith("model/"):
        import models

        A["pic:texture"] = models.fileface() if n == "model/File" else models.bolge()
    else:
        import trpics

        for k, v in trpics.JOBS[n]().items():
            if isinstance(v, (dict, str)):
                X[k] = v
            else:
                a = np.asarray(v[0])
                assert a.dtype == np.uint8 and a.shape[2] == 4, (n, k, a.dtype, a.shape)
                A["pic:" + k] = a
    os.makedirs(STORE, exist_ok=True)
    f = store(n)
    np.savez_compressed(f + ".new.npz", stamp=s, more=json.dumps(X), **A)
    os.replace(f + ".new.npz", f)
    print("%s: %d pictures" % (n, len(A)))


def load(n):
    z = np.load(store(n))
    return {k[4:]: z[k] for k in z.files if k.startswith("pic:")}, json.loads(str(z["more"]))


def refresh(only=None, jobs=None):
    """draws everything that is missing or old, several processes side by side (at most half of the processor)"""
    L = [n for n in (only or names()) if not fresh(n)]
    jobs = jobs or max(2, (os.cpu_count() or 4) // 2)
    run = []
    bad = []
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")

    def end(n, p):
        o = p.communicate()[0].decode("utf-8", "replace")
        if p.returncode:
            bad.append((n, o[-1500:]))

    for n in L:
        while len(run) >= jobs:
            run[0][1].wait() if all(p.poll() is None for _, p in run) else None
            for r in [r for r in run if r[1].poll() is not None]:
                end(*r)
                run.remove(r)
        run.append(
            (
                n,
                subprocess.Popen(
                    [sys.executable, os.path.abspath(__file__), "-draw", n], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env
                ),
            )
        )
    for r in run:
        end(*r)
    for n, o in bad:
        print("PROBLEM", n, "\n", o)
    assert not bad, "%d jobs failed" % len(bad)
    return L


# ---------- archives
def entries(d):
    u = lambda o: struct.unpack_from("<I", d, o)[0]
    tab = u(0x10)
    n = u(tab + 8)
    names_ = tab + 12 * n
    R = {}

    def nm(i):
        o = names_ + (u(tab + 12 * i) & 0xFFFFFF)
        e = o
        while d[e : e + 2] != b"\0\0":
            e += 2
        return bytes(d[o:e]).decode("utf-16le")

    def walk(i, end, pre):
        while i < end:
            isdir = u(tab + 12 * i) >> 24
            a, b = u(tab + 12 * i + 4), u(tab + 12 * i + 8)
            if isdir:
                walk(i + 1, b, pre + nm(i) + "/")
                i = b
            else:
                R[pre + nm(i)] = (tab + 12 * i, a, b)
                i += 1

    walk(1, n, "")
    return R


def replace(d, k, blob):
    """file k of the archive gets new contents; longer ones go to the end (pictures start at multiples of 128)"""
    d = bytearray(d)
    e, a, n = entries(d)[k]
    if len(blob) <= n and len(blob) == n:
        d[a : a + n] = blob
        return bytes(d)
    while len(d) % 128:
        d.append(0)
    struct.pack_into("<II", d, e + 4, len(d), len(blob))
    d += blob
    struct.pack_into("<I", d, 0xC, len(d))
    return bytes(d)


def picture(v, a):
    """new bytes of the picture v; another width is possible while the stored size (powers of two) stays the same"""
    import clim
    import pic

    w, h = clim.info(v)[:2]
    if a.shape[:2] != (h, w):
        p2 = lambda x: max(8, 1 << int(np.ceil(np.log2(x))))
        assert (p2(a.shape[1]), p2(a.shape[0])) == (p2(w), p2(h)), ("stored size", a.shape, w, h)
        v = bytearray(v)
        struct.pack_into("<HH", v, len(v) - 0xC, a.shape[1], a.shape[0])
        v = bytes(v)
    n = pic.enc(v, a)
    assert len(n) == len(v)
    return n


def panes(v, want):
    """changed places and sizes in a layout file"""
    import clyt

    P = {r["name"]: r for r in clyt.panes(v)}
    v = bytearray(v)
    for k, c in want.items():
        p = P[k]["at"]
        if "org" in c:
            v[p + 9] = c["org"]
        if "pos" in c:
            struct.pack_into("<%df" % len(c["pos"]), v, p + 36, *c["pos"])
        if "size" in c:
            struct.pack_into("<2f", v, p + 68, *c["size"])
        assert set(c) <= {"org", "pos", "size"}, c
    return bytes(v)


def build(show=False):
    import darc
    import langpics
    import trpics
    from kpr import lz11

    refresh()
    arcs = langpics.arcs()
    out = {}
    twin = {}
    done = {}
    rd = lambda f: lz11(open(f, "rb").read())
    short = lambda k: langpics.key(k).split("/")[-1]
    en = lambda v: next((v[l] for l in ("ENG", "US_ENG") if l in v), None)
    for n in trpics.JOBS:
        A, X = load(n)
        V = arcs["lyt/" + n]
        f = en(V)
        d = rd(V[X.pop("source")] if "source" in X else f)
        E = darc.read(d)
        used = []
        eng = darc.read(rd(f))
        for k, v in E.items():
            s = short(k)
            if k.endswith(".bclim") and s[:-6] in A:
                a = A[s[:-6]]
                e = next(x for q, x in eng.items() if short(q) == s) if any(short(q) == s for q in eng) else v
                try:
                    b = picture(v, a)
                except AssertionError:
                    b = picture(e, a)  # the English picture fits
                d = replace(d, k, b)
                used.append(s[:-6])
                twin.setdefault(e, (n, b))
            elif k.endswith(".bclyt") and s in X:
                d = replace(d, k, panes(v, X.pop(s)))
        assert not set(A) - set(used), (n, "not in the archive", set(A) - set(used))
        assert not X, (n, "left over", list(X))
        out[f] = d
        done[f] = used
    for n, v in arcs.items():  # the same picture in other archives
        f = en(v)
        if not f:
            continue
        d = out.get(f) or rd(f)
        hit = []
        for k, x in darc.read(d).items():
            if k.endswith(".bclim") and x in twin and twin[x][0] != n:
                d = replace(d, k, twin[x][1])
                hit.append(short(k)[:-6] + " from " + twin[x][0])
        if hit:
            out[f] = d
            done.setdefault(f, [])
            done[f] += hit
    import models

    for n, t, q in (("model/File", models.FILE, models.quads), ("model/Arrow", models.ARROW, bytes)):
        f = t % "ENG"
        out[f] = q(models.put(open(f, "rb").read(), load(n)[0]["texture"]))
        done[f] = ["texture"]
    if show:
        for f in done:
            print(f, len(done[f]), " ".join(done[f][:14]), "..." if len(done[f]) > 14 else "")
    print("pictures: %d in %d files" % (sum(map(len, done.values())), len(out)))
    return out


if __name__ == "__main__":
    os.chdir(paths.ORIGINAL)
    if sys.argv[1:2] == ["-draw"]:
        draw(sys.argv[2])
    else:
        import time

        t = time.time()
        L = refresh(sys.argv[1:] or None)
        print("drawn: %d of %d, %.0f s" % (len(L), len(names()), time.time() - t))
        if len(sys.argv) == 1:
            build(True)
