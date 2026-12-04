"""Stage 3 (issue 98): numbers behind the reserved zones of DESIGN.md section 5 (a trial script, not a tool).

    python -I rk3568_ddr3_core/probes/stage3/zones.py rk3568_ddr3_core

Block mm (SoC centre (0, 0), x east, y south). Ball positions are read from the placed board file (text: each
footprint's position and rotation, its pads' local positions), never turned in the head (LAY-7). Prints
  - the balls the DDR auxiliary parts serve (ZQ, VREF, RESET on both DRAMs; RZQ and VREFOUT on the SoC);
  - for the SoC-side R3 (RZQ, H7) and C25 / C26 (VREFOUT, P8): free spots for an RK_0402 on the back, nearest the
    ball, whose courtyard overlaps none of the 57 back-side capacitors at their official positions
    (lib/soc_decap_official.csv) nor each other;
  - per supply rail with "close" capacitors: its balls' centroid, nearest free SoC side (east / south: west and north
    are the DRAMs'), and the courtyard area the zones must hold."""
import csv, math, os, re, sys

BD = sys.argv[1]
OX = OY = 100.0
pcb = open(os.path.join(BD, "rk3568_ddr3_core.kicad_pcb"), encoding="utf-8").read()
core = re.search(r'\[core\]\s*origin = \[([-\d.]+), ([-\d.]+)\]', open(os.path.join(BD, "board.toml"), encoding="utf-8").read())
CX, CY = float(core.group(1)), float(core.group(2))


def part(ref):
    for blk in re.split(r'\n\t\(footprint "', pcb)[1:]:
        if re.search(r'\(property "Reference" "%s"' % ref, blk):
            m = re.search(r'^[^\n]*\n\t\t\(layer "[^"]+"\)\n(?:.*\n)*?\t\t\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', blk)
            x, y, r = float(m.group(1)), float(m.group(2)), float(m.group(3) or 0)
            pads = {p: (float(a), float(b)) for p, a, b in re.findall(r'\(pad "([^"]+)" smd \w+\s*\(at ([-\d.]+) ([-\d.]+)', blk)}
            return x, y, r, pads
    raise SystemExit("no " + ref)


def ball(ref, name):
    """block mm of a top-side part's pad: KiCad turns a footprint by r counter-clockwise on screen (y down)."""
    x, y, r, pads = part(ref)
    px, py = pads[name]
    c, s = math.cos(math.radians(r)), math.sin(math.radians(r))
    return (round(x + px * c + py * s - OX - CX, 4), round(y - px * s + py * c - OY - CY, 4))


print("DDR auxiliary balls (block mm):")
for ref, names in (("U2", ("L8", "M8", "H1", "T2")), ("U3", ("L8", "M8", "H1", "T2")), ("U1", ("H7", "P8"))):
    print("  %s %s" % (ref, "  ".join("%s %s" % (n, ball(ref, n)) for n in names)))

# ---- free spots under the SoC for R3, C25, C26 (RK_0402 courtyard 1.75 x 0.85)
crt = {"0201": (1.10, 0.60), "0402": (1.75, 0.85), "0603": (2.50, 1.20)}
rects = []
for r in csv.DictReader(open(os.path.join(BD, "lib", "soc_decap_official.csv"), encoding="utf-8")):
    w, h = crt[r["package"]]
    a = math.radians(float(r["rot_bottom"]))
    u = (abs(math.cos(a)), abs(math.sin(a)))
    if abs(u[0] - u[1]) < 1e-6:                     # 45 deg: its bounding box (conservative)
        e = (w + h) / 2 / math.sqrt(2)
        hx = hy = e
    else:
        hx, hy = (w / 2, h / 2) if u[0] > u[1] else (h / 2, w / 2)
    rects.append((float(r["x"]) - hx, float(r["y"]) - hy, float(r["x"]) + hx, float(r["y"]) + hy, r["ref"]))
free = lambda R: all(R[2] <= q[0] or R[0] >= q[2] or R[3] <= q[1] or R[1] >= q[3] for q in rects)


def spot(b, taken):
    best = None
    for i in range(-80, 81):
        for j in range(-80, 81):
            x, y = b[0] + i * 0.025, b[1] + j * 0.025
            for rot, (hx, hy) in ((0, (0.875, 0.425)), (90, (0.425, 0.875))):
                R = (x - hx, y - hy, x + hx, y + hy)
                if free(R) and all(R[2] <= q[0] or R[0] >= q[2] or R[3] <= q[1] or R[1] >= q[3] for q in taken):
                    d = math.hypot(x - b[0], y - b[1])
                    if best is None or d < best[0]:
                        best = (d, x, y, rot, R)
    return best


taken = []
print("free RK_0402 spots on the back (courtyards clear of the 57 at their official positions and of each other):")
for ref, bn in (("R3", "H7"), ("C25", "P8"), ("C26", "P8")):
    b = ball("U1", bn)
    s = spot(b, taken)
    if s is None:
        print("  %s at %s: none within 2 mm" % (ref, bn))
        continue
    taken.append(s[4][:4] + (ref,))
    print("  %-3s (%s %s): centre (%.3f, %.3f) rot %d, %.3f mm from the ball centre" % (ref, bn, b, s[1], s[2], s[3], s[0]))

# ---- close capacitors per rail
nets = {r["ball"]: r["net"] for r in csv.DictReader(open(os.path.join(BD, "nets_u1.csv"), encoding="utf-8"))}
ROWS = "A B C D E F G H J K L M N P R T U V W Y AA AB AC AD AE AF AG AH".split()
pos = lambda n: ((int(re.sub(r"^[A-Z]+", "", n)) - 1 - 13.5) * 0.65, (ROWS.index(re.sub(r"\d+$", "", n)) - 13.5) * 0.65)
close = {"VDD_CPU": ["0603"] * 2, "VDD_LOGIC": ["0603"] * 2, "VDD_GPU": ["0603"] * 2, "VDD_NPU": ["0603"] * 2,
         "VCCA1V8_IMAGE": ["0402"] * 2, "VCCA1V8_PMU": ["0402"], "VCCA_1V8": ["0402"] * 3, "VCCIO6": ["0402"],
         "VDDA0V9_IMAGE": ["0402"], "VDDA0V9_PMU": ["0402"] * 2, "VDDA_0V9": ["0402"]}
print("close capacitors (19): rail, balls' centroid, side, courtyard area")
tot = {"E": 0.0, "S": 0.0}
for rail, pk in close.items():
    bs = [pos(n) for n, v in nets.items() if v == rail]
    cx, cy = sum(p[0] for p in bs) / len(bs), sum(p[1] for p in bs) / len(bs)
    side = "E" if cx >= cy else "S"
    a = sum(crt[p][0] * crt[p][1] for p in pk)
    tot[side] += a
    print("  %-14s %2d balls, centroid (%6.2f, %6.2f), side %s, %d parts, %.2f mm2" % (rail, len(bs), cx, cy, side, len(pk), a))
print("  courtyard area by side: %s mm2" % {k: round(v, 2) for k, v in tot.items()})
