"""Page decoupling: the SoC's back-side decoupling (issue 52; DESIGN 2.2) and the power flags of every rail.

Large rails, the counts of the AIoT reference schematic's "chip back side" (#52): VDD_CPU 3, VDD_LOGIC 4, VDD_GPU 3,
VDD_NPU 2, VCC_DDR 5. VCC_DDR's five are the HDG's Fig. 2-50 (p.44): 2 x 100 nF 0201, 2 x 4.7 uF 0402, 1 x 10 uF 0603;
the others are 100 nF 0201 (no source gives their values: the most common back-side value on EVB1, a choice of stage 2).
Small rails: one 100 nF 0201 per ball (#52), the balls counted from ../nets_u1.csv. References C42 on.

Every rail is a global label driven by nothing on this board (no PMIC, DESIGN 1), so each gets a PWR_FLAG here, on a
page where it has pins (its capacitors; docs/tools.md K78); GND likewise.
"""
import csv, os

from Tools.KiCadDesignTools.schematic.sheet import FP

HERE = os.path.dirname(os.path.abspath(__file__))
LARGE = [
    ("VDD_CPU", ["100nF"] * 3),
    ("VDD_LOGIC", ["100nF"] * 4),
    ("VDD_GPU", ["100nF"] * 3),
    ("VDD_NPU", ["100nF"] * 2),
    ("VCC_DDR", ["100nF", "100nF", "4.7uF", "4.7uF", "10uF"]),
]
SIZE = {"100nF": "C0201", "4.7uF": "C0402", "10uF": "C0603"}
NOT_SMALL = {"GND", "VDD_CPU_COM", ""} | {r for r, _ in LARGE}
STEP, ROW, I0, I1 = 4, 20, 8, 152     # grid units: column step, row pitch, first and last column


def small_rails():
    """[(rail, balls)] of the small rails, by name: every supply net of U1 that is not a large rail."""
    count = {}
    with open(os.path.join(HERE, "..", "nets_u1.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["net"] not in NOT_SMALL and not r["net"].startswith("DDR_"):
                count[r["net"]] = count.get(r["net"], 0) + 1
    return sorted(count.items())


def build(sh):
    sh.title("SoC back-side decoupling (issue 52): large rails by the AIoT schematic's counts, one 100 nF per small-rail ball", 6, 5)
    sh.note("Each rail ends in a PWR_FLAG (no regulator on this board): the flag stands after the rail's capacitors.", 6, 7)
    items = [(rail, vals) for rail, vals in LARGE] + [(rail, ["100nF"] * n) for rail, n in small_rails()] + [("GND", [])]
    c, i, j = 42, I0, 19
    for rail, vals in items:
        need = STEP * (len(vals) + 1)
        if i + need > I1:
            i, j = I0, j + ROW
        for v in vals:
            sh.C("C%d" % c, v, i, j, rail, fp=FP[SIZE[v]])
            c, i = c + 1, i + STEP
        sh.flag(rail, i, j - 2)
        i += STEP + 2
