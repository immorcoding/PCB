"""The two DDR3L pages' common drawing (not a page itself: ddr_a.py and ddr_b.py call draw()).

A part U2 / U3 (Micron MT41K256M16TW-107:P, symbol from lib/ddr3_96ball_pins.csv, three units: power, data, control)
from its ball -> net table ../nets_u2.csv / nets_u3.csv (issue 97: data point to point to the chip's two SoC byte lanes,
address / control / CK shared by both chips), and the parts at the chip (DESIGN 2.2; if-ddr3 "拓扑和附属器件"):
  ZQ         240 ohm 1 % to ground (HDG p.16-17; CHK 19)
  VREFCA     1 nF at the ball (HDG p.17; CHK 20)
  VREFDQ     1 nF at the ball; the net is DDR_VREFOUT, the SoC's VREFOUT (issue 28)
  RESET      1 nF at the chip's pin (HDG p.17; CHK 21)
  decoupling 16 x 100 nF, one beside each power ball, on the back (user 2026-12-03, issue 97; as EVB1)
"""
from Tools.KiCadDesignTools.schematic.sheet import FP

DECAPS = 16


def draw(sh, ref, side, first_r, first_c):
    """The page of one chip: ref U2 / U3, side "A" / "B", its resistor R<first_r> and capacitors from C<first_c>."""
    lanes = "0, 1" if side == "A" else "2, 3"
    sh.title("%s MT41K256M16TW-107:P (DDR3L %s): SoC bytes %s; nets: nets_%s.csv" % (ref, side, lanes, ref.lower()), 6, 5)
    sh.note("At the chip (DESIGN 2.2): ZQ 240R 1%%, 1 nF at VREFCA, VREFDQ and RESET, %d x 100 nF (back side)" % DECAPS, 6, 7)
    c, x, j = first_c, 8, 20
    sh.R("R%d" % first_r, "240R 1%", x, j, "DDR_ZQ_%s" % side, "GND", fp=FP["R0402"])
    x += 5
    for net in ("DDR_VREFCA", "DDR_VREFOUT", "DDR_RESETN"):
        sh.C("C%d" % c, "1nF", x, j, net, fp=FP["C0402"])
        c, x = c + 1, x + 5
    for _ in range(DECAPS):
        sh.C("C%d" % c, "100nF", x, j, "VCC_DDR", fp=FP["C0402"])
        c, x = c + 1, x + 4
    if side == "A":                  # DDR_VREFCA: a divider of passives feeds the chips' power-input balls (K78: here)
        sh.flag("DDR_VREFCA", x + 2, 14)
    sh.table_part("MT41K256M16TW-107", ref, "nets_%s.csv" % ref.lower(), 6, 28, per_page=3, value="MT41K256M16TW-107:P",
                  fields={"MPN": "MT41K256M16TW-107:P", "Manufacturer": "Micron"})
    return c
