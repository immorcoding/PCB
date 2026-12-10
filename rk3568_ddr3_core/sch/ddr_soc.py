"""Page ddr_soc: the DDR parts at the SoC and at the T's branch point (DESIGN 2.2; if-ddr3 "拓扑和附属器件").

  R3        DDR_RZQ (H7) 120 ohm 1 % to ground, at the ball (HDG p.16-17; CHK 4); package 0201 as on the vendor boards
            (EVB1 sheet 11 R1100, AIoT sheet 12 R1100; both draw R0201), footprint the board's RK_0201
  R4, R5    VREFCA: 2 x 1 kohm 1 % from VCC_DDR, one divider for both chips, between their address ends (issue 28;
            HDG p.16 Fig. 2-15; DESIGN 2.2; placement issue 34)
  C25, C26  DDR_VREFOUT (P8): 1 nF to VCC_DDR and 1 nF to ground near the SoC (HDG p.16 Fig. 2-15; CHK 10: must not be
            removed; AIoT sheet 26 C3149, C3150, "close to SOC"). DDR_VREFOUT is the chips' VREFDQ (issue 28)
  R6, R7, C27  CK at the branch point, back side: CK_P and CK_N each 49.9 ohm 1 % to one 100 pF C0G to ground (HDG p.18,
            179; CHK 13, 43; values read from a low-resolution page image, OPEN.md #28;
            the same 49.9 ohm 1 % x 2 and 100 pF C0G 50 V are drawn on AIoT sheet 26, R3105 / R3107 / C3104)
"""
from Tools.KiCadDesignTools.schematic.sheet import FP

SRC_RZQ = "Package follows Rockchip EVB1 schematic (p. 11 R1100) and AIoT reference (p. 12 R1100)"


def build(sh):
    sh.title("DDR at the SoC: RZQ, VREFOUT capacitors, VREFCA divider, CK termination at the branch point", 6, 5)
    sh.note("RZQ (H7)", 6, 9)
    sh.R("R3", "120R 1%", 8, 20, "DDR_RZQ", "GND", fp=FP["R0201"], fields={"Source": SRC_RZQ})
    sh.note("DDR_VREFOUT (P8) = VREFDQ of both chips: 1 nF to VCC_DDR and to GND at the SoC", 20, 9)
    sh.C("C25", "1nF", 22, 20, "VCC_DDR", "DDR_VREFOUT", fp=FP["C0402"])
    sh.C("C26", "1nF", 34, 20, "DDR_VREFOUT", fp=FP["C0402"])
    sh.note("VREFCA divider: 2 x 1k 1% from VCC_DDR, shared by both chips", 6, 31)
    sh.R("R4", "1k 1%", 8, 41, "VCC_DDR", "DDR_VREFCA", fp=FP["R0402"])
    sh.R("R5", "1k 1%", 8, 59, "DDR_VREFCA", "GND", fp=FP["R0402"])
    sh.note("CK termination at the T's branch point (back side)", 34, 31)
    sh.R("R6", "49.9R 1%", 36, 41, "DDR_CK_P", "DDR_CK_TERM", fp=FP["R0402"])
    sh.R("R7", "49.9R 1%", 48, 41, "DDR_CK_N", "DDR_CK_TERM", fp=FP["R0402"])
    sh.C("C27", "100pF C0G", 42, 59, "DDR_CK_TERM", fp=FP["C0402"])
