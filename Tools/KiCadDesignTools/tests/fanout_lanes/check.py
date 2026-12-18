"""Regression benchmark for the small supplies' lanes of the BGA fan-out (issue 211): lanes.py (the planner: groups,
the search over the strips between via sites, the sites kept free, the matching that guards the other balls' sites,
the pass that lays each group again), model.py (the lanes, since issue 259 the only way: the plan fixed like the small level's,
the sites it keeps free closed to every via, the count with it fixed), product.py (fan_assign.json
`small_first.level.lanes`, the report's lines), geometry.py (the lanes drawn at their class width).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_lanes.check

Judged from outside: data files in, fan_assign.json / fan_geom.json and the exit codes out. The solves run in the
system Python (scipy) through core.heavy, one at a time; nothing is written into the repository.

Synthetic arrays (tests/fanout_caps/syn.py: pitch 0.65, pads 0.30, rules 0.09 / 0.09, via 0.30 / 0.15, hole to copper
0.2: a track 0.4 wide passes a strip only with both via sites at its sides free, or beside two empty ball positions
with that side free), no outward vias, every small supply leaving east:
   stack    rows A (ground), B (VA at B1, then signals), C (VB at C1, then signals), D without balls, E (ground);
            VA 0.4 on L3, VB 0.4 on L4, both required. Both lanes run along row C beside the
            empty row D, on top of each other on their two layers (the same lattice points past their starts), the
            sites the second needs free already free for the first; both at 0.4 from the via, every ball out, the
            geometry clean.
   guard    rows A (VA at A1, its via pinned to its north-east corner, then ground), B and C balls without a net; [cost]
            lane_site = 0.01 (length first): the straight way along row A would keep both site rows of row A's ground
            balls free and leave them without a via site: the matching refuses it, the lane goes down and runs along a
            lower row at 0.4 from the via (row A's ground keeps its northern sites), every ball out.
   degrade  two rows of ground, VA 0.4 required at A1: every way at 0.4 takes all the sites of some ground ball: the lane
            stays thin up to the last step, the group is listed as short with the ground balls that held it, the
            product lists it under the required tracks not at their width (the assignment's exit code 1), every ball out.
   same     the stack case in a second folder: fan_assign.json byte for byte the same (the times aside).
(Before issue 259 the case "plain" ran the stack case with small_first = "must": no "lanes" in the product; "must" is
refused with the three levels, the only way since issue 259.)

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import os, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, geometry
from Tools.KiCadDesignTools.tests.fanout_caps import syn


def ent(net, layer, width=0.4):
    return '[[bga.U1.track]]\nnets = ["%s"]\nlayers = ["%s"]\nwidth = %g\nexit_width = 0.45\nmust = true\n' % (net, layer, width)


def fan(mode, body, more=""):
    """(mode: "lanes", the only way since issue 259: [solve] small_first is gone, not written)"""
    return ('[solve]\ntime = 60\n%s[bga.U1]\nlayers = ["L1", "L4"]\nempty_sites = true\noutward = false\n%s'
            % (more, body))


STACK_ROWS = ("\nA GND GND GND GND GND GND GND GND\nB VA S1 S2 S3 S4 S5 S6 S7\nC VB T1 T2 T3 T4 T5 T6 T7\nD . . . . . . . .\n"
              "E GND GND GND GND GND GND GND GND\n")
STACK = (ent("VA", "L3") + ent("VB", "L4") + '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA", "VB"]\nsides = ["E"]\n'
         '[[group]]\nname = "sig"\nbga = "U1"\nnets = ["S*", "T*"]\nsides = ["N", "E", "S"]\n')
GUARD_ROWS = "\nA VA GND GND GND GND GND GND\nB - - - - - - -\nC - - - - - - -\n"
GUARD = (ent("VA", "L4") + '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA"]\nsides = ["E"]\n'
         '[[pin]]\nbga = "U1"\nballs = ["A1"]\nsite = "NE"\n')
JOIN_ROWS = STACK_ROWS.replace("C VB", "C VA")
JOIN = ('[[bga.U1.track]]\nballs = ["B1", "C1"]\nlayers = ["L3", "L4"]\nwidth = 0.4\nexit_width = 0.45\nmust = true\njoin = "ball"\n'
        '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA"]\nsides = ["E"]\n'
        '[[group]]\nname = "sig"\nbga = "U1"\nnets = ["S*", "T*"]\nsides = ["N", "E", "S"]\n')
DEG_ROWS = "\nA VA GND GND GND GND GND\nB GND GND GND GND GND GND\n"
DEG = ent("VA", "L4") + '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA"]\nsides = ["E"]\n'


def run(root, name, rows, text, bad, geom=True, fail=False):
    d = syn.folder(root, name, rows, text, {})
    code, prod, problems = assign.run(d, quiet=True)
    if (code != 0 or bool(problems)) != fail:
        bad.append("%s: assign exit %d %s" % (name, code, problems[:3]))
    G = None
    if geom:
        gc, gp, _ = geometry.run(d, quiet=True)
        G = gp["bga"]["U1"]
        if gc != 0 or G["problems"]:
            bad.append("%s: geometry exit %d %s" % (name, gc, [p["text"] for p in G["problems"]][:3]))
    # the run-twice comparison (`same`): only the wall-clock fields "seconds" and (issue 259, the `levels` record)
    # "solve_seconds" are stripped; every other byte must be the same
    text = re.sub(r'"(seconds|solve_seconds)": [0-9.]+', "", open(os.path.join(d, "fan_assign.json"), encoding="utf-8").read())
    return prod["bga"]["U1"], G, code, text


def record(U):
    return ((U.get("small_first") or {}).get("level") or {}).get("lanes") or {}


def lane_of(R, ball):
    for g in R.get("groups", []):
        for ln in g["lanes"]:
            if ln["lead"] == ball:
                return dict(ln, refused=g.get("refused", 0))
    return None


def widths(G, ball):
    t = [t for t in (G or {}).get("tracks", []) if t["role"] == "lead" and t["ball"] == ball]
    out = []
    for x in (t[0]["w"] if t else []):
        if not out or out[-1] != x:
            out.append(x)
    return out


def main(argv):
    bad, got = [], {}
    root = tempfile.mkdtemp(prefix="fanout_lanes_")
    try:
        # stack
        U, G, _, text1 = run(root, "stack", STACK_ROWS, fan("lanes", STACK), bad)
        R = record(U)
        a, b = lane_of(R, "B1"), lane_of(R, "C1")
        if not a or not b:
            bad.append("stack: lanes %s" % R.get("groups"))
        else:
            row = {q[1] for q in a["nodes"][2:]} | {q[1] for q in b["nodes"][2:]}
            fa, fb = {tuple(s) for s in a["free"]}, {tuple(s) for s in b["free"]}
            if (a["layer"], b["layer"]) != ("L3", "L4") or row != {2} or a["nodes"][-6:] != b["nodes"][-6:] or a["thin"] != 0 or b["thin"] != 0 \
                    or min(a["beside_empty"], b["beside_empty"]) < 5 or len(fb - fa) > 1 or len(fa) < 5 or U["left"] \
                    or 0.4 not in widths(G, "B1") or 0.4 not in widths(G, "C1") or 0.09 in widths(G, "B1") + widths(G, "C1") \
                    or R["share"]["must"] != 1.0 or R["short"]:
                bad.append("stack: layers %s / %s, rows %s, nodes %s / %s, thin %s / %s, beside %s / %s, free %d / %d, left %s, widths %s / %s, share %s" % (
                    a["layer"], b["layer"], sorted(row), a["nodes"], b["nodes"], a["thin"], b["thin"], a["beside_empty"], b["beside_empty"],
                    len(fa), len(fb), U["left"], widths(G, "B1"), widths(G, "C1"), R["share"]))
            got["stack"] = "VA on %s and VB on %s along row C beside the empty row (%d / %d steps beside it), %d sites free for the first, %d more for the second, 0.4 from the via" % (
                a["layer"], b["layer"], a["beside_empty"], b["beside_empty"], len(fa), len(fb - fa))
        # same
        _, _, _, text2 = run(root, "same", STACK_ROWS, fan("lanes", STACK), bad, geom=False)
        if text1 != text2:
            bad.append("same: fan_assign.json differs between two runs of the same data")
        # guard
        U, G, _, _ = run(root, "guard", GUARD_ROWS, fan("lanes", GUARD, "[cost]\nlane_site = 0.01\n"), bad)
        R = record(U)
        a = lane_of(R, "A1")
        if not a or not a["refused"] or a["thin"] != 0 or a["nodes"][-1][1] == 0 or U["left"] or widths(G, "A1")[:1] != [0.4] \
                or any(s[1] == 0 for s in a["free"]):
            bad.append("guard: lane %s, left %s, widths %s" % (a, U["left"], widths(G, "A1")))
        else:
            got["guard"] = "the way along row A refused %d time(s) (row A's ground without a site), the lane down to row %s and along it at 0.4" % (
                a["refused"], "ABC"[a["nodes"][-1][1]])
        # issue 229, join: B1 and C1 of one small supply (join = "ball"): on one via as before. Issue 232 round 3: the
        # [cost] joined variant (two lanes, two vias) is no longer required: the lanes' own guard releases both lanes
        # there (two vias of one small supply cost a plane via: no fixed path, the must check reports them short, exit
        # 1; it did so on issue 229's own head too) and the key is not used (docs/tools.md K315, K318): reported only
        js = {}
        for name, more in (("join", ""), ("joined", "[cost]\njoined = 24.0\n")):
            sub = [] if name == "joined" else bad
            U, G, _, _ = run(root, name, JOIN_ROWS, fan("lanes", JOIN, more), sub)
            R = record(U)
            lanes_ = [ln for g in R.get("groups", []) for ln in g["lanes"]]
            vias = sorted({tuple(U["balls"][n]["via"]["site"]) for n in ("B1", "C1") if U["balls"][n].get("via")})
            js[name] = (len(lanes_), sum(1 for ln in lanes_ if ln.get("joiner")), len(vias), U["left"], len(sub))
        if js.get("join", (0,))[:3] != (1, 1, 1) or js["join"][3]:
            bad.append("join: (lanes, joined, vias, left) %s (want 1 lane joined on 1 via)" % js)
        else:
            got["join"] = "one via for B1 + C1 as before; [cost] joined (not required): %s lanes, %s vias, %s" % (
                js["joined"][0], js["joined"][2], "clean" if not js["joined"][4] else "lanes released (K318)")
        # issue 229, layouts: the stack plan's groups each get the plan's own layout first and more, every one complete
        # (all its balls), no thinner; issue 232 round 3: every corner of each ball tried, up to lanes.ALTS_MAX, each
        # layout's via sites (ball -> site) another than every earlier one's
        from Tools.KiCadDesignTools.planning.fanout import data as data_, lanes as lanes_
        P_ = data_.load(os.path.join(root, "stack"))
        B_ = P_.bgas["U1"]
        res = lanes_.plan(P_, B_)
        alts, badp = lanes_.alternatives(res["planner"], res["record"])
        ok_ = bool(alts) and all(1 <= len(a) <= lanes_.ALTS_MAX for a in alts.values())
        for gid, a in alts.items():
            seen_ = set()
            for al in a:
                s_ = tuple(sorted(al["sites"].items()))
                ok_ &= s_ not in seen_ and al["thin_mm"] <= a[0]["thin_mm"] + 1e-9 and set(al["sites"]) == set(a[0]["sites"])
                seen_.add(s_)
        if not ok_:
            bad.append("layouts: %s" % {g: [(al["sites"], al["thin_mm"]) for al in a] for g, a in alts.items()})
        else:
            got["layouts"] = "%s layouts per group, %d incompatible pairs" % ([len(a) for _, a in sorted(alts.items())], len(badp))
        # degrade
        U, G, code, _ = run(root, "degrade", DEG_ROWS, fan("lanes", DEG), bad, fail=True)
        R = record(U)
        a = lane_of(R, "A1")
        sh = [s for s in R.get("short", []) if "A1" in s["balls"]]
        held = sorted({h["ball"] for s in sh for h in s.get("guard", [])})
        must = ((U.get("small_first") or {}).get("must") or {}).get("short") or []
        if not a or a["thin"] in (0,) or not sh or not sh[0]["must"] or not held or not all(U["balls"][n]["net"] == "GND" for n in held) \
                or U["left"] or code != 1 or [t["ball"] for t in must] != ["A1"]:
            bad.append("degrade: lane %s, short %s, left %s, exit %d, product's short %s" % (a, sh, U["left"], code, must))
        else:
            got["degrade"] = "VA thin %s of %d steps, held by %s, listed as short (exit 1)" % (
                "all" if a["thin"] is None else a["thin"], a["steps"], " ".join(held))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_lanes: %d problems" % len(bad))
        for b_ in bad:
            print("  " + b_)
        return 1
    print("OK fanout_lanes: stack %s; same data twice the same product; guard %s; degrade %s; issue 229: %s; %s" % (
        got["stack"], got["guard"], got["degrade"], got.get("join"), got.get("layouts")))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
