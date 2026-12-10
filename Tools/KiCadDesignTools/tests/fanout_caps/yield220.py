"""Issue 220 (B), the joint yield check by hand (needs numpy and scipy: check.py runs it in the solver's Python): a
yielding block 3.0 x 0.8 mm (x -1.5 .. 1.5, y -0.4 .. 0.4) with its net's via sites at both ends (x -1.2 and 1.2);
the core (YIELD_WIDTH 0.35 wide) is 0.45 high. A pad of another net biting 0.17 into it from the north, and one from
the south at the same x: each alone leaves the two vias one piece, together they cut it (caps.YieldBlock.gone /
joined, as _yield_pairs judges two candidates); the south one moved 1 mm east does not meet the north one's bite
(no pair offered) and leaves it whole. Prints one JSON line."""
import json

from Tools.KiCadDesignTools.planning.fanout import caps

CLR, VIA_R = 0.09, 0.15


def main():
    poly = [(-1.5, -0.4), (1.5, -0.4), (1.5, 0.4), (-1.5, 0.4)]
    pb = {"polys": [poly]}
    yb = caps.YieldBlock("VA", pb, [(-1.2, 0.0), (1.2, 0.0)], VIA_R, CLR)
    # a 0.30 x 0.30 pad whose edge stands `bite` inside the block's edge, at x
    pad = lambda x, north, bite: ("box", caps.Box((x, (0.4 + 0.15 - bite) * (-1 if north else 1)), (1.0, 0.0), (0.0, 1.0), 0.15, 0.15))
    n, s, far = pad(0.0, True, 0.17), pad(0.0, False, 0.17), pad(1.0 - 0.0, False, 0.17)
    out = {}
    g = {k: yb.gone([v]) for k, v in (("n", n), ("s", s), ("far", far))}
    out["need"] = len(yb.need)
    out["alone"] = {k: (None if v is None else yb.joined(v[0])) for k, v in g.items()}
    out["meet_ns"] = bool(g["n"] and g["s"] and (g["n"][1] & g["s"][0]).any())
    out["together_ns"] = yb.joined(g["n"][0] | g["s"][0]) if g["n"] and g["s"] else None
    out["meet_nfar"] = bool(g["n"] and g["far"] and (g["n"][1] & g["far"][0]).any())
    out["together_nfar"] = yb.joined(g["n"][0] | g["far"][0]) if g["n"] and g["far"] else None
    out["judge_ns"] = yb.judge([n, s])[0]
    print(json.dumps(out))


if __name__ == "__main__":
    main()
