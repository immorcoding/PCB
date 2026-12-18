"""Stage 4o (version F): the run's counts from its products and logs, beside the numbers expected from the scratch
run J8 (the coordinator's brief, 2026-12-18). Run from the worktree root:
    python rk3568_ddr3_core/review/stage4o/scripts/counts_F.py  > counts.md / counts.csv"""
import collections, csv, json, re

B = "rk3568_ddr3_core/"
L = B + "review/stage4o/logs_F/"
O = B + "review/stage4o/"
A = json.load(open(B + "core/fan_assign.json", encoding="utf-8"))["bga"]
G = json.load(open(B + "core/fan_geom.json", encoding="utf-8"))["bga"]
D = json.load(open(L + "drc.json", encoding="utf-8"))
run = open(L + "run.log", encoding="utf-8", errors="replace").read()
draw = open(L + "draw.log", encoding="utf-8", errors="replace").read()
chk = open(L + "fanout_check.txt", encoding="utf-8", errors="replace").read()
geom_txt = open(B + "core/fan_geom.txt", encoding="utf-8", errors="replace").read()

u = A["U1"]
t = u["totals"]
lv = u["levels"]
caps = u["capacitors"]["totals"]
sw = u["small_window"]
fill = u["fill"]["nets"]["GND"]
dtypes = collections.Counter(v["type"] for v in D["violations"])
hard = [k for k in dtypes if k not in ("silk_over_copper", "silk_overlap", "skew_out_of_range", "track_dangling",
                                        "via_dangling")]
asec = int(re.search(r"assign seconds (\d+)", run).group(1))
gsec = int(re.search(r"geometry seconds (\d+)", run).group(1))
m = re.search(r"(\d+) segments, (\d+) vias written", draw)
ncap = "%s (%d refs listed)" % (re.search(r"(\d+) capacitors placed", draw).group(1), len(re.search(r"placed on the B side \(([^)]*)\)", draw).group(1).split()))
small = re.search(r"0\.2 及以上 ([\d.]+)%", geom_txt).group(1)
fails = re.findall(r"^\[(\w+)\][^\n]*：(\d+) 处$", chk, re.M)
fails = [(k, n) for k, n in fails if n != "0"]
pb = re.search(r"^  (VDD_LOGIC（[^\n]*)$", chk, re.M)

ao = open(L + "assign.out", encoding="utf-8").read()
rows = [
    ("SoC high-priority balls out", "119", re.search(r"high-priority balls (\d+ / \d+ \(bound \d+\))", ao).group(1)),
    ("SoC pairs out as a unit", "48", "%d of %d" % (t["pairs_unit"], t["pairs"])),
    ("SoC low-priority balls out", "253 / 253 (bound 253, proven)", re.search(r"low-priority balls (\d+ / \d+ \(bound \d+, \w+)", ao).group(1) + ")"),
    ("SoC back-side parts placed", "64 / 64", "%d / %d" % (caps["placed"], caps["wanted"])),
    ("U2 / U3 balls out", "52 / 52 each", "; ".join(re.search(r"^%s: (\d+ / \d+) out" % r, ao, re.M).group(1) for r in ("U2", "U3"))),
    ("Small supplies, field length at >= 0.2 mm: before the windows -> geometry", "73.2 -> 94.0 %",
     "%.1f -> %s %% (assign: %.2f of %.2f mm; geometry report)" % (100 * sw["at02_field"][0] / sw["field_mm"][0], small, sw["at02_field"][0], sw["field_mm"][0])),
    ("GND vias before -> after the fill", "136 -> 181", "%d -> %d" % (fill["before"], fill["after"])),
    ("Assign time", "about 7900 s (J8 7895 s)", "%d s (%d h %02d min)" % (asec, asec // 3600, asec % 3600 // 60)),
    ("Geometry findings (U1 / U2 / U3)", "0", " / ".join(str(len(G[r]["problems"])) for r in ("U1", "U2", "U3")) + " (%d s)" % gsec),
    ("Drawn: parts / segments / vias", "64 / 3138 / 572", "%s / %s / %s" % (ncap, m.group(1), m.group(2))),
    ("DRC violations (refilled)", "768", str(len(D["violations"]))),
] + [("DRC " + k, {"silk_over_copper": "168", "silk_overlap": "199", "skew_out_of_range": "3", "track_dangling": "199",
                  "via_dangling": "199"}.get(k, "0"), str(n)) for k, n in sorted(dtypes.items())] + [
    ("DRC hard types (anything else)", "none", ", ".join(hard) or "none"),
    ("DRC unconnected", "310", str(len(D.get("unconnected_items", [])))),
    ("Fan-out check: failing items", "1: [pad_block] VDD_LOGIC on L6 is 2 zones (issue 248)",
     "%d: %s" % (len(fails), "; ".join("[%s] %s 处" % f for f in fails)) + (" — " + pb.group(1) if pb else "")),
    ("Solves stopped by the time safety (limit.safety)", "—", "; ".join("%s %.1f s (limit %.0f)" % (s["class"], s["seconds"], s["limit"]) for s in u["limit"].get("safety", []))),
]
with open(O + "counts.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["item", "expected (J8)", "version F"])
    w.writerows(rows)
print("| Item | Expected (J8, from the brief) | Version F |\n|---|---|---|")
for r in rows:
    print("| %s | %s | %s |" % r)
