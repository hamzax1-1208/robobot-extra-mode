"""Where everything is. Scripts that read game files run inside work/original, so they can use the game's own file names."""

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXTS = os.path.join(ROOT, "turkish")  # the Turkish translation
SONGS = os.path.join(ROOT, "songs")  # your own boss music (optional)
MOD = os.path.join(ROOT, "mod", "0004000000183600")  # the finished mod

WORK = os.path.join(ROOT, "work")  # everything below can be deleted at any time
ORIGINAL = os.path.join(WORK, "original")  # the files taken out of your copy of the game
PROGRAM = os.path.join(WORK, "program.bin")  # the game's program, unpacked
NAMES = os.path.join(WORK, "names.txt")  # the names of all files in the game
CACHE = os.path.join(WORK, "cache")  # finished parts, so that a second build is quick
MUSIC = os.path.join(WORK, "music")  # songs in the game's format

FONTS = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts")
WORKERS = min(6, os.cpu_count() or 1)  # processes that work side by side
