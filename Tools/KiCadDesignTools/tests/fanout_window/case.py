"""The solver half of the fanout_window benchmark (check.py): run in the solver Python (scipy) through core.heavy.
    python -m Tools.KiCadDesignTools.tests.fanout_window.case <board dir>
Prints one JSON line: per variant the window model's record on the hand-made state (check.py's doc)."""
import collections, json, sys

from Tools.KiCadDesignTools.planning.fanout import data, window


def state(B):
    """The hand-made state (check.py's doc): GND at A_k on site (k, 1) and at C_k on site (k, 2) (VA's two flanks), VA
    (B1) on site (0, 2) on L4 with its path along row B to the east rim; the signals F1 / F2 on sites (1, 6) / (2, 6),
    their tracks up from row F and east along the lattice rows 2 and 3 (the lattice points of rows C and D)."""
    raw = {}
    for n, b in B.balls.items():
        if b.kind == "plane":
            k = b.c + 1
            raw[n] = {"site": [k, 1] if b.r == 0 else [k, 2], "layer": None}
    raw["B1"] = {"site": [0, 2], "layer": "L4"}
    raw["F1"] = {"site": [1, 6], "layer": "L4"}
    raw["F2"] = {"site": [2, 6], "layer": "L4"}
    E = B.ncol
    balls = {"B1": {"kind": "track", "layer": "L4", "nodes": [[c, 1] for c in range(0, E + 1)], "small": {"fixed": False},
                    "exit": {"side": "E"}},
             "F1": {"kind": "signal", "layer": "L4", "nodes": [[0, 5], [0, 4], [0, 3], [0, 2]] + [[c, 2] for c in range(1, E + 1)],
                    "exit": {"side": "E"}},
             "F2": {"kind": "signal", "layer": "L4", "nodes": [[1, 5], [1, 4]] + [[c, 3] for c in range(1, E + 1)],
                    "exit": {"side": "E"}}}
    return raw, balls


def main():
    P = data.load(sys.argv[1])
    B = P.bgas["U1"]
    out = {}
    for variant in ("B", "A"):
        B._small = {"balls": {}, "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set), "free": set()}
        B.cap_fix = None
        raw, balls = state(B)
        win = {"side": "E", "balls": ["B1"], "box": [-1, B.ncol, 1, 3]}       # rows B to D: F1 / F2 enter from below
        _, _, cur = window.solve(P, B, raw, [], balls, win, variant=variant, limit=60.0, diag=False, current=True)
        raw2, entries, info = window.solve(P, B, raw, [], balls, win, variant=variant, limit=60.0, diag=False)
        e = entries.get("B1") or {}
        out[variant] = {"current_broken": cur["current"]["n_broken"], "status": info.get("status"), "laid": sorted(entries),
                        "released": info.get("released"), "moved": info.get("moved"), "wide": e.get("wide"),
                        "nodes": e.get("nodes"), "at02": (info.get("at02_model_mm") or {}).get("B1"), "vars": info.get("vars"),
                        "new_sites": info.get("new_sites"), "same": raw2 == raw if raw2 is not None else None}
    print(json.dumps(window.jsonable(out)))


if __name__ == "__main__":
    main()
