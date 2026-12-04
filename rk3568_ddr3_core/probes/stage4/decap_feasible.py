"""Stage 4 (issue 99, OPEN.md #42, #45, #47): can each of the 57 SoC back-side capacitors stand near its official
(LP4X) position on the vias of our own fan-out? A count for stage 5, which places them; the official positions are
reference only (user 2026-12-04).

    python rk3568_ddr3_core/probes/stage4/decap_feasible.py [<fan_geom.json>] [--json FILE] [--radius R] [--reach D]
                                                            [--only C1,C2]

For each capacitor of lib/soc_decap_official.csv: its two pads (Rockchip land: 0201 0.25 x 0.30 / 0.55, 0402
0.55 x 0.55 / 0.90, 0603 0.80 x 0.90 / 1.40) at every centre within R (1.0 mm) of the official centre on a 0.025 mm
grid, in the four orientations. A spot is feasible when, for both pads:
- the pad keeps the SoC area's clearance (0.09) from every via pad and every L6 track of another net, and the hole to
  copper (0.2) from those vias' holes (via 0.30 / 0.15);
- the pad sits on a via of its own net (the via's disk meets the pad), or a straight short track (0.15 wide) from the
  pad's nearest point to such a via is at most D (0.5 mm) long and keeps the same clearances from the other nets' vias
  and L6 tracks and from the capacitor's other pad.
Each capacitor alone: two capacitors may claim the same spot (their courtyards are not checked against each other).
Vias and tracks from the fan-out product (core/fan_geom.json, U1; block mm = BGA-centre mm). Pure Python.
"""
import csv, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.normpath(os.path.join(HERE, "..", ".."))
LAND = {"0201": (0.25, 0.30), "0402": (0.55, 0.55), "0603": (0.80, 0.90)}
CLR, HOLE_CLR, TRACK = 0.09, 0.20, 0.15
STEP = 0.025


def d_pt_rect(px, py, r):
    return math.hypot(max(r[0] - px, 0, px - r[2]), max(r[1] - py, 0, py - r[3]))


def nearest_in_rect(px, py, r):
    return (min(max(px, r[0]), r[2]), min(max(py, r[1]), r[3]))


def d_pt_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def d_seg_seg(a, b, c, d):
    return min(d_pt_seg(a, c, d), d_pt_seg(b, c, d), d_pt_seg(c, a, b), d_pt_seg(d, a, b)) if not _cross(a, b, c, d) else 0.0


def _cross(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def d_seg_rect(a, b, r):
    if d_pt_rect(a[0], a[1], r) == 0 or d_pt_rect(b[0], b[1], r) == 0:
        return 0.0
    cs = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]
    return min(d_seg_seg(a, b, cs[i], cs[(i + 1) % 4]) for i in range(4))


