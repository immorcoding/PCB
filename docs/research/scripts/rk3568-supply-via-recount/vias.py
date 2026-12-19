"""Supply / ground balls of the RK3568 SoC: how each reaches a via on L1.
Usage: python -I vias.py <board_n.json | fan_geom.json> <fan_assign.json (our board, for ball kinds)> <label> <out.json>
A fan_geom.json (our board) is converted to the normalized-dump shape first (balls from fan_assign, size 0.3).
Read only; prints a summary and writes per-ball / per-via records."""
import collections, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graph import Board, ball_rc, ring_of, EDGE, P

src, asg, label, out = sys.argv[1:5]
A = json.load(open(asg, encoding="utf-8"))["bga"]["U1"]
raw = json.load(open(src, encoding="utf-8"))
if "bga" in raw:          # our fan_geom.json
    g = raw["bga"]["U1"]
    d = {"file": src, "balls": {}, "vias": [], "tracks": [], "parts": [], "zones": []}
    for n, b in A["balls"].items():
        d["balls"][n] = {"at": b["pos"], "net": b["net"], "size": [0.3, 0.3]}
    for v in g["vias"]:
        d["vias"].append({"at": v["pos"], "net": v["net"], "w": v["size"], "drill": v["drill"], "role": v["role"]})
    for t in g["tracks"]:
        pts = t["pts"]
        for i in range(len(pts) - 1):
            w = t["w"][i] if i < len(t["w"]) else t["w"][-1]
            d["tracks"].append({"s": pts[i], "e": pts[i + 1], "w": w, "layer": t["layer"], "net": t["net"], "role": t["role"]})
else:
    d = raw

# stacked duplicates (same net, centres within 0.02 mm; EVB1 has three VCC_DDR pairs): keep one
_kept, DUPS = [], []
for v in d["vias"]:
    if any(u["net"] == v["net"] and math.dist(u["at"], v["at"]) < 0.02 for u in _kept):
        DUPS.append(v)
    else:
        _kept.append(v)
d["vias"] = _kept
KIND = {}
for n, b in A["balls"].items():
    if b["kind"] == "plane":
        KIND[n] = "GND" if b["net"] == "GND" else b["net"]     # our big-supply name
    elif b["kind"] == "track":
        KIND[n] = "small"
B = Board(d)
balls = d["balls"]
OUT1 = EDGE + P        # one pitch outside the field edge


def zone_of(x, y):
    m = max(abs(x), abs(y))
    return "field" if m <= EDGE + 0.01 else "ring" if m <= OUT1 + 0.01 else "out"


def l1(info, v):
    return (info[0] in ("trk", "join") and info[1] == "L1") or B.nodes[v][0] == "via"


def reach(k, through_balls):
    """shortest L1 path from ball node k to every via; through_balls: may cross other balls' pads"""
    def stop(u):
        kd = B.nodes[u][0]
        if kd == "via" or kd == "part":
            return True
        if u in B.attached and B.nodes[B.attached[u]][0] == "via":
            return True
        if not through_balls and (kd == "ball" or (u in B.attached and B.attached[u] != k)):
            return True
        return False
    dist, prev = B.dijkstra(k, stop=stop, allow=l1, maxd=6.0)
    res = {}
    for u, dd in dist.items():
        if u == k:
            continue
        o = None
        if B.nodes[u][0] == "via":
            o = u
        elif u in B.attached and B.nodes[B.attached[u]][0] == "via":
            o = B.attached[u]
        if o is None:
            continue
        # the via's own centre: add the distance from the attached end to the centre if we stopped at an end
        if o != u:
            dd = dd + math.dist(B.nodes[u][2:4], B.nodes[o][2:4])
        if o not in res or dd < res[o][0]:
            # balls crossed
            crossed = []
            for (a, b_, info) in B.path(prev, u):
                for z in (a, b_):
                    bz = z if B.nodes[z][0] == "ball" else B.attached.get(z)
                    if bz is not None and bz != k and B.nodes[bz][0] == "ball":
                        nm = B.nodes[bz][4]
                        if nm not in crossed:
                            crossed.append(nm)
            res[o] = (round(dd, 4), crossed)
    return res


recs = {}
via_balls = collections.defaultdict(dict)       # via node -> ball -> direct length
for n, bl in balls.items():
    if n not in KIND:
        continue
    k = B.ball_node.get(n)
    r = {"net": bl["net"], "group": KIND[n], "ring": ring_of(n), "direct": {}, "any": None, "any_path": []}
    if k is not None:
        dr = reach(k, False)
        for o, (dd, cr) in dr.items():
            r["direct"][o] = dd
            via_balls[o][n] = dd
        an = reach(k, True)
        if an:
            o, (dd, cr) = min(an.items(), key=lambda kv: kv[1][0])
            r["any"] = dd
            r["any_via"] = o
            r["any_path"] = cr
    recs[n] = r


def vinfo(o):
    v = B.nodes[o][4]
    return v


groups = collections.OrderedDict()
for n, r in recs.items():
    groups.setdefault(r["group"], []).append(n)


