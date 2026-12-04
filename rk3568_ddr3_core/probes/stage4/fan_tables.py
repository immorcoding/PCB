"""Stage 4 (issue 99): the report tables of the fan-out from its two products, for the stage's hand-back and DESIGN.md.

    python rk3568_ddr3_core/probes/stage4/fan_tables.py [<fan_assign.json> [<fan_geom.json>]]

Per BGA: track ends per layer (geometry), vias, shared vias, balls on ties (chosen by the assignment), ties drawn;
per supply / ground net of U1: balls, vias, balls per via, balls on ties; per ring of U1 (1 = outermost): ground balls
with a dog-bone of their own / on ties, beside the ground balls per ring of the official LP4X board (docs/wiki/
bga-fanout.md, 官方板：每圈球的出线; the per-ring via counts of the official board are not in the wiki, only ring 1's
4 of 19 ground balls with a ground via beside them, issue 153); the soft power channels' sites holding a via and the
ball on each; per line group the far end's inversions before and after the swap table. Pure Python.
"""
import collections, json, os, sys

BOARD = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
LP4X_GND = {1: 19, 2: 14, 3: 44, 4: 8, 5: 9, 6: 22, 7: 16, 8: 14, 9: 10, 10: 16}     # rings 11-14 together: 37


def main(argv):
    ap = argv[0] if argv else os.path.join(BOARD, "core", "fan_assign.json")
    gp = argv[1] if len(argv) > 1 else os.path.join(os.path.dirname(ap), "fan_geom.json")
    A = json.load(open(ap, encoding="utf-8"))["bga"]
    G = json.load(open(gp, encoding="utf-8"))["bga"] if os.path.exists(gp) else {}
    print("per BGA: track ends per layer | vias | shared vias | balls on ties | ties drawn (+ left out)")
    for ref, D in A.items():
        T = D["totals"]
        g = G.get(ref, {})
        ends = collections.Counter(s["layer"] for s in g.get("stubs", {}).values())
        tied = sum(len(p.get("tied", [])) for p in D.get("planes", {}).values())
        print("  %s: %s | %d | %d | %d | %s" % (ref, " ".join("%s %d" % kv for kv in sorted(ends.items())) or "-",
              T["vias"], T["shared"], tied, "%d (+%d left out)" % (g["ties"]["drawn"], len(g["ties"]["skipped"])) if g else "-"))
    U = A["U1"]
    per = collections.defaultdict(lambda: [0, set(), 0, None])
    for n, b in U["balls"].items():
        if b["kind"] in ("plane", "track"):
            r = per[b["net"]]
            r[0] += 1
            if b.get("via"):
                r[1].add(tuple(b["via"]["site"]))
            if b.get("steps"):
                r[2] += 1
            r[3] = b["kind"]
    print("U1 per supply / ground net: balls | vias | balls per via | on ties | kind")
    for net, (n, v, t, k) in sorted(per.items(), key=lambda kv: (-kv[1][0], kv[0])):
        print("  %-15s %3d | %3d | %.2f | %d | %s" % (net, n, len(v), n / max(1, len(v)), t, k))
    print("U1 ground per ring: balls | own dog-bone | on ties | vias || LP4X ground balls")
    for ring, balls, boned, tied, vias in U.get("planes", {}).get("GND", {}).get("rings", []):
        print("  ring %2d: %3d | %3d | %2d | %3d || %s" % (ring, balls, boned, tied, vias, LP4X_GND.get(ring, "(11-14: 37)" if ring == 11 else "")))
    used = {}
    for ch in U["channels"]:
        for s in ch.get("used", []):
            used[tuple(s)] = "%s-%s" % (ch["from"], ch["to"])
    print("U1 soft channel sites holding a via: %d" % len(used))
    for n, b in sorted(U["balls"].items()):
        if b.get("via") and tuple(b["via"]["site"]) in used:
            print("  %s %s ring %d (%s) site %s %s -> %s" % (used[tuple(b["via"]["site"])], n, b["ring"], b["net"], b["via"]["site"],
                                                          b["via"]["corner"], b.get("layer") or "via"))
    print("line groups: far-end inversions before -> after the swap table")
    for ref, D in A.items():
        for name, g in D.get("groups", {}).items():
            if g.get("inversions") is not None:
                print("  %s %s: %d stubs, %s -> %s" % (ref, name, len(g.get("stubs", [])), g.get("inversions"), g.get("inversions_after")))


if __name__ == "__main__":
    main(sys.argv[1:])
