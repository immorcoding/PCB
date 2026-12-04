"""Stage 3 (issue 98): the official positions of the SoC's 57 back-side capacitors (Placement = under) and the official
power / ground vias in the ball field, moved into our SoC-centre frame (block mm: x east, y south, A1 at (-8.775,
-8.775)); a trial script, not a tool (the board folder's tools are in Tools/KiCadDesignTools).

    python -I rk3568_ddr3_core/probes/stage3/decap_official.py <lp4x.json> <evb1.json> <board dir> [--write]

Inputs: the two KiCad Allegro-import dumps of Rockchip's boards (read as data: packages with every pad, two-pad parts,
vias near the packages; board mm, y down), our footprint of U1 (<board dir>/rk3568_ddr3_core.pretty/BGA-636*.kicad_mod,
text), the capacitors' AIoT references (<board dir>/sch/decoupling.py, its literal table SOC read by ast, not
imported), the pad nets of our capacitors (<board dir>/rk3568_ddr3_core.kicad_pcb, text), our ball -> net table
(nets_u1.csv). Nothing is imported from the repository.

The frame (LAY-7: through ball positions, never by turning in the head): per official board, a least-squares affine
map from the official U1000's ball centres to ours, ball by ball by name (all common names); it must be a rotation
(|scale - 1| and shear < 1e-4, determinant +1: the part is on the top side on both) with a residual under 0.001 mm.
Every official point (pad centres, via centres) goes through that map. Official nets become ours through the balls:
an official net's balls carry which of our nets (all listed when several).

Per capacitor: the LP4X template first (the board that matches the AIoT schematic), by its AIoT reference; it counts
only when it is on BOTTOM, has two pads, one on ground and one on a net whose balls are our rail, and its land (pad
pitch) is our package's. Else EVB1 by the same reference and the same tests. The position written is the middle of the
two pad centres; the rotation is the KiCad orientation of our footprint on the back (B.Cu) that puts pad 1 (the rail:
checked on the board file) on the official rail pad: on the back at rotation r pad 1 (-p/2, 0) lands at
(-p/2 cos r, p/2 sin r) (placement.ball_field.box with bottom = True; docs/tools.md K36), so r = atan2(dy, -dx) of the
rail pad's direction, snapped to the nearest 45 degrees when within 0.05 (the dump's coordinates are rounded to 0.1 um,
which leaves up to 0.007 degrees). Covered vias: official vias whose centre lies inside a pad rectangle (official land, the part's
own axis), listed with their mapped net; "touching" ones (copper overlapping the pad, centre outside) apart.

Checks of the 57 at those positions with our land (RK_0201 / 0402 / 0603: pads as rectangles, the roundrect corners
ignored, so the gaps are a lower bound): copper gap between pads of different parts (least overall, and least between
different nets), courtyard overlaps (rectangles of the made footprints), every pad, body and courtyard inside the SoC
body (+-9.5).

--write: lib/soc_decap_official.csv and lib/soc_vias_official.csv in the board folder (else only the report)."""
import ast, collections, csv, json, math, os, re, sys

args = [a for a in sys.argv[1:] if not a.startswith("--")]
LP4X, EVB1, BD = args
WRITE = "--write" in sys.argv
BODY = 9.5                                    # SoC package body half size (19 x 19)
LAND = {"0201": (0.55, 0.25, 0.30, (1.10, 0.60), (0.60, 0.30)),   # pitch, pad along, pad across, courtyard, Fab body
        "0402": (0.90, 0.55, 0.55, (1.75, 0.85), (1.00, 0.50)),
        "0603": (1.40, 0.80, 0.90, (2.50, 1.20), (1.60, 0.80))}
CASE = lambda pitch: "0201" if pitch < 0.75 else "0402" if pitch < 1.2 else "0603" if pitch < 1.75 else "big"
BALL = re.compile(r"^[A-Z]{1,2}\d+$")

