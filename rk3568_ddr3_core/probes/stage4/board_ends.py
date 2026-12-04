"""Stage 4 (issue 99): the DDR track ends as they stand on the board, read from the board file (text, no pcbnew), for
the review's two questions: (1) every differential pair at every BGA: the distance between its two track ends and the
other ends that lie between them; (2) the byte groups' order at both ends: inversions before and after a swap table.

    python rk3568_ddr3_core/probes/stage4/board_ends.py [<board>.kicad_pcb] [--assign <fan_assign.json>]

A track end: an end point of a DDR net's segment that no other segment or via of the net shares and that lies outside
the three rule areas (the fan-out's stubs end 0.5 mm beyond them). Block mm (the SoC centre at (0, 0); the board file
is in page mm, the block at board.toml [core] origin + KiCad's page offset 100).

Pairs: "between" = the other track ends of the same BGA and side whose coordinate along that side lies strictly
between the pair's two (every layer listed, the pair's own layer first). The fan-out check (planning.fanout.check)
judges a pair only by "same layer, same side".

Inversions: the product's convention (planning.fanout.product `_orders`): the SoC's ends of a group clockwise round
the SoC centre, cut at the widest gap; the DRAM's ends of the same nets clockwise round the DRAM, read backwards;
a pair of nets is inverted when the two orders disagree. Two ends of one group at the same point (on two layers) are
in no order: such a pair is not counted either way and is listed. Two layers are otherwise projected onto one: a byte
group ends on one layer right outside the SoC's rule area (bytes 0, 3 come back to L1, bytes 1, 2 go down to L6
through the via array, #53), so the order that counts is the order of the ends in plan view. "After": (a) the swap
table of fan_assign.json (computed by the assignment from its estimated exits) applied to the board's order; (b) the
same rule (each swappable DQ position takes the DQ the DRAM order wants there) applied to the board's own order.
"""
import collections, json, math, os, re, sys

BOARD = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OFF = 100.0 + 26.475
AREAS = {"U1": (-10.5, -10.5, 10.5, 10.5), "U2": (-24.475, -14.92, -14.475, 1.08), "U3": (-11.55, -24.475, 4.45, -14.475)}
CENTRE = {"U1": (0.0, 0.0), "U2": (-19.475, -6.92), "U3": (-3.55, -19.475)}
LAYER = {"F.Cu": "L1", "In3.Cu": "L4", "L4_SIG": "L4", "B.Cu": "L6"}
PAIRS = ["DDR_DQS0", "DDR_DQS1", "DDR_DQS2", "DDR_DQS3", "DDR_CK"]
BYTES = {0: "U2", 1: "U2", 2: "U3", 3: "U3"}


def byte_nets(k):
    return ["DDR_DQ%d" % (8 * k + i) for i in range(8)] + ["DDR_DM%d" % k, "DDR_DQS%d_P" % k, "DDR_DQS%d_N" % k]


def read(path):
    txt = open(path, encoding="utf-8").read()
    segs, vias = [], []
    for m in re.finditer(r"\(segment\s+\(start ([-\d.]+) ([-\d.]+)\)\s+\(end ([-\d.]+) ([-\d.]+)\)\s+\(width [-\d.]+\)\s+"
                         r"\(layer \"([^\"]+)\"\)\s+\(net \"([^\"]+)\"\)", txt):
        x0, y0, x1, y1, lay, net = m.groups()
        segs.append((net, LAYER.get(lay, lay), (float(x0) - OFF, float(y0) - OFF), (float(x1) - OFF, float(y1) - OFF)))
    for m in re.finditer(r"\(via\s+(?:\(type [a-z_]+\)\s+)?\(at ([-\d.]+) ([-\d.]+)\)[\s\S]*?\(net \"([^\"]+)\"\)", txt):
        vias.append((m.group(3), (float(m.group(1)) - OFF, float(m.group(2)) - OFF)))
    return segs, vias


def side_of(ref, p):
    x0, y0, x1, y1 = AREAS[ref]
    return "W" if p[0] < x0 else "E" if p[0] > x1 else "N" if p[1] < y0 else "S" if p[1] > y1 else None


def ends(segs, vias):
    key = lambda p: (round(p[0], 4), round(p[1], 4))
    deg = collections.Counter()
    for net, lay, a, b in segs:
        deg[net, key(a)] += 1
        deg[net, key(b)] += 1
    via_at = {(net, key(p)) for net, p in vias}
    out = []
    for net, lay, a, b in segs:
        if not net.startswith("DDR_"):
            continue
        for p in (a, b):
            if deg[net, key(p)] == 1 and (net, key(p)) not in via_at and not any(
                    x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for x0, y0, x1, y1 in AREAS.values()):
                ref = min(AREAS, key=lambda r: max(AREAS[r][0] - p[0], p[0] - AREAS[r][2], AREAS[r][1] - p[1], p[1] - AREAS[r][3]))
                out.append({"ref": ref, "net": net, "layer": lay, "pos": (round(p[0], 4), round(p[1], 4)), "side": side_of(ref, p)})
    return out


def along(e):
    return e["pos"][0] if e["side"] in ("N", "S") else e["pos"][1]


def clockwise(items, centre):
    """items [(net, pos)] round `centre` clockwise from north, cut at the widest gap (product._clockwise); ties kept."""
    ang = lambda p: math.atan2(p[0] - centre[0], -(p[1] - centre[1])) % (2 * math.pi)
    key = sorted(items, key=lambda s: (ang(s[1]), s[0]))
    a = [ang(s[1]) for s in key]
    gaps = [((a[(i + 1) % len(a)] - a[i]) % (2 * math.pi), i) for i in range(len(a))]
    cut = max(gaps, key=lambda g: (g[0], -g[1]))[1] + 1
    return key[cut:] + key[:cut]


