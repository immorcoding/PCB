"""Copper trial: plan.md from plan_data.json (plan_l3.py) and the products of the board copy.

    python plan_md.py <copy board dir> <trial dir>
"""
import collections, json, os, sys

BD, OUT = sys.argv[1], sys.argv[2]
J = json.load(open(os.path.join(OUT, "plan_data.json"), encoding="utf-8"))
A = json.load(open(os.path.join(BD, "core", "fan_assign.json"), encoding="utf-8"))["bga"]
G = json.load(open(os.path.join(BD, "core", "fan_geom.json"), encoding="utf-8"))["bga"]["U1"]
C = J["u1_local"]


def loc(p):
    return "(%g, %g)" % (round(C[0] + p[0], 4), round(C[1] + p[1], 4))


def l1_groups(net):
    """The net's balls and vias joined by its L1 fan-out tracks (fan_geom.json): ball -> the vias of its group."""
    pts = {}
    parent = {}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def add(k):
        parent.setdefault(k, k)

    def join(a, b):
        add(a), add(b)
        parent[find(a)] = find(b)
    key = lambda p: (round(p[0], 4), round(p[1], 4))
    balls = {b: r for b, r in A["U1"]["balls"].items() if r["net"] == net}
    for b, r in balls.items():
        add(("ball", b))
        pts.setdefault(key(r["pos"]), []).append(("ball", b))
    vias = [v for v in G["vias"] if v["net"] == net]
    for v in vias:
        add(("via", key(v["pos"])))
        pts.setdefault(key(v["pos"]), []).append(("via", key(v["pos"])))
    for t in G["tracks"]:
        if t["net"] != net or t["layer"] != "L1":
            continue
        ks = [key(p) for p in t["pts"]]
        for a, b in zip(ks, ks[1:]):
            add(("pt", a)), add(("pt", b))
            join(("pt", a), ("pt", b))
        for k in ks:
            for item in pts.get(k, []):
                join(("pt", k), item)
    for v in vias:                                    # a via on a ball's pad (via-in-pad) or its bone end: by the track
        for b in v.get("balls", []):
            pass
    out = {}
    for b in balls:
        r = find(("ball", b))
        out[b] = sorted(k[1] for k in parent if k[0] == "via" and find(k) == r)
    return out


L = []
w = L.append
w("# Copper trial, step 1: the plan of U1's L3 supply copper (version F products)")
w("")
w("Text first (PWR-7); the sketch is `trial.sketch` (written by `scripts/plan_l3.py`, data `plan_data.json`, this file by")
w("`scripts/plan_md.py`). **Scratch only**: the board folder's `copper.sketch`, `core/*` and board are not changed; the")
w("zones go on the copy `E:/Projects/claude_workspace/PCB-copper-trial/rk3568_ddr3_core/`.")
w("")
w("Frame: sketch mm = board mm − origin (%g, %g) (the board's local frame, as the review pictures); U1 at board (%g, %g) ="
  % (J["origin"][0], J["origin"][1], J["u1_board"][0], J["u1_board"][1]))
w("local (%g, %g), rotation 0; block mm (the products' frame) = local − (%g, %g). Ball region = the rule area `BGA_SOC`"
  % (C[0], C[1], C[0], C[1]))
w("(read from the board: a %d-point polygon, block mm %s, local (%g, %g)–(%g, %g))." % (
    J["rule_area_points"], J["rule_area_block"], C[0] + J["rule_area_block"][0], C[1] + J["rule_area_block"][1],
    C[0] + J["rule_area_block"][2], C[1] + J["rule_area_block"][3]))
