"""DRAM decoupling by value class, merged per mirrored DRAM pair (clamshell parts share one field).
Usage: python -I cap_classes.py <pc_*.json> <pairs: A+B,C+D,...>"""
import json, statistics, sys
from collections import Counter
d = json.load(open(sys.argv[1], encoding="utf-8"))
groups = [g.split("+") for g in sys.argv[2].split(",")]
mmm = lambda xs: "-" if not xs else "%.2f / %.2f / %.2f" % (min(xs), statistics.median(xs), max(xs))
for g in groups:
    rs = [r for r in d["caps"] if r["mem"] in g and r["supply"] in ("VCC_DDR", "VCC25_DDR")]
    print("%s: %d caps on VCC_DDR / VPP; sides %s; under field %d" % ("+".join(g), len(rs), dict(Counter(r["side"] for r in rs)), sum(r["under"] for r in rs)))
    for cls in sorted({(r["supply"], r["vclass"], r["pkg"]) for r in rs}):
        q = [r for r in rs if (r["supply"], r["vclass"], r["pkg"]) == cls]
        hw = Counter((r["path_how"] or "none").split(" (")[0] for r in q)
        print("  %-9s %-6s %-5s n %2d top/bot %d/%d under %d | pad->ball %s | centre->edge %s | copper->ball via %s %s" % (
            cls + (len(q), sum(r["side"] == "TOP" for r in q), sum(r["side"] == "BOTTOM" for r in q), sum(r["under"] for r in q),
                   mmm([r["pad_to_ball"] for r in q]), mmm([r["dist_box"] for r in q]),
                   mmm([r["path_to_ball_via"] for r in q if r["path_to_ball_via"] is not None]), dict(hw))))
