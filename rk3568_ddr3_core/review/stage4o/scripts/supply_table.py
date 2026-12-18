"""Stage 4o (version F): one row per supply net of the SoC (U1), every number from the fan-out products.

    python supply_table.py <fan_assign.json> <fan_geom.json> <board.toml> <out.md> [<out.csv>]

Sources (U1 only; VCC_DDR's DRAM side is not counted):
  balls          fan_assign.json bga.U1.balls, by net
  vias           fan_assign.json bga.U1.fill.nets[net] before / after (the [[plane]] nets); without a fill entry the
                 vias of the net in fan_geom.json bga.U1.vias (before = after); `more_vias` (issue 252) listed apart
  drawn          fan_geom.json bga.U1.tracks of the net by role (mm), and bga.U1.capacitors.pad_blocks (L6 zones the
                 draw step writes, pieces and mm2)
  planned only   fan_assign.json bga.U1.outlines (the L3 territory of a large supply: planned, no copper drawn; the
                 L3 pour is stage 5)
  narrowest      the least width of the net's drawn tracks
  >= 0.2         share of the net's drawn track length at width >= 0.2 mm (all roles), and of its leads only
  caps           fan_geom.json bga.U1.capacitors.placed: parts with a pad on the net (refs)
  free sites     fan_assign.json bga.U1.fill.nets[net]: candidates not filled, by reason, and `untried`
"""
import csv, json, math, sys, tomllib
from collections import Counter, defaultdict

fa, fg, bt, out_md = sys.argv[1:5]
out_csv = sys.argv[5] if len(sys.argv) > 5 else None
A = json.load(open(fa, encoding="utf-8"))["bga"]["U1"]
G = json.load(open(fg, encoding="utf-8"))["bga"]["U1"]
board = tomllib.load(open(bt, "rb"))
power = list(board["power"]["nets"])
ground = board["power"]["ground"]
nets = [ground] + [n for n in power if n != ground]

balls = Counter(b["net"] for b in A["balls"].values() if b.get("net"))
kind = {}
for b in A["balls"].values():
    if b.get("net") in nets:
        kind.setdefault(b["net"], Counter())[b["kind"]] += 1
fill = A.get("fill", {}).get("nets", {})
gvias = Counter(v["net"] for v in G["vias"])
more = Counter(m["net"] for m in A.get("more_vias", []))


def seglen(p, q):
    return math.hypot(q[0] - p[0], q[1] - p[1])


role_mm = defaultdict(Counter)
wide_mm, all_mm, lead_wide, lead_all, least = Counter(), Counter(), Counter(), Counter(), {}
for t in G["tracks"]:
    n = t["net"]
    if n not in nets:
        continue
    ws = t["w"] if len(t["w"]) == len(t["pts"]) - 1 else [t["w"][0]] * (len(t["pts"]) - 1)
    for (p, q), w in zip(zip(t["pts"], t["pts"][1:]), ws):
        L = seglen(p, q)
        role_mm[n][t["role"]] += L
        all_mm[n] += L
        if w >= 0.2 - 1e-6:
            wide_mm[n] += L
        if t["role"] == "lead":
            lead_all[n] += L
            if w >= 0.2 - 1e-6:
                lead_wide[n] += L
        least[n] = min(least.get(n, 9), w)


def area(poly):
    return abs(sum(poly[i][0] * poly[i - 1][1] - poly[i - 1][0] * poly[i][1] for i in range(len(poly)))) / 2


pads = defaultdict(lambda: [0, 0.0])
for pb in G.get("capacitors", {}).get("pad_blocks", []):
    for pc in pb["pieces"]:
        pads[pb["net"]][0] += 1
        pads[pb["net"]][1] += area(pc["outline"])
l3 = defaultdict(lambda: [0, 0.0])
for o in A.get("outlines", []):
    if o["layer"] != "L6":
        l3[(o["net"], o["layer"])][0] += o.get("pieces", 1)
        l3[(o["net"], o["layer"])][1] += o["area"]
caps = defaultdict(list)
for p in G.get("capacitors", {}).get("placed", []):
    for n in sorted({pd["net"] for pd in p["pads"]}):
        if n in nets:
            caps[n].append(p["ref"])

rows = []
for n in nets:
    if not balls.get(n):
        continue
    f = fill.get(n)
    if f:
        vb, va = f["before"], f["after"]
        free = "补孔未用的候选 %d（%s）；未试 %d" % (f["candidates"] - f["added"],
                                         "、".join("%s %d" % kv for kv in sorted(f.get("not", {}).items())), f.get("untried", 0))
    else:
        vb = va = gvias.get(n, 0)
        free = "无数据（产物只对 [[plane]] 网络补孔、列候选）"
    drawn = "；".join("%s %.1f" % (r, mm) for r, mm in sorted(role_mm[n].items(), key=lambda kv: -kv[1]))
    if n in pads:
        drawn += "；L6 垫块 %d 块 %.2f mm²" % (pads[n][0], pads[n][1])
    plan = "；".join("%s 分区 %d 块 %.2f mm²" % (L, k, a) for (nn, L), (k, a) in sorted(l3.items()) if nn == n)
    if not plan:
        plan = ("地：L2 / L5 整层和外层铺地（阶段 5），扇出产物里没有" if n == ground else
                "线头以外的小铜皮（阶段 5），扇出产物里没有")
    rows.append({
        "net": n,
        "kind": "/".join("%s %d" % kv for kv in sorted(kind.get(n, {}).items())),
        "balls": balls[n],
        "vias_before": vb, "vias_after": va,
        "more_vias": more.get(n, 0),
        "drawn_mm": round(all_mm[n], 1),
        "drawn": drawn or "无",
        "planned_only": plan,
        "narrowest": round(least[n], 4) if n in least else "无数据（没有画线）",
        "share_ge_0.2": "%.1f %%" % (100 * wide_mm[n] / all_mm[n]) if all_mm[n] else "无数据（没有画线）",
        "lead_share_ge_0.2": "%.1f %%" % (100 * lead_wide[n] / lead_all[n]) if lead_all[n] else "—（没有线头）",
        "caps": "%d：%s" % (len(caps[n]), " ".join(caps[n])) if caps[n] else "0",
        "free_sites": free,
    })

hdr = ["net", "kind", "balls", "vias_before", "vias_after", "more_vias", "drawn_mm", "drawn", "planned_only",
       "narrowest", "share_ge_0.2", "lead_share_ge_0.2", "caps", "free_sites"]
zh = ["网络", "球的种类（产物 kind）", "球", "补孔前过孔", "补孔后过孔", "其中器件多出的孔（more_vias）", "画出的线 mm",
      "画出的铜（按角色，mm）", "只规划、没画的", "最窄画出线宽", "≥ 0.2 的长度占比（全部画线）", "≥ 0.2 占比（只算线头）",
      "上面的背面件", "附近剩下的孔位"]
with open(out_md, "w", encoding="utf-8") as f:
    f.write("| " + " | ".join(zh) + " |\n|" + "---|" * len(zh) + "\n")
    for r in rows:
        f.write("| " + " | ".join(str(r[k]) for k in hdr) + " |\n")
if out_csv:
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, hdr)
        w.writeheader()
        w.writerows(rows)
print("rows", len(rows))
