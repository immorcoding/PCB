"""Stage 4 (issue 99; #59's three risks, OPEN.md #53): the tee via band re-estimated from the fan-out's real track
ends. An estimate, not planning/tee_plan (which does not exist yet): the band is #59's default layout B (two rows
1.12 mm apart about the axis, 1.00 mm within a row, so 0.50 mm per signal via along the axis, ground vias on the
axis; the CK pair first, at the SoC end, across the axis 0.70 apart). Lengths are octilinear (45 / 90 degree)
distances between points, no detours, plus the fan-out's own copper inside the rule areas. Three conventions (issue
99 review): (0) the leads only (the first estimate: pad or via to track end); (1) the leads and the dog-bones (pad to
via, on the DRAMs 0.566 mm, the reviewer found them left out); (2) as (1) plus the via barrels by the height of the
layers each joins (DESIGN 6: KiCad's convention, core.stackup.via_height): a branch has the DRAM's via L4-L1, the
tee via belongs to the trunk (both branches leave it on L4), a trunk has the tee via from its layer to L4 and, on L6,
the SoC's via L1-L6. Block mm (the SoC centre at (0, 0)).

    python rk3568_ddr3_core/probes/stage4/tee_risks.py [<fan_geom.json>] [--axis-x X] [--start-y Y] [--conv 0|1|2]

The axis (#59): from beyond the SoC's A1 corner north through the gap between the DRAMs' corners (x = --axis-x,
default -13.0, the middle of where two rows of 0.40 vias keep 0.15 from both DDR rule areas), then 45 degrees
towards the equal-length centre (-17.79, -21.16). Reports: the mouth (DRAM body corners and rule-area corners), the
trunks of each layer that must pass it and the width they need (0.45 per trunk outside the areas, #59, plus the band
1.52); per net the trunk, the two branches and their natural difference, for two orders along the band: (1) by how
close the trunk's track end is to the band's start (the order the trunks reach it), (2) the order that minimises the
largest natural difference (assignment); the band's extent against the outline and the margin rule (#60 2).
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.dirname(BOARD))
from Tools.KiCadDesignTools.core import stackup as _stackup          # noqa: E402

_S = _stackup.load("JLC06161H-3313E")
CU = {"L1": "F.Cu", "L4": "In3.Cu", "L6": "B.Cu"}
BARREL = lambda a, b: _S.via_height(CU[a], CU[b]) if a != b else 0.0
C = (-17.79, -21.16)
TEE = ["DDR_A%d" % i for i in range(15)] + ["DDR_BA0", "DDR_BA1", "DDR_BA2", "DDR_RASN", "DDR_CASN", "DDR_WEN", "DDR_CKE",
                                            "DDR_CS0N", "DDR_ODT0", "DDR_RESETN", "DDR_CK_P", "DDR_CK_N"]
PITCH = 0.50                      # along the axis per signal via (layout B: 1.00 within a row, two rows staggered)
ROW = 0.56                        # each row's offset from the axis (rows 1.12 apart)
VIA_R = 0.20
LANE = 0.45                       # a trunk outside the areas: 0.15 track + 0.30 gap (#59)
BAND_W = 1.52                     # two rows 1.12 apart + one via (#59 B)
SOC_AREA = 10.5
A_AREA = (-24.475, -14.92, -14.475, 1.08)
B_AREA = (-11.55, -24.475, 4.45, -14.475)
A_BODY = (-23.475, -13.92, -15.475, 0.08)
B_BODY = (-10.55, -23.475, 3.45, -15.475)
OUTLINE = (-26.475, -26.475, 17.0, 17.0)


def octo(a, b):
    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
    return max(dx, dy) + (math.sqrt(2) - 1) * min(dx, dy)


def plen(pts):
    return sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))


def axis_points(n, x0, y0):
    """n via positions along the axis from (x0, y0): north to the 45 degree line through C, then towards C."""
    y1 = x0 - (C[0] - C[1])                     # where x - y = C.x - C.y meets x = x0
    out = []
    s = 0.0
    for k in range(n):
        if y0 - s >= y1:
            p, d = (x0, y0 - s), (0.0, -1.0)
        else:
            t = s - (y0 - y1)
            p, d = (x0 - t / math.sqrt(2), y1 - t / math.sqrt(2)), (-1 / math.sqrt(2), -1 / math.sqrt(2))
        side = 1 if k % 2 == 0 else -1          # alternate rows
        nx, ny = -d[1], d[0]
        out.append((p[0] + side * ROW * nx, p[1] + side * ROW * ny))
        s += PITCH
    return out


def main(argv):
    geom = argv[0] if argv and not argv[0].startswith("--") else os.path.join(BOARD, "core", "fan_geom.json")
    opt = lambda k, d: float(argv[argv.index(k) + 1]) if k in argv else d
    x0, y0 = opt("--axis-x", -13.0), opt("--start-y", -11.05)
    G = json.load(open(geom, encoding="utf-8"))["bga"]
    ends, lead, bone = {}, {}, {}
    for ref in ("U1", "U2", "U3"):
        D = G[ref]
        cx, cy = D["centre"]
        for ball, s in D["stubs"].items():
            if s["net"] in TEE:
                ends[ref, s["net"]] = ((s["pos"][0] + cx, s["pos"][1] + cy), s["layer"], s["side"])
        for t in D["tracks"]:
            if t["role"] == "lead" and t["net"] in TEE:
                lead[ref, t["net"]] = lead.get((ref, t["net"]), 0.0) + plen(t["pts"])
            if t["role"] == "bone" and t["net"] in TEE:
                bone[ref, t["net"]] = bone.get((ref, t["net"]), 0.0) + plen(t["pts"])
    miss = [(r, n) for r in ("U1", "U2", "U3") for n in TEE if (r, n) not in ends]
    if miss:
        print("track ends missing (left out of the estimate): %s" % ", ".join("%s %s" % m for m in miss))
        gone = {n for _, n in miss}
        TEE[:] = [n for n in TEE if n not in gone]
    # the mouth
    body = math.dist((A_BODY[2], A_BODY[1]), (B_BODY[0], B_BODY[3]))
    area = math.dist((A_AREA[2], A_AREA[1]), (B_AREA[0], B_AREA[3]))
    print("mouth: DRAM body corners %.3f mm apart (#59 had 4.54 with 9 x 14 bodies), rule-area corners %.3f" % (body, area))
    lo, hi = A_AREA[2] + 0.15 + VIA_R + ROW, B_AREA[0] - 0.15 - VIA_R - ROW
    print("axis x where both rows keep 0.15 from both DDR rule areas: %.3f .. %.3f (used %.3f)" % (lo, hi, x0))
    # CK pair first (across the axis), then the other 25
    slots = axis_points(len(TEE) - 1, x0, y0)
    ck = slots[0]
    d = (0.0, -1.0)
    ck_pts = {"DDR_CK_P": (x0 - 0.35, ck[1]), "DDR_CK_N": (x0 + 0.35, ck[1])}
    others = [n for n in TEE if not n.startswith("DDR_CK_")]
    rest = slots[1:]
    mouth_y = A_AREA[1]                        # the north edge of DRAM A's rule area: the trunks pass beside the band here

    def extra(ref, n, conv):
        """The fan-out's copper of net n at part ref besides the lead, by convention conv."""
        if conv == 0:
            return 0.0
        e = bone.get((ref, n), 0.0)
        if conv == 2:
            L = ends[ref, n][1]
            if ref == "U1":
                e += BARREL(L, "L4") + BARREL("L1", L)          # the tee via to L4; on L6 the SoC's via L1-L6
            else:
                e += BARREL("L1", L)                            # the DRAM's via L1-L4
        return e

    def measure(order, conv=1):
        pos = dict(ck_pts)
        pos.update({n: p for n, p in zip(order, rest)})
        rows = {}
        for n in TEE:
            v = pos[n]
            trunk = octo(ends["U1", n][0], v) + lead["U1", n] + extra("U1", n, conv)
            ba = octo(v, ends["U2", n][0]) + lead["U2", n] + extra("U2", n, conv)
            bb = octo(v, ends["U3", n][0]) + lead["U3", n] + extra("U3", n, conv)
            rows[n] = (trunk, ba, bb, abs(ba - bb), v)
        return rows

    start = (x0, y0)
    by_reach = sorted(others, key=lambda n: octo(ends["U1", n][0], start))
    conv = int(opt("--conv", 1))
    print("convention %d: %s" % (conv, ("the leads only", "the leads and the dog-bones",
                                        "the leads, the dog-bones and the via barrels")[conv]))
    print("dog-bones of the T nets: U1 %s; U2 %s; U3 %s mm" % tuple(
        ", ".join(sorted({"%.3f" % bone[r, n] for n in TEE if (r, n) in bone})) or "-" for r in ("U1", "U2", "U3")))
    print("via barrels: L1-L4 %.4f, L4-L6 %.4f, L1-L6 %.4f mm" % (BARREL("L1", "L4"), BARREL("L4", "L6"), BARREL("L1", "L6")))
    r1 = measure(by_reach, conv)
    # the order that minimises the largest natural difference: bottleneck assignment by bisection on the limit
    try:
        from scipy.optimize import linear_sum_assignment
        import numpy as np
        cost = np.zeros((len(others), len(rest)))
        for i, n in enumerate(others):
            for j, v in enumerate(rest):
                cost[i, j] = abs((octo(v, ends["U2", n][0]) + lead["U2", n]) - (octo(v, ends["U3", n][0]) + lead["U3", n]))
        lo_, hi_ = 0.0, float(cost.max())
        best = None
        for _ in range(40):
            mid = (lo_ + hi_) / 2
            c2 = np.where(cost <= mid, cost, 1e6)
            ri, ci = linear_sum_assignment(c2)
            if c2[ri, ci].max() < 1e6:
                hi_, best = mid, (ri, ci)
            else:
                lo_ = mid
        order2 = [None] * len(rest)
        for i, j in zip(*best):
            order2[j] = others[i]
        r2 = measure(order2, conv)
    except ImportError:
        r2 = None
    for title, rows in (("(1) order by reach", r1), ("(2) order minimising the largest difference", r2)):
        if rows is None:
            continue
        diffs = sorted(r[3] for r in rows.values())
        br = [max(r[1], r[2]) for r in rows.values()]
        print("%s: natural difference median %.2f, max %.2f mm; branches longest %.2f mm (limit 15.24), over the limit %d; "
              "trunks %.1f .. %.1f mm" % (title, diffs[len(diffs) // 2], diffs[-1], max(br), sum(1 for b in br if b > 15.24),
                                         min(r[0] for r in rows.values()), max(r[0] for r in rows.values())))
        over = sorted(((max(rows[n][1], rows[n][2]), n) for n in TEE if max(rows[n][1], rows[n][2]) > 15.24), reverse=True)
        print("    over 15.24: %s" % (", ".join("%s %.2f" % (n[4:], b) for b, n in over) or "none"))
        for n in TEE:
            t, a, b, dd, v = rows[n]
            print("    %-11s trunk %s %5.2f  branch A %5.2f  B %5.2f  diff %4.2f  via (%.2f, %.2f)" % (
                n, ends["U1", n][1], t, a, b, dd, v[0], v[1]))
        past = [n for n in TEE if rows[n][4][1] < mouth_y]
        per = {L: sum(1 for n in past if ends["U1", n][1] == L) for L in ("L1", "L6")}
        need = {L: per[L] * LANE + BAND_W for L in per}
        print("    vias beyond the mouth (y < %.2f): %d; trunks to pass it L1 %d, L6 %d; width needed L1 %.2f, L6 %.2f mm "
              "against %.2f (bodies) / %.2f (rule areas)" % (mouth_y, len(past), per["L1"], per["L6"], need["L1"], need["L6"], body, area))
    # the band's extent and the outline
    allv = list(ck_pts.values()) + rest
    ext = (min(p[0] for p in allv) - VIA_R, min(p[1] for p in allv) - VIA_R, max(p[0] for p in allv) + VIA_R, max(p[1] for p in allv) + VIA_R)
    print("band: %d signal vias, extent (%.2f, %.2f)-(%.2f, %.2f) (via copper); to the outline west %.2f, north %.2f mm" % (
        len(allv), *ext, ext[0] - OUTLINE[0], ext[1] - OUTLINE[1]))
    west = min(A_AREA[0], ext[0]) - 2.0
    north = min(B_AREA[1], ext[1]) - 2.0
    print("margin rule (#60 2: 2 mm beyond the DDR rule areas west and north), with the band counted like a rule area: "
          "west edge %.3f, north edge %.3f (now %.3f, %.3f): grows by %.3f west, %.3f north" % (
              west, north, OUTLINE[0], OUTLINE[1], max(0.0, OUTLINE[0] - west), max(0.0, OUTLINE[1] - north)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
