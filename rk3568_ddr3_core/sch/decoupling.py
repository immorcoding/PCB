"""Page decoupling: the SoC's decoupling, counts, values and packages exactly as Rockchip's AIoT reference schematic
(RK3568_AIoT_REF_SCH_V10_20210204, sheets 11-20; the user 2026-12-03 on issue 97: as the reference design, not one
per ball), and the power flags of every rail.

Each capacitor carries two fields for stage 3: Placement "under" (the sheet's "Caps should be placed under the U1000
package", or between the dashed green line and U1000) or "close" ("placed close to the U1000 package"), and Source,
the AIoT sheet and reference it copies. Large rails, sheet 11 (VDD_CPU, VDD_LOGIC, VDD_GPU, VDD_NPU) and sheet 12
(VCC_DDR); small rails, sheets 13-20: the capacitors drawn at the SoC's own supply balls (per-ball 100 nF, the per-rail
1 uF / 4.7 uF), for the rails of this board (lib/rk3568_power_balls.csv, ball-side names); parts of things this board
does not have (regulators, beads, the crystal, signal capacitors such as C1200 NPOR, C1400 VBUSDET, C1712 HPD) are out.
Packages are the sheet's (C0201 / C0402 / C0603): the stage 2 revision's feasibility study found that each fits on
the back as on Rockchip's own boards (DESIGN 2.2); the short names map to the board's footprints with Rockchip's land
(board.toml [[footprints.made]] RK_0201 / RK_0402 / RK_0603; OPEN.md #42). Which balls share which capacitor
is stage 3. References from C28 on (DESIGN 2.2 has the ranges).

Every rail is a global label driven by nothing on this board (no PMIC, DESIGN 1), so each gets a PWR_FLAG here, on a
page where it has pins (its capacitors; docs/tools.md K78); GND likewise.
"""
from Tools.KiCadDesignTools.schematic.sheet import FP

