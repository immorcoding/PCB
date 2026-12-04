"""Measure the SoC fan-out of one normalized board. Ball kinds (ground / supply / DDR / other) come from our board's
fan_assign.json (same chip, same balls). Usage: python -I analyze.py <board_n.json> <fan_assign.json> <out.json>"""
import collections, json, math, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graph import Board, ball_rc, ring_of, site_of, crossing, seg_pt, seg_seg, Grid, EDGE, P

d = json.load(open(sys.argv[1], encoding="utf-8"))
A = json.load(open(sys.argv[2], encoding="utf-8"))["bga"]["U1"]
KIND = {}
for n, b in A["balls"].items():
    k = b["kind"]
    KIND[n] = {"plane": "gnd" if b["net"] == "GND" else "bigsup", "track": "smallsup", "signal": "ddr",
               "via": "ddr", "placeholder": "other"}[k]
    if n == "M15":
        KIND[n] = "other_sig"           # VDD_CPU_COM, a feedback line
OURNET = {n: b["net"] for n, b in A["balls"].items()}
B = Board(d)
balls = d["balls"]
NETBALLS = collections.defaultdict(list)
for n, bl in balls.items():
    if bl["net"]:
        NETBALLS[bl["net"]].append(n)
# net class per board: a net is "plane" if most of its balls are ground / supply balls by our kinds
NETKIND = {}
for net, bs in NETBALLS.items():
    ks = collections.Counter(KIND[b] for b in bs)
    NETKIND[net] = ks.most_common(1)[0][0]
plane_kinds = ("gnd", "bigsup", "smallsup")


def is_plane_net(net):
    return NETKIND.get(net) in plane_kinds or (net not in NETKIND and any(s in net.upper() for s in ("GND", "VSS", "VDD", "VCC")))


res = {"file": d["file"], "balls": {}, "vias": [], "ties": [], "notes": []}

# ------------------------------------------------------------------ vias in the field, on the lattice
fv = []
for k in B.vias:
    v = B.nodes[k][4]
    x, y = v["at"]
    if abs(x) <= EDGE + 0.01 and abs(y) <= EDGE + 0.01:
        s = site_of(x, y)
        fv.append({"node": k, "at": v["at"], "net": v["net"], "w": v["w"], "drill": v["drill"], "site": s,
                   "plane": is_plane_net(v["net"]), "balls": [], "pads": []})
VIA_BY_NODE = {v["node"]: v for v in fv}
res["notes"].append("field vias %d, on the lattice %d" % (len(fv), sum(1 for v in fv if v["site"])))


# ------------------------------------------------------------------ per ball: direct L1 reach (dog-bones, ties, out)
def l1_only(info, v):
    return info[0] in ("trk", "join") and info[1] == "L1"


for n, bl in balls.items():
    r, c = ball_rc(n)
    rec = {"ring": ring_of(n), "kind": KIND[n], "net": bl["net"], "our_net": OURNET[n], "at": bl["at"], "copper": False}
    res["balls"][n] = rec
    k = B.ball_node.get(n)
    if k is None:
        continue
    rec["copper"] = bool(B.adj[k])
    if not rec["copper"]:
        continue

    def stop(u):
        kd = B.nodes[u][0]
        return kd in ("via", "ball", "part") or (u in B.attached and B.attached[u] != k)
    dist, prev = B.dijkstra(k, stop=stop, allow=lambda info, v: l1_only(info, v) or B.nodes[v][0] == "via", maxd=3.0)
    term = {}
    for u, dd in dist.items():
        if u == k:
            continue
        if B.nodes[u][0] in ("via", "ball", "part"):
            o = u
        elif u in B.attached and B.attached[u] != k:
            o = B.attached[u]
        else:
            continue
        if o not in term or dd < term[o][0]:
            term[o] = (dd, u)
    vias, ties, parts = [], [], []
    for o, (dd, u) in term.items():
        kd = B.nodes[o][0]
        pth = B.path(prev, u)
        ws = sorted({round(i[2], 4) for _, _, i in pth if i[0] == "trk"})
        if kd == "via":
            vias.append((dd, o, ws, len(pth)))
        elif kd == "ball":
            ties.append((dd, B.nodes[o][4], ws))
        elif kd == "part":
            parts.append((dd, B.nodes[o][4]))
    vias.sort()
    rec["bones"] = []
    for dd, u, ws, nseg in vias:
        v = VIA_BY_NODE.get(u)
        vx, vy = B.nodes[u][2:4]
        dx, dy = vx - bl["at"][0], vy - bl["at"][1]
        corner = ("N" if dy < -0.1 else "S" if dy > 0.1 else "") + ("W" if dx < -0.1 else "E" if dx > 0.1 else "")
        out = (dx * bl["at"][0] > 0.01) + (dy * bl["at"][1] > 0.01) - (dx * bl["at"][0] < -0.01) - (dy * bl["at"][1] < -0.01)
        rec["bones"].append({"len": round(dd, 4), "ctr": round(math.hypot(dx, dy), 4), "w": ws, "corner": corner,
                             "outward": out, "site": v["site"] if v else site_of(vx, vy), "in_field": v is not None,
                             "via_w": B.nodes[u][4]["w"], "segs": nseg})
        if v:
            v["balls"].append(n)
    rec["ties"] = [{"to": t, "len": round(dd, 4), "w": ws} for dd, t, ws in sorted(ties)]
    rec["parts_l1"] = [p for _, p in parts]

