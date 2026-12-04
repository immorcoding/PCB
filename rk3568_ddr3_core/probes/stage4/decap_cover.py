"""Stage 4 (issue 99, OPEN.md #42, #45, #47): what the SoC fan-out offers the 57 back-side capacitors at their
official (LP4X) positions.

    python rk3568_ddr3_core/probes/stage4/decap_cover.py [<fan_geom.json>] [--json FILE]

For each capacitor of lib/soc_decap_official.csv, each of its two pads (Rockchip land: 0201 0.25 x 0.30, 0402
0.55 x 0.55, 0603 0.80 x 0.90, along the part x across; the part axis by rot_bottom) against the SoC's vias of the
fan-out product (core/fan_geom.json, U1, block mm = BGA-centre mm since U1 stands at (0, 0)) and its L6 tracks:
- lands: a via of the pad's own net whose disk meets the pad (covers its centre: "centre"; else "touch");
- conflict: a via of another net, or an L6 track of another net, closer to the pad than the clearance of the SoC
  area (0.09) -- the capacitor cannot stand there as the official board has it;
- nearest: the nearest via of the pad's net (centre to pad edge) when none lands.
The four courtyard pairs of OPEN.md #47 and the 16 capacitors whose official pads touch no via are listed with what
the fan-out gives them. Pure Python.
"""
import csv, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.normpath(os.path.join(HERE, "..", ".."))
LAND = {"0201": (0.25, 0.30), "0402": (0.55, 0.55), "0603": (0.80, 0.90)}
CLR = 0.09
SIXTEEN = "C52 C54 C57 C58 C60 C65 C70 C72 C79 C84 C86 C87 C88 C94 C99 C100".split()
COURT = [("C75", "C102"), ("C99", "C101"), ("C99", "C102"), ("C65", "C92")]


def rect_of(cx, cy, pkg, rot):
    a, b = LAND[pkg]
    w, h = (a, b) if int(round(float(rot))) % 180 == 0 else (b, a)
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def d_pt_rect(px, py, r):
    dx = max(r[0] - px, 0, px - r[2])
    dy = max(r[1] - py, 0, py - r[3])
    return math.hypot(dx, dy)


def d_seg_rect(a, b, r, steps=40):
    return min(d_pt_rect(a[0] + (b[0] - a[0]) * t / steps, a[1] + (b[1] - a[1]) * t / steps, r) for t in range(steps + 1))


def main(argv):
    geom = argv[0] if argv and not argv[0].startswith("--") else os.path.join(BOARD, "core", "fan_geom.json")
    G = json.load(open(geom, encoding="utf-8"))["bga"]["U1"]
    cx, cy = G["centre"]
    vias = [((v["pos"][0] + cx, v["pos"][1] + cy), v["net"], v["size"] / 2, v["balls"]) for v in G["vias"]]
    l6 = [(t["net"], [(p[0] + cx, p[1] + cy) for p in t["pts"]], t["w"]) for t in G["tracks"] if t["layer"] == "L6"]
    caps = list(csv.DictReader(open(os.path.join(BOARD, "lib", "soc_decap_official.csv"))))
    rows = {}
    for c in caps:
        rec = {"ref": c["ref"], "rail": c["rail"], "pkg": c["package"], "pads": {}}
        for side, net in (("rail", c["rail"]), ("gnd", "GND")):
            r = rect_of(float(c[side + "_pad_x"]), float(c[side + "_pad_y"]), c["package"], c["rot_bottom"])
            own = [(round(max(0.0, d_pt_rect(p[0], p[1], r) - rad), 4), p, bl, d_pt_rect(p[0], p[1], r) == 0)
                   for p, n, rad, bl in vias if n == net]
            land = [o for o in own if o[0] <= 1e-9]
            bad = []
            for p, n, rad, bl in vias:
                if n != net:
                    g = d_pt_rect(p[0], p[1], r) - rad
                    if g < CLR - 1e-9:
                        bad.append("via %s %s at (%.3f, %.3f) gap %.3f" % (n, "/".join(bl), p[0], p[1], g))
            for n, pts, ws in l6:
                if n == net:
                    continue
                for (a, b), w in zip(zip(pts, pts[1:]), ws):
                    g = d_seg_rect(a, b, r) - w / 2
                    if g < CLR - 1e-9:
                        bad.append("L6 track %s gap %.3f" % (n, g))
                        break
            near = min(own, key=lambda o: o[0]) if own else None
            rec["pads"][side] = {
                "net": net, "rect": [round(v, 4) for v in r],
                "lands": [{"via": [round(o[1][0], 4), round(o[1][1], 4)], "balls": o[2], "centre": o[3]} for o in land],
                "conflicts": bad,
                "nearest": None if land or near is None else {"via": [round(near[1][0], 4), round(near[1][1], 4)],
                                                              "balls": near[2], "edge_gap": near[0]}}
        rows[c["ref"]] = rec
    # summary
    both = [r for r in rows.values() if r["pads"]["rail"]["lands"] and r["pads"]["gnd"]["lands"]]
    one = [r for r in rows.values() if bool(r["pads"]["rail"]["lands"]) != bool(r["pads"]["gnd"]["lands"])]
    none = [r for r in rows.values() if not r["pads"]["rail"]["lands"] and not r["pads"]["gnd"]["lands"]]
    conf = [r for r in rows.values() if r["pads"]["rail"]["conflicts"] or r["pads"]["gnd"]["conflicts"]]
    print("57 capacitors at the official positions against %s:" % os.path.relpath(geom, BOARD).replace("\\", "/"))
    print("  both pads on a same-net via: %d; one pad: %d; neither: %d; a pad blocked by another net's via or L6 track: %d"
          % (len(both), len(one), len(none), len(conf)))
    for r in sorted(rows.values(), key=lambda r: int(r["ref"][1:])):
        def s(p):
            d = r["pads"][p]
            if d["lands"]:
                t = "on %s" % ",".join("%s%s" % ("/".join(l["balls"]), "*" if l["centre"] else "") for l in d["lands"])
            elif d["nearest"]:
                t = "none (nearest %s %.3f)" % ("/".join(d["nearest"]["balls"]), d["nearest"]["edge_gap"])
            else:
                t = "none"
            return t + ("; BLOCKED: " + "; ".join(d["conflicts"]) if d["conflicts"] else "")
        print("  %-4s %-14s %-5s rail %s | gnd %s" % (r["ref"], r["rail"], r["pkg"], s("rail"), s("gnd")))
    print("  (* the via centre inside the pad)")
    print("the 16 whose official pads touch no via:")
    for ref in SIXTEEN:
        r = rows[ref]
        print("  %s: rail %s, gnd %s" % (ref, *("on via" if r["pads"][p]["lands"] else "nearest %s" % (
            "%.3f" % r["pads"][p]["nearest"]["edge_gap"] if r["pads"][p]["nearest"] else "-") for p in ("rail", "gnd"))))
    if "--json" in argv:
        json.dump(rows, open(argv[argv.index("--json") + 1], "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
