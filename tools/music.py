"""Your own boss music for Extra Mode (optional). Audio files in the folder "songs" replace the music of the last fights;
the name of the file says which one (see FIGHTS), and any format Windows can play will do.

A song plays to its end and then starts again. A line in songs/loops.txt gives it a better place to jump back:

    NAME  CUT  FROM-TO  LENGTH

CUT = seconds to leave out at the beginning, FROM-TO = where in the song the jump may happen (seconds), LENGTH = how far it
jumps back (seconds). The exact place is found by comparing the sound before and after the jump.

prepare(game) turns the songs into the game's music format (work/music); files() and patterns() are used by the build."""

import glob
import hashlib
import os
import subprocess
import sys

import paths

FIGHTS = {  # name of the song: (music file of the game that it replaces in Extra Mode, fight)
    "haltmann": ("TRT_LP_TTIDM2", "President Haltmann 2.0"),
    "darkmatter": ("K2Boss", "Dark Matter Clone"),
    "sectonia": ("TRT_LP_TTQUEEN1", "Sectonia Clone"),
    "galacta": ("b_machine01", "Galacta Knight, first part"),
    "galacta2": ("TRT_LP_TTGNIGHT1", "Galacta Knight, second part"),
}
FORMATS = (".mp3", ".m4a", ".aac", ".flac", ".wav", ".wma", ".ogg", ".opus")
LOOPS = os.path.join(paths.SONGS, "loops.txt")
RATE = 32000  # like the game's own music
BLOCK = 14336  # samples in one block of a music file; a loop can only start at the beginning of a block
CONVERTER = os.path.join(paths.WORK, "cstm.exe")


def original(stream):
    return "snd/stream/%s.dspadpcm.bcstm" % stream


def finished(name):
    return os.path.join(paths.MUSIC, name + ".bcstm")


def songs():
    """{name: audio file} of the songs that are there, in the order of the fights"""
    from gamefile import Problem

    found = {}
    for name in FIGHTS:
        files = [f for f in glob.glob(os.path.join(paths.SONGS, name + ".*")) if f.lower().endswith(FORMATS)]
        if len(files) > 1:
            raise Problem('There is more than one song for "%s" in the folder "songs". Please keep one.' % name)
        if files:
            found[name] = files[0]
    return found


def loops():
    """{name: (cut, from, to, length)} from songs/loops.txt"""
    from gamefile import Problem

    result = {}
    if os.path.exists(LOOPS):
        for line in open(LOOPS, encoding="utf-8-sig"):
            line = line.split("#")[0].split()
            if not line:
                continue
            try:
                name, cut, place, length = line
                low, high = place.split("-")
                result[name] = float(cut), float(low), float(high), float(length)
                assert name in FIGHTS
            except (ValueError, AssertionError):
                raise Problem("songs/loops.txt: this line cannot be read: %s" % " ".join(line)) from None
    return result


def files():
    """{file in the mod: contents}"""
    return {"sne/stream/%s.dspadpcm.bcstm" % FIGHTS[n][0]: open(finished(n), "rb").read() for n in songs()}


def patterns():
    """names for the program patch: these files have an Extra Mode copy"""
    return ["snd/stream/%s." % FIGHTS[n][0] for n in songs()]


def prepare(game):
    """makes every song that is new or changed -> names of the fights with a song"""
    from gamefile import Problem, write

    todo, loop = [], loops()
    for name, path in songs().items():
        recipe = [open(path, "rb").read(), repr(loop.get(name)).encode()] + [
            open(os.path.join(paths.ROOT, "tools", f), "rb").read() for f in ("music.py", "tune.py", "cstm.cs")
        ]
        stamp = hashlib.sha256(b"|".join(hashlib.sha256(r).digest() for r in recipe)).hexdigest()
        note = finished(name) + ".txt"
        if not (os.path.exists(finished(name)) and os.path.exists(note) and open(note).read() == stamp):
            write(os.path.join(paths.ORIGINAL, original(FIGHTS[name][0])), game.read(original(FIGHTS[name][0])))
            todo.append((name, path, note, stamp))
    if todo:
        print("Converting %d song%s ..." % (len(todo), "s" if len(todo) > 1 else ""), flush=True)
        converter()
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        jobs = [
            subprocess.Popen(
                [sys.executable, os.path.abspath(__file__), n, p],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
            )
            for n, p, _, _ in todo
        ]
        for job, (name, path, note, stamp) in zip(jobs, todo):
            text = job.communicate()[0].strip()
            if job.returncode:
                raise Problem("The song %s could not be converted:\n%s" % (os.path.basename(path), text[-1500:]))
            print("  " + text, flush=True)
            write(note, stamp.encode())
    return [FIGHTS[n][1] for n in songs()]


