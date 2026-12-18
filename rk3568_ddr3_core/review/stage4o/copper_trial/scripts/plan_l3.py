"""Copper trial (issue 99 follow-up): the plan of U1's L3 supply copper, from the products of version F.

Reads the board COPY (never the board folder of the worktree), writes the sketch text and the plan data.
Python 3.12 with numpy (no KiCad); the union of a net's rectangles is the tool's own (planning.fanout.outline.pieces,
the same call as planning.fanout.neck), imported from the worktree read-only.

    python plan_l3.py <copy board dir> <out dir>

Steps (each listed in plan.md):
  1. the L3 [[bga.U1.block]] rects of core/fan_plan.toml, one union per net (outline.pieces, other nets as obstacles,
     as neck.py does); its area against fan_assign.json "outlines" (the product gives areas only, no polygons);
  2. pass 1, the product's half gap: each net's territory less every cell within gap/2 (the block's own gap, 0.2 ->
     0.1; the product's Region keeps half the gap off an edge it shares with another net) of another net's territory
     (a square dilation: edges stay at 0 / 90 degrees); pass 2, the corners: where two pass-1 regions still come
     closer than the gap, the later net (NETS order) gives up the cells within the gap of the earlier nets' regions;
     the result as polygons through outline.pieces again (its closings listed);
  3. clipped to the rule area BGA_SOC (read from the board);
  4. per polygon: the net's vias inside / outside (board file), the net's balls through those vias (fan_assign.json
     vias), other nets' vias inside, other nets' vias whose pad crosses the edge, L3 (In2.Cu) segments that touch it.
"""
import json, os, re, sys, tomllib
from collections import deque

import numpy as np

WT = os.path.abspath(os.path.join(os.path.dirname(__file__), *[".."] * 5))
sys.path.insert(0, WT)
from Tools.KiCadDesignTools.planning.fanout import outline  # noqa: E402

BD, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
NETS = ["VCC_DDR", "VDD_CPU", "VDD_LOGIC", "VDD_GPU", "VDD_NPU"]

# ------------------------------------------------------------------------------------------------ inputs
board_toml = tomllib.load(open(os.path.join(BD, "board.toml"), "rb"))
ORIGIN = board_toml["board"]["origin"]
plan = tomllib.load(open(os.path.join(BD, "core", "fan_plan.toml"), "rb"))
A = json.load(open(os.path.join(BD, "core", "fan_assign.json"), encoding="utf-8"))["bga"]["U1"]
pcb = open(os.path.join(BD, "rk3568_ddr3_core.kicad_pcb"), encoding="utf-8").read()

m = re.search(r'\(footprint "[^"]*"\s*\(layer "[^"]*"\)\s*\(uuid "[^"]*"\)\s*\(at ([-\d.]+) ([-\d.]+)\)'
              r'(?:(?!\(footprint ).)*?\(property "Reference" "U1"', pcb, re.S)
U1 = (float(m.group(1)), float(m.group(2)))           # board mm, rotation 0 (no angle in its at)
C = (round(U1[0] - ORIGIN[0], 4), round(U1[1] - ORIGIN[1], 4))   # U1 centre in sketch (local) mm


def to_local(p):                                     # block mm -> sketch mm
    return (round(C[0] + p[0], 4), round(C[1] + p[1], 4))


def board_to_block(x, y):
    return (round(x - U1[0], 4), round(y - U1[1], 4))


def blocks_of(text, tag):
    out = []
    for mm_ in re.finditer(r'\n\t\(%s\b' % tag, text):
        i, d = mm_.start() + 1, 0
        for k in range(i, len(text)):
            if text[k] == "(":
                d += 1
            elif text[k] == ")":
                d -= 1
                if d == 0:
                    out.append(text[i:k + 1])
                    break
    return out


vias = []
for s in blocks_of(pcb, "via"):
    at = re.search(r'\(at ([-\d.]+) ([-\d.]+)\)', s)
    net = re.search(r'\(net "([^"]*)"\)', s)
    size = re.search(r'\(size ([\d.]+)\)', s)
    vias.append({"pos": board_to_block(float(at.group(1)), float(at.group(2))), "net": net.group(1) if net else "",
                 "size": float(size.group(1))})
