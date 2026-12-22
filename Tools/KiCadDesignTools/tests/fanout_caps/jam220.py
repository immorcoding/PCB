"""Issue 220, round 3 (K276): the path step's cell rounds, by hand (model.route on a small array, in the solver's Python:
numpy, scipy; check.py runs it through core.heavy).

JAM: four signal balls in one column (C3 .. F3 of a 6 x 7 array, pitch 0.65), each with its via at its NE corner, every
track to the north on L4; ground balls without vias round them. The geometry step's cell check is replaced by a
stand-in (`stand_in`): lattice point X = (2, 1) draws no track (K = 0); with more it reports the tracks less one, as
the real one does. The shortest paths put 3 tracks through X. Before round 3 the path step gave X one row (at most 2)
and, X still not drawing with the 1 track of the next solve, accepted the layer (`more = ... if n not in jam`): a jam
handed to the geometry step. Now X is tightened again while it does not draw: tracks through X per solve 3, 1, 0,
every ball out, no cell left (route.jams empty), none stuck.
HARD: K = 0 at all four lattice points S1's via can start from (no way round): the soft rounds do not clear it, the
price goes up (JAM_HARD, below a high-priority ball): S1 stays out, the cell is listed (route.stuck, route.jams).

Prints one JSON line: {"jam": {"through": [tracks through X per solve], "final", "lost", "jams"}, "hard": {...}}."""
import json, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import data, model, product
from Tools.KiCadDesignTools.tests.fanout_caps import syn

MAP = """
A G G  G  G G G
B G G  G  G G G
C G G  S1 G G G
D G G  S2 G G G
E G G  S3 G G G
F G G  S4 G G G
G G G  G  G G G
"""
BOARD = syn.BOARD.replace('nets = ["VA", "VB"]', 'nets = []')
FAN = '[solve]\ntime = 30\n[bga.U1]\nsides = ["N"]\nlayers = ["L4"]\n'


def stand_in(Xs, K, seen):
    """The geometry step's cell check replaced: each lattice point of Xs draws at most K tracks."""
    def cell_jams(P, B, L, raw, fl, sk, st, mine, chosen, un, held=None):
        got, need, keep = product.layer_paths(B, L, fl, sk, st, mine, chosen, un, lambda n: raw.get(n, {}).get("layer") == L)
        through = {X: sum(1 for path in got.values() if X in [tuple(q) for q in path]) for X in Xs}
        seen.append(sum(through.values()))
        return {X: t - 1 for X, t in through.items() if t > K}
    return cell_jams


def one(P, B, Xs, K):
    raw = {}
    for n, b in B.balls.items():
        if b.net and b.net.startswith("S"):
            raw[n] = {"site": [b.c + 1, b.r], "layer": "L4"}          # its NE corner
        else:
            raw[n] = {"site": None, "layer": None}
    seen = []
    real = model.cell_jams
    model.cell_jams = stand_in(Xs, K, seen)
    try:
        flows, sinks, start, lost, own, side, units, crossed = model.route(P, B, raw)
    finally:
        model.cell_jams = real
    return {"through": seen, "final": seen[-1] if seen else None, "lost": sorted(lost),
            "stuck": {L: [[list(n), k] for n, k in sorted(c.items())] for L, c in model.route.stuck.items()},
            "jams": {L: [[list(n), k] for n, k in sorted(c.items())] for L, c in model.route.jams.items()}}


def main():
    root = tempfile.mkdtemp(prefix="jam220_")
    try:
        d = syn.folder(root, "jam", MAP, FAN, {}, board=BOARD)
        P = data.load(d)
        B = P.bgas["U1"]
        out = {"jam": one(P, B, [(2, 1)], 0)}
        B = data.load(d).bgas["U1"]
        out["hard"] = one(P, B, B.feed("L4", (3, 2)), 0)                  # every start of S1's via
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print(json.dumps(out, sort_keys=True))


if __name__ == "__main__":
    main()