# ties as pairs
seen = set()
for n, rec in res["balls"].items():
    for t in rec.get("ties", []):
        key = tuple(sorted((n, t["to"])))
        if key in seen:
            continue
        seen.add(key)
        r1, c1 = ball_rc(key[0])
        r2, c2 = ball_rc(key[1])
        res["ties"].append({"balls": key, "net": rec["net"], "kind": rec["kind"], "len": t["len"], "w": t["w"],
                            "rings": [ring_of(key[0]), ring_of(key[1])], "adjacent": max(abs(r1 - r2), abs(c1 - c2)) == 1,
                            "ortho": abs(r1 - r2) + abs(c1 - c2) == 1})

# ------------------------------------------------------------------ signal balls: exit along copper
for n, rec in res["balls"].items():
    if not rec["copper"] or rec["kind"] in plane_kinds:
        continue
    k = B.ball_node[n]
    dist, prev = B.dijkstra(k, maxd=40.0)
    best = None
    for u, du in dist.items():
        pu = B.nodes[u][2:4]
        if not B.inside(pu):
            continue
        for v, w, info in B.adj[u]:
            if info[0] != "trk":
                continue
            pv = B.nodes[v][2:4]
            if B.inside(pv):
                continue
            # the geometry of the piece from u to v
            a, b = (info[3], info[4]) if math.dist(info[3], pu) < math.dist(info[4], pu) else (info[4], info[3])
            cr = crossing(a, b)
            if cr is None:
                continue
            t, q, side = cr
            tot = du + math.dist(pu, a) + math.dist(a, q)
            if best is None or tot < best[0]:
                best = (tot, u, q, side, info[1], info[2])
    parts_in = sorted({B.nodes[u][4][0] for u in dist if B.nodes[u][0] == "part" and B.inside(B.nodes[u][2:4])})
    rec["parts_in_field"] = parts_in
    vias_reached = [u for u in dist if B.nodes[u][0] == "via"]
    if best is None:
        far = max(dist, key=lambda u: max(abs(B.nodes[u][2]), abs(B.nodes[u][3])))
        rec["exit"] = None
        rec["farthest"] = [round(B.nodes[far][2], 3), round(B.nodes[far][3], 3)]
        rec["nvias_reached"] = len(vias_reached)
        continue
    tot, u, q, side, layer, w = best
    pth = B.path(prev, u)
    # geometry inside the field: (layer, a, b, width) pieces from the ball to the crossing
    pieces = []
    nvia = 0
    for (x, y, info) in pth:
        if info[0] == "trk":
            px, py = B.nodes[x][2:4], B.nodes[y][2:4]
            a, b = (info[3], info[4]) if math.dist(info[3], px) <= math.dist(info[4], px) else (info[4], info[3])
            pieces.append((info[1], a, b, info[2]))
        elif B.nodes[y][0] == "via":
            nvia += 1
    pu = B.nodes[u][2:4]
    for v, w2, info in B.adj[u]:
        pass
    # last piece to the crossing
    pieces.append((layer, tuple(pu), tuple(q), w))
    # vias passed: count via nodes on the path
    vnodes = [y for (x, y, info) in pth if B.nodes[y][0] == "via"]
    first_via = None
    if vnodes:
        vv = B.nodes[vnodes[0]]
        dx, dy = vv[2] - rec["at"][0], vv[3] - rec["at"][1]
        first_via = {"at": [round(vv[2], 4), round(vv[3], 4)], "site": site_of(vv[2], vv[3]), "w": vv[4]["w"],
                     "corner": ("N" if dy < -0.1 else "S" if dy > 0.1 else "") + ("W" if dx < -0.1 else "E" if dx > 0.1 else ""),
                     "ctr": round(math.hypot(dx, dy), 4),
                     "outward": (dx * rec["at"][0] > 0.01) + (dy * rec["at"][1] > 0.01) - (dx * rec["at"][0] < -0.01) - (dy * rec["at"][1] < -0.01)}
        # dog-bone: L1 pieces before the first via
        bone = 0.0
        for (L, a, b, ww) in pieces:
            if L != "L1":
                break
            bone += math.dist(a, b)
        first_via["bone_len"] = round(bone, 4)
        first_via["bone_w"] = sorted({ww for (L, a, b, ww) in pieces[:1] if L == "L1"})
    straight = math.dist(rec["at"], q)
    # bends: direction changes between consecutive pieces on the same layer
    bends = 0
    prevd = None
    prevL = None
    clean = [(L, a, b, ww) for (L, a, b, ww) in pieces if math.dist(a, b) > 1e-4]
    for (L, a, b, ww) in clean:
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        if prevd is not None and L == prevL:
            dd = abs((ang - prevd + math.pi) % (2 * math.pi) - math.pi)
            if dd > math.radians(2):
                bends += 1
        prevd, prevL = ang, L
    # widths along the path
    bylen = collections.Counter()
    narrow = []
    pos = 0.0
    for (L, a, b, ww) in clean:
        ln = math.dist(a, b)
        bylen[(L, ww)] += ln
        if ww < 0.1:
            narrow.append((pos, pos + ln))
        pos += ln
    rec["exit"] = {"layer": layer, "side": side, "at": [round(q[0], 4), round(q[1], 4)], "len": round(tot, 4),
                   "straight": round(straight, 4), "detour": round(tot / straight, 4) if straight > 1e-6 else None,
                   "vias": len(vnodes), "first_via": first_via, "bends": bends,
                   "layers": sorted({L for (L, a, b, ww) in clean}),
                   "width_len": {"%s %.4f" % kk: round(vv, 4) for kk, vv in bylen.items()},
                   "narrow_len": round(sum(b - a for a, b in narrow), 4),
                   "narrow_from": round(narrow[0][0], 4) if narrow else None,
                   "narrow_to": round(narrow[-1][1], 4) if narrow else None,
                   "pieces": [[L, [round(a[0], 4), round(a[1], 4)], [round(b[0], 4), round(b[1], 4)], ww] for (L, a, b, ww) in clean]}

