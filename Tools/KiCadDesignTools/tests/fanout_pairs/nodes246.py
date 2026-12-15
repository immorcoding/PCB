"""Issue 246 (K340): [solve] unit_nodes = "hard", by hand (model.solve_bga on a small array in the solver's Python: numpy,
scipy; check.py runs it through core.heavy).

The array of `behind` (check.py, issue 228) without its capacitor: a low-priority ball SX (D6) behind a wall of seven
diagonal low-priority pairs (strict units on L1) that may only leave east. On L1 SX's way east passes a node of a pair
track's lone way; the low-priority level, counting strips, has it out there; laid out the unit crosses it, the paths
close that node (`block`) and lose SX (K288). The paths step is wrapped to record its first call's layer solves.
   off      unit_nodes absent, [solve] path_rounds = 0: SX lost in the paths after a `block` (the level had it on L1)
   rounds   unit_nodes absent, path_rounds as default: the same loss, then a path round (ban, via need) brings SX out
   hard     unit_nodes = "hard", path_rounds = 0: the level knows the rule: SX by a via, every pair a unit, the first
            paths solve loses nothing and nothing is lost after a `block`

Prints one JSON line: {"off": {...}, "rounds": {...}, "hard": {...}}."""
import json, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import data, model
from Tools.KiCadDesignTools.tests.fanout_caps import syn
from Tools.KiCadDesignTools.tests.fanout_pairs.check import ROWS_BEHIND, BOARD_BEHIND

FAN = """[solve]
time = 60
[cost]
layer = { L4 = 1 }
[bga.U1]
layers = ["L1", "L4"]
outward = false
[[group]]
name = "spare"
bga = "U1"
nets = ["DAP", "DAN", "DBP", "DBN", "DCP", "DCN", "DDP", "DDN", "DEP", "DEN", "DFP", "DFN", "DGP", "DGN"]
[[group]]
name = "sx"
bga = "U1"
nets = ["SX"]
sides = ["E"]
[bga.U1.low]
nets = ["D[A-G][PN]", "SX"]
"""
SX = "D6"


def one(d, nodes, rounds):
    P = data.load(d)
    if nodes:
        P.solve["unit_nodes"] = nodes
    if rounds is not None:
        P.solve["path_rounds"] = rounds
    B = P.bgas["U1"]
    calls, n_route = [], [0]
    real_rl, real_route = model._route_layer, model.route

    def rl(P_, B_, L, movers, *a, **kw):
        got = real_rl(P_, B_, L, movers, *a, **kw)
        if n_route[0] == 1 and kw.get("force") is None and kw.get("force_wide") is None and isinstance(got, tuple):
            calls.append({"layer": L, "lost": sorted(got[3]), "block": sorted(str(x) for x in a[6]) if len(a) > 6 else []})
        return got

    def route(*a, **kw):
        n_route[0] += 1
        return real_route(*a, **kw)
    model._route_layer, model.route = rl, route
    try:
        out = model.solve_bga(P, B, P.share["mode"], float(P.solve["time"]), False)
    finally:
        model._route_layer, model.route = real_rl, real_route
    sx = out["balls"].get(SX) or {}
    units = sum(1 for U in (out.get("units") or {}).values() for u in U.values())
    return {"lost": sorted(out["lost"]), "sx": {"site": sx.get("site"), "layer": sx.get("layer")}, "units": units,
            "first": calls, "routes": n_route[0], "low": [(out.get("low") or {}).get(k) for k in ("out", "of")],
            "rounds": [{k: r.get(k) for k in ("round", "lost", "kept", "banned")} for r in out.get("path_rounds", [])]}


def main():
    root = tempfile.mkdtemp(prefix="nodes246_")
    res = {}
    try:
        d = syn.folder(root, "nodes", ROWS_BEHIND, FAN, {}, BOARD_BEHIND)
        res["off"] = one(d, None, 0)
        res["rounds"] = one(d, None, None)
        res["hard"] = one(d, "hard", 0)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print(json.dumps(res, sort_keys=True, default=str))


if __name__ == "__main__":
    main()