def converter():
    """cstm.exe is made from cstm.cs with the compiler that every Windows has"""
    from gamefile import Problem

    source = os.path.join(paths.ROOT, "tools", "cstm.cs")
    if os.path.exists(CONVERTER) and os.path.getmtime(CONVERTER) > os.path.getmtime(source):
        return
    compiler = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe")
    if not os.path.exists(compiler):
        raise Problem("Own songs need the .NET Framework 4 of Windows, and it was not found:\n  %s" % compiler)
    r = subprocess.run([compiler, "/nologo", "/optimize+", "/out:" + CONVERTER, source], capture_output=True, text=True)
    if r.returncode:
        raise Problem("The music converter could not be made:\n%s" % (r.stdout + r.stderr))


def run(*command, exact=True):
    r = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode < 0 or r.returncode and exact:
        raise SystemExit((r.stdout + r.stderr).strip())


# ---------- the loop
def exact(m, r, e, d, z=0.03, w=2.5):
    """loop length to the sample: best match of the sound around e-d with the sound around e"""
    i = int((e - d) * r)
    a = max(0, i - int(w * r))
    A = m[a : i + int(w * r)]
    j = a + int(round(d * r))
    k = int(z * r)
    B = m[j - k : j + len(A) + k]
    n = tune.good(len(A) + len(B))
    c = np.fft.irfft(np.fft.rfft(B, n) * np.conj(np.fft.rfft(A, n)), n)[: 2 * k + 1]
    s = np.concatenate([[0], np.cumsum(B.astype(np.float64) ** 2)])
    c = c / np.sqrt((s[len(A) : len(A) + 2 * k + 1] - s[: 2 * k + 1]) * (A**2).sum() + 1e-9)
    t = int(np.argmax(c))
    return int(round(d * r)) + t - k, float(c[t])


