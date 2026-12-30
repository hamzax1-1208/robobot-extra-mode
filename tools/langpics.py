"""The language versions of the layout archives and of the pictures in them"""

import collections
import glob
import re

import darc
from kpr import lz11


def fam(f):
    return re.sub(r"\.(?:(?:US|EU|JP)_)?(?:ENG|GER|FRA|SPA|ITA|JPN)\.arc\.cmp$|\.(?:US|EU|JP)\.arc\.cmp$|\.arc\.cmp$", "", f)


def lang(f):
    m = re.search(r"\.((?:(?:US|EU|JP)_)?(?:ENG|GER|FRA|SPA|ITA|JPN)|US|EU|JP)\.arc\.cmp$", f)
    return m[1] if m else "-"


def key(k):
    return re.sub(r"_(?:(?:US|EU|JP)_)?(?:ENG|GER|FRA|SPA|ITA|JPN|JP|US|EU)(?=\.bclim$|_|$)", "", k)


def arcs():
    F = collections.defaultdict(dict)
    for f in sorted(glob.glob("lyt/**/*Lang*.cmp", recursive=True)):
        f = f.replace("\\", "/")
        F[fam(f)][lang(f)] = f
    return F


def versions(fam, only=None):
    """{picture: {language: stored bytes}}"""
    R = {}
    for l, f in arcs()[fam].items():
        for k, x in darc.read(lz11(open(f, "rb").read())).items():
            if k.endswith(".bclim"):
                q = key(k).split("/")[-1][:-6]
                if not only or q in only:
                    R.setdefault(q, {})[l] = x
    return R
