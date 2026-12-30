"""More enemies for Extra Mode, in fair places: a copy of an enemy the room already has (so its model is loaded).
Walkers stand on open flat floor of a platform where the original game put a walker too, flyers in open air next to an
original flyer (so Kirby can get there), away from the entrance, doors, switches and other enemies. At most 4 per room,
about one for every three. Only Extra Mode's own maps get them.
plan(stage folder) -> {map: [(offset of the enemy to copy, x, y, wuid)]} ; add(map data, that list) -> new map data"""

import glob
import struct

from kpr import load, objects, u32

KINDS = set(
    """Helmetwaddledee Mechwaddledee Waddledoo Waddledee Sirkibble Broomhatter Mechcappy Cappy Bladeknight Poppybrosjr Chilly Sparky Gabon Rocky Hothead Noddy Spynam Flamer Galbo
Knucklejoe Venog Wester Chip Elec Sheld Walky Bomber Wonkey Labo Workers Craby DoctorEnemy Simirror Wheelie Kabu""".split()
)
MOVES = set(
    "WalkTurnCliff WalkStraight WalkAround Wait Straight TurnCliff Walk Move Pursuit Search Jump WalkAttack ThrowUp AttackRotation WalkAdjust Dash Attack MoveStraight MoveAround MoveTurnCliff".split()
)
FLYERS = {
    "Mechscarfy": {"Wait", "Pursuit"},
    "Mechbrontoburt": {"Fly", "Sin", "UpDown", "WaitPursuit"},
    "Propeller": {"Wait"},
    "Brontoburt": {"UpDown"},
    "Scarfy": {"Wait"},
    "Blipper": {"Pursuit", "MoveAround"},
    "Squishy": {"Pursuit", "MoveStraight"},
    "Mamatee": {"Pursuit", "MoveAround"},
}  # (the last three swim)
CALM = {
    "AreaDollyCamera",
    "AreaRotationCamera",
    "ProjectionMapCamera",
    "AreaLock",
    "ArrowBoard",
    "VisualPiece",
    "AreaFlow",
}  # cameras and other things without a body
GATES = {
    "StartPortal": 8,
    "Door": 6,
    "DoorLarge": 8,
    "DoorGoal": 6,
    "DoorAllowArmor": 6,
    "WarpPipe": 6,
    "ThreeDWarpStar": 5,
    "ThreeDWarpFloor": 5,
    "WarpStar": 6,
    "WarpMachine": 6,
    "ArmorLandingField": 6,
    "TransPod": 6,
    "CannonBlow": 5,
    **{
        k: 6
        for k in "SlideBlock DiceH5 RecklessRunCar HeaterPanel RotIronHammerX RotIronBallY PoisonGas RotGasBurnerX BoxWater CarryHeavyBox LaneCrossOverBar EnemyGenerateBox BigCan Gondola ArmorMBoss".split()
    },
}  # Kirby arrives here or leaves from here, and big or moving things: distance to keep, in blocks
B16 = 16
FREE = bytes(4)
WATER = bytes((8, 0, 0, 0))
LIMIT = 4
TALL = 3
FLOORS = {
    bytes((a, 0, b, 0)) for a in (0, 0x80, 2) for b in (1, 0x1A, 0x27)
}  # solid ground, the two kinds of thin platforms (2 and 80 = marks without influence on the shape)


