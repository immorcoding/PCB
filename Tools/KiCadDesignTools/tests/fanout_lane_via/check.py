"""Regression benchmark for the soft cost of a via on a site a best-effort small supply's planned lane keeps free (issue
239, [cost] lane_via / lane_via_lanes with [solve] small_first = "lanes"): the sites come from the lane planner laying
every small supply (lanes.soft_sites), stay open, and a via there costs in the solves after the plan (model.py: the solve
with the costs, the low-priority layers' solve, the room solve; not the parts' placing model), after each solve's count.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_lane_via.check

Synthetic array (tests/fanout_caps/syn.py, pitch 0.65; layers L1 the pads, L4 signal), nine columns, six rows:
    A  ground
    B  balls without a net
    C  S1 - T1 - S2 - T2 - S3   (S* high-priority, T* low-priority signals; L4 only, leaving south)
    D  VS (a best-effort small supply 0.4 on L4, leaving east), then balls without a net
    E  balls without a net
    F  ground
VS's planned lane runs east along row D at 0.4, both rows of sites beside it free (C / D and D / E); the signals of row C
have two corners on that lane (the shorter way south) and two on row B / C.
   off      no key: every ball out; the signals' vias on the lane's row (the shorter way)
   on       [cost] lane_via = 10: the same counts item by item (high-priority balls out, left, low-priority balls out,
            vias, layers), fewer vias on the lane's sites (the product's small_first.lane_via against the same sites
            counted on off's product)
   lanes    [cost] lane_via_lanes = 10 (the second form): the same counts, no more vias there than on
   zero     lane_via = 0: fan_assign.json byte for byte that of no key (the times aside)
   data     lane_via without small_first = "lanes", or with lanes = "sites", or below 0: refused (data.FanError)
Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import os, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout_caps import syn

ROWS = ("\nA GND GND GND GND GND GND GND GND GND\nB - - - - - - - - -\nC S1 - T1 - S2 - T2 - S3\nD VS - - - - - - - -\n"
        "E - - - - - - - - -\nF GND GND GND GND GND GND GND GND GND\n")
BOARD = syn.BOARD.replace('nets = ["VA", "VB"]', 'nets = ["VA", "VB", "VS"]')


def fan(cost="", solve='small_first = "lanes"\n'):
    return ('[solve]\ntime = 60\n%s%s[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
            '[[bga.U1.track]]\nnets = ["VS"]\nlayers = ["L4"]\nwidth = 0.4\nexit_width = 0.45\n'
            '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VS"]\nsides = ["E"]\n'
            '[[group]]\nname = "sig"\nbga = "U1"\nnets = ["S*", "T*"]\nlayers = ["L4"]\nsides = ["S"]\n'
            '[bga.U1.low]\nnets = ["T*"]\n') % (solve, cost)


def counts(U):
    t = U["totals"]
    return {"out": t["out"], "left": list(U["left"]), "low": [t.get("low_out"), t.get("low")], "vias": t["vias"], "by_layer": t["by_layer"]}


def on_sites(U, sites):
    """The balls whose via stands on one of `sites` (the lane's sites as the on run listed them)."""
    return sorted(n for n, b in U["balls"].items() if b.get("via") and tuple(b["via"]["site"]) in sites)


def main():
    root = tempfile.mkdtemp(prefix="fanlanevia_")
    bad, got, prods, texts = [], {}, {}, {}
    try:
        for name, cost in (("off", ""), ("on", "[cost]\nlane_via = 10\n"), ("lanes", "[cost]\nlane_via_lanes = 10\n"),
                           ("zero", "[cost]\nlane_via = 0\n")):
            d = syn.folder(root, name, ROWS, fan(cost), {}, board=BOARD)
            code, prod, problems = assign.run(d, quiet=True)
            if code != 0 or problems:
                bad.append("%s: assign exit %d %s" % (name, code, problems[:3]))
            prods[name] = prod["bga"]["U1"]
            texts[name] = re.sub(r'"seconds(_all)?": [0-9.]+', "", open(os.path.join(d, "fan_assign.json"), encoding="utf-8").read())
        lv = ((prods["on"].get("small_first") or {}).get("level") or {}).get("lanes", {}).get("lane_via")
        if not lv or not lv.get("sites"):
            bad.append("on: no lane_via record (small_first.level.lanes.lane_via)")
        else:
            sites = {tuple(s["site"]) for s in lv["sites"]}
            occ = {k: on_sites(prods[k], sites) for k in ("off", "on", "lanes")}
            prod_occ = (prods["on"].get("small_first") or {}).get("lane_via") or {}
            c0 = counts(prods["off"])
            for k in ("on", "lanes"):
                if counts(prods[k]) != c0:
                    bad.append("%s: counts %s, off %s" % (k, counts(prods[k]), c0))
            if not occ["off"] or len(occ["on"]) >= len(occ["off"]) or len(occ["lanes"]) > len(occ["on"]) \
                    or prod_occ.get("occupied") != len(occ["on"]):
                bad.append("occupied lane sites: off %s, on %s, lanes %s (product %s)" % (occ["off"], occ["on"], occ["lanes"], prod_occ))
            got["sites"] = "%d sites; vias on them off %d (%s), on %d, lanes %d; counts the same (%d out, low %d / %d, %d vias)" % (
                len(sites), len(occ["off"]), " ".join(occ["off"]), len(occ["on"]), len(occ["lanes"]), c0["out"], c0["low"][0], c0["low"][1], c0["vias"])
        if texts["zero"] != texts["off"]:
            bad.append("zero: fan_assign.json differs from no key")
        refused = 0
        for name, text in (("not lanes", fan("[cost]\nlane_via = 5\n", 'small_first = "must"\n')),
                           ("sites", fan("[cost]\nlane_via = 5\n", 'small_first = "lanes"\nlanes = "sites"\n')),
                           ("below 0", fan("[cost]\nlane_via_lanes = -1\n"))):
            try:
                data.load(syn.folder(root, "e_" + name.replace(" ", "_"), ROWS, text, {}, board=BOARD))
                bad.append("data: %s accepted" % name)
            except data.FanError:
                refused += 1
        got["data"] = "%d refused" % refused
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_lane_via: %d problems" % len(bad))
        for b_ in bad:
            print("  " + b_)
        return 1
    print("OK fanout_lane_via: %s; lane_via = 0 the product of no key; data %s" % (got["sites"], got["data"]))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
