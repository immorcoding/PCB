"""Issue 229, by hand (in the solver's Python: numpy, scipy): the exact parts model of caps.py and the yielding block
judged piece by piece. Prints one JSON line (check.py `parts229` compares it).

clash   two 0201 (the benchmark's footprint: pads 0.25 x 0.30 at +-0.275, courtyard +-0.545 x +-0.295, so 0.145 round
        the pads), side by side along y, part_gap 0.28, clearance 0.09: their pads 0.27 apart (courtyards overlap
        0.02), 0.29 (courtyards touch: KiCad's DRC calls that overlapping), 0.2905 (0.0005 apart, under CRT_MIN),
        0.292 and 0.40 apart: clash, clash, clash, no, no; end to end along x 0.30 apart: no; a VA stub (0.254 wide)
        whose copper comes 0.05 from the other's GND pad: clash (under the clearance), 0.12: no; two GND stubs into one
        via at 90 degrees: clash, at 180: no (a GND via shared by parts is the official boards' way).
rows    caps.reindex on those parts together (each case 20 mm from the next): two candidates share a clique row or are
        a pair row of their own (caps.conflicts) exactly when they clash.
cover   an 0603's pad (0.8 x 0.9) holds the centres of two via sites one pitch (0.65) apart, and of four (a 2 x 2 block),
        with IN_MARGIN; an 0402's (0.55) holds none.
pieces  a yielding block of two rectangles 1.0 apart, two vias of its net in each: before issue 229 one main piece (the
        other never joined); now each piece joined on its own (yield `judge` True), and a cut through one piece is
        found (False).
"""
import json

from Tools.KiCadDesignTools.planning.fanout import caps

G, CLR = 0.28, 0.09


def part(cx, cy, stub=None, gstub=None, gsite=(0, 0), theta=0):
    """A candidate record as caps.build makes it (the fields the clash uses): an 0201 at (cx, cy) along x."""
    u, v = (1.0, 0.0), (0.0, 1.0)
    r = {"boxes": {"rail": caps.Box((cx - 0.275, cy), u, v, 0.125, 0.15), "gnd": caps.Box((cx + 0.275, cy), u, v, 0.125, 0.15)},
         "crt_box": caps.Box((cx, cy), u, v, 0.545, 0.295), "width": 0.254, "theta": theta,
         "rail": {"path": stub, "site": (9, 9), "net": "VA"}, "gnd": {"path": gstub, "site": gsite, "net": "GND"}}
    r["xb"] = caps._xboxes(r, G, CLR, 0.15)
    r["_dir"] = {k: caps._stub_dir(r, k) for k in ("rail", "gnd") if caps._stub_dir(r, k) is not None}
    return r


def moved(r, dx):
    """The record moved dx in x (boxes, paths, courtyard)."""
    mb = lambda b: caps.Box((b.c[0] + dx, b.c[1]), b.u, b.v, b.hu, b.hv)
    out = dict(r, boxes={k: mb(b) for k, b in r["boxes"].items()}, crt_box=mb(r["crt_box"]),
               xb=[(x0 + dx, y0, x1 + dx, y1) for x0, y0, x1, y1 in r["xb"]], xc=[(t, (x0 + dx, y0, x1 + dx, y1)) for t, (x0, y0, x1, y1) in r["xc"]])
    for k in ("rail", "gnd"):
        out[k] = dict(r[k], path=[(p[0] + dx, p[1]) for p in r[k]["path"]] if r[k]["path"] else None,
                      site=(r[k]["site"][0] + 1000 * int(dx), r[k]["site"][1]))
    return out


class _C:
    pass


def main():
    out = {}
    cases = []
    for name, dx, dy in (("y0.27", 0.0, 0.30 + 0.27), ("y0.29", 0.0, 0.30 + 0.29), ("y0.2905", 0.0, 0.30 + 0.2905),
                         ("y0.292", 0.0, 0.30 + 0.292), ("y0.40", 0.0, 0.30 + 0.40), ("x0.30", 0.80 + 0.30, 0.0)):
        cases.append((name, part(0.0, 0.0), part(dx, dy)))
    for name, gap in (("stub0.05", 0.05), ("stub0.12", 0.12)):
        cases.append((name, part(0.0, 0.0, stub=[(-0.275, 0.0), (-0.275, 1.4)]),           # a VA stub up to y 1.4 (its via), the
                      part(-0.275 - 0.127 - gap - 0.4, 0.8)))              # other part west of it, its GND pad gap from the copper
    for name, (bx, by), path in (("angle90", (3.0, 3.0), [(0.0, 0.5), (0.0, 0.0)]), ("angle180", (3.0, -3.0), [(0.5, 0.0), (0.0, 0.0)])):
        cases.append((name, part(-3.0, 0.0, gstub=[(-0.5, 0.0), (0.0, 0.0)]), part(bx, by, gstub=path)))   # one GND via at (0, 0)
    out["clash"] = {name: caps.clash(a, b, G, CLR) for name, a, b in cases}
    C = _C()
    C.cands, C.part_gap, C.clr = [], G, CLR
    for i, (name, a, b) in enumerate(cases):                 # each case 20 mm from the next
        C.cands += [moved(a, 20 * i), moved(b, 20 * i)]
    caps.reindex(C)
    rows = {}
    for i, (name, a, b) in enumerate(cases):
        rows[name] = bool(set(C.cands[2 * i]["cells"]) & set(C.cands[2 * i + 1]["cells"])) or (2 * i, 2 * i + 1) in caps.conflicts(C)
    out["rows"] = rows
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
