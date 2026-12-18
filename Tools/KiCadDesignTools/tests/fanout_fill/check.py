"""Regression benchmark for the vias filled in last (issue 187): planning/fanout/fill.py (the pick, run by the assignment
step at its end), geometry.py (the fill drawn again, finding `fill`).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_fill.check

Self-contained: small arrays with an assignment written by hand (no solver, no board; tests/fanout_geom/prefs.py's
folder: pitch 0.65, pads 0.30, the rule area BGA_MCU's values: track 0.09 .. 0.1016, clearance 0.09, via 0.30 / 0.15,
hole to copper 0.2; `tie` and `bone` 0.254). Ball (c, r) is "<row letter><c + 1>", a via site (i, j) the cell corner
between columns i - 1, i and rows j - 1, j; a 4 x 4 array has 25 sites, 16 of them on the outermost row (never filled:
`edge`) and 9 inside, each with four balls at its corners. The pick runs as the assignment step runs it
(fill.apply on the assignment), then the geometry step draws the result again from the assignment.

1. ALL (4 x 4 GND, no via assigned, [[plane]] mesh = "lattice", fill = true): the 9 inside sites are all centres of a
   2 x 2 block of GND: all 9 filled (blocks 0 -> 9 of 9), the 16 outer sites `edge`; the geometry step draws 9 vias of
   role "fill", no finding.
2. ORDER (the same, fill = 3): the block centres by their distance to the field's centre, then row, then column:
   (2, 2) first, then (2, 1), (1, 2) (the four at one pitch, row 1 before row 2); the other 22 candidates untried.
3. DOGBONE (ALL without mesh): every inside site filled, each joined by one dog-bone to its north-west ball (the first
   corner of the net in the order NW, NE, SW, SE), role "fill".
4. TRACK (ALL with B2 a signal SX leaving on L1 from its pad through its north-east site (2, 1) and north out by (2, 0)):
   (2, 1) holds SX's track: `track`; the other 8 inside sites filled (their distance to SX's pad and track is 0.4596 -
   0.15 - 0.15 = 0.16 and 0.4596 - 0.045 - 0.15 = 0.26, both above the clearance). Blocks: the 5 sites without SX at a
   corner, all filled.
5. PLAN_ONLY (ALL with B2 and C3 balls without a net, unconnected = "low"): B2 planned on L1 from its pad through
   (1, 1) and north out by (1, 0); C3 planned with a via at (3, 3) on L4 east out of the field: (1, 1) and (3, 3)
   `plan_only`, the other 7 filled. Blocks: (3, 1) and (1, 3), both filled.
6. PART (ALL with C3 = VA, its via at (3, 2); one back-side capacitor C1 on L6 between GND and VA: its GND pad 0.4 x 0.4
   centred on site (2, 2) with a stub to B1's GND via at (1, 2), its VA pad on VA's via (3, 2), its courtyard over the
   sites (2, 2), (3, 2), (2, 3), (3, 3)): (2, 2) lies on the capacitor's GND pad and is filled (the exception for the
   ground pad of the via's own net); (2, 3) and (3, 3) lie in the courtyard: `part`; the other 5 inside sites filled.
   The geometry step draws the capacitor and the fill clean (finding `caps` none).
And without `fill` the fill does nothing: the assignment keeps no "fill" and the geometry product of ALL is the one
of issue 179 (no via of role fill, no key "fill").

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass. Nothing is written into the repository.
"""
import json, os, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import data, fill, geometry
from Tools.KiCadDesignTools.tests.fanout_geom import prefs

lead = prefs.lead
ALL = ["GND GND GND GND"] * 4
TRACK = ["GND GND GND GND", "GND SX GND GND", "GND GND GND GND", "GND GND GND GND"]
PLAN_ONLY = ["GND GND GND GND", "GND ~ GND GND", "GND GND ~ GND", "GND GND GND GND"]
PART = ["GND GND GND GND", "GND GND GND GND", "GND GND VA GND", "GND GND GND GND"]
PLANE = '[[bga.U1.plane]]\nnets = ["GND"]\n%s'
INSIDE = sorted((i, j) for i in range(1, 4) for j in range(1, 4))


