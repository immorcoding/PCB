"""Back-side two-pad parts under the SoC on the official boards: per pad, the same-net via it sits on / touches / is
away from, how the away ones connect (L6 track to a via, L6 pour, nothing), and what our fan-out offers at the same
place (our nearest via of the same rail). Usage: python -I d8.py"""
import collections, json, math, sys
from matplotlib.path import Path
sys.path.insert(0, "scripts")
from graph import Board, site_of

ours = json.load(open("data/ours_a.json"))
OURV = collections.defaultdict(list)
for v in ours["vias"]:
    OURV[v["net"]].append(v)
# placeholders' planned vias are signal-like: not offered to a rail
summary = {}
for b in ["lp4x", "evb1"]:
    d = json.load(open("data/%s_n.json" % b, encoding="utf-8"))
    a = json.load(open("data/%s_a.json" % b))
    # official net -> our net through the balls
    m = collections.defaultdict(collections.Counter)
    for n, x in a["balls"].items():
        if x["net"]:
            m[x["net"]][x["our_net"]] += 1
    tomine = {k: v.most_common(1)[0][0] for k, v in m.items()}
    tomine["GND"] = "GND"
    B = Board(d)
    l6fill = collections.defaultdict(list)
    for z in d["zones"]:
        for L, polys in z["filled"].items():
            if L == "L6":
                for o in polys:
                    l6fill[z["net"]].append(Path(o["outline"]))
    rows = []
    for k in B.part_pads:
        ref, pn = B.nodes[k][4]
        part = [f for f in d["parts"] if f["ref"] == ref][0]
        if part["layer"] != "L6" or len(part["pads"]) != 2:
            continue
        if max(abs(part["at"][0]), abs(part["at"][1])) > 9.5:
            continue
        pad = [p for p in part["pads"] if p["n"] == pn][0]
        net = pad["net"]
        cx, cy = pad["at"]
        # pad rectangle in frame: size given in pad-local; rot is the pad's absolute angle on the board; the frame is
        # rotated by -135 deg from the board. Use the half-diagonal test with the true orientation:
        rot = math.radians(pad["rot"] - 135.0 * 0)   # computed below from the two pads' axis instead
        other = [p for p in part["pads"] if p["n"] != pn][0]
        ax = math.atan2(other["at"][1] - cy, other["at"][0] - cx)
        hu, hv = min(pad["size"]) / 2, max(pad["size"]) / 2          # along the part axis: the smaller one
        u = (math.cos(ax), math.sin(ax))
        best = None
        state = "away"
        for vk in B.vias:
            v = B.nodes[vk][4]
            if v["net"] != net:
                continue
            dx, dy = v["at"][0] - cx, v["at"][1] - cy
            lu, lv = dx * u[0] + dy * u[1], -dx * u[1] + dy * u[0]
            gap = math.hypot(max(abs(lu) - hu, 0), max(abs(lv) - hv, 0)) - v["w"] / 2
            if abs(lu) <= hu and abs(lv) <= hv:
                st = "on"
            elif gap <= 0:
                st = "touch"
            else:
                st = None
            if st == "on" or (st == "touch" and state != "on"):
                state = st
                best = v
        how = None
        if state == "away":
            dist, prev = B.dijkstra(k, stop=lambda u_: B.nodes[u_][0] == "via",
                                    allow=lambda info, v_: (info[0] in ("trk", "join") and info[1] == "L6") or B.nodes[v_][0] == "via", maxd=5)
            vv = sorted((dd, u_) for u_, dd in dist.items() if B.nodes[u_][0] == "via")
            pour = any(p.contains_point((cx, cy)) for p in l6fill.get(net, []))
            if vv:
                how = "L6 track %.2f mm to a via" % vv[0][0]
                best = B.nodes[vv[0][1]][4]
            elif pour:
                how = "L6 pour"
            else:
                how = "nothing on L6 within 5 mm"
        # ours at the same place: nearest our via of the same rail to the official via (or to the pad centre)
        mine = tomine.get(net, net)
        ref_pt = best["at"] if best else (cx, cy)
        cand = OURV.get(mine, [])
        dmin = min((math.dist(ref_pt, v["at"]) for v in cand), default=None)
        dpad = min((math.dist((cx, cy), v["at"]) for v in cand), default=None)
        rows.append({"ref": ref, "pad": pn, "net": net, "our_net": mine, "value": part["value"], "state": state, "how": how,
                     "pad_at": [round(cx, 3), round(cy, 3)], "via_at": best["at"] if best else None,
                     "via_site": site_of(*best["at"]) if best else None,
                     "ours_nearest_to_via": round(dmin, 3) if dmin is not None else None,
                     "ours_nearest_to_pad": round(dpad, 3) if dpad is not None else None})
    json.dump(rows, open("data/%s_caps.json" % b, "w"), indent=0)
    parts = collections.defaultdict(list)
    for r in rows:
        parts[r["ref"]].append(r)
    print("== %s: %d back-side two-pad parts in the field (%d pads)" % (b, len(parts), len(rows)))
    print("   pads by state:", dict(collections.Counter(r["state"] for r in rows)))
    print("   away pads:", dict(collections.Counter(r["how"].split(" ")[0] + " " + r["how"].split(" ")[1] for r in rows if r["how"])))
    tr = sorted(float(r["how"].split()[2]) for r in rows if r["how"] and r["how"].startswith("L6 track"))
    print("   away by L6 track, lengths:", tr)
    print("   parts touching no via with either pad:", sum(1 for p in parts.values() if all(r["state"] == "away" for r in p)))
    c = collections.Counter()
    for r in rows:
        if r["state"] in ("on", "touch") or (r["how"] or "").startswith("L6 track"):
            dd = r["ours_nearest_to_via"]
            c["none" if dd is None else "same site" if dd < 0.01 else "<=0.65" if dd < 0.66 else "<=0.92" if dd < 0.93 else "<=1.3" if dd < 1.31 else ">1.3"] += 1
    print("   pads with an official via: our nearest same-rail via to that official via:", dict(c))
    c2 = collections.Counter()
    for r in rows:
        dd = r["ours_nearest_to_pad"]
        c2["none" if dd is None else "<=0.3" if dd <= 0.3 else "<=0.5" if dd <= 0.5 else "<=1.0" if dd <= 1.0 else ">1.0"] += 1
    print("   all pads: our nearest same-rail via to the pad centre:", dict(c2))
    summary[b] = rows