# ------------------------------------------------------------------ vias: which balls they serve
for v in fv:
    res["vias"].append({"at": v["at"], "net": v["net"], "w": v["w"], "drill": v["drill"], "site": v["site"],
                        "plane": v["plane"], "balls": sorted(set(v["balls"]))})

# ------------------------------------------------------------------ clearances of signal tracks inside the field
lay_items = collections.defaultdict(lambda: Grid(0.4))
for t in B.tracks:
    x0, x1 = sorted((t["s"][0], t["e"][0]))
    y0, y1 = sorted((t["s"][1], t["e"][1]))
    lay_items[t["layer"]].add_box(x0, y0, x1, y1, ("t", t))
for k in B.vias:
    v = B.nodes[k][4]
    for L in ("L1", "L4", "L6", "L3"):
        lay_items[L].add_box(v["at"][0], v["at"][1], v["at"][0], v["at"][1], ("v", v))
for n, bl in balls.items():
    lay_items["L1"].add_box(bl["at"][0], bl["at"][1], bl["at"][0], bl["at"][1], ("b", bl))
for f in d["parts"]:
    for p in f["pads"]:
        for L in p["layers"]:
            lay_items[L].add_box(p["at"][0], p["at"][1], p["at"][0], p["at"][1], ("p", p))