class Room:
    def __init__(s, f):
        s.f = f
        s.d = load(f)
        d = s.d
        o = u32(d, 0x14 + 8)
        p = u32(d, o)
        s.W, s.H = u32(d, p), u32(d, p + 4)
        s.q = p + 8
        s.O = list(objects(d))
        s.E = [(b, x) for q, b, x in s.O if q == 8]
        p = u32(d, 0x14)
        assert (u32(d, p), u32(d, p + 4)) == (s.W, s.H)
        s.B = {
            (i % s.W, i // s.W) for i, v in enumerate(struct.unpack_from("<%dh" % (s.W * s.H), d, p + 8)) if v >= 0
        }  # layer 0: breakable blocks (some are up to 3 cells wide, the layer only names one of them)

    def blocks(s, c, r, k=4):
        return any((i, j) in s.B for i in range(c - k, c + k + 1) for j in range(r - k, r + k + 1))

    def cell(s, c, r):
        i = s.q + 4 * (r * s.W + c)
        return bytes(s.d[i : i + 4]) if 0 <= c < s.W and 0 <= r < s.H else None

    def stand(s, c, r):
        return (
            s.cell(c, r - 1) in FLOORS and s.cell(c, r) in (FREE, WATER) and all(s.cell(c, r + k) == s.cell(c, r) for k in range(TALL))
        )  # floor below, room for an enemy above

    def floor(s, c, r):
        """left and right end of the flat open floor around (c,r)"""
        a = b = c
        k = s.cell(c, r)  # air or water, the same all along
        while s.stand(a - 1, r) and s.cell(a - 1, r) == k:
            a -= 1
        while s.stand(b + 1, r) and s.cell(b + 1, r) == k:
            b += 1
        return a, b

    def good(s, x):
        return (
            x["kind"] in KINDS
            and x["variation"] in MOVES
            and "depend" not in x
            and x["group"] == 0
            and x["size"] == "Normal"
            and x["y"] % B16 == 0
            and s.stand(x["x"] // B16, x["y"] // B16)
        )

    def air(s, c, r):
        k = s.cell(c, r)
        return k in (FREE, WATER) and all(s.cell(i, j) == k for i in range(c - 2, c + 3) for j in range(r - 2, r + 3))

    def flies(s, x):
        return (
            x["variation"] in FLYERS.get(x["kind"], ())
            and "depend" not in x
            and x["group"] == 0
            and x["size"] == "Normal"
            and s.air(x["x"] // B16, x["y"] // B16)
        )

    def places(s):
        """-> [(distance to the next enemy in blocks, x, y, the enemies of the original this place was made for)]: all fair places"""
        P = {}
        W = [t for t in s.E if s.good(t[1])]
        F = [t for t in s.E if s.flies(t[1])]
        for t in [t for _, t in W + F]:
            c, r = t["x"] // B16, t["y"] // B16
            fly = t["kind"] in FLYERS
            if fly:  # open air on the whole way from the original flyer
                a = b = c
                while a > c - 12 and s.air(a - 1, r) and s.cell(a - 1, r) == s.cell(c, r):
                    a -= 1
                while b < c + 12 and s.air(b + 1, r) and s.cell(b + 1, r) == s.cell(c, r):
                    b += 1
                way = range(a, b + 1)
            else:
                a, b = s.floor(c, r)
                way = range(max(a + 2, c - 12), min(b - 2, c + 12) + 1)  # two blocks of floor are left on both sides
            for k in way:
                x, y = k * B16 + t["x"] % B16, t["y"] if fly else r * B16
                near = 99
                if s.blocks(k, r):
                    continue
                for sec, _, o in s.O:
                    if "x" not in o or "y" not in o or not isinstance(o["x"], (int, float)):
                        continue
                    dx, dy = abs(o["x"] - x) / B16, abs(o["y"] - y) / B16
                    if sec == 8:
                        near = min(near, max(dx, dy * 1.5))
                    elif (
                        sec == 5
                        and dx < GATES.get(o["kind"], 0)
                        and dy < min(6, GATES.get(o["kind"], 0))
                        or sec == 5
                        and o["kind"] not in CALM
                        and o["kind"] not in GATES
                        and dx < 3.5
                        and dy < 4
                        or sec in (6, 7)
                        and dx < 1.5
                        and dy < 2
                    ):
                        break
                else:
                    if near >= 3:
                        P[x, y] = near, fly
        return sorted(((min(n, 12), x, y, F if fly else W) for (x, y), (n, fly) in P.items()), key=lambda p: (-p[0], p[1], p[2]))


def numbers(v):
    """all whole numbers anywhere in an object"""
    if isinstance(v, bool):
        return set()
    if isinstance(v, int):
        return {v}
    if isinstance(v, dict):
        return set().union(*map(numbers, v.values())) if v else set()
    if isinstance(v, list):
        return set().union(*map(numbers, v)) if v else set()
    return set()


def plan(folder):
    R = [Room(f.replace("\\", "/")) for f in sorted(glob.glob(folder + "/*.dat"))]
    used = set().union(*(numbers(x) for m in R for _, _, x in m.O)) if R else set()
    top = max((x.get("wuid", 0) for m in R for _, _, x in m.O), default=0)
    ids = iter(i for i in range(top - 1, 99, -1) if i not in used)
    out = {}
    for m in R:
        want = min(LIMIT, (len(m.E) + 2) // 3) if len(m.E) > 1 else 0
        L = []
        count = {}
        for n, x, y, T in m.places() if want else []:
            if len(L) == want:
                break
            if any(max(abs(x - a), abs(y - c) * 1.5) < 7 * B16 for _, a, c, _ in L):
                continue
            b, t = min(T, key=lambda t: (count.get(t[1]["kind"], 0), abs(t[1]["x"] - x) + 3 * abs(t[1]["y"] - y)))
            if t["kind"] not in FLYERS:
                x += t["x"] % B16 - x % B16  # walkers stand like the copied one: at the edge or in the middle of a block
            if any(max(abs(e["x"] - x), abs(e["y"] - y) * 1.5) < 3 * B16 for _, e in m.E):
                continue
            count[t["kind"]] = count.get(t["kind"], 0) + 1
            L.append((b, x, y, next(ids)))
        if L:
            out[m.f] = L
    return out


def add(d, L):
    """append copies of enemies (new enemy list + objects at the end of the file, the rest stays where it is); levels
    and sizes are those the copied enemy has in d"""
    import tomato as T

    t = u32(d, 0x14 + 32)
    old = [u32(d, t + 4 + 4 * i) for i in range(u32(d, t))]
    r = bytearray(d)
    assert u32(d, 8) == len(d)
    while len(r) % 4:
        r.append(0)
    a = len(r)
    N = []
    body = b""
    for b, x, y, w in L:
        assert b in old
        o = bytearray(d[b : b + u32(d, b + 8)])
        T.setint(o, 0, "x", x)
        T.setint(o, 0, "y", y)
        T.setint(o, 0, "wuid", w)
        o += bytes(-len(o) % 4)
        N.append(a + 4 * (len(old) + len(L) + 1) + len(body))
        body += o
    r += struct.pack("<%dI" % (len(old) + len(L) + 1), len(old) + len(L), *old, *N) + body
    struct.pack_into("<I", r, 0x14 + 32, a)
    struct.pack_into("<I", r, 8, len(r))
    return bytes(r)


def all_():
    r = {}
    for f in sorted(glob.glob("map/Step/Level[1-6]/Stage*")):
        r.update(plan(f.replace("\\", "/")))
    return r
