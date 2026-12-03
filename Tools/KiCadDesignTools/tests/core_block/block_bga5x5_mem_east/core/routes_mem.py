"""The core block's routes file (fixture of tests/core_block): U1's three east balls B5, C5, D5 to the memory U2, in
block coordinates (no BOARD: the board folder's own board; busroute reads it with the block origin added). Each route
starts with the fan-out's lead (pad to track end at x 2.9, outside the rule area) and goes on to U2's pad: the middle
one straight, the outer two with a 45 degree step at x 3.5 to the pad's row (U2's pads at x 5.3, y -0.8 / 0 / 0.8).
"""
from Tools.KiCadDesignTools.planning.fanout import read

GROUP = "mem"
NETS = ["S8", "S10", "S13"]


def routes(job):
    fan = read.current(job.board)
    out = {}
    for ball, net, pad, y in (("B5", "S8", "U2.1", -0.8), ("C5", "S10", "U2.2", 0.0), ("D5", "S13", "U2.3", 0.8)):
        lead = fan.lead("U1", ball)
        layer, pts = lead[-1]
        x0, y0 = pts[-1]
        step = [] if y0 == y else [(3.5, y0), (round(3.5 + abs(y - y0), 4), y)]
        out[net] = lead[:-1] + [(layer, pts + step + [pad])]
    return out