# ---------------------------------------------------------------- ours
fp = [f for f in os.listdir(os.path.join(BD, "rk3568_ddr3_core.pretty")) if f.startswith("BGA-636")][0]
txt = open(os.path.join(BD, "rk3568_ddr3_core.pretty", fp), encoding="utf-8").read()
ours = {m.group(1): (float(m.group(2)), float(m.group(3)))
        for m in re.finditer(r'\(pad "([A-Z]{1,2}\d+)" smd \w+\s*\(at (-?[\d.]+) (-?[\d.]+)\)', txt)}
assert len(ours) == 636, len(ours)
ournet = {r["ball"]: r["net"] for r in csv.DictReader(open(os.path.join(BD, "nets_u1.csv"), encoding="utf-8"))}

tree = ast.parse(open(os.path.join(BD, "sch", "decoupling.py"), encoding="utf-8").read())
SOC = FIRST = None
for node in tree.body:
    if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
        if node.targets[0].id == "SOC":
            SOC = ast.literal_eval(node.value)
        elif node.targets[0].id == "FIRST":
            FIRST = ast.literal_eval(node.value)
caps = [dict(ref="C%d" % (FIRST + k), rail=r[0], value=r[1], case=r[2][1:], placement=r[3], aiot="%s" % r[5],
             sheet=r[4]) for k, r in enumerate(SOC)]
under = [c for c in caps if c["placement"] == "under"]

pcb = open(os.path.join(BD, "rk3568_ddr3_core.kicad_pcb"), encoding="utf-8").read()
padnet = {}
for blk in re.split(r'\n\t\(footprint "', pcb)[1:]:
    m = re.search(r'\(property "Reference" "([^"]+)"', blk)
    if m:
        padnet[m.group(1)] = {p: n for p, n in re.findall(r'\(pad "(\d+)".*?\(net "([^"]*)"\)', blk, re.S)}
for c in under:
    pn = padnet[c["ref"]]
    assert pn.get("1") == c["rail"] and pn.get("2") == "GND", (c["ref"], pn)


# ---------------------------------------------------------------- official boards
def fit(pairs):
    """Least-squares affine (x', y') = A (x, y) + t over [(official, ours)]; -> (A, t, residual max)."""
    n = len(pairs)
    sx = sum(p[0][0] for p in pairs) / n; sy = sum(p[0][1] for p in pairs) / n
    tx = sum(p[1][0] for p in pairs) / n; ty = sum(p[1][1] for p in pairs) / n
    Sxx = sum((p[0][0] - sx) ** 2 for p in pairs); Syy = sum((p[0][1] - sy) ** 2 for p in pairs)
    Sxy = sum((p[0][0] - sx) * (p[0][1] - sy) for p in pairs)
    det = Sxx * Syy - Sxy * Sxy
    A = []
    for k in (0, 1):
        bx = sum((p[0][0] - sx) * (p[1][k] - (tx, ty)[k]) for p in pairs)
        by = sum((p[0][1] - sy) * (p[1][k] - (tx, ty)[k]) for p in pairs)
        A.append(((Syy * bx - Sxy * by) / det, (Sxx * by - Sxy * bx) / det))
    t = (tx - A[0][0] * sx - A[0][1] * sy, ty - A[1][0] * sx - A[1][1] * sy)
    f = lambda q: (A[0][0] * q[0] + A[0][1] * q[1] + t[0], A[1][0] * q[0] + A[1][1] * q[1] + t[1])
    res = max(math.dist(f(o), u) for o, u in pairs)
    return A, t, res, f


