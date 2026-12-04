"""Stage 4 (issue 99): how U1's ring-1 plane balls connect and which ring-2 balls take a via, from the two products.

    python rk3568_ddr3_core/probes/stage4/ring1.py [<fan_assign.json> [<fan_geom.json>]]

Per ring-1 ground / supply ball: its via (outward = one pitch straight out beyond the pad, issue 161; else the corner
site it takes), and its pad-layer joins drawn by the geometry step (orthogonal ties, diagonal ties, dog-bones to a
neighbour's via: roles tie / mesh). Ring 2: the real and the placeholder balls that take a via. Pure Python.
"""
import collections, json, os, sys

BOARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")


def main(argv):
    ap = argv[0] if argv else os.path.join(BOARD, "core", "fan_assign.json")
    gp = argv[1] if len(argv) > 1 else os.path.join(os.path.dirname(ap), "fan_geom.json")
    a = json.load(open(ap, encoding="utf-8"))["bga"]["U1"]
    g = json.load(open(gp, encoding="utf-8"))["bga"]["U1"]
    out = {tuple(o["site"]) for o in a["edge"]["outward"]}
    joins = collections.defaultdict(list)
    for t in g["tracks"]:
        if t["role"] in ("tie", "mesh"):
            p, q = t["ball"].split("-")
            joins[p].append("%s %s" % (t["role"], q))
            joins[q].append("%s %s" % (t["role"], p))
    kinds = collections.Counter()
    print("ring-1 plane balls of U1:")
    for name, b in sorted(a["balls"].items(), key=lambda kv: (kv[1]["net"] or "", kv[0])):
        if b["ring"] != 1 or b["kind"] != "plane":
            continue
        v = b.get("via")
        how = "no via" if not v else ("outward" if tuple(v["site"]) in out else "corner %s" % v["corner"])
        kinds[(b["net"], how.split()[0])] += 1
        print("  %-5s %-8s %-10s joins: %s" % (name, b["net"], how, ", ".join(sorted(joins[name])) or "-"))
    print("  totals:", dict(sorted(kinds.items())))
    print("ring 2, balls that take a via:")
    for kind in ("signal", "track", "placeholder"):
        names = sorted(n for n, b in a["balls"].items() if b["ring"] == 2 and b["kind"] == kind and b.get("via"))
        print("  %-11s %d: %s" % (kind, len(names), " ".join(names)))


if __name__ == "__main__":
    main(sys.argv[1:])
