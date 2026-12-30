"""Builds the whole Extra Mode mod into the folder mod (started by build.py, inside work/original).
Extra Mode has its OWN copies of the maps (map/StpX), so the story and Meta Knightmare keep the originals."""

import glob
import os
import re
from multiprocessing import Pool

import build_extra as B
import more as X
import paths
import tomato as T
from kpr import load, lz11, objects, s

OUT = paths.MOD.replace("\\", "/") + "/"


def put(rel, data):
    p = OUT + rel
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if not (os.path.exists(p) and open(p, "rb").read() == data):
        open(p, "wb").write(data)
    return rel


def one_map(f):
    o = load(f)
    d = bytearray(o)
    m = re.search(r"Level([1-6])", f)
    n = k = 0
    want = []
    for sec, b, x in objects(o):
        c = B.plan(int(m[1]), sec, x) if m else {}
        if m and T.drinks(x, sec):
            c = {**c, "kind": "MTomato"}
            k += 1
        for q, v in c.items():
            B.setstr(d, b, q, v)
        want.append((sec, {**x, **c}))
        n += bool(c)
    d = bytes(d)
    assert len(d) == len(o) and [(a, x) for a, _, x in objects(d)] == want, f
    if f in T.SPOTS:
        x, y = T.SPOTS[f]
        w = T.free_wuid(f)
        d = T.add_item(d, x, y, w)
        new = (6, dict(wuid=w, x=x, y=y, itemAppearKind="All", itemCategory="Item", kind="MTomato", variation="Fixed"))
        got = [(a, x) for a, _, x in objects(d)]
        i = got.index(new)
        assert got[:i] + got[i + 1 :] == want, f
    L = X.plan(os.path.dirname(f)).get(f, []) if m else []  # more enemies
    if L:
        old = objects(d)
        at = {b: x for q, b, x in old if q == 8}
        d = X.add(d, L)
        got = objects(d)
        e = [(8, {**at[b], "x": x, "y": y, "wuid": w}) for b, x, y, w in L]
        assert [t for t in got if t[1] in {t[1] for t in old}] == old and [
            (q, x) for q, b, x in got if b not in {t[1] for t in old}
        ] == e, f
    return put("romfs/" + f.replace("map/Step/", "map/StpX/"), d), n, k, f, len(L)


def maps():
    fs = [f.replace("\\", "/") for f in sorted(glob.glob("map/Step/Level[1-7]/**/*.dat", recursive=True))] + [
        "map/Step/Etc/ArenaEx/Boss%d.dat" % i for i in (10, 11, 12, 15)
    ]
    with Pool(paths.WORKERS) as p:
        R = p.map(one_map, fs, chunksize=8)
    dr = [r[3] for r in R if r[2]]
    print(
        "maps",
        len(R),
        "| objects changed",
        sum(r[1] for r in R),
        "| tomatoes: before bosses, in the extra fights and the Soul fight",
        len(T.SPOTS),
        ", instead of energy drinks",
        sum(r[2] for r in R),
        "in",
        len(dr),
        "rooms | more enemies",
        sum(r[4] for r in R),
        "in",
        sum(r[4] > 0 for r in R),
        "rooms",
    )
    return [r[0] for r in R] + [put("romfs/fdg/Archive.dat", T.archive(dr))]


def code():
    import patch_code as P

    o, _ = P.build()
    return [put("exefs/code.ips", P.ips(o))]


def menu():
    import lz
    import menu_script as M
    import menu_text

    new = M.build()
    c = lz.pack(new)
    assert lz11(c) == new
    r = [put("romfs/mint/Etc.bin.cmp", c)] + [put("romfs/" + k, v) for k, v in menu_text.build().items()]
    print("menu: script", len(c), "bytes (original %d) and" % os.path.getsize("mint/Etc.bin.cmp"), len(r) - 1, "languages")
    return r


def cubes():
    import gold

    r = [put("romfs/" + k, v) for k, v in gold.build().items()]
    print("gold Code Cubes:", len(r), "files")
    return r


def titles():
    import titles as X

    r = [put("romfs/" + k, v) for k, v in X.build().items()]
    print("EX titles:", len(r), "files")
    return r


def credit():
    import credit as X

    return [put("romfs/" + k, v) for k, v in X.build().items()]


def turkish():
    import turkish as X

    return [put("romfs/" + k, v) for k, v in X.build().items()]


def items():
    import items as X

    r = [put("romfs/" + k, v) for k, v in X.build().items()]
    print("stars and 1-Ups:", len(r), "files")
    return r


def medal():
    import medal as X

    r = [put("romfs/" + k, v) for k, v in X.build().items()]
    print("Extra medal:", len(r), "files")
    return r


def music():
    import music as X

    r = [put("romfs/" + k, v) for k, v in X.files().items()]
    print("boss music:", len(r), "tracks")
    return r


def armor(i):
    import armor as X

    r = [put("romfs/" + k, v) for k, v in X.build(X.GROUPS[i]).items()]
    print("white Robobot Armor, part %d:" % (i + 1), len(r), "files")
    return r


def armor1():
    return armor(0)


def armor2():
    return armor(1)


def armor3():
    return armor(2)


def part(n):
    import contextlib
    import io
    import time

    b = io.StringIO()
    t = time.time()
    with contextlib.redirect_stdout(b):
        r = globals()[n]()
    return r, b.getvalue() + "   (%s: %.0f s)\n" % (n, time.time() - t), 0


if __name__ == "__main__":
    import time
    from concurrent.futures import ProcessPoolExecutor

    t0 = time.time()
    with ProcessPoolExecutor(paths.WORKERS) as p:  # the parts do not depend on each other
        R = [
            p.submit(part, n)
            for n in ("turkish", "titles", "cubes", "menu", "code", "credit", "music", "items", "medal", "armor1", "armor2", "armor3")
        ]
        made = maps()
        for r in R:
            x, o, s = r.result()
            print(o, end="")
            made += x
    print("%.0f s" % (time.time() - t0))
    assert len(set(made)) == len(made), "two parts of the mod write the same file"
    # drop files from earlier builds that are no longer part of the mod (only inside this build folder)
    have = {os.path.relpath(os.path.join(r, x), OUT).replace("\\", "/") for r, _, fs in os.walk(OUT) for x in fs}
    for x in have - set(made):
        os.remove(OUT + x)
    print("files", len(made), "| bytes", sum(os.path.getsize(OUT + x) for x in made), "| removed old", len(have - set(made)))