class Official:
    def __init__(self, name, path):
        d = json.load(open(path, encoding="utf-8"))
        self.name, self.d = name, d
        pk = [p for p in d["packages"] if p["ref"] == "U1000"][0]
        self.pk = pk
        balls = {p["n"]: p for p in pk["pads"] if BALL.match(p["n"])}
        common = sorted(set(balls) & set(ours))
        A, t, res, f = fit([(tuple(balls[n]["at"]), ours[n]) for n in common])
        detA = A[0][0] * A[1][1] - A[0][1] * A[1][0]
        sc = (math.hypot(A[0][0], A[1][0]), math.hypot(A[0][1], A[1][1]))
        shear = A[0][0] * A[0][1] + A[1][0] * A[1][1]
        assert abs(sc[0] - 1) < 1e-4 and abs(sc[1] - 1) < 1e-4 and abs(shear) < 1e-4 and detA > 0 and res < 1e-3, \
            (name, sc, shear, detA, res)
        self.f = f
        self.angle = math.degrees(math.atan2(A[1][0], A[0][0]))
        self.fitinfo = "%s: %d balls matched by name (U1000 %s, %d pads, rot %s on the board); map = rotation by %.4f deg, " \
                       "scale %.6f / %.6f, det %+.6f, residual max %.6f mm" % (
                           name, len(common), pk["layer"], len(pk["pads"]), pk["rot"], self.angle, sc[0], sc[1], detA, res)
        o2u = collections.defaultdict(collections.Counter)
        for n in common:
            o2u[balls[n]["net"]][ournet.get(n, "") or "(nc)"] += 1
        self.o2u = o2u
        self.vias = [dict(v, q=f(tuple(v["at"]))) for v in d["vias"]]
        self.parts = {p["ref"]: p for p in d["parts"]}

    def ournets(self, onet):
        """Our nets the official net's balls carry (most first); [] when the net has no SoC ball."""
        return [n for n, _ in self.o2u[onet].most_common()] if onet in self.o2u else []

    def match(self, c):
        """(part, why-not) of the capacitor c on this board by its AIoT reference."""
        p = self.parts.get(c["aiot"])
        if p is None:
            return None, "no %s" % c["aiot"]
        if p["layer"] != "BOTTOM" or p["npads"] != 2:
            return None, "%s on %s with %d pads" % (c["aiot"], p["layer"], p["npads"])
        nets = [self.ournets(x["net"]) for x in p["pads"]]
        gi = [k for k in (0, 1) if nets[k][:1] == ["GND"]]
        if len(gi) != 1:
            return None, "%s: pad nets %s -> ours %s" % (c["aiot"], [x["net"] for x in p["pads"]], nets)
        ri = 1 - gi[0]
        if c["rail"] not in nets[ri]:
            return None, "%s: rail pad net %s -> ours %s, not %s" % (c["aiot"], p["pads"][ri]["net"], nets[ri], c["rail"])
        pitch = math.dist(p["pads"][0]["at"], p["pads"][1]["at"])
        if CASE(pitch) != c["case"]:
            return None, "%s: land %s (pitch %.3f), ours %s" % (c["aiot"], CASE(pitch), pitch, c["case"])
        vnorm = lambda v: v.replace(" ", "").replace("UF", "uF").replace("NF", "nF").lower()
        return dict(part=p, ri=ri, gi=gi[0], value_ok=vnorm(p["value"]) == vnorm(c["value"]), nets=nets), None


boards = [Official("LP4X", LP4X), Official("EVB1", EVB1)]
for b in boards:
    print(b.fitinfo)


