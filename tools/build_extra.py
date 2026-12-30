"""The enemies of Extra Mode:  every enemy goes up at least one level, with a rising minimum per world, never past its cap."""

import struct

from kpr import s, u32

FLOOR = {1: 2, 2: 2, 3: 3, 4: 3, 5: 4, 6: 4}
# Highest level each enemy's own script supports with a real effect.
CAP = {
    k: 4
    for k in """Bigchip Bladeknight Blipper Bomber Brontoburt Capsulej3 Chip Como Craby Dekabu Funnyrobats Glunk
Grizzo Helmetwaddledee Hothead Kabu Knucklejoe Labo Mamatee Mechbrontoburt Mechscarfy Mechwaddledee Mumbies Propeller
Scarfy Shotzo Squishy Waddledee Waddledoo Wheelie Workers Grandy""".split()
}
CAP.update(
    Wonkey=5,
    Degout=3,
    DoctorEnemy=3,
    Gabon=3,
    Gigatzo=3,
    Poppybrosjr=3,
    Sheld=3,
    ArmorWaddledee=3,
    RocketlauncherWaddledee=3,
    Simirror=3,  # hand their level on to a rider/copy: stay at story maximum
    Elec=2,
    Flamer=2,
    Mechcappy=2,
    Foley=2,
)  # 3-slot table indexed directly: Lv3 would overrun it
# Deliberately untouched: Gordo (level = spacing/timing of the pattern), UfoEnemy (100% reward).
MBOSS_CAP = 3
# Their scripts pause (3 - level) times between two throws: at Lv3 they never pause and the whole game stands still as
# soon as they become active. Lv2 is safe.
NOPAUSE = {("Poppybrosjr", "Wait"): 2, ("Poppybrosjr", "LaneWait"): 2, ("Gabon", "Wait"): 2}


def setstr(d, b, key, new):
    for i in range(u32(d, b + 28)):
        if s(d, b + u32(d, b + 32 + 8 * i)) == key:
            v = b + u32(d, b + 36 + 8 * i)
            assert u32(d, v) == 4
            p = b + u32(d, v + 4)
            n = u32(d, p)
            e = new.encode()
            assert len(e) <= n
            d[p : p + 4 + n] = struct.pack("<I", len(e)) + e.ljust(n, b"\0")
            return
    raise KeyError(key)


def plan(w, sec, x):
    """-> dict of field changes wanted for one object"""
    c = {}
    k = x.get("kind")
    if sec == 8:
        n = int(x["level"][2:])
        cap = NOPAUSE.get((k, x["variation"]), CAP.get(k, 0))
        t = min(max(FLOOR[w], n + 1), cap)
        if t > n:
            c["level"] = "Lv%d" % t
        if x["size"] == "BigForMetaGo":
            c["size"] = "Big"
    elif (sec == 7 and x["enemyCategory"] == "MBoss") or (sec == 5 and k == "ArmorMBoss"):
        n = int(x["level"][2:])
        t = min(max(FLOOR[w], n + 1), MBOSS_CAP)
        if t > n:
            c["level"] = "Lv%d" % t
    return c
