"""Regression benchmark for the geometry step's local repair (issue 228 round 4, planning/fanout/repair.py): where
drawn copper breaks a rule, the tracks round it keep their topology and directions and their lines move by the least
total (a pure-Python LP). Pure Python, no board, no solver process: copper by hand on the 0.1 um grid (0.65 mm
pitch, track 0.09, clearance 0.09, via 0.30 / 0.15, hole to copper 0.2, min_seg_k 1.0: the shortest segment 0.09).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_repair.check

Hand cases (the three of RK3568 round 3, issue 228, in the cell's own coordinates):
   corner  a track turning from south to east through a 45 degree piece 0.0707 long: repaired to the shortest
           segment (0.09 + 1 grid unit of rounding margin), the least move.
   pair    a pair unit turning from east to south, its two corners not concentric (the 45 degree pieces 0.153 apart
           centre to centre, 0.0626 between the edges): repaired to the pair's pitch 0.21 on the 45 degree pieces
           (gap 0.12), no finding left.
   nets    a lead from a via (its 45 degree piece on the cell's diagonal) beside another net's turn whose parallel 45
           degree piece is 0.133 away centre to centre (needs 0.18): repaired, the clearance holds.
   lp      the LP itself on three small problems with known optima.
Random: a clean bus (five tracks turning together at 0.18, vias beside it) perturbed 40 times (seed 228): one line of
one track moved by 0.02 - 0.06 mm across; every trial that breaks a rule is handed to the repair; how many are clean
again, and no trial makes copper outside its window move. Expected numbers below (EXPECT).
"""
import math, random, sys

from Tools.KiCadDesignTools.planning.fanout import geometry, repair
from Tools.KiCadDesignTools.planning.fanout.geometry import Seg

G = 10000
W, S = 900, 900
K = dict(s=S, rvia=1500, rhole=750, h2c=2000, w=W, cell=13000, pitch=6500, shortest=lambda x: max(int(math.ceil(1.0 * x.w)), 1),
         pairs={}, coupled=geometry.pair_coupled, tol=geometry.PAIR_GAP_TOL, bend_tol=1.1,
         move_max=int(repair.MOVE_MAX * G), window=int(repair.WINDOW * 6500))
EXPECT = {"corner": 901, "random_broken": 35, "random_fixed": 35}
fails = []


def expect(what, got, want):
    if got != want:
        fails.append("%s: %r, expected %r" % (what, got, want))


def track(net, ball, pts, w=W):
    return [Seg(net, "L6", a, b, w, "lead", ball) for a, b in zip(pts, pts[1:])]


def ln(x):
    return math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1])


def run(segs, env, pairs=None):
    rec = repair.repair(segs, {"L6": env}, dict(K, pairs={"L6": pairs or {}}), Seg)
    left = repair.faults(segs, env, dict(K, pairs=pairs or {}))
    return rec, left


# ---- the LP
expect("lp 1", [round(v, 6) for v in repair._lp([1, 1], [({0: 1, 1: 2}, ">=", 4), ({0: 3, 1: 1}, ">=", 6)], 2)], [1.6, 1.2])
expect("lp 2", [round(v, 6) for v in repair._lp([1, 1], [({0: 1, 1: -1}, "==", -2), ({0: 1}, ">=", 1)], 2)], [1.0, 3.0])
expect("lp 3", repair._lp([1, 1], [({0: 1}, ">=", 3), ({0: -1}, ">=", -2)], 2), None)

# ---- corner: south, a 45 degree piece of 0.05 x 0.05, east
segs = track("A", "A1", [(0, -6500), (0, -2800), (500, -2300), (6500, -2300)])
env = {"vias": [], "pads": []}
before = repair.faults(segs, env, K)
expect("corner: findings before", [f[0] for f in before], ["short"])
rec, left = run(segs, env)
expect("corner: findings after", left, [])
expect("corner: the 45 degree piece", round(ln(segs[1])), EXPECT["corner"])
expect("corner: first and last points", (segs[0].a, segs[-1].b), ((0, -6500), (6500, -2300)))

# ---- pair: east then south, corners not concentric (round 3's [18, 26])
P = track("D0P", "AD18", [(-5410, 2100), (-1758, 2100), (-1050, 2808), (-1050, 28750)])
N = track("D0N", "AE18", [(-4540, 0), (-1700, 0), (1050, 2750), (1050, 28750)])
segs = P + N
pairs = {"AD18": ("AE18", 2100, 1200, None), "AE18": ("AD18", 2100, 1200, None)}
before = repair.faults(segs, env, dict(K, pairs=pairs))
expect("pair: findings before", sorted({f[0] for f in before}), ["clearance", "pair_gap"])
rec, left = run(segs, env, pairs)
expect("pair: findings after", left, [])
p45 = next(x for x in segs if x.ball == "AD18" and x.a[0] != x.b[0] and x.a[1] != x.b[1])
n45 = next(x for x in segs if x.ball == "AE18" and x.a[0] != x.b[0] and x.a[1] != x.b[1])
gap45 = abs((p45.a[0] - p45.a[1]) - (n45.a[0] - n45.a[1])) / math.sqrt(2) - W
expect("pair: the gap of the 45 degree pieces within 2 um of 0.12", abs(gap45 - 1200) <= 20, True)

