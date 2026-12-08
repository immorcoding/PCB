"""Page soc_aux: four parts on balls of the SoC that the vendor's unused-pin sheet leaves floating (DESIGN 2.2, 2.3;
issue 99, comment 7519775164: the user's board decision, the back-side load equal to the official board's).

  R8   PCIE30_RESREF (U19)   200 ohm 1 % to ground (EVB1 schematic; the AIoT reference agrees)
  R9   HDMI_TX_REXT (AA18)   1.62 kohm 1 % to ground
  C104 HDMI_TX_HPDIN (AB18)  100 nF X5R 10 V to ground
  C105 NPOR_U (AH27, pin nPOR_u)  100 nF X5R 10 V to ground; nothing drives the ball on this board (no reset source)
Values and packages (0201) from the vendor schematics, Rockchip EVB1 pages 14 / 17 / 12; the footprints are the board's
RK_0201 (the same as the 100 nF decoupling).
"""
from Tools.KiCadDesignTools.schematic.sheet import FP

SRC = "Rockchip EVB1 schematic (pp. 14 / 17 / 12); AIoT reference agrees"


def build(sh):
    sh.title("SoC balls fitted with a back-side part (issue 99): PCIE30_RESREF, HDMI_TX_REXT, HDMI_TX_HPDIN, NPOR_U", 6, 5)
    sh.note("The vendor's unused-pin sheet says leave floating; fitted so the back-side load equals the official board's.", 6, 7)
    sh.note("PCIE30_RESREF (U19)", 6, 13)
    sh.R("R8", "200R 1%", 8, 24, "PCIE30_RESREF", "GND", fp=FP["R0201"], fields={"Source": SRC})
    sh.note("HDMI_TX_REXT (AA18)", 22, 13)
    sh.R("R9", "1.62K 1%", 24, 24, "HDMI_TX_REXT", "GND", fp=FP["R0201"], fields={"Source": SRC})
    sh.note("HDMI_TX_HPDIN (AB18)", 38, 13)
    sh.C("C104", "100nF X5R 10V", 40, 24, "HDMI_TX_HPDIN", fp=FP["C0201"], fields={"Source": SRC})
    sh.note("nPOR_u (AH27), net NPOR_U", 54, 13)
    sh.C("C105", "100nF X5R 10V", 56, 24, "NPOR_U", fp=FP["C0201"], fields={"Source": SRC})