def rect_pts(c, u, hu, hv):
    v = (-u[1], u[0])
    return [(c[0] + su * hu * u[0] + sv * hv * v[0], c[1] + su * hu * u[1] + sv * hv * v[1])
            for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def local(q, c, u):
    dx, dy = q[0] - c[0], q[1] - c[1]
    return dx * u[0] + dy * u[1], -dx * u[1] + dy * u[0]


def seg_seg(a, b, c, d):
    """least distance between segments ab and cd (no crossing test: rectangles here do not cross without a corner
    inside the other, which rect_gap checks)."""
    def pt(p, a, b):
        ux, uy = b[0] - a[0], b[1] - a[1]
        L = ux * ux + uy * uy
        t = 0 if L == 0 else max(0, min(1, ((p[0] - a[0]) * ux + (p[1] - a[1]) * uy) / L))
        return math.hypot(p[0] - a[0] - t * ux, p[1] - a[1] - t * uy)
    return min(pt(a, c, d), pt(b, c, d), pt(c, a, b), pt(d, a, b))


def inside(p, R):
    """point p inside convex polygon R (counter-clockwise or clockwise)."""
    s = [((R[(i + 1) % 4][0] - R[i][0]) * (p[1] - R[i][1]) - (R[(i + 1) % 4][1] - R[i][1]) * (p[0] - R[i][0])) for i in range(4)]
    return all(x >= -1e-12 for x in s) or all(x <= 1e-12 for x in s)


def rect_gap(R, S):
    """gap between two rectangles (corner lists); negative-or-zero when they overlap (returned as 0 then, with True)."""
    if any(inside(p, S) for p in R) or any(inside(p, R) for p in S):
        return 0.0, True
    return min(seg_seg(R[i], R[(i + 1) % 4], S[j], S[(j + 1) % 4]) for i in range(4) for j in range(4)), False


def overlap_area(R, S):
    """area of the intersection of two convex polygons (Sutherland-Hodgman)."""
    def clip(P, a, b):
        out = []
        side = lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        for i in range(len(P)):
            p, q = P[i], P[(i + 1) % len(P)]
            sp, sq = side(p), side(q)
            if sp >= 0:
                out.append(p)
            if (sp >= 0) != (sq >= 0):
                t = sp / (sp - sq)
                out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
        return out
    orient = sum(S[i][0] * S[(i + 1) % 4][1] - S[(i + 1) % 4][0] * S[i][1] for i in range(4))
    P = list(R)
    for i in range(4):
        a, b = (S[i], S[(i + 1) % 4]) if orient > 0 else (S[(i + 1) % 4], S[i])
        P = clip(P, a, b)
        if not P:
            return 0.0
    return abs(sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P)))) / 2


rows, placed = [], []
for c in under:
    m = why = None
    tried = []
    for b in boards:
        m, why = b.match(c)
        if m:
            src = b
            break
        tried.append("%s: %s" % (b.name, why))
    if not m:
        rows.append(dict(c, board="none", note="; ".join(tried)))
        continue
    p = m["part"]
    rp, gp = src.f(tuple(p["pads"][m["ri"]]["at"])), src.f(tuple(p["pads"][m["gi"]]["at"]))
    mid = ((rp[0] + gp[0]) / 2, (rp[1] + gp[1]) / 2)
    d = math.dist(rp, gp)
    dirr = ((rp[0] - mid[0]) / (d / 2), (rp[1] - mid[1]) / (d / 2))
    rot = math.degrees(math.atan2(dirr[1], -dirr[0])) % 360
    snap = round(rot / 45) * 45 % 360          # the official parts stand at multiples of 45 deg to the SoC; the dump's
    rot = snap if abs((rot - snap + 180) % 360 - 180) < 0.05 else round(rot, 3)   # 0.1 um coordinates leave < 0.01 deg
    u = (gp[0] - rp[0]) / d, (gp[1] - rp[1]) / d          # pad 1 (rail) -> pad 2 (ground)
    osz = sorted(p["pads"][0]["size"])
    hu, hv = osz[0] / 2, osz[1] / 2                       # official land: the smaller side along the part (wiki)
    cover = {"rail": [], "gnd": []}
    touch = {"rail": [], "gnd": []}
    for key, pc in (("rail", rp), ("gnd", gp)):
        for v in src.vias:
            lu, lv = local(v["q"], pc, u)
            g = math.hypot(max(abs(lu) - hu, 0), max(abs(lv) - hv, 0))
            nets = src.ournets(v["net"]) or ["(signal:%s)" % v["net"]]
            item = "%.3f:%.3f:%s" % (round(v["q"][0], 3) + 0.0, round(v["q"][1], 3) + 0.0, "|".join(nets))
            if abs(lu) <= hu and abs(lv) <= hv:
                cover[key].append(item)
            elif g < v["w"] / 2:
                touch[key].append(item)
    pitch, pa, pc_, crt, fab = LAND[c["case"]]
    our_r = (mid[0] + u[0] * -pitch / 2, mid[1] + u[1] * -pitch / 2)
    our_g = (mid[0] + u[0] * pitch / 2, mid[1] + u[1] * pitch / 2)
    pads = [(rect_pts(our_r, u, pa / 2, pc_ / 2), c["rail"]), (rect_pts(our_g, u, pa / 2, pc_ / 2), "GND")]
    placed.append(dict(ref=c["ref"], pads=pads, crt=rect_pts(mid, u, crt[0] / 2, crt[1] / 2),
                       fab=rect_pts(mid, u, fab[0] / 2, fab[1] / 2)))
    own = lambda L, net: sum(1 for x in L if net in x.split(":")[2].split("|"))
    rows.append(dict(c, board=src.name, oref=p["ref"], ovalue=p["value"], value_ok=m["value_ok"], x=mid[0], y=mid[1],
                     rot=rot, axis=round(math.degrees(math.atan2(u[1], u[0])) % 180, 3), rail_x=rp[0], rail_y=rp[1],
                     gnd_x=gp[0], gnd_y=gp[1], cover=cover, touch=touch,
                     n_rail=own(cover["rail"], c["rail"]), n_gnd=own(cover["gnd"], "GND"),
                     note="; ".join(tried)))