def count(order, pos, wanted):
    """Inversions of `order` (nets) against `wanted`; pairs at the same point are not counted (returned apart)."""
    rank = {n: i for i, n in enumerate(wanted)}
    inv, tied = 0, []
    for i in range(len(order)):
        for j in range(i + 1, len(order)):
            a, b = order[i], order[j]
            if pos[a] == pos[b]:
                tied.append((a, b))
            elif rank[a] > rank[b]:
                inv += 1
    return inv, tied


def main(argv):
    path = argv[0] if argv and not argv[0].startswith("--") else os.path.join(BOARD, "rk3568_ddr3_core.kicad_pcb")
    ap = argv[argv.index("--assign") + 1] if "--assign" in argv else os.path.join(BOARD, "core", "fan_assign.json")
    segs, vias = read(path)
    E = ends(segs, vias)
    by = collections.defaultdict(list)
    for e in E:
        by[e["ref"], e["net"]].append(e)
    print("track ends read from %s: %d (DDR nets)" % (os.path.basename(path), len(E)))
    many = [(k, len(v)) for k, v in by.items() if len(v) != 1]
    if many:
        print("  nets with more than one end at a part: %s" % many)
    print("\n(1) differential pairs: distance between the two track ends, and the ends between them (same part, same side)")
    for ref in ("U1", "U2", "U3"):
        for base in PAIRS:
            p, n = by.get((ref, base + "_P")), by.get((ref, base + "_N"))
            if not p or not n:
                continue
            p, n = p[0], n[0]
            d = math.dist(p["pos"], n["pos"])
            same = p["layer"] == n["layer"] and p["side"] == n["side"]
            lo, hi = sorted((along(p), along(n)))
            mid = sorted((e for e in E if e["ref"] == ref and e["side"] == p["side"] and e["net"] not in (p["net"], n["net"])
                          and lo < along(e) < hi), key=along) if p["side"] == n["side"] else []
            on = [e for e in mid if e["layer"] == p["layer"]]
            off = [e for e in mid if e["layer"] != p["layer"]]
            print("  %s %-8s %s %s / %s %s: %.3f mm apart; between on %s: %s; on other layers: %s" % (
                ref, base, p["layer"], p["side"], n["layer"], n["side"], d, p["layer"],
                ", ".join(e["net"][4:] for e in on) or "-", ", ".join("%s (%s)" % (e["net"][4:], e["layer"]) for e in off) or "-"))
            if not same:
                print("      (the two ends are not on one layer and side)")
    plan = json.load(open(ap, encoding="utf-8"))["bga"] if os.path.exists(ap) else {}
    print("\n(2) byte groups: inversions SoC end against DRAM end (board track ends)")
    for k in range(4):
        nets = byte_nets(k)
        far = BYTES[k]
        soc = [(n, by[("U1", n)][0]["pos"]) for n in nets if ("U1", n) in by]
        dram = [(n, by[(far, n)][0]["pos"]) for n in nets if (far, n) in by]
        order = [n for n, _ in clockwise(soc, CENTRE["U1"])]
        wanted = [n for n, _ in clockwise(dram, CENTRE[far])][::-1]
        pos = dict(soc)
        inv, tied = count(order, pos, wanted)
        rank = {n: i for i, n in enumerate(wanted)}
        # (a) the assignment's swap table: ball -> the net it takes (at the SoC)
        g = (plan.get("U1", {}).get("groups", {}) or {}).get("u1_byte%d" % k, {})
        ball_of = {d["net"]: b for b, d in plan.get("U1", {}).get("balls", {}).items() if d.get("net")}
        takes = {s["ball"]: s["takes"] for s in g.get("swaps", [])}
        new_a = [takes.get(ball_of.get(n), n) for n in order]
        pos_a = {new_a[i]: pos[order[i]] for i in range(len(order))}
        inv_a, _ = count(new_a, pos_a, wanted)
        # (b) the same rule on the board's own order
        movable = [i for i, n in enumerate(order) if re.fullmatch(r"DDR_DQ\d+", n)]
        new_b = list(order)
        for i, n in zip(movable, sorted((order[i] for i in movable), key=rank.get)):
            new_b[i] = n
        pos_b = {new_b[i]: pos[order[i]] for i in range(len(order))}
        inv_b, _ = count(new_b, pos_b, wanted)
        print("  byte %d (U1 - %s): %d ends at the SoC, %d at the DRAM; inversions %d; after the assignment's swap table %d; "
              "after the same rule on the board's order %d" % (k, far, len(soc), len(dram), inv, inv_a, inv_b))
        print("      SoC clockwise: %s" % " ".join("%s(%s)" % (n[4:], by[("U1", n)][0]["layer"]) for n in order))
        print("      DRAM wanted:   %s" % " ".join(n[4:] for n in wanted))
        if tied:
            print("      at one point on two layers (not counted): %s" % ", ".join(
                "%s(%s) / %s(%s) at %s" % (a[4:], by[("U1", a)][0]["layer"], b[4:], by[("U1", b)][0]["layer"], pos[a]) for a, b in tied))
        sw = ["%s -> %s" % (order[i][4:], new_b[i][4:]) for i in range(len(order)) if new_b[i] != order[i]]
        print("      swaps by the board's order: %s" % (", ".join(sw) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
