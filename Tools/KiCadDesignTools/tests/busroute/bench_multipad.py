"""Routes of the busroute benchmark's multi-pad cases (copied next to a board of check.make_board by check.py).

Nets with three pads, on the bench's two packages (U1 0.65 mm at (13, 12), U2 0.8 mm at (27, 15.9)):
  tee     TEE on U1.F15, U2.A1 and U2.A3, a T: a trunk F15 -> A1 on L1 with a via at its corner (23.3, 9.8) and a
          branch from that via to A3, written as two chains of one net and passed through Bus.keep. A fork at a via
          is RTE-11's declared exception (DESIGN.md's topology table); KiCad's corner_angle still compares the tracks
          at the via (docs/tools.md K42), so DRC's track_angle is not counted here and busroute lists the fork (NOTE).
          Length by hand: trunk 1.95 + 0.9 sqrt2 + 2.9 + 0.5 sqrt2, branch 1.6 + 0.5 sqrt2 = 9.1370 (the via joins
          L1 to L1: no height; no pad-to-die; no bend inside a pad)
  daisy   DAISY on U1.F15, U2.A1 and U2.B1: one chain F15 -> A1 -> B1 that runs through A1's centre (a daisy chain).
          Length by hand: 1.95 + 1.1 sqrt2 + 2.9 + 0.3 sqrt2 + 0.4 + 0.8 = 8.0299
Must fail (TEE board):
  tee_track   the tee without the via: three tracks meet on the line (RTE-11; DRC reports track_angle): CORNER
  tee_open    the trunk alone: A3 is not reached (PATH)
  tee_mid     the branch starts at (23.0, 9.8), on the trunk's straight but not at one of its points (PATH)
Origin (TEE board, check.py writes a board.toml with origin [100, 100] next to it):
  tee_toml    no ORIGIN here: the origin comes from board.toml, the build is the one of `tee`
  tee_clash   ORIGIN = (0, 0) here against board.toml's [100, 100]: the build stops (exit 2)
BUSROUTE_BENCH selects the variant.
"""
import os

VARIANT = os.environ.get("BUSROUTE_BENCH", "tee")
BOARD = "bench.kicad_pcb"
if VARIANT == "tee_clash":
    ORIGIN = (0, 0)
elif VARIANT != "tee_toml":
    ORIGIN = (100, 100)
GROUP = "multipad"
if VARIANT == "tee":
    DRC_IGNORE = {"track_angle": "the fork at a via (RTE-11's declared exception): corner_angle compares the tracks at a via (K42)"}

TRUNK = [("L1", ["U1.F15", (19.5, 10.7), (20.4, 9.8), (23.3, 9.8), "U2.A1"])]
TRUNK_VIA = [("L1", ["U1.F15", (19.5, 10.7), (20.4, 9.8), (23.3, 9.8)]), ("via", (23.3, 9.8)), ("L1", [(23.3, 9.8), "U2.A1"])]
BRANCH = [("L1", [(23.3, 9.8), (24.9, 9.8), "U2.A3"])]


def routes(job):
    if VARIANT == "daisy":
        return {"DAISY": [("L1", ["U1.F15", (19.5, 10.7), (20.6, 9.6), (23.5, 9.6), (23.8, 9.9), "U2.A1", "U2.B1"])]}
    if VARIANT == "tee_track":
        return {"TEE": [TRUNK, BRANCH]}
    if VARIANT == "tee_open":
        return {"TEE": TRUNK}
    if VARIANT == "tee_mid":
        return {"TEE": [TRUNK, [("L1", [(23.0, 9.8), (23.2, 9.6), (24.7, 9.6), "U2.A3"])]]}
    bus = job.bus()
    bus.keep({"TEE": [TRUNK_VIA, BRANCH]})
    return bus.routes()
