"""Regression benchmark for issue 252 (`[solve] join_tie`, `[caps] prune_by`, `[caps] order` as a table): two joined
balls of one small supply each on a via of its own, tied on the pad layer (lanes.tie_layouts, the placing model's
layouts, lanes._tie_in, model.assign / route, product, geometry).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_tie.check

A synthetic array (tests/fanout_caps/syn.py, pitch 0.65; L1 the pads, L3 the small supply's layer, L4 the parts' side):
VA a required small supply on the two orthogonal neighbours B3 + B4 (join = "ball"), two 0201 parts on VA, one pad on
a supply via ([caps] per_via rail 1), the parts in two steps (part_gap):
   off      the key absent: B3 + B4 on one via (the "ball" join), one part placed, the other left
   tie      join_tie = true: the placing model takes a tie layout (B3 and B4 a via each, tied on L1, the lane from one of
            them): both parts placed, the product says join_kind "tie", the geometry draws the tie on L1 (role "tie")
            with no problem, the product's own check clean, every ball out
   data     join_tie without small_first = "lanes", prune_by = "x", per_part without prune_by: refused (exit 2)
   combo    prune_by = "combo" (per_part 30): every (supply site, ground site, orientation) kept before a second of one,
            the representatives counted in the product (capacitors.two_step), both parts placed with the tie

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import json, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data, geometry
from Tools.KiCadDesignTools.tests.fanout_caps import syn

ROWS = """
A S1  S2  S3  S4  S5  S6  S7
B S8  GND VA  VA  GND GND S9
C S10 GND GND GND GND GND S11
D S12 S13 S14 S15 S16 S17 S18
"""
PARTS = {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")}
BOARD = syn.BOARD


def fan(solve="", caps=""):
    return ('[solve]\ntime = 60\nsmall_first = "lanes"\n%s[caps]\nsolve = "count"\npart_gap = 0.28\nangles = [0, 90]\n%s'
            '[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
            '[[bga.U1.track]]\nballs = ["B3", "B4"]\nmust = true\nlayers = ["L3"]\nwidth = 0.2\njoin = "ball"\n'
            '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA"]\nsides = ["E"]\n'
            '[[group]]\nname = "sig"\nbga = "U1"\nnets = ["S*"]\nsides = ["N", "E", "S", "W"]\n'
            '[[bga.U1.cap]]\nrefs = %s\n') % (solve, caps, json.dumps(sorted(PARTS)))


def run(root, name, text, bad, geom=True):
    d = syn.folder(root, name, ROWS, text, PARTS, board=BOARD)
    code, prod, problems = assign.run(d, quiet=True)
    U = prod["bga"]["U1"] if prod else {}
    got = {"code": code, "problems": problems, "left": list(U.get("left", [])),
           "parts": ((U.get("capacitors") or {}).get("totals") or {}).get("placed"),
           "joins": {n: (b.get("join"), b.get("join_kind")) for n, b in (U.get("balls") or {}).items() if b.get("join")},
           "vias": {n: (b.get("via") or {}).get("site") for n, b in (U.get("balls") or {}).items() if n in ("B3", "B4")},
           "two_step": (U.get("capacitors") or {}).get("two_step")}
    if geom and code == 0:
        gc, gp, _ = geometry.run(d, quiet=True)
        G = gp["bga"]["U1"]
        got["geom"] = (gc, [p["text"] for p in G["problems"]][:3])
        got["ties"] = [t for t in G.get("tracks", []) if t["role"] == "tie"]
    return got


def main():
    root = tempfile.mkdtemp(prefix="fantie_")
    bad, say = [], {}
    try:
        for name, solve, caps in (("join_tie without lanes", "join_tie = true\n", ""), ("prune_by x", "", 'prune_by = "x"\n'),
                                  ("per_part alone", "", "per_part = 10\n")):
            text = fan(solve, caps)
            if name.startswith("join_tie"):
                text = text.replace('small_first = "lanes"\n', "")
            try:
                data.load(syn.folder(root, "e_" + name.replace(" ", "_"), ROWS, text, PARTS, board=BOARD))
                bad.append("data: %s accepted" % name)
            except data.FanError:
                pass
        off = run(root, "off", fan(), bad, geom=False)
        if off["code"] != 0 or off["problems"] or off["parts"] != 1 or off["joins"].get("B4", (None, None))[1] != "ball" or off["left"]:
            bad.append("off: %s" % {k: off[k] for k in ("code", "problems", "parts", "joins", "left")})
        say["off"] = "%s part, B4 %s" % (off["parts"], off["joins"].get("B4"))
        tie = run(root, "tie", fan("join_tie = true\n"), bad)
        kinds = {v[1] for v in tie["joins"].values()}
        if tie["code"] != 0 or tie["problems"] or tie["parts"] != 2 or kinds != {"tie"} or tie["left"] \
                or len({tuple(v) for v in tie["vias"].values() if v}) != 2 or tie.get("geom", (1,))[0] != 0 or tie["geom"][1] \
                or len(tie.get("ties") or []) != 1 or (tie["ties"][0]["layer"] if tie.get("ties") else None) != "L1":
            bad.append("tie: %s" % {k: tie.get(k) for k in ("code", "problems", "parts", "joins", "vias", "left", "geom", "ties")})
        say["tie"] = "%s parts, joins %s, vias %s" % (tie["parts"], tie["joins"], tie["vias"])
        combo = run(root, "combo", fan("join_tie = true\n", 'prune_by = "combo"\nper_part = 30\n'), bad)
        pp = (combo["two_step"] or {}).get("per_part") or {}
        reps, combos, kept = (pp.get(k, {}).get("max") for k in ("reps", "combos", "kept"))
        if combo["code"] != 0 or combo["problems"] or combo["parts"] != 2 or combo.get("geom", (1,))[0] != 0 or combo["geom"][1] \
                or not reps or not combos or reps > combos or kept > 60 or "prune_by" in ((off["two_step"] or {}).get("options") or {}):
            bad.append("combo: %s" % {k: combo.get(k) for k in ("code", "problems", "parts", "geom")} | {"per_part": pp})
        say["combo"] = "%s parts, %s combinations, %s kept with a representative, %s kept (2 parts x 30)" % (combo["parts"], combos, reps, kept)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_tie: " + "; ".join(str(b) for b in bad))
        return 1
    print("OK fanout_tie: data refused (join_tie without lanes, prune_by x, per_part alone); off: %s; tie: %s; combo: %s" % (
        say["off"], say["tie"], say["combo"]))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