segs = []
for s in blocks_of(pcb, "segment"):
    if '(layer "In2.Cu")' not in s:
        continue
    a = re.search(r'\(start ([-\d.]+) ([-\d.]+)\)', s)
    b = re.search(r'\(end ([-\d.]+) ([-\d.]+)\)', s)
    w = re.search(r'\(width ([\d.]+)\)', s)
    net = re.search(r'\(net "([^"]*)"\)', s)
    segs.append({"a": board_to_block(float(a.group(1)), float(a.group(2))),
                 "b": board_to_block(float(b.group(1)), float(b.group(2))), "w": float(w.group(1)),
                 "net": net.group(1) if net else ""})
area_rect, area_npts = None, 0                       # the rule area BGA_SOC (bounding box of its polygon, block mm)
for s in blocks_of(pcb, "zone"):
    if '(name "BGA_SOC")' in s:
        pts = [(float(x), float(y)) for x, y in re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', s)]
        xs_, ys_ = [p[0] for p in pts], [p[1] for p in pts]
        area_rect = (round(min(xs_) - U1[0], 4), round(min(ys_) - U1[1], 4), round(max(xs_) - U1[0], 4),
                     round(max(ys_) - U1[1], 4))
        area_npts = len(pts)
assert area_rect is not None

via_balls = {}                                       # block pos -> (net, balls, role) of the product
for v in A["vias"]:
    via_balls[(round(v["pos"][0], 4), round(v["pos"][1], 4))] = (v["net"], v["balls"], v.get("role"))
net_balls = {n: sorted(b for b, r in A["balls"].items() if r["net"] == n) for n in NETS}
prod_area = {o["net"]: o for o in A["outlines"] if o["layer"] == "L3"}

# ------------------------------------------------------------------------------------------------ step 1: unions
L3 = [b for b in plan["bga"]["U1"]["block"] if b["layer"] == "L3"]
rects = {n: [r for b in L3 if b["net"] == n for r in b["rects"]] for n in NETS}
gaps = {n: max(b.get("gap", 0.0) for b in L3 if b["net"] == n) for n in NETS}
union, union_notes = {}, {}
for n in NETS:
    others = [r for k in NETS if k != n for r in rects[k]]
    pcs, notes = outline.pieces(rects[n], others)
    union[n], union_notes[n] = pcs, notes

# ------------------------------------------------------------------------------------------------ step 2: the gap
CELL = 0.025                                         # every rect coordinate and gap is a multiple of it (asserted)
HALF = 10.5
N = int(round(2 * HALF / CELL))


def gi(v):
    k = (v + HALF) / CELL
    assert abs(k - round(k)) < 1e-6, v
    return int(round(k))


def cells_of(mmv):
    k = mmv / CELL
    assert abs(k - round(k)) < 1e-6, mmv
    return int(round(k))


terr = {}
for n in NETS:
    g = np.zeros((N, N), bool)                       # [i (x), j (y)]
    for x0_, y0_, x1_, y1_ in rects[n]:
        g[gi(x0_):gi(x1_), gi(y0_):gi(y1_)] = True
    terr[n] = g
for n in NETS:
    assert not any((terr[n] & terr[k]).any() for k in NETS if k != n)


def dilate(g, k):
    out = g.copy()
    for _ in range(k):                               # square dilation by one cell, k times
        s = out.copy()
        s[1:, :] |= out[:-1, :]
        s[:-1, :] |= out[1:, :]
        t = s.copy()
        t[:, 1:] |= s[:, :-1]
        t[:, :-1] |= s[:, 1:]
        out = t
    return out


p1 = {}
for n in NETS:
    other = np.zeros((N, N), bool)
    for k in NETS:
        if k != n:
            other |= dilate(terr[k], cells_of(max(gaps[n], gaps[k]) / 2))
    p1[n] = terr[n] & ~other
fin, pass2 = {}, {}
for idx, n in enumerate(NETS):
    grown = {k: dilate(fin[k], cells_of(max(gaps[n], gaps[k]))) for k in NETS[:idx]}
    other = np.zeros((N, N), bool)
    for k in grown:
        other |= grown[k]
    fin[n] = p1[n] & ~other
    lost = p1[n] & other
    pass2[n] = []
    seen = np.zeros_like(lost)
    for i0, j0 in zip(*np.nonzero(lost)):
        if seen[i0, j0]:
            continue
        comp, dq = [], deque([(i0, j0)])
        seen[i0, j0] = True
        while dq:
            a, b = dq.popleft()
            comp.append((a, b))
            for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                c, d = a + da, b + db
                if 0 <= c < N and 0 <= d < N and lost[c, d] and not seen[c, d]:
                    seen[c, d] = True
                    dq.append((c, d))
        ii, jj = [c[0] for c in comp], [c[1] for c in comp]
        bx = (round(min(ii) * CELL - HALF, 4), round(min(jj) * CELL - HALF, 4),
              round((max(ii) + 1) * CELL - HALF, 4), round((max(jj) + 1) * CELL - HALF, 4))
        near = [k for k in grown if grown[k][ii, jj].any()]
        pass2[n].append({"rect_block": bx, "rect_local": [*to_local(bx[:2]), *to_local(bx[2:])],
                         "area": round(len(comp) * CELL * CELL, 4), "because_of": near})


def runs(g):
    """Cells as rectangles: per column of x the runs in y, joined across columns with the same run."""
    out = []
    for i in range(N):
        col = g[i]
        j = 0
        while j < N:
            if col[j]:
                k = j
                while k < N and col[k]:
                    k += 1
                out.append([round(i * CELL - HALF, 4), round(j * CELL - HALF, 4), round((i + 1) * CELL - HALF, 4),
                            round(k * CELL - HALF, 4)])
                j = k
            else:
                j += 1
    merged = []
    for r in out:
        for m_ in merged:
            if m_[2] == r[0] and m_[1] == r[1] and m_[3] == r[3]:
                m_[2] = r[2]
                break
        else:
            merged.append(r)
    return merged


cells = {n: runs(fin[n]) for n in NETS}
shrunk, shrunk_notes = {}, {}
for n in NETS:
    others = [c for k in NETS if k != n for c in cells[k]]
    pcs, notes = outline.pieces(cells[n], others, min_width=0.1)
    shrunk[n], shrunk_notes[n] = pcs, notes

# ------------------------------------------------------------------------------------------------ step 3: clip
x0, y0, x1, y1 = area_rect
clip_note = {}
for n in NETS:
    bb = [p for pc in shrunk[n] for p in pc["outline"]]
    inside = all(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for p in bb)
    clip_note[n] = "inside BGA_SOC, nothing clipped" if inside else "REACHES OUT OF BGA_SOC"


# ------------------------------------------------------------------------------------------------ step 4: contents
def seg_touches(pc, a, b, w):
    if outline.contains(pc, a) or outline.contains(pc, b):
        return True
    return outline.seg_dist(pc, a, b) <= w / 2 + 1e-9


def ring_dist_to_point(pc, p):
    return min(outline.seg_pt(p, c, d) for r in outline.rings(pc) for c, d in zip(r, r[1:] + r[:1]))


rows = []
for n in NETS:
    for k, pc in enumerate(shrunk[n]):
        own_in = [v for v in vias if v["net"] == n and outline.contains(pc, v["pos"])]
        own_out = [v for v in vias if v["net"] == n and not outline.contains(pc, v["pos"]) and
                   max(abs(v["pos"][0]), abs(v["pos"][1])) <= 10.5]
        balls_in = sorted({b for v in own_in for b in via_balls.get(v["pos"], (None, [], None))[1]})
        foreign = [v for v in vias if v["net"] != n and outline.contains(pc, v["pos"])]
        fseg = [s for s in segs if s["net"] != n and seg_touches(pc, s["a"], s["b"], s["w"])]
        oseg = [s for s in segs if s["net"] == n and seg_touches(pc, s["a"], s["b"], s["w"])]
        edge_cut = [v for v in vias if v["net"] != n and not outline.contains(pc, v["pos"]) and
                    ring_dist_to_point(pc, v["pos"]) < v["size"] / 2]
        rows.append({"net": n, "piece": k, "outline": pc["outline"], "holes": pc.get("holes", []),
                     "area": round(outline.area(pc), 4), "own_in": own_in, "own_out": own_out,
                     "balls_in": balls_in, "foreign": foreign, "fseg": fseg, "oseg": oseg, "edge_cut": edge_cut})


def fmt_pt(p):
    return "%g,%g" % to_local(p)


# ------------------------------------------------------------------------------------------------ the sketch
S = ["# Copper trial (issue 99 follow-up, NOT the board's copper.sketch): U1's five large supplies on L3, the L3",
     "# territories of version F's planner (core/fan_plan.toml [[bga.U1.block]] layer L3; fan_assign.json 'outlines'",
     "# gives their areas), pulled back by half the block's gap (0.1 mm) from each other, and at the corners where that",
     "# leaves less than the gap, the later net by the gap (plan.md). Written by plan_l3.py.",
     "# Sketch mm = board mm - origin (the board's local frame); U1 centre at %g,%g." % C,
     "origin %g %g" % tuple(ORIGIN),
     "planes L2 L3 L5",
     "gap %g                    # the planner's block gap (fan_plan.toml gap = 0.2), NOT profile C's 0.5 (plan.md)" % max(gaps.values()),
     "minedge 0.1               # the half gap leaves 0.1 / 0.125 mm steps on the planner's 0.325 mm rects (default 0.2; plan.md)",
     "area BGA_SOC minwidth=0.1 layers=L3  %g,%g  %g,%g   # DESIGN.md: L3 inside the SoC rule area 0.10" % (
         C[0] + x0, C[1] + y0, C[0] + x1, C[1] + y1),
     ""]
for r in rows:
    many = len([q_ for q_ in rows if q_["net"] == r["net"]]) > 1
    r["name"] = "%s_L3%s" % (r["net"].lower(), "_%d" % r["piece"] if many else "")
    S.append("region %s %s L3" % (r["name"], r["net"]))
    pts = [fmt_pt(p) for p in r["outline"]]
    for i in range(0, len(pts), 8):
        S.append("  " + "  ".join(pts[i:i + 8]))
    if r["holes"]:
        S.append("# HOLES NOT WRITTEN (the sketch has no holes): %s" % r["holes"])
    S.append("")
with open(os.path.join(OUT, "trial.sketch"), "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(S))

# ------------------------------------------------------------------------------------------------ plan data
J = {"u1_board": U1, "u1_local": C, "origin": ORIGIN, "rule_area_block": area_rect, "rule_area_points": area_npts,
     "nets": {}}
for n in NETS:
    J["nets"][n] = {"rects": rects[n], "gap": gaps[n], "product_area": prod_area[n]["area"],
                    "product_pieces": prod_area[n]["pieces"], "product_closed": prod_area[n]["closed"],
                    "union_pieces": len(union[n]), "union_area": round(sum(outline.area(p) for p in union[n]), 4),
                    "union_notes": union_notes[n],
                    "union_outline_local": [[to_local(p) for p in pc["outline"]] for pc in union[n]],
                    "pass1_area": round(float(p1[n].sum()) * CELL * CELL, 4), "pass2": pass2[n],
                    "trial_pieces": len(shrunk[n]), "trial_area": round(sum(outline.area(p) for p in shrunk[n]), 4),
                    "trial_notes": shrunk_notes[n], "clip": clip_note[n], "balls": net_balls[n],
                    "power": [p for p in A["power"] if p["net"] == n and p["layer"] == "L3"]}
J["rows"] = [{"net": r["net"], "name": r["name"], "area": r["area"],
              "outline_local": [to_local(p) for p in r["outline"]], "holes": r["holes"],
              "own_in": [[to_local(v["pos"]), v["size"], list(via_balls.get(v["pos"], (None, [], None))[1:])] for v in r["own_in"]],
              "own_out": [[to_local(v["pos"]), v["size"], list(via_balls.get(v["pos"], (None, [], None))[1:])] for v in r["own_out"]],
              "balls_in": r["balls_in"],
              "foreign": [[v["net"], to_local(v["pos"]), v["size"]] for v in r["foreign"]],
              "fseg": [[s["net"], to_local(s["a"]), to_local(s["b"]), s["w"]] for s in r["fseg"]],
              "oseg": [[s["net"], to_local(s["a"]), to_local(s["b"]), s["w"]] for s in r["oseg"]],
              "edge_cut": [[v["net"], to_local(v["pos"]), v["size"]] for v in r["edge_cut"]]} for r in rows]
with open(os.path.join(OUT, "plan_data.json"), "w", encoding="utf-8") as f:
    json.dump(J, f, indent=1)
for n in NETS:
    d = J["nets"][n]
    print(n, "product", d["product_area"], "union", d["union_area"], d["union_pieces"], "notes", len(d["union_notes"]),
          "| pass1", d["pass1_area"], "| trial", d["trial_area"], d["trial_pieces"], "notes", d["trial_notes"], "|", d["clip"])
    for p in d["pass2"]:
        print("   pass 2:", p)
for r in J["rows"]:
    print(r["name"], r["area"], "own vias in", len(r["own_in"]), "out", len(r["own_out"]), "balls", len(r["balls_in"]),
          "foreign vias", len(r["foreign"]), "foreign L3 segs", len(r["fseg"]), "own L3 segs", len(r["oseg"]),
          "foreign vias on the edge", len(r["edge_cut"]), "holes", len(r["holes"]))
print("rule area", area_rect, area_npts, "points; U1", U1, "local", C)