w("")
w("## Where the shapes come from, and every change to them")
w("")
w("1. **The product holds no polygon.** `fan_assign.json` `bga.U1.outlines` gives per (net, layer) only `area`, `pieces`,")
w("   `holes`, `closed`. The L3 polygons are rebuilt from the plan file the solver read (`core/fan_plan.toml`, the L3")
w("   `[[bga.U1.block]]` `rects`), with the tool's own union (`planning.fanout.outline.pieces`, other nets' rects as")
w("   obstacles, exactly as `planning.fanout.neck` calls it). The rebuilt areas equal the product's to 4 decimals")
w("   (table below): the shapes are the product's. Every L3 territory is a union of axis-parallel rectangles; the union")
w("   needed no closing (`closed` = [] in the product and in the rebuild); 1 piece each, no holes.")
w("2. **Clipping to the ball region: nothing to clip.** Every rect lies within ±10.4 of U1's centre, inside `BGA_SOC` (±10.5).")
w("3. **The territories touch each other** (VCC_DDR | VDD_CPU along x = 0, etc.). The product's meaning: `gap = 0.2` on")
w("   every L3 block, and the planner's `Region` keeps *half the gap* off an edge shared with another net")
w("   (`planning/fanout/neck.py` `Region`). Pass 1 pulls each territory back by 0.1 mm (square dilation of the other")
w("   nets' territories: edges stay at 0 / 90°).")
w("4. **Pass 2, corners (smallest change beyond the product).** At a T junction or corner the half offsets leave less")
w("   than the gap (√2 × 0.1 = 0.141 at a corner; `cu_sketch check` refused the pass-1 sketch with 3 `[gap]` errors at")
w("   (23.825, 25.875), (29.450, 24.475), (26.525, 28.475)). There the later net (order VCC_DDR, VDD_CPU, VDD_LOGIC,")
w("   VDD_GPU, VDD_NPU) gives up the cells within the gap (Chebyshev, so ≥ 0.2 Euclidean) of the earlier nets. Cut:")
w("")
w("   | Net | Square cut (local mm) | mm² | Because of |")
w("   |---|---|---|---|")
for n, d in J["nets"].items():
    for p in d["pass2"]:
        r = p["rect_local"]
        w("   | %s | (%g, %g)–(%g, %g) | %g | %s |" % (n, r[0], r[1], r[2], r[3], p["area"], ", ".join(p["because_of"])))
w("")
w("5. **Sketch parameters that differ from the tool's defaults or from the profile** (each a change, listed):")
w("   - `gap 0.2`: the planner's block gap. **Profile C and `DESIGN.md` 本板取值 say 0.5 mm between L3 blocks (PWR-8).** With")
w("     0.5 each territory would lose 0.25 mm along every shared edge, i.e. most of a 0.325 mm half-pitch step, and the")
w("     planner's necks (`power[].least` 0.75 mm, its `neck` 0.6) were computed with 0.2. Kept the product's 0.2; the")
w("     conflict is a finding (README).")
w("   - `minedge 0.1` (default 0.2): pass 1 on the planner's 0.325 mm rect steps leaves edges of 0.100 and 0.125 mm")
w("     (`cu_sketch check` gave 6 `[short-edge]` errors with the default). Not smoothing them: that would change the shape.")
w("   - `area BGA_SOC minwidth=0.1 layers=L3`: `DESIGN.md` 本板取值 \"L3 在 SoC 规则区内的最小铜宽 0.10 mm\". The zones are")
w("     written with minimum width 0.1.")
w("   - `plane_clearance`: left at the default 0.127. The rule file's 0.09 clearance in `BGA_SOC` (`bga_clearance`)")
w("     excludes zones (`A.Type != 'Zone'`), so the fill keeps the PWR net class's 0.127 from other nets' vias whatever")
w("     the zone says. **Expected consequence** (to be measured after the fill): between two other-net 0.30 mm vias")
w("     0.65 mm apart the L3 copper is 0.65 − 2 × (0.15 + 0.127) = 0.096 mm, below the zone's 0.10 minimum width: those")
w("     passages fill empty. The planner's neck model used 0.09 / hole clearance 0.2 (0.10 mm left).")
w("6. **No L3 track of any net touches any of the five polygons** (the L3 fan-out leads of the small supplies run")
w("   outside the territories), so no piece is cut by a track. Other nets' **vias** inside the polygons get the")
w("   zone clearance (counted per polygon below).")
w("")
w("## Areas")
w("")
w("| Net | Product `outlines` area mm² | Rebuilt union mm² | After pass 1 | Trial polygon (after pass 2) | Pieces | Planner's least neck (`power[].least`, mm) |")
w("|---|---|---|---|---|---|---|")
for n, d in J["nets"].items():
    least = ", ".join(sorted({"%g" % p["least"] for p in d["power"]})) or "—"
    w("| %s | %g | %g | %g | %g | %d | %s |" % (n, d["product_area"], d["union_area"], d["pass1_area"], d["trial_area"],
                                              d["trial_pieces"], least))
