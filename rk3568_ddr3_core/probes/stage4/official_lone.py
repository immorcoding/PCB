"""Stage 4 (issue 99): the SoC pairs' lone lengths on Rockchip's official boards by the fan-out check's own method.

The check (planning.fanout.check, issue 160) takes each track of a pair as one polyline from its ball to its track end
and calls geometry.lone(p, n, BEND_TOL * pitch, step=0.005): a track runs alone up to the first point after which every
sampled point of it stays within 1.1 pitches of the other track, to its end. Here the same steps (geometry._along,
geometry._pt_seg, the same limit and sampling) on the official boards' L1 copper, in our SoC frame (the comparison's
normalised dumps, ball by ball fitted).

Where the track "ends": our track ends stand 0.5 mm outside the rule area (half side 10.5), i.e. on the square
+-11.0 round the SoC centre, and our pairs meet that square square-on. Each official track is cut where it crosses
that square; it is measured against its partner's L1 run continued past the square (to the square +-12.0, or as far
as it goes on L1), so that a pair crossing the square at 45 degrees (cut ends a diagonal apart) is not counted apart
for the cut alone. The pitch is the official pair's own (0.249) and ours (0.2516) for comparison.

Usage: python rk3568_ddr3_core/probes/stage4/official_lone.py <dump_n.json> [...]   (from the repository root)"""
import json, math, os, sys

sys.path.insert(0, os.getcwd())
from Tools.KiCadDesignTools.planning.fanout import data, geometry

PAIRS = [("DDR_DQS0", "G1", "G2"), ("DDR_DQS1", "L2", "L1"), ("DDR_DQS2", "A11", "B11"), ("DDR_DQS3", "B15", "A15"),
         ("DDR_CK", "B4", "A4")]          # our P ball, N ball (nets_u1.csv); the official nets are those of the balls
END = 11.0                                # our track ends: the rule area's half side 10.5 + stub 0.5
EXT = (12.0, 11.75, 11.5, 11.25, 11.1)    # the partner's run continued to the first of these squares it reaches
PITCHES = (0.249, 0.2516)
STEP = 0.005                              # the check's sampling


def key(p):
    return (round(p[0], 3), round(p[1], 3))


def chain(d, ball, end):
    """The ball's net's L1 polyline from the pad centre to where it first crosses the +-end square (the shortest
    such path over the L1 tracks), or None."""
    b = d["balls"][ball]
    start = tuple(b["at"])
    adj = {}
    for t in d["tracks"]:
        if t["net"] == b["net"] and t["layer"] == "L1":
            a, c = tuple(t["s"]), tuple(t["e"])
            adj.setdefault(key(a), []).append(c)
            adj.setdefault(key(c), []).append(a)
    best = None
    stack = [([start], {key(start)})]
    while stack:
        path, seen = stack.pop()
        last = path[-1]
        if max(abs(last[0]), abs(last[1])) > end:
            a = path[-2]
            t = 1.0
            for k in (0, 1):
                for lim in (-end, end):
                    if (a[k] - lim) * (last[k] - lim) < 0:
                        t = min(t, (lim - a[k]) / (last[k] - a[k]))
            cut = path[:-1] + [(a[0] + t * (last[0] - a[0]), a[1] + t * (last[1] - a[1]))]
            ln = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(cut, cut[1:]))
            if best is None or ln < best[0]:
                best = (ln, cut)
            continue
        for nx in adj.get(key(last), []):
            if key(nx) not in seen:
                stack.append((path + [nx], seen | {key(nx)}))
    return best[1] if best else None


def alone(p, q, limit):
    """geometry.lone's one direction: how far polyline p runs before every later sample stays within limit of q;
    None when p's end is not within limit of q."""
    segs = list(zip(q, q[1:]))
    pts = geometry._along(p, STEP)
    far = None
    for k, (x, _) in enumerate(pts):
        if min(geometry._pt_seg(x, a, b) for a, b in segs) > limit + 1e-9:
            far = k
    if far == len(pts) - 1:
        return None
    return pts[0 if far is None else far + 1][1]


def main():
    print("lone lengths: geometry.lone's steps (limit %g x pitch, sampling %g mm), each track cut at the square +-%g, "
          "its partner continued past it" % (data.BEND_TOL, STEP, END))
    for f in sys.argv[1:]:
        d = json.load(open(f, encoding="utf-8"))
        print("== %s" % os.path.basename(f))
        worst = {p: [] for p in PITCHES}
        for base, bp, bn in PAIRS:
            cut = {b: chain(d, b, END) for b in (bp, bn)}
            ext = {}
            for b in (bp, bn):
                ext[b] = next((c for c in (chain(d, b, e) for e in EXT) if c), cut[b])
            nets = "%s / %s" % (d["balls"][bp]["net"], d["balls"][bn]["net"])
            if not cut[bp] or not cut[bn]:
                print("  %-9s %s / %s (%s): no L1 run out to the square +-%g" % (base, bp, bn, nets, END))
                continue
            ends = math.hypot(cut[bp][-1][0] - cut[bn][-1][0], cut[bp][-1][1] - cut[bn][-1][1])
            row = []
            for pitch in PITCHES:
                lim = data.BEND_TOL * pitch
                a, b = alone(cut[bp], ext[bn], lim), alone(cut[bn], ext[bp], lim)
                if a is None or b is None:
                    row.append("pitch %.4f: not together at the square" % pitch)
                else:
                    worst[pitch].append(max(a, b))
                    row.append("pitch %.4f: %.3f / %.3f" % (pitch, a, b))
            print("  %-9s %s / %s (%s): cut ends %.3f apart; %s" % (base, bp, bn, nets, ends, "; ".join(row)))
        for pitch, w in worst.items():
            print("  pitch %.4f: longest alone %s over %d pairs" % (pitch, "%.3f" % max(w) if w else "-", len(w)))


if __name__ == "__main__":
    main()
