"""Page ddr_a: U2, DDR3L A, west of the SoC (issue 34), on the SoC's byte lanes 0 and 1: R1, C1-C19 (sch/dram.py)."""
from .dram import draw


def build(sh):
    draw(sh, "U2", "A", 1, 1)