def main(argv):
    geom = argv[0] if argv and not argv[0].startswith("--") else os.path.join(BOARD, "core", "fan_geom.json")
    R = float(argv[argv.index("--radius") + 1]) if "--radius" in argv else 1.0
    D = float(argv[argv.index("--reach") + 1]) if "--reach" in argv else 0.5
    G = json.load(open(geom, encoding="utf-8"))["bga"]["U1"]
    cx, cy = G["centre"]
    vias = [((v["pos"][0] + cx, v["pos"][1] + cy), v["net"], v["size"] / 2, v.get("drill", 0.15) / 2, v["balls"]) for v in G["vias"]]
    l6 = []
    for t in G["tracks"]:
        if t["layer"] == "L6":
            pts = [(p[0] + cx, p[1] + cy) for p in t["pts"]]
            for (a, b), w in zip(zip(pts, pts[1:]), t["w"]):
                l6.append((t["net"], a, b, w / 2))
    caps = list(csv.DictReader(open(os.path.join(BOARD, "lib", "soc_decap_official.csv"))))
    if "--only" in argv:
        only = argv[argv.index("--only") + 1].split(",")
        caps = [c for c in caps if c["ref"] in only]
    n = int(round(R / STEP))
    offs = [(i * STEP, j * STEP) for i in range(-n, n + 1) for j in range(-n, n + 1) if math.hypot(i * STEP, j * STEP) <= R + 1e-9]
    offs.sort(key=lambda o: math.hypot(*o))

    def other_ok_rect(r, net):
        for p, vn, vr, hr, _ in vias:
            if vn != net:
                g = d_pt_rect(p[0], p[1], r)
                if g - vr < CLR - 1e-9 or g - hr < HOLE_CLR - 1e-9:
                    return False
        for tn, a, b, hw in l6:
            if tn != net and d_seg_rect(a, b, r) - hw < CLR - 1e-9:
                return False
        return True

    def other_ok_seg(a, b, net, other_pad):
        hw = TRACK / 2
        for p, vn, vr, hr, _ in vias:
            if vn != net:
                g = d_pt_seg(p, a, b)
                if g - vr - hw < CLR - 1e-9 or g - hr - hw < HOLE_CLR - 1e-9:
                    return False
        for tn, c, d, thw in l6:
            if tn != net and d_seg_seg(a, b, c, d) - thw - hw < CLR - 1e-9:
                return False
        return d_seg_rect(a, b, other_pad) - hw >= CLR - 1e-9

    def serve(r, net, other_pad):
        """How the pad r of `net` reaches a via of its net: ("on", via) / ("track", via, length) / None."""
        best = None
        for p, vn, vr, hr, bl in vias:
            if vn != net:
                continue
            g = d_pt_rect(p[0], p[1], r)
            if g <= vr + 1e-9:
                return ("on", bl, 0.0)
            q = nearest_in_rect(p[0], p[1], r)
            L = math.hypot(p[0] - q[0], p[1] - q[1])
            if L <= D + 1e-9 and (best is None or L < best[2]) and other_ok_seg(q, p, net, other_pad):
                best = ("track", bl, round(L, 3))
        return best

    out = {}
    all_vias, all_l6 = vias, l6
    for c in caps:
        ox, oy = float(c["x"]), float(c["y"])
        far = R + D + 1.5                                    # only what can come near this capacitor's spots
        vias = [v for v in all_vias if math.hypot(v[0][0] - ox, v[0][1] - oy) <= far]
        l6 = [t for t in all_l6 if d_pt_seg((ox, oy), t[1], t[2]) <= far]
        a, b = LAND[c["package"]]
        rel = {"rail": (float(c["rail_pad_x"]) - ox, float(c["rail_pad_y"]) - oy), "gnd": (float(c["gnd_pad_x"]) - ox, float(c["gnd_pad_y"]) - oy)}
        horiz = abs(rel["rail"][0]) > abs(rel["rail"][1])
        found = None
        tried = 0
        for k in range(4):                                   # the four orientations, the official one first
            th = k * math.pi / 2
            co, si = round(math.cos(th)), round(math.sin(th))
            rp = {s: (v[0] * co - v[1] * si, v[0] * si + v[1] * co) for s, v in rel.items()}
            h = horiz if k % 2 == 0 else not horiz
            w_, h_ = (a, b) if h else (b, a)
            for dx, dy in offs:
                tried += 1
                rects = {s: (ox + dx + v[0] - w_ / 2, oy + dy + v[1] - h_ / 2, ox + dx + v[0] + w_ / 2, oy + dy + v[1] + h_ / 2) for s, v in rp.items()}
                if not (other_ok_rect(rects["rail"], c["rail"]) and other_ok_rect(rects["gnd"], "GND")):
                    continue
                sr = serve(rects["rail"], c["rail"], rects["gnd"])
                if sr is None:
                    continue
                sg = serve(rects["gnd"], "GND", rects["rail"])
                if sg is None:
                    continue
                cand = (sr[0] == "on") + (sg[0] == "on"), -math.hypot(dx, dy)
                if found is None or cand > found["key"]:
                    found = {"key": cand, "centre": [round(ox + dx, 3), round(oy + dy, 3)], "move": round(math.hypot(dx, dy), 3),
                             "turn": 90 * k, "rail": sr, "gnd": sg}
                if cand[0] == 2:
                    break
            if found is not None and found["key"][0] == 2:
                break
        out[c["ref"]] = {"rail": c["rail"], "pkg": c["package"], "official": [ox, oy], "spot": found}
    ok = [r for r, v in out.items() if v["spot"]]
    both_on = [r for r, v in out.items() if v["spot"] and v["spot"]["key"][0] == 2]
    print("%d capacitors within" % len(out) + " %.2f mm of the official centre, pads on or within %.2f mm of a same-net via (%s):" % (
        R, D, os.path.relpath(geom, BOARD).replace("\\", "/")))
    print("  feasible %d / %d (both pads on a via %d); no spot: %s" % (len(ok), len(out), len(both_on),
          " ".join(r for r in out if not out[r]["spot"]) or "none"))
    for r, v in sorted(out.items(), key=lambda kv: int(kv[0][1:])):
        s = v["spot"]
        if s is None:
            print("  %-4s %-14s %-5s NO SPOT" % (r, v["rail"], v["pkg"]))
            continue
        def f(x):
            return "on %s" % "/".join(x[1]) if x[0] == "on" else "track %.2f to %s" % (x[2], "/".join(x[1]))
        print("  %-4s %-14s %-5s at (%.3f, %.3f) moved %.3f turned %d: rail %s | gnd %s" % (
            r, v["rail"], v["pkg"], s["centre"][0], s["centre"][1], s["move"], s["turn"], f(s["rail"]), f(s["gnd"])))
    if "--json" in argv:
        for v in out.values():
            if v["spot"]:
                v["spot"].pop("key")
        json.dump(out, open(argv[argv.index("--json") + 1], "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
