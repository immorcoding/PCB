"""Markdown tables from measure.py results (no coordinates).
Usage: python -I report.py <board label> <res.json> [<res grown 1 pitch.json>]"""
import json
import re
import sys
from collections import Counter

label, R = sys.argv[1], json.load(open(sys.argv[2], encoding="utf-8"))
R1 = {(r["byte"], r["mem"]): r for r in json.load(open(sys.argv[3], encoding="utf-8"))} if len(sys.argv) > 3 else {}
short = lambda n: re.sub(r"^(LP)?DDR\d?_", "", n)
LS = {"L2-GND1": "L2", "L3-POWER": "L3", "L4-S1": "L4", "L5-GND2": "L5", "S1": "L4", "GND1": "L2", "GND2": "L5", "POWER": "L3",
      "TOP": "L1", "BOTTOM": "L6"}
ls = lambda l: LS.get(l, l)

print("### %s\n" % label)
print("| byte | memory (side) | lane | layers (lines) | vias per line (lines) | DQ swapped | inv. as built (DQS 2 / 1) | at 1 pitch | "
      "inv. no swap (DQS 2 / 1) | tool's swap on same balls | remaining pairs by kind | crossing layers |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in R:
    lay = Counter("-".join(ls(x) for x in l["layers"]) for l in r["lines"])
    via = Counter(l["vias"] for l in r["lines"])
    lanes = sorted({(l.get("mem_func") or "?")[:3] for l in r["lines"] if l.get("mem_func", "") and l["mem_func"].startswith("DQ") and "DQS" not in l["mem_func"]})
    nom = r["nominal"]
    nsw = sum(1 for s in r["swapped"])
    r1 = R1.get((r["byte"], r["mem"]))
    print("| %s | %s (%s) | %s | %s | %s | %s | %d / %d | %s | %s | %s | %s | %s |" % (
        r["byte"], r["mem"], "top" if r["mem_layer"] == "TOP" else "bottom", ",".join(lanes) or "-",
        ", ".join("%s (%d)" % kv for kv in sorted(lay.items(), key=lambda kv: -kv[1])),
        ", ".join("%d (%d)" % kv for kv in sorted(via.items())),
        nsw if nom else "-", r["inversions"], r["inversions_dqs_one"], r1["inversions"] if r1 else "-",
        "%d / %d" % (nom["inversions"], nom["inversions_dqs_one"]) if nom else "-",
        nom["tool_swap_from_nominal"] if nom else "-",
        ", ".join("%s %d" % kv for kv in sorted(r["composition"].items())) or "-",
        ", ".join("%s %d" % (k.replace("L4-S1", "L4").replace("TOP", "L1").replace("BOTTOM", "L6"), v)
                  for k, v in sorted(r["crossing_layers"].items())) or "-"))
print()
print("Mapping as built (SoC bit -> memory bit, per chip; `=` same index):\n")
for r in R:
    if not r["nominal"]:
        continue
    m = {}
    for l in r["lines"]:
        sn, f = l["soc_name"], l["mem_func"]
        if not f or "DQS" in f or "DM" in f:
            continue
        i = int(re.search(r"DQ[LU]?(\d+)", sn).group(1)) % (8 if sn.startswith("DDR3_DQ") else 100)
        m[i] = f
    print("- byte %s -> %s: %s" % (r["byte"], r["mem"], " ".join("%d>%s" % (i, m[i][2:]) for i in sorted(m))))
print()
print("Pairs still inverted as built, and the layers where their paths cross (projection, top view):\n")
for r in R:
    items = []
    for p in r["pairs"]:
        a, b = (short(x) for x in p["pair"])
        xs = sorted({"%s %s/%s" % (c["where"].replace(" field", ""), ls(c["layers"][0]), ls(c["layers"][1])) for c in p["crossings"]})
        items.append("%s x %s [%s]" % (a, b, "; ".join(xs) or "no projected crossing"))
    print("- byte %s -> %s: %s" % (r["byte"], r["mem"], ", ".join(items) or "none"))
print()