def cap_case():
    """Case 6's assignment: B1's GND via at (1, 2), C3's VA via at (3, 2), the capacitor C1 on L6."""
    s = lambda i, j: (round((i - 0.5 - 1.5) * 0.65, 4), round((j - 0.5 - 1.5) * 0.65, 4))     # a site, BGA-centre mm
    box = lambda c, half: {"centre": list(c), "u": [1.0, 0.0], "v": [0.0, 1.0], "half": [half, half], "rr": 0.0}
    g, v = s(2, 2), s(3, 2)
    lo, hi = s(2, 2), s(3, 3)
    court = [[lo[0] - 0.3, lo[1] - 0.3], [hi[0] + 0.3, lo[1] - 0.3], [hi[0] + 0.3, hi[1] + 0.3], [lo[0] - 0.3, hi[1] + 0.3]]
    placed = {"ref": "C1", "lib": "x:C", "pos": [round((g[0] + v[0]) / 2, 4), g[1]], "theta": 0, "centre": [round((g[0] + v[0]) / 2, 4), g[1]],
              "court": court, "width": 0.254, "rail": "VA", "gnd": "GND",
              "rail_pad": {"num": "1", "net": "VA", "box": box(v, 0.2), "site": [3, 2], "path": None},
              "gnd_pad": {"num": "2", "net": "GND", "box": box(g, 0.2), "site": [1, 2], "path": [list(g), list(s(1, 2))]}}
    return {"B1": {"via": {"site": [1, 2]}}, "C3": {"via": {"site": [3, 2]}}}, {"layer": "L6", "side": "B", "placed": [placed], "not": []}


def pick(root, name, rows, plane, balls=None, extra="", caps=None, top=""):
    """A folder, the fill picked as the assignment step does, the geometry drawn again. -> (record, geometry BGA, code)."""
    d = prefs.folder(root, name, rows, top=top, bga=extra + (PLANE % plane if plane is not None else ""), balls=balls)
    path = os.path.join(d, "fan_assign.json")
    A = json.load(open(path, encoding="utf-8"))
    if caps:
        A["bga"]["U1"]["capacitors"] = caps
    P = data.load(d)
    fill.apply(P, A)
    json.dump(A, open(path, "w", encoding="utf-8"))
    code, prod, _ = geometry.run(d, quiet=True)
    return A["bga"]["U1"].get("fill"), prod["bga"]["U1"], code


