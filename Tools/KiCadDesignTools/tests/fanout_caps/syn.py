"""The synthetic arrays of the back-side capacitor benchmark (check.py): a map of balls written into a temp board folder
(geo.json with `parts`, board.toml, fan.toml). Pitch 0.65, pads 0.30, track / clearance 0.09, via 0.30 / 0.15, hole to
copper 0.2 (the rule area BGA, the array's centre at (20, 30)). Four copper layers, signal L1 (the balls) and L4 (the
capacitors' side, the back). Capacitors: RK_0201 (pads 0.25 x 0.30 at +-0.275, courtyard +-0.545 x +-0.295) and
RK_0402 (pads 0.55 x 0.55 at +-0.45, courtyard +-0.87 x +-0.42), RK_0603 (issue 216: pads 0.8 x 0.9 at +-0.7, courtyard
+-1.25 x +-0.6), parked on the top side far away."""
import json, os

PITCH, PAD, CX, CY = 0.65, 0.30, 20.0, 30.0
FOOT = {"0201": {"pads": [(-0.275, 0.0), (0.275, 0.0)], "size": [0.25, 0.30], "rr": 0.0625, "court": (0.545, 0.295)},
        "0402": {"pads": [(-0.45, 0.0), (0.45, 0.0)], "size": [0.55, 0.55], "rr": 0.1375, "court": (0.87, 0.42)},
        "0603": {"pads": [(-0.7, 0.0), (0.7, 0.0)], "size": [0.8, 0.9], "rr": 0.2, "court": (1.25, 0.6)}}     # issue 216
BOARD = """
[board]
name = "syncaps"
[layers]
roles = ["signal", "ground", "power", "signal"]
[power]
ground = "GND"
nets = ["VA", "VB"]
"""


def part(ref, pkg, n1, n2, x=80.0, y=80.0):
    f = FOOT[pkg]
    a, b = f["court"]
    return {"lib": "syn:RK_%s" % pkg, "side": "F", "pos": [x, y], "rot": 0.0,
            "courtyard": [[a, -b], [a, b], [-a, b], [-a, -b]],
            "pads": [{"num": str(k + 1), "net": n, "pos": list(p), "size": list(f["size"]), "angle": 0.0, "shape": "roundrect",
                      "rr": f["rr"]} for k, (p, n) in enumerate(zip(f["pads"], (n1, n2)))]}


def folder(root, name, rows, fan, parts, board=BOARD, pitch=PITCH):
    """rows: lines of a map, the first word the row letter, then one net per column ("." no ball, "-" a ball without a
    net). parts: {ref: (package, net of pad 1, net of pad 2)}. fan: fan.toml's text (geo = "geo.json" put first).
    pitch: the ball pitch (issue 295: 0.8 for a DRAM-like array)."""
    d = os.path.join(root, name)
    os.makedirs(d)
    lines = [l.split() for l in rows.strip().splitlines()]
    nc, nr = max(len(l) for l in lines) - 1, len(lines)
    pads = []
    for r, cells in enumerate(lines):
        for c, net in enumerate(cells[1:]):
            if net != ".":
                pads.append({"ref": "U1", "num": "%s%d" % (cells[0], c + 1), "net": None if net == "-" else net, "layers": ["L1"],
                             "r": PAD / 2, "pos": [round(CX + (c - (nc - 1) / 2) * pitch, 4), round(CY + (r - (nr - 1) / 2) * pitch, 4)]})
    h = (max(nc, nr) / 2 + 3) * pitch
    geo = {"pads": pads, "rules": {"w_area": 0.09, "clr_area": 0.09, "via_area": [0.30, 0.15], "hole_clr": 0.2, "extend": 0.3,
                                   "min_seg": 0.05, "min_seg_k": 0.555},     # issue 228: 0.05 at 0.09 wide, as before
           "areas": {"BGA": {"rect": [CX - h, CY - h, CX + h, CY + h]}},
           "parts": {ref: part(ref, *spec) for ref, spec in parts.items()}}
    json.dump(geo, open(os.path.join(d, "geo.json"), "w", encoding="utf-8"), indent=0)
    open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(board)
    open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write('geo = "geo.json"\n' + fan)
    return d
