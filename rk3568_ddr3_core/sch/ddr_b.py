"""Page ddr_b: U3, DDR3L B, north of the SoC (issue 34), on the SoC's byte lanes 2 and 3: R2, C13-C24 (sch/dram.py)."""
from .dram import draw


def build(sh):
    draw(sh, "U3", "B", 2, 13)