# ---- nets: a lead from a via on the cell's diagonal, another net's turn 0.133 beside it (round 3's [14, 24])
C = track("CLKP", "AD15", [(-3250, -3250), (0, 0), (0, 5030)])
D = track("D2N", "AC14", [(0, -4540), (0, -1880), (1880, 0), (4540, 0)])
segs = C + D
env = {"vias": [((-3250, -3250), "CLKP"), ((-3250, 3250), "CLKN"), ((3250, 3250), "GND")], "pads": []}
before = repair.faults(segs, env, K)
expect("nets: findings before", sorted({f[0] for f in before}), ["clearance"])
rec, left = run(segs, env)
expect("nets: findings after", left, [])

# ---- random: a bus of five turning together, vias beside it; one line moved
rnd = random.Random(228)


def bus():
    """Five tracks 0.18 apart turning from east to south together (concentric 45 degree pieces), then jogging east by
    0.2 together: lines east, 45, south, 45, south."""
    out = []
    p = 1800
    for k in range(5):
        c = -6000 - int(round(k * p * math.sqrt(2)))       # the turn's 45 degree line x - y = c
        y = 12000 + int(round(k * p * (math.sqrt(2) - 1)))   # where the jog starts
        out += track("B%d" % k, "B%d" % k, [(-20000, k * p), (c + k * p, k * p), (-k * p, -k * p - c), (-k * p, y),
                                            (-k * p + 2000, y + 2000), (-k * p + 2000, 30000)])
    return out


base = bus()
benv = {"vias": [((-9750, -3250), "GND"), ((3250, -3250), "GND"), ((6500, 9750), "GND")], "pads": []}
expect("random: the bus clean", repair.faults(base, benv, K), [])
broken = fixed = 0
for t in range(40):
    segs = bus()
    k = rnd.randrange(5)
    mine = [x for x in segs if x.ball == "B%d" % k]
    j = rnd.randrange(1, len(mine) - 1)                     # an inner line (the first and last stay)
    d = rnd.choice((-1, 1)) * rnd.randint(200, 600)
    dx, dy = repair._dir(mine[j].a, mine[j].b)
    nx, ny = -dy, dx
    sh = (int(round(nx * d / math.hypot(nx, ny))), int(round(ny * d / math.hypot(nx, ny))))
    # the line moved across, its two vertices where it meets its unchanged neighbours
    new_c = (lambda p: (p[0] + sh[0], p[1] + sh[1]))
    pts = [mine[0].a] + [x.b for x in mine]
    pts2 = list(pts)
    pts2[j], pts2[j + 1] = new_c(pts[j]), new_c(pts[j + 1])

    def meet(p0, d0, p1, d1):
        det = d0[0] * (-d1[1]) - d0[1] * (-d1[0])
        tt = ((p1[0] - p0[0]) * (-d1[1]) - (p1[1] - p0[1]) * (-d1[0])) / det
        return (int(round(p0[0] + tt * d0[0])), int(round(p0[1] + tt * d0[1])))
    dj = repair._dir(pts[j], pts[j + 1])
    pts2[j] = meet(pts[j - 1], repair._dir(pts[j - 1], pts[j]), pts2[j], dj)
    pts2[j + 1] = meet(pts[j + 2], repair._dir(pts[j + 2], pts[j + 1]), pts2[j + 1], dj)
    for x, a, b in zip(mine, pts2, pts2[1:]):
        x.a, x.b = a, b
    if not repair.faults(segs, benv, K):
        continue
    broken += 1
    far = [(x.a, x.b) for x in segs if x.ball != "B%d" % k and min(abs(x.a[1]), abs(x.b[1])) > 25000]
    rec, left = run(segs, benv)
    fixed += not left
    expect("random %d: copper far away unmoved" % t, [(x.a, x.b) for x in segs if x.ball != "B%d" % k and min(abs(x.a[1]), abs(x.b[1])) > 25000], far)
print("random: %d of 40 trials broke a rule, %d repaired clean" % (broken, fixed))
expect("random: broken", broken, EXPECT["random_broken"])
expect("random: repaired", fixed, EXPECT["random_fixed"])
if fails:
    print("FAIL fanout_repair: " + "; ".join(fails))
    sys.exit(1)
print("OK fanout_repair: corner, pair, nets, lp; random %d / %d repaired" % (fixed, broken))
