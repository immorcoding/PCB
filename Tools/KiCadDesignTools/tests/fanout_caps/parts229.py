"""Issue 229, by hand (in the solver's Python: numpy, scipy): the exact parts model of caps.py and the yielding block
judged piece by piece. Prints one JSON line (check.py `parts229` compares it).

clash   two 0201 (the benchmark's footprint: pads 0.25 x 0.30 at +-0.275, courtyard +-0.545 x +-0.295, so 0.145 round
        the pads), side by side along y, part_gap 0.28: their pads 0.27 apart (courtyards overlap 0.02, thinner than the
        points' step 0.05), 0.29 (courtyards touch: KiCad's DRC calls that overlapping), 0.2905 (0.0005 apart, under
        CRT_MIN), 0.292 and 0.40 apart; end to end along x 0.30; one with a stub of 0.254 whose copper comes 0.20 from
        the other's pad (less than part_gap). Each: clash (caps.clash) and a common point (Points.region): exact
        together means "clash" = "a common point or in caps.clashes".
cover   an 0603's pad (0.8 x 0.9) holds the centres of two via sites one pitch (0.65) apart, and of four (a 2 x 2 block),
        with IN_MARGIN; an 0402's (0.55) holds none.
pieces  a yielding block of two rectangles 1.0 apart, two vias of its net in each: before issue 229 one main piece (the
        other never joined); now each piece joined on its own (yield `judge` True), and a cut through one piece is
        found (False).
"""
import json, math

from Tools.KiCadDesignTools.planning.fanout import caps


def part(cx, cy, theta=0.0, stub=None, g=0.28):
    """A candidate record as caps.build makes it (the fields the clash uses): an 0201 at (cx, cy) along x."""
    u, v = (1.0, 0.0), (0.0, 1.0)
    rp = caps.Box((cx - 0.275, cy), u, v, 0.125, 0.15)
    gp = caps.Box((cx + 0.275, cy), u, v, 0.125, 0.15)
    r = {"boxes": {"rail": rp, "gnd": gp}, "crt_box": caps.Box((cx, cy), u, v, 0.545, 0.295), "width": 0.254,
         "rail": {"path": stub, "site": None, "net": "VA"}, "gnd": {"path": None, "site": (0, 0), "net": "GND"}}
    return r


class _B:
    ncol, nrow, px, py = 8, 8, 0.65, 0.65


def main():
    out = {}
    g = 0.28
    P = caps.Points(_B())
    res = {}
    for name, dy, dx in (("y0.27", 0.30 + 0.27, 0.0), ("y0.29", 0.30 + 0.29, 0.0), ("y0.2905", 0.30 + 0.2905, 0.0),
                         ("y0.292", 0.30 + 0.292, 0.0), ("y0.40", 0.30 + 0.40, 0.0), ("x0.30", 0.0, 0.80 + 0.30)):
        a, b = part(0.0, 0.0), part(dx, dy)
        pa, pb = set(P.region(caps._pieces(a, g))), set(P.region(caps._pieces(b, g)))
        res[name] = {"clash": caps.clash(a, b, g), "point": bool(pa & pb)}
    a = part(0.0, 0.0, stub=[(-0.275, 0.0), (-0.275, 0.45)])        # a stub up from the rail pad, 0.254 wide
    b = part(0.0, 0.45 + 0.127 + 0.20 + 0.15)                       # the other's rail pad 0.20 above the stub's copper
    res["stub0.20"] = {"clash": caps.clash(a, b, g), "point": bool(set(P.region(caps._pieces(a, g))) & set(P.region(caps._pieces(b, g))))}
    out["clash"] = res
    own = lambda hu, hv: caps.Box((0.0, 0.0), (1.0, 0.0), (0.0, 1.0), hu, hv)
    cov = {}
    for name, (hu, hv) in (("0603", (0.4, 0.45)), ("0402", (0.275, 0.275))):
        two = all(own(hu, hv).inside((x - 0.325, 0.0), -caps.IN_MARGIN) for x in (0.0, 0.65))
        four = all(own(hu, hv).inside((x - 0.325, y - 0.325), -caps.IN_MARGIN) for x in (0.0, 0.65) for y in (0.0, 0.65))
        cov[name] = [two, four]
    out["cover"] = cov
    pb = {"polys": [[(0.0, 0.0), (1.0, 0.0), (1.0, 0.6), (0.0, 0.6)], [(2.0, 0.0), (3.0, 0.0), (3.0, 0.6), (2.0, 0.6)]]}
    sites = [(0.2, 0.3), (0.8, 0.3), (2.2, 0.3), (2.8, 0.3)]
    yb = caps.YieldBlock("VA", pb, sites, 0.15, 0.09)
    whole, _ = yb.judge([], (), sites)
    cut, _ = yb.judge([("seg", (2.5, -0.5), (2.5, 1.1), 0.1)], (), sites)
    out["pieces"] = {"pieces": int(yb.npieces), "need": len(yb.need), "joined": bool(whole), "cut": bool(cut)}
    print(json.dumps(out, sort_keys=True))


if __name__ == "__main__":
    main()