clr = collections.defaultdict(list)
for t in B.tracks:
    if is_plane_net(t["net"]):
        continue
    if not (B.inside(t["s"]) and B.inside(t["e"])):
        continue
    ln = math.dist(t["s"], t["e"])
    if ln < 0.02:
        continue
    x0, x1 = sorted((t["s"][0], t["e"][0]))
    y0, y1 = sorted((t["s"][1], t["e"][1]))
    best = (9.0, None)
    bk = {}
    for kind, it in lay_items[t["layer"]].near(x0 - 0.6, y0 - 0.6, x1 + 0.6, y1 + 0.6):
        if it["net"] == t["net"] or not it["net"] and kind != "b":
            continue
        if kind == "t":
            g = seg_seg(t["s"], t["e"], it["s"], it["e"]) - t["w"] / 2 - it["w"] / 2
        elif kind == "v":
            g = seg_pt(it["at"], t["s"], t["e"])[0] - t["w"] / 2 - it["w"] / 2
        elif kind == "b":
            g = seg_pt(it["at"], t["s"], t["e"])[0] - t["w"] / 2 - min(it["size"]) / 2
        else:
            g = seg_pt(it["at"], t["s"], t["e"])[0] - t["w"] / 2 - min(it["size"]) / 2
        if g < best[0]:
            best = (g, kind)
        if g < bk.get(kind, 9.0):
            bk[kind] = g
    clr[t["layer"]].append((round(best[0], 4), best[1], round(ln, 4), t["w"], {k: round(v, 4) for k, v in bk.items()}, t["net"]))
res["clearance"] = clr


# ------------------------------------------------------------------ crossings of gaps (tracks per channel)
def count_cross(layer, a, b, exclude_nets=()):
    n = 0
    nets = []
    for kind, it in lay_items[layer].near(min(a[0], b[0]) - 0.1, min(a[1], b[1]) - 0.1, max(a[0], b[0]) + 0.1, max(a[1], b[1]) + 0.1):
        if kind != "t" or it["net"] in exclude_nets:
            continue
        if seg_seg(a, b, it["s"], it["e"]) == 0.0:
            nets.append(it["net"])
    return sorted(set(nets))


sites = {}
for v in fv:
    if v["site"]:
        sites[v["site"]] = v
gaps = []
for i in range(29):
    for j in range(29):
        for di, dj in ((1, 0), (0, 1)):
            i2, j2 = i + di, j + dj
            if i2 > 28 or j2 > 28:
                continue
            a = ((i - 14) * P, (j - 14) * P)
            b = ((i2 - 14) * P, (j2 - 14) * P)
            occ = ((i, j) in sites) + ((i2, j2) in sites)
            ex = [sites[s]["net"] for s in ((i, j), (i2, j2)) if s in sites]
            row = {"a": [i, j], "b": [i2, j2], "occ": occ}
            for L in ("L4", "L6"):
                row[L] = len(count_cross(L, a, b, ex))
            gaps.append(row)
res["site_gaps"] = gaps
# ball-to-ball gaps on L1 (orthogonal neighbours)
bgaps = []
for n, bl in balls.items():
    r, c = ball_rc(n)
    for dr, dc in ((0, 1), (1, 0)):
        r2, c2 = r + dr, c + dc
        if r2 > 27 or c2 > 27:
            continue
        from graph import ROWS
        m = "%s%d" % (ROWS[r2], c2 + 1)
        if m not in balls:
            continue
        ex = [bl["net"], balls[m]["net"]]
        nets = count_cross("L1", tuple(bl["at"]), tuple(balls[m]["at"]), ex)
        bgaps.append({"a": n, "b": m, "rings": [ring_of(n), ring_of(m)], "n": len(nets), "nets": nets})
res["ball_gaps"] = bgaps

# ------------------------------------------------------------------ track width / length inventory inside the field
inv = collections.Counter()
for t in B.tracks:
    if B.inside(t["s"]) and B.inside(t["e"]):
        cls = "plane" if is_plane_net(t["net"]) else "signal"
        inv["%s %s %.4f" % (t["layer"], cls, t["w"])] += math.dist(t["s"], t["e"])
res["track_inventory"] = {k: round(v, 2) for k, v in inv.most_common()}
res["netkind"] = NETKIND
json.dump(res, open(sys.argv[3], "w", encoding="utf-8"), indent=0)
print("balls with copper", sum(1 for r in res["balls"].values() if r["copper"]), "exits",
      sum(1 for r in res["balls"].values() if r.get("exit")), "field vias", len(fv), "ties", len(res["ties"]))
print(res["notes"])