# ---------------------------------------------------------------- checks
worst_any = worst_diff = (9e9, None)
over_cu, over_crt = [], []
for i in range(len(placed)):
    for j in range(i + 1, len(placed)):
        A, B = placed[i], placed[j]
        for R, rn in A["pads"]:
            for S, sn in B["pads"]:
                g, ov = rect_gap(R, S)
                if ov:
                    over_cu.append((A["ref"], B["ref"]))
                if g < worst_any[0]:
                    worst_any = (g, (A["ref"], rn, B["ref"], sn))
                if rn != sn and g < worst_diff[0]:
                    worst_diff = (g, (A["ref"], rn, B["ref"], sn))
        a = overlap_area(A["crt"], B["crt"])
        if a > 0.001:
            over_crt.append((A["ref"], B["ref"], round(a, 4)))
outside = []
for P in placed:
    pts = [q for R, _ in P["pads"] for q in R] + P["crt"] + P["fab"]
    ext = max(max(abs(q[0]), abs(q[1])) for q in pts)
    cu = max(max(abs(q[0]), abs(q[1])) for R, _ in P["pads"] for q in R)
    P["ext"], P["cu_ext"] = ext, cu
    if ext > BODY:
        outside.append((P["ref"], round(ext, 3)))

# ---------------------------------------------------------------- report
by = collections.Counter(r["board"] for r in rows)
print("\n57 under capacitors: %s" % dict(by))
for r in rows:
    if r["board"] == "none":
        print("  %s %s %s %s %s: no counterpart: %s" % (r["ref"], r["rail"], r["value"], r["case"], r["aiot"], r["note"]))
        continue
    print("  %-4s %-14s %-6s %s %s <- %s %s %-6s (%7.3f, %7.3f) rot %7.3f axis %5.1f vias rail %d gnd %d%s%s%s" % (
        r["ref"], r["rail"], r["value"], r["case"], r["aiot"], r["board"], r["oref"], r["ovalue"], r["x"], r["y"], r["rot"],
        r["axis"], r["n_rail"], r["n_gnd"], "" if r["value_ok"] else "  VALUE DIFFERS",
        "  touching %s" % {k: len(v) for k, v in r["touch"].items() if v} if any(r["touch"].values()) else "",
        "  (%s)" % r["note"] if r["note"] else ""))