w("")
w("## Per polygon: what it must join, what lies inside")
w("")
for r in J["rows"]:
    n = r["net"]
    d = J["nets"][n]
    grp = l1_groups(n)
    inside = {tuple(v[0]) for v in r["own_in"]}
    inside_block = {(round(p[0] - C[0], 4), round(p[1] - C[1], 4)) for p in inside}
    w("### `%s` — %s on L3, %g mm², %d vertices" % (r["name"], n, r["area"], len(r["outline_local"])))
    w("")
    w("Outline (local mm): " + "  ".join("%g,%g" % tuple(p) for p in r["outline_local"]))
    w("")
    w("- **The net's vias it must join: %d inside, %d of the net's vias in `BGA_SOC` outside it.**" % (
        len(r["own_in"]), len(r["own_out"])))
    gv = {(round(v["pos"][0] + C[0], 4), round(v["pos"][1] + C[1], 4)): v for v in G["vias"] if v["net"] == n}
    for v in r["own_in"]:
        g_ = gv.get(tuple(v[0]), {})
        role, balls = g_.get("role"), g_.get("balls", [])
        w("  - (%g, %g) %g mm, %s%s" % (v[0][0], v[0][1], v[1], role or "?", (" — balls " + " ".join(balls)) if balls else " (no ball: fill / part via)"))
    reach = {b: [g for g in grp[b] if g in inside_block] for b in grp}
    via_own = sorted(b for b in r["balls_in"])
    via_l1 = sorted(b for b in grp if b not in r["balls_in"] and reach[b])
    none = sorted(b for b in grp if not reach[b])
    w("- **The net's balls (%d): through their own via inside %d** (%s); **through L1 fan-out tracks to a via inside %d** (%s); **none %d**%s." % (
        len(grp), len(via_own), " ".join(via_own) or "—", len(via_l1), " ".join(via_l1) or "—", len(none),
        (" (" + " ".join(none) + ")") if none else ""))
    cnt = collections.Counter(v[0] for v in r["foreign"])
    w("- **Other nets' vias inside: %d** (they get the zone clearance): %s." % (
        len(r["foreign"]), ", ".join("%s %d" % kv for kv in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0])))))
    cnt2 = collections.Counter(v[0] for v in r["edge_cut"])
    w("- Other nets' vias outside whose pad crosses the edge: %d (%s)." % (
        len(r["edge_cut"]), ", ".join("%s %d" % kv for kv in sorted(cnt2.items(), key=lambda kv: (-kv[1], kv[0]))) or "—"))
    w("- L3 tracks touching it: other nets %d, own %d." % (len(r["fseg"]), len(r["oseg"])))
    w("")
w("## U2 / U3 (the DDR3 chips)")
w("")
for u in ("U2", "U3"):
    d = A[u]
    nets = sorted({"%s (%s, %d balls)" % (r["net"], r["kind"], sum(1 for q in d["balls"].values() if q["net"] == r["net"]))
                   for r in d["balls"].values() if r["net"] and r["net"] != "GND" and
                   (r["kind"] in ("plane", "track") or "VREF" in r["net"])})
    w("- %s: the product has no `outlines` (keys: %s); `core/fan_plan.toml` has no `[[bga.%s.block]]`. Supply nets of its"
      " balls (ground left out; the VREF nets are fanned out as signals): %s. **Not planned by the solver; nothing drawn.**" % (
          u, "outlines absent" if "outlines" not in d else "present", u, ", ".join(nets) or "none"))
w("")
open(os.path.join(OUT, "plan.md"), "w", encoding="utf-8", newline="\n").write("\n".join(L))
print("\n".join(L[-8:]))