FIRST = 28
# (rail, value, package, placement, AIoT sheet, AIoT reference)
SOC = [
    ("VDD_CPU", "100nF", "C0402", "under", 11, "C1000"),
    ("VDD_CPU", "4.7uF", "C0402", "under", 11, "C1001"),
    ("VDD_CPU", "22uF", "C0603", "under", 11, "C1004"),
    ("VDD_CPU", "22uF", "C0603", "close", 11, "C1002"),
    ("VDD_CPU", "22uF", "C0603", "close", 11, "C1003"),
    ("VDD_LOGIC", "100nF", "C0201", "under", 11, "C1005"),
    ("VDD_LOGIC", "4.7uF", "C0402", "under", 11, "C1006"),
    ("VDD_LOGIC", "1uF", "C0402", "under", 11, "C1007"),
    ("VDD_LOGIC", "1uF", "C0402", "under", 11, "C1008"),
    ("VDD_LOGIC", "22uF", "C0603", "under", 11, "C1009"),
    ("VDD_LOGIC", "22uF", "C0603", "close", 11, "C1010"),
    ("VDD_LOGIC", "10uF", "C0603", "close", 11, "C1011"),
    ("VDD_GPU", "100nF", "C0201", "under", 11, "C1012"),
    ("VDD_GPU", "4.7uF", "C0402", "under", 11, "C1013"),
    ("VDD_GPU", "22uF", "C0603", "under", 11, "C1014"),
    ("VDD_GPU", "22uF", "C0603", "close", 11, "C1015"),
    ("VDD_GPU", "10uF", "C0603", "close", 11, "C1016"),
    ("VDD_NPU", "100nF", "C0201", "under", 11, "C1017"),
    ("VDD_NPU", "22uF", "C0603", "under", 11, "C1018"),
    ("VDD_NPU", "22uF", "C0603", "close", 11, "C1019"),
    ("VDD_NPU", "10uF", "C0603", "close", 11, "C1020"),
    ("VCC_DDR", "100nF", "C0201", "under", 12, "C1100"),
    ("VCC_DDR", "100nF", "C0201", "under", 12, "C1101"),
    ("VCC_DDR", "4.7uF", "C0402", "under", 12, "C1102"),
    ("VCC_DDR", "4.7uF", "C0402", "under", 12, "C1103"),
    ("VCC_DDR", "10uF", "C0603", "under", 12, "C1104"),
    # small rails, by name; the ball(s) each 100 nF is drawn at in the comment
    ("MIPI_AVDD_0V9", "100nF", "C0201", "under", 17, "C1601"),       # W14
    ("MIPI_AVDD_0V9", "100nF", "C0201", "under", 18, "C1701"),       # W16
    ("MIPI_AVDD_0V9", "100nF", "C0201", "under", 18, "C1703"),       # W15
    ("MIPI_AVDD_1V8", "100nF", "C0201", "under", 17, "C1600"),       # Y14
    ("MIPI_AVDD_1V8", "100nF", "C0201", "under", 18, "C1700"),       # Y17
    ("MIPI_AVDD_1V8", "100nF", "C0201", "under", 18, "C1702"),       # Y15
    ("USB_AVDD_0V9", "100nF", "C0201", "under", 15, "C1403"),        # P22
    ("USB_AVDD_0V9", "100nF", "C0201", "under", 15, "C1406"),        # R8
    ("USB_AVDD_1V8", "100nF", "C0201", "under", 15, "C1402"),        # P23
    ("USB_AVDD_1V8", "100nF", "C0201", "under", 15, "C1405"),        # P9
    ("VCC3V3_PMU", "100nF", "C0201", "under", 13, "C1203"),          # Y20
    ("VCC3V3_PMU", "100nF", "C0201", "under", 13, "C1210"),          # W19
    ("VCCA1V8_IMAGE", "100nF", "C0201", "under", 18, "C1713"),       # M22
    ("VCCA1V8_IMAGE", "100nF", "C0201", "under", 18, "C1717"),       # W18
    ("VCCA1V8_IMAGE", "1uF", "C0402", "close", 18, "C1715"),
    ("VCCA1V8_IMAGE", "4.7uF", "C0402", "close", 18, "C1720"),
    ("VCCA1V8_PMU", "100nF", "C0201", "under", 13, "C1207"),         # Y21
    ("VCCA1V8_PMU", "1uF", "C0402", "close", 13, "C1206"),
    ("VCCA_1V8", "100nF", "C0201", "under", 13, "C1212"),            # N10
    ("VCCA_1V8", "100nF", "C0201", "under", 16, "C1510"),            # H22
    ("VCCA_1V8", "100nF", "C0201", "under", 15, "C1407"),            # R22
    ("VCCA_1V8", "100nF", "C0201", "under", 15, "C1411"),            # U22
    ("VCCA_1V8", "1uF", "C0402", "close", 13, "C1211"),
    ("VCCA_1V8", "4.7uF", "C0402", "close", 15, "C1410"),
    ("VCCA_1V8", "4.7uF", "C0402", "close", 15, "C1414"),
    ("VCCIO4", "100nF", "C0201", "under", 16, "C1500"),              # J21
    ("VCCIO6", "100nF", "C0201", "under", 17, "C1602"),              # R9, U9
    ("VCCIO6", "1uF", "C0402", "close", 17, "C1603"),
    ("VCCIO_ACODEC", "100nF", "C0201", "under", 20, "C1900"),        # H17
    ("VCCIO_FLASH", "100nF", "C0201", "under", 14, "C1300"),         # H18
    ("VCCIO_SD", "100nF", "C0201", "under", 14, "C1301"),            # L22
    ("VCC_1V8", "100nF", "C0201", "under", 16, "C1511"),             # H20
    ("VCC_3V3", "100nF", "C0201", "under", 16, "C1509"),             # V12
    ("VCC_3V3", "100nF", "C0201", "under", 19, "C1800"),             # V10, V11
    ("VCC_3V3", "100nF", "C0201", "under", 15, "C1401"),             # M23
    ("VCC_3V3", "100nF", "C0201", "under", 15, "C1404"),             # P10
    ("VDDA0V9_IMAGE", "100nF", "C0201", "under", 18, "C1714"),       # M20
    ("VDDA0V9_IMAGE", "100nF", "C0201", "under", 18, "C1718"),       # V17, V18
    ("VDDA0V9_IMAGE", "4.7uF", "C0402", "under", 18, "C1719"),
    ("VDDA0V9_IMAGE", "1uF", "C0402", "close", 18, "C1716"),
    ("VDDA0V9_PMU", "100nF", "C0201", "under", 13, "C1205"),         # V21
    ("VDDA0V9_PMU", "100nF", "C0201", "under", 13, "C1213"),         # V19
    ("VDDA0V9_PMU", "1uF", "C0402", "close", 13, "C1204"),
    ("VDDA0V9_PMU", "1uF", "C0402", "close", 13, "C1214"),
    ("VDDA_0V9", "100nF", "C0201", "under", 13, "C1209"),            # P11
    ("VDDA_0V9", "100nF", "C0201", "under", 15, "C1408"),            # R20, R21
    ("VDDA_0V9", "100nF", "C0201", "under", 15, "C1412"),            # U20, U21
    ("VDDA_0V9", "4.7uF", "C0402", "under", 15, "C1409"),
    ("VDDA_0V9", "4.7uF", "C0402", "under", 15, "C1413"),
    ("VDDA_0V9", "1uF", "C0402", "close", 13, "C1208"),
]
STEP, ROW, I0, I1 = 4, 18, 8, 152     # grid units: column step, row pitch, first and last column


def rails():
    """The rails in the order of SOC, each once."""
    seen = []
    for r in SOC:
        if r[0] not in seen:
            seen.append(r[0])
    return seen


def build(sh):
    sh.title("SoC decoupling as the AIoT reference schematic (sheets 11-20): under the package, then close to it", 6, 5)
    sh.note("Fields: Placement (under / close, the sheet's note or dashed line) and Source (AIoT sheet, reference). "
            "Each rail ends in a PWR_FLAG (no regulator on this board).", 6, 7)
    refs = {id(r): "C%d" % (FIRST + k) for k, r in enumerate(SOC)}
    j = 13
    for group, head in (("under", "Under the U1000 package (back side, in the ball field)"),
                        ("close", "Close to the U1000 package (outside the ball field)")):
        sh.note(head, 6, j)
        i, j = I0, j + 8
        for rail in rails() + (["GND"] if group == "under" else []):
            parts = [r for r in SOC if r[0] == rail and r[3] == group]
            if not parts and not (group == "under"):
                continue
            need = STEP * (len(parts) + 1)
            if i + need > I1:
                i, j = I0, j + ROW
            for r in parts:
                sh.C(refs[id(r)], r[1], i, j, rail, fp=FP[r[2]],
                     fields={"Placement": r[3], "Source": "AIoT sheet %d %s" % (r[4], r[5])})
                i += STEP
            if group == "under":
                sh.flag(rail, i, j - 2)
            i += STEP + 2
        j += ROW - 4