print("\nchecks with our land (RK_*), %d parts:" % len(placed))
print("  least pad copper gap, any nets: %.4f mm %s" % worst_any)
print("  least pad copper gap, different nets: %.4f mm %s" % worst_diff)
print("  pad copper overlaps between parts: %d %s" % (len(over_cu), over_cu[:10]))
print("  courtyard overlaps (> 0.001 mm2): %d %s" % (len(over_crt), over_crt))
print("  outside the SoC body (+-9.5; pads, Fab body, courtyard): %d %s; farthest courtyard / Fab point %.3f, farthest pad copper %.3f"
      % (len(outside), outside, max(P["ext"] for P in placed), max(P["cu_ext"] for P in placed)))
print("  covered vias, our rail / GND, total: %d / %d; parts with none on a pad: %s" % (
    sum(r.get("n_rail", 0) for r in rows), sum(r.get("n_gnd", 0) for r in rows),
    ["%s(%s)" % (r["ref"], "rail" if not r["n_rail"] else "gnd") for r in rows if r["board"] != "none" and (not r["n_rail"] or not r["n_gnd"])]))

# power / ground vias inside the SoC body
supply = {n for n in ournet.values() if n and not n.startswith("DDR_")} - {"VDD_CPU_COM"}
vrows = []
for b in boards:
    cnt = collections.Counter()
    for v in b.vias:
        q = v["q"]
        if abs(q[0]) > BODY or abs(q[1]) > BODY:
            continue
        nets = b.ournets(v["net"])
        if not nets or not (set(nets) & supply):
            cnt["signal / other"] += 1
            continue
        vrows.append(dict(board=b.name, x=q[0], y=q[1], net="|".join(nets), onet=v["net"], drill=v["drill"], dia=v["w"],
                          layers="-".join(v["layers"])))
        cnt["|".join(nets) if len(nets) > 1 else ("GND" if nets == ["GND"] else "supply")] += 1
    print("%s vias inside the SoC body: %s" % (b.name, dict(cnt)))
    amb = sorted({r["net"] for r in vrows if r["board"] == b.name and "|" in r["net"]})
    if amb:
        print("   official nets whose balls carry several of our nets:", amb)

if WRITE:
    lib = os.path.join(BD, "lib")
    with open(os.path.join(lib, "soc_decap_official.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["ref", "rail", "value", "package", "aiot_ref", "board", "official_ref", "official_value", "x", "y",
                    "rot_bottom", "rail_pad_x", "rail_pad_y", "gnd_pad_x", "gnd_pad_y", "rail_pad_vias", "gnd_pad_vias",
                    "touching_vias", "note"])
        for r in rows:
            if r["board"] == "none":
                w.writerow([r["ref"], r["rail"], r["value"], r["case"], r["aiot"], "none"] + [""] * 12 + [r["note"]])
                continue
            f3 = lambda v: "%.3f" % (round(v, 3) + 0.0)
            w.writerow([r["ref"], r["rail"], r["value"], r["case"], r["aiot"], r["board"], r["oref"], r["ovalue"],
                        f3(r["x"]), f3(r["y"]), "%g" % round(r["rot"], 3), f3(r["rail_x"]), f3(r["rail_y"]), f3(r["gnd_x"]),
                        f3(r["gnd_y"]), " ".join(r["cover"]["rail"]), " ".join(r["cover"]["gnd"]),
                        " ".join(r["touch"]["rail"] + r["touch"]["gnd"]), r["note"]])
    with open(os.path.join(lib, "soc_vias_official.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["board", "x", "y", "net", "official_net", "drill", "diameter", "layers"])
        for r in sorted(vrows, key=lambda r: (r["board"] != "LP4X", r["board"], round(r["y"], 3), round(r["x"], 3))):
            w.writerow([r["board"], "%.3f" % (round(r["x"], 3) + 0.0), "%.3f" % (round(r["y"], 3) + 0.0), r["net"], r["onet"], "%g" % r["drill"], "%g" % r["dia"],
                        r["layers"]])
    print("wrote lib/soc_decap_official.csv (%d rows), lib/soc_vias_official.csv (%d rows)" % (len(rows), len(vrows)))