def main():
    tmp = tempfile.mkdtemp(prefix="fanout_fill_")
    bad, said = [], []

    def need(what, got, want):
        if got != want:
            bad.append("%s: %r, by hand %r" % (what, got, want))
    sites = lambda F: sorted(tuple(v["site"]) for v in F["vias"])
    why = lambda F: {tuple(x["site"]): x["why"] for x in F["not"]}
    geo_fill = lambda G: sorted(tuple(v["site"]) for v in G["vias"] if v["role"] == "fill")
    try:
        lattice = 'mesh = "lattice"\nfill = %s\n'
        # 1. ALL
        F, G, code = pick(tmp, "all", ALL, lattice % "true")
        S = F["nets"]["GND"]
        need("all", (sites(F), S["added"], S["before"], S["after"], S["blocks"], S["blocks_before"], S["blocks_after"], S["not"],
                     S["candidates"], S["untried"]), (INSIDE, 9, 0, 9, 9, 0, 9, {"edge": 16}, 25, 0))
        need("all: geometry", (code, G["problems"], geo_fill(G), G["fill"]["nets"]["GND"]["blocks_after"]), (0, [], INSIDE, 9))
        said.append("all 9 / 9 blocks, 16 edge")
        # 2. ORDER
        F, G, code = pick(tmp, "order", ALL, lattice % "3")
        S = F["nets"]["GND"]
        need("order", ([tuple(v["site"]) for v in F["vias"]], S["added"], S["untried"], S["after"]), ([(2, 2), (2, 1), (1, 2)], 3, 22, 3))
        need("order: geometry", (code, G["problems"], geo_fill(G)), (0, [], [(1, 2), (2, 1), (2, 2)]))
        said.append("fill = 3: (2, 2), (2, 1), (1, 2)")
        # 3. DOGBONE
        F, G, code = pick(tmp, "dogbone", ALL, "fill = true\n")
        bones = sorted((t["ball"], tuple(t["pts"][0]), tuple(t["pts"][-1])) for t in G["tracks"] if t["role"] == "fill")
        nw = lambda i, j: "ABCD"[j - 1] + str(i)
        need("dogbone", (sites(F), [v["new"] for v in F["vias"]], [v["balls"] for v in sorted(F["vias"], key=lambda v: tuple(v["site"]))]), (INSIDE, [1] * 9, [[nw(*q)] for q in INSIDE]))
        need("dogbone: geometry", (code, G["problems"], len(bones), sorted({b[0].split("-")[0] for b in bones})),
             (0, [], 9, sorted({nw(*q) for q in INSIDE})))
        said.append("dog-bones 9")
        # 4. TRACK
        F, G, code = pick(tmp, "track", TRACK, lattice % "true", balls={"B2": lead("L1", [[2, 1], [2, 0]], "N")})
        S = F["nets"]["GND"]
        need("track", (sites(F), why(F).get((2, 1)), S["blocks"], S["blocks_after"]), ([q for q in INSIDE if q != (2, 1)], "track", 5, 5))
        need("track: geometry", (code, G["problems"]), (0, []))
        said.append("track: (2, 1) left, 8 filled")
        # 5. PLAN_ONLY
        planned = lambda **k: dict({"via": None, "layer": None, "nodes": None, "exit": None}, **k)
        F, G, code = pick(tmp, "plan_only", PLAN_ONLY, lattice % "true", extra='unconnected = "low"\n',
                          balls={"B2": planned(layer="L1", nodes=[[1, 1], [1, 0]], exit={"side": "N"}),
                                 "C3": planned(via={"site": [3, 3]}, layer="L4", nodes=[[3, 2], [4, 2]], exit={"side": "E"})})
        S = F["nets"]["GND"]
        need("plan_only", (sites(F), why(F).get((1, 1)), why(F).get((3, 3)), S["blocks"], S["blocks_after"]),
             ([q for q in INSIDE if q not in ((1, 1), (3, 3))], "plan_only", "plan_only", 2, 2))
        need("plan_only: geometry", (code, G["problems"]), (0, []))
        said.append("plan-only balls: (1, 1) path, (3, 3) via left")
        # 6. PART
        balls, caps = cap_case()
        F, G, code = pick(tmp, "part", PART, lattice % "true", balls=balls, caps=caps)
        need("part", (sites(F), why(F).get((2, 3)), why(F).get((3, 3))),
             ([q for q in INSIDE if q not in ((3, 2), (2, 3), (3, 3), (1, 2))], "part", "part"))
        need("part: geometry", (code, G["problems"]), (0, []))
        said.append("part: (2, 2) on the ground pad filled, (2, 3) (3, 3) in the courtyard left")
        # 7. LAST (issue 252, [geometry] fill = "last"): the drawn copper only: the plan-only plan and the courtyard no reason
        last = '[geometry]\nfill = "last"\n'
        F, G, code = pick(tmp, "plan_last", PLAN_ONLY, lattice % "true", extra='unconnected = "low"\n', top=last,
                          balls={"B2": planned(layer="L1", nodes=[[1, 1], [1, 0]], exit={"side": "N"}),
                                 "C3": planned(via={"site": [3, 3]}, layer="L4", nodes=[[3, 2], [4, 2]], exit={"side": "E"})})
        need("last: plan-only", (sites(F), code, G["problems"]), (list(INSIDE), 0, []))
        balls, caps = cap_case()
        F, G, code = pick(tmp, "part_last", PART, lattice % "true", balls=balls, caps=caps, top=last)
        texts = [n["text"] for n in F["not"] if tuple(n["site"]) in ((2, 3), (3, 3))]
        need("last: part", (any("courtyard" in t for t in texts), code, G["problems"]), (False, 0, []))
        said.append("fill last: the plan-only plan no reason (9 filled), the courtyard none (%s)" % (
            ", ".join("%s %s" % (list(q), "filled" if q in sites(F) else why(F).get(q)) for q in ((2, 3), (3, 3)))))
        # 8. the fan-out check's `plan` item under fill = "last" (issue 252): fill copper on B2's planned way a note, any
        #    other copper there still a failure (planning.fanout.check.plan_item, a board stand-in)
        import types
        from Tools.KiCadDesignTools.planning.fanout import check as fcheck
        dP = prefs.folder(tmp, "plan_note", PLAN_ONLY, bga='unconnected = "low"\n' + PLANE % (lattice % "true"))
        Bp = data.load(dP).bgas["U1"]
        planB2 = {"balls": {"B2": planned(layer="L1", nodes=[[1, 1], [1, 0]], exit={"side": "N"})}}
        a_, b_ = Bp.site_xy(1, 1), Bp.site_xy(2, 1)
        for fill_on, label in ((True, "fill"), (False, "track")):
            cu = types.SimpleNamespace(segs=[("GND", "L1", b_, a_, 0.127)], vias=[("GND", b_, 0.30, 0.15)] if fill_on else [])
            got = fcheck.plan_item(Bp, cu, planB2, lambda p_: p_, {}, 0.09, 0.09, 0.2, fill_idx={0} if fill_on else set())
            fills = [x for x in got if x.get("fill")]
            need("check plan: %s" % label, (bool(got), bool(fills), all(x.get("fill") for x in got)),
                 (True, fill_on, fill_on))
        said.append("check `plan` (fill = \"last\"): fill copper on a planned way a note, a track there a failure")
        # without fill: nothing
        F, G, code = pick(tmp, "none", ALL, 'mesh = "lattice"\n')
        need("no fill", (F, code, geo_fill(G), "fill" in G), (None, 0, [], False))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if bad:
        print("FAIL fanout_fill: %d finding(s)" % len(bad))
        print("\n".join(bad))
        return 1
    print("OK fanout_fill: " + "; ".join(said) + "; without fill nothing")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
