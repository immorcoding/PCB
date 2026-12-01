"""Routes of the busroute benchmark's multi-pad cases (copied next to a board of check.make_board by check.py).

Nets with three pads, on the bench's two packages (U1 0.65 mm at (13, 12), U2 0.8 mm at (27, 15.9)):
  tee     TEE on U1.F15, U2.A1 and U2.A3, a T as spec #64 I draws it: the trunk on L1 from F15 north of U2 into the
          fork via V (24.6, 9.0); two branches on L3 from V, west and east, each to a via north of its ball (D1
          (23.8, 9.2), D3 (25.4, 9.2)) and down to the ball on L1. Three chains of one net, passed through Bus.keep.
          A fork at a via is RTE-11's declared exception (DESIGN.md's topology table): busroute lists it (NOTE).
          Length by hand: trunk 1.95 + 2.7 sqrt2 + 1.8 + 0.6 sqrt2 + 0.4 = 8.8169; each branch 0.6 + 0.2 sqrt2 on
          L3 + 1.1 on L1 = 1.9828; three vias each L1 - L3 = 0.035 + 0.0994 + 0.0152 + 0.1 + 0.0152 / 2 = 0.2572
          (the stackup of six_layer.kicad_pcb); 8.8169 + 2 x 1.9828 + 3 x 0.2572 = 13.5542
  daisy   DAISY on U1.F15, U2.A1 and U2.B1: one chain F15 -> A1 -> B1 that runs through A1's centre (a daisy chain).
          Length by hand: 1.95 + 1.1 sqrt2 + 2.9 + 0.3 sqrt2 + 0.4 + 0.8 = 8.0299
Must fail (TEE board):
  tee_track   a T on L1 alone: the trunk F15 -> A1 with a corner at (23.3, 9.8) and a branch from that corner to A3;
              three tracks meet on the line (RTE-11; DRC reports track_angle there): CORNER
  tee_open    that trunk alone: A3 is not reached (PATH)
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

V, D1, D3 = (24.6, 9.0), (23.8, 9.2), (25.4, 9.2)
TEE = [[("L1", ["U1.F15", (19.5, 10.7), (22.2, 8.0), (24.0, 8.0), (24.6, 8.6), V]), ("via", V)],
       [("L3", [V, (24.0, 9.0), D1]), ("via", D1), ("L1", [D1, "U2.A1"])],
       [("L3", [V, (25.2, 9.0), D3]), ("via", D3), ("L1", [D3, "U2.A3"])]]
TRUNK = [("L1", ["U1.F15", (19.5, 10.7), (20.4, 9.8), (23.3, 9.8), "U2.A1"])]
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
    bus.keep({"TEE": TEE})
    return bus.routes()