def jump(m, r, length, low, high):
    """the moment between low and high where the sound before and after the jump is most alike, right before a strong beat"""
    hop, win, k = r // 200, 1024, 200
    w = np.hanning(win)
    f = np.fft.rfftfreq(win, 1 / r)
    e = np.geomspace(80, 12000, 41)
    band = [(f >= e[i]) & (f < max(e[i + 1], e[i] + r / win)) for i in range(40)]

    def bands(a, z):
        i = np.arange(int(a * r), int(z * r), hop)
        X = np.abs(np.fft.rfft(np.stack([m[j - win // 2 : j + win // 2] * w for j in i]), axis=1))
        return np.log10(np.stack([X[:, q].mean(1) if q.any() else X[:, 0] for q in band], 1) + 1e-2)

    def mean(v, a, z):
        c = np.concatenate([[0], np.cumsum(v)])
        i = np.arange(len(v))
        return (c[np.clip(i + z, 0, len(v))] - c[np.clip(i + a, 0, len(v))]) / (z - a)

    P = 2.0
    A = bands(low - P, high + P)
    B = bands(low - P - length / r, high + P - length / r)
    n = min(len(A), len(B))
    A, B = A[:n], B[:n]
    d = np.abs(A - B).mean(1)
    on = np.maximum(np.diff(B, axis=0, prepend=B[:1]), 0).mean(1) + np.maximum(np.diff(A, axis=0, prepend=A[:1]), 0).mean(1)
    cost = mean(d, -20, 20) + 0.8 * mean(d, -100, 100) + 0.5 * mean(d, -390, 390) - 0.9 * np.minimum(mean(on, 0, 4), 0.25)
    cost[: int(P * k)] = 9
    cost[-int(P * k) :] = 9
    return low - P + int(np.argmin(cost)) / k


def looped(a, r, cut, low, high, length):
    """-> (samples, start of the loop): the song up to the jump, faded into the place it jumps to"""
    m = a.mean(1)
    if not 2 < low <= high < len(a) / r - 2 or low - length < 2.5:
        raise SystemExit("songs/loops.txt does not fit this song (%.1f s long)" % (len(a) / r))
    D, match = exact(m, r, (low + high) / 2, length)
    e = jump(m, r, D, low, high)
    x = tune.resample(a, r, RATE)
    E = int(round(e * RATE))
    S = E - int(round(D * RATE / r))
    f = int(0.045 * RATE)
    t = (np.arange(f) + 0.5) / f
    u, v = x[E - f : E].copy(), x[S - f : S].copy()
    c = float((u * v).sum() / np.sqrt((u**2).sum() * (v**2).sum() + 1e-9))
    g1, g2 = np.cos(t * np.pi / 2), np.sin(t * np.pi / 2)
    g = 1 / np.sqrt(1 + 2 * max(c, 0) * g1 * g2)
    y = x[:E].copy()
    y[E - f :] = (u * g1[:, None] + v * g2[:, None]) * g[:, None]
    c0 = int(cut * RATE)
    y = y[c0:]
    s0 = S - c0
    k = -s0 % BLOCK
    return np.concatenate([y, x[S : S + k]]), s0 + k


def whole(a, r):
    """-> (samples, start of the loop): the whole song without the silence at both ends, then from the beginning again"""
    x = tune.resample(a, r, RATE)
    loud = np.nonzero(np.abs(x).max(1) > 0.01)[0]
    if not len(loud) or loud[-1] - loud[0] < 5 * RATE:
        raise SystemExit("the song is silent or shorter than 5 seconds")
    y = x[max(0, loud[0] - RATE // 50) : loud[-1] + RATE // 5].copy()
    n = RATE // 20
    y[-n:] *= np.linspace(1, 0, n)[:, None]
    return np.concatenate([y, y[:BLOCK]]), BLOCK  # the first block comes again at the end, so the loop can start at the second one


def limit(a, top=0.97):
    """turns loud peaks down so that nothing is cut off"""
    from numpy.lib.stride_tricks import sliding_window_view

    p = np.abs(a).max(1)
    g = np.minimum(1, top / np.maximum(p, 1e-9))
    if g.min() == 1:
        return a
    n = 161
    q = sliding_window_view(np.pad(g, (n, n), constant_values=1), n).min(1)
    w = np.hanning(n + 2)[1:-1]
    w /= w.sum()
    q = np.convolve(q, w, "same")[n // 2 + 1 :][: len(g)]
    return a * np.minimum(q, g)[:, None]


def make(name, path):
    """one song -> work/music/NAME.bcstm, as loud as the music it replaces"""
    stream, fight = FIGHTS[name]
    old = os.path.join(paths.ORIGINAL, original(stream))
    os.makedirs(paths.MUSIC, exist_ok=True)
    wav, old_wav = (os.path.join(paths.MUSIC, name + e) for e in (".wav", "_old.wav"))
    run("powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(paths.ROOT, "tools", "decode.ps1"), path, wav)
    a, r = tune.load(wav)
    settings = loops().get(name)
    y, start = looped(a, r, *settings) if settings else whole(a, r)
    n = min(int(0.02 * RATE), len(y))
    if settings:
        y[:n] *= np.linspace(0, 1, n)[:, None]
    run(CONVERTER, "dec", old, old_wav, exact=False)  # a few entries in the game's own files differ, that is no mistake
    y = limit(y * 10 ** ((tune.lufs(*tune.load(old_wav)) - tune.lufs(y, RATE)) / 20))
    tune.save(wav, y, RATE)
    run(CONVERTER, "enc", old, wav, finished(name), str(start))
    run(CONVERTER, "dec", finished(name), old_wav)
    for f in (wav, old_wav):
        os.remove(f)
    print("%s: %s, plays %.1f s, then again from %.1f s" % (fight, os.path.basename(path), len(y) / RATE, start / RATE))


if __name__ == "__main__":
    import numpy as np
    import tune

    make(sys.argv[1], sys.argv[2])