def matching(bs, maxlen):
    """max bipartite matching ball -> via over direct paths <= maxlen"""
    match = {}

    def aug(b, seen):
        for o, dd in sorted(recs[b]["direct"].items(), key=lambda kv: kv[1]):
            if dd > maxlen or o in seen:
                continue
            seen.add(o)
            if o not in match or aug(match[o], seen):
                match[o] = b
                return True
        return False
    for b in bs:
        aug(b, set())
    return len(match), match


summary = {}
for grp, bs in groups.items():
    nets = sorted({recs[b]["net"] for b in bs})
    vias_f = [k for k in B.vias if B.net_of[k] in nets and zone_of(*B.nodes[k][2:4]) == "field"]
    vias_r = [k for k in B.vias if B.net_of[k] in nets and zone_of(*B.nodes[k][2:4]) == "ring"]
    sizes = collections.Counter((vinfo(k)["w"], vinfo(k)["drill"]) for k in vias_f + vias_r)
    s = {"nets": nets, "balls": len(bs), "vias_field": len(vias_f), "vias_ring": len(vias_r), "sizes": {str(k): v for k, v in sizes.items()}}
    for L in (0.55, 0.75, 1.0):
        s["bone<=%.2f" % L] = sum(1 for b in bs if any(dd <= L for dd in recs[b]["direct"].values()))
        # exclusive: a via within L reached directly (no other pad) by no other ball at all
        s["excl<=%.2f" % L] = sum(1 for b in bs if any(dd <= L and len(via_balls[o]) == 1 for o, dd in recs[b]["direct"].items()))
        nm, mt = matching(bs, L)
        s["match<=%.2f" % L] = nm
        s["unmatched<=%.2f" % L] = sorted(set(bs) - set(mt.values()))
    s["bone_field<=0.55"] = sum(1 for b in bs if any(dd <= 0.55 and zone_of(*B.nodes[o][2:4]) == "field" for o, dd in recs[b]["direct"].items()))
    s["any<=1.0"] = sum(1 for b in bs if recs[b]["any"] is not None and recs[b]["any"] <= 1.0)
    s["no_direct"] = [b for b in bs if not recs[b]["direct"]]
    s["no_bone<=0.55"] = [{"ball": b, "net": recs[b]["net"], "nearest_direct": min(recs[b]["direct"].values()) if recs[b]["direct"] else None,
                           "any": recs[b]["any"], "through": recs[b]["any_path"]}
                          for b in bs if not any(dd <= 0.55 for dd in recs[b]["direct"].values())]
    s["multi_direct<=0.55"] = sum(1 for b in bs if sum(1 for dd in recs[b]["direct"].values() if dd <= 0.55) >= 2)
    # shared vias: reached directly by >= 2 balls of the group
    sh = []
    for o in vias_f + vias_r:
        vb = via_balls.get(o, {})
        if len(vb) >= 2:
            sh.append({"at": [round(c, 3) for c in B.nodes[o][2:4]], "balls": {b: vb[b] for b in sorted(vb)}})
    s["shared_vias"] = sh
    s["all_vias"] = [{"at": [round(c, 3) for c in B.nodes[o][2:4]], "zone": zone_of(*B.nodes[o][2:4]), "net": B.net_of[o],
                      "role": vinfo(o).get("role"), "balls": {b: via_balls.get(o, {})[b] for b in sorted(via_balls.get(o, {}))}}
                     for o in vias_f + vias_r]
    s["shared_hist"] = dict(collections.Counter(len(x["balls"]) for x in sh))
    s["unserved_vias"] = sum(1 for o in vias_f if not via_balls.get(o))
    # via-less balls (no direct via): path length to nearest via through other pads
    s["via_less"] = [{"ball": b, "net": recs[b]["net"], "any": recs[b]["any"], "through": recs[b]["any_path"]} for b in s["no_direct"]]
    # every ball: nearest direct length
    s["per_ball"] = {b: {"net": recs[b]["net"], "direct": sorted(recs[b]["direct"].values())[:4],
                         "direct_shared_with": sorted({x for o, dd in recs[b]["direct"].items() if dd <= 1.0 for x in via_balls[o] if x != b}),
                         "any": recs[b]["any"], "through": recs[b]["any_path"]} for b in bs}
    summary[grp] = s

json.dump({"label": label, "file": d["file"], "duplicates_dropped": DUPS, "groups": summary}, open(out, "w", encoding="utf-8"), indent=1)
print("==", label, d["file"])
for grp, s in summary.items():
    print("%-10s nets %s" % (grp, ",".join(s["nets"]) if grp != "small" else "%d nets" % len(s["nets"])))
    print("   balls %d  vias field %d ring %d  sizes %s  unserved field vias %d" % (s["balls"], s["vias_field"], s["vias_ring"], s["sizes"], s["unserved_vias"]))
    print("   bone<=.55/.75/1.0 %d/%d/%d  excl %d/%d/%d  match %d/%d/%d  any<=1.0 %d  multi %d  no_direct %d  shared %s" % (
        s["bone<=0.55"], s["bone<=0.75"], s["bone<=1.00"], s["excl<=0.55"], s["excl<=0.75"], s["excl<=1.00"],
        s["match<=0.55"], s["match<=0.75"], s["match<=1.00"], s["any<=1.0"], s["multi_direct<=0.55"], len(s["no_direct"]), s["shared_hist"]))
