"""Builds the Extra Mode mod for Kirby: Planet Robobot from your own copy of the game.

    python build.py [GAME FILE]

GAME FILE is a decrypted .cci or .3ds file. Without it, the file is looked for in the folder "game".
The finished mod is written to mod/0004000000183600. The game file is only read, and nothing is sent anywhere."""

import glob
import hashlib
import importlib.util
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(ROOT, "tools")
sys.path.insert(0, TOOLS)
PACKAGES = {"numpy": "numpy", "PIL": "pillow", "keystone": "keystone-engine"}
LONGEST = 118  # characters in the longest file name inside this folder (Windows allows 259 with everything before it)
FONTS = ("ariblk.ttf", "timesbd.ttf", "impact.ttf")  # for a few letters in the Turkish pictures and the EX badge


def check_computer():
    from gamefile import Problem
    import paths

    if sys.version_info < (3, 12) or sys.maxsize < 2**32:
        raise Problem("Python 3.12 or newer (64-bit) is needed. This is %s." % sys.version.split()[0])
    if len(ROOT) + LONGEST > 259:
        raise Problem("This folder is too deep for Windows. Please move it to a shorter place, for example C:\\ExtraMode.")
    missing = [p for m, p in PACKAGES.items() if importlib.util.find_spec(m) is None]
    if missing:
        raise Problem("Missing Python packages: %s\nInstall them with:  python -m pip install -r requirements.txt" % ", ".join(missing))
    fonts = [f for f in FONTS if not os.path.exists(os.path.join(paths.FONTS, f))]
    if fonts:
        raise Problem("These Windows fonts are missing in %s: %s" % (paths.FONTS, ", ".join(fonts)))


def find_game(args):
    from gamefile import Problem

    if args:
        if not os.path.isfile(args[0]):
            raise Problem("There is no file\n  %s" % args[0])
        return args[0]
    found = [f for e in ("cci", "3ds") for f in glob.glob(os.path.join(ROOT, "game", "*." + e))]
    if len(found) != 1:
        raise Problem(
            'Drag your game file (.cci or .3ds) onto "Build the mod.bat",\nor put it into the folder "game" (there %s now).'
            % ("is none" if not found else "are %d" % len(found))
        )
    return found[0]


def compare(folder):
    """how many files are the same as in the build that was tested in the game -> (same, all files with a known checksum, names of the others)"""
    with open(os.path.join(TOOLS, "tested.sha256"), encoding="utf-8") as f:
        known = dict(reversed(line.split(None, 1)) for line in f.read().splitlines())
    other = []
    for name, checksum in known.items():
        path = os.path.join(folder, name)
        if not os.path.exists(path) or hashlib.sha256(open(path, "rb").read()).hexdigest() != checksum:
            other.append(name)
    return len(known) - len(other), len(known), other


def main(args):
    begin = time.time()
    check_computer()
    import gamefile
    import music
    import paths

    path = find_game(args)
    print("Reading your game file ...", flush=True)
    game = gamefile.take_out(path)
    songs = music.prepare(game)
    print("Building the mod, this takes a minute or two ...", flush=True)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    if subprocess.run([sys.executable, os.path.join(TOOLS, "make_mod.py")], cwd=paths.ORIGINAL, env=env).returncode:
        raise SystemExit("\nThe build stopped with an error (see above).")
    same, known, other = compare(paths.MOD)
    if songs and "exefs/code.ips" in other:  # with songs the program patch knows their names too
        other.remove("exefs/code.ips")
        known -= 1
    print("\nDone in %.0f seconds: %d of %d files are identical to the tested build." % (time.time() - begin, same, known))
    if other:
        print("Different: %s%s" % (", ".join(other[:5]), " ..." if len(other) > 5 else ""))
        print("Small differences in pictures are normal with other versions of Windows fonts or Python packages.")
    print("Boss music: %s" % (", ".join(songs) + " from your folder" if songs else "the game's own"))
    print("\nThe mod is in\n  %s" % paths.MOD)
    print("In Azahar: right-click the game, Open, Mods Location, and copy the folders exefs and romfs in there.")


if __name__ == "__main__":
    if sys.version_info < (3, 12):
        sys.exit("Python 3.12 or newer is needed. This is %s." % sys.version.split()[0])
    from gamefile import Problem

    try:
        main(sys.argv[1:])
    except Problem as problem:
        sys.exit("\n%s" % problem)
