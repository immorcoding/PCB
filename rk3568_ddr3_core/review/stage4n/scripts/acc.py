"""Issue 204, a run's numbers: python acc.py <worktree> <run dir>"""
import collections, json, math, os, sys
sys.path.insert(0, sys.argv[1])
from Tools.KiCadDesignTools.planning.fanout import caps, product

d = sys.argv[2]
U = json.load(open(os.path.join(d, "fan_assign.json"), encoding="utf-8"))["bga"]["U1"]
G = json.load(open(os.path.join(d, "fan_geom.json"), encoding="utf-8"))["bga"]["U1"]
S = U["solve"]
print("real %s / %s, pairs %s, placeholders %s / %s left %s" % (S["real"]["out"], S["real"]["of"], U["totals"]["pairs_unit"],
                                                              S["placeholders"]["out"], S["placeholders"]["of"], S["placeholders"]["left"]))
K = U["capacitors"]
T = K["totals"]
pl = K["placed"]
n0603 = sum(1 for r in pl if "0603" in r["lib"])
print("parts %d / %d, 0603 placed %d, ground vias %s, 45 deg %d, bound %s" % (
    T["placed"], T["wanted"], n0603, T.get("ground_vias"), sum(1 for r in pl if r["theta"] % 90), K.get("bound")))
at = {r["ref"]: r for r in pl}
vpos = {b: v["pos"] for v in U["vias"] for b in v.get("balls", [])}
for r in K["not"]:
    b = r.get("blockers", {})
    cs = ["%s(%.2f,%.2f)" % (c, at[c]["centre"][0], at[c]["centre"][1]) for c in b.get("caps", [])[:3] if c in at]
    vs = []
    for s in b.get("vias", [])[:3]:
        net, balls = s.split(" ")
        p = vpos.get(balls.split("+")[0])
        vs.append("%s %s(%.2f,%.2f)" % (net, balls, p[0], p[1]) if p else s)
    print("  NOT %s %s: %s | parts %s | vias %s" % (r["ref"], r["why"], r.get("text", "")[:60], " ".join(cs), "; ".join(vs)))
for p in G.get("power", []):
    print("  way out %-10s per via %s%s" % (p["net"], p["least"], "  per ball %s" % p["ball_least"] if "ball_least" in p else ""))
print("findings U1 %d: %s" % (len(G["problems"]), [x["kind"] for x in G["problems"]]))
MUST = {"M20": 0.3, "R20": 0.3, "R21": 0.3, "U20": 0.3, "U21": 0.3, "V17": 0.3, "V18": 0.3, "V19": 0.4}
tot = thin = 0.0
per = collections.defaultdict(list)
for t in G["tracks"]:
    bl = t.get("ball")
    if bl in MUST and t["layer"] != "L1":
        cls = MUST[bl]
        for a, b, w in zip(t["pts"], t["pts"][1:], t["w"]):
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            inside = sum(1 for i in range(50) if max(abs(a[0] + (b[0] - a[0]) * (i + .5) / 50), abs(a[1] + (b[1] - a[1]) * (i + .5) / 50)) <= 9.1) / 50
            tot += L * inside
            thin += L * inside if w < cls - 1e-6 else 0.0
            if inside:
                per[bl].append(w)
print("must share at class width %.1f %%; min width per ball %s" % (100 * (1 - thin / tot) if tot else 0,
      {b: round(min(ws), 3) for b, ws in sorted(per.items())}))
boxes = {r["ref"]: [product.cap_box(r[k]["box"]) for k in ("rail_pad", "gnd_pad")] for r in pl}
rows = []
for i, a in enumerate(pl):
    for b in pl[i + 1:]:
        if "0603" in a["lib"] or "0603" in b["lib"]:
            if math.hypot(a["centre"][0] - b["centre"][0], a["centre"][1] - b["centre"][1]) < 4:
                rows.append((min(caps.poly_dist(x.corners(), y.corners()) for x in boxes[a["ref"]] for y in boxes[b["ref"]]), a["ref"], b["ref"]))
rows.sort()
print("closest pair with an 0603: %s" % ("%s-%s %.3f" % (rows[0][1], rows[0][2], rows[0][0]) if rows else "-"))
for pb in K.get("pad_blocks", []):
    y = pb.get("yield")
    if y:
        print("  block %s %.2f -> %.2f joined %s width %s" % (pb["net"], y["area"], y["after"], y["joined"], y["width"]))
