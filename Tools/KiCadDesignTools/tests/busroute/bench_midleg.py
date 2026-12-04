"""Routes of the busroute benchmark's mid-leg cases (issue 150; copied next to a board of check.midleg_board by check.py).

The board: 40 x 30 mm, six layers, ground pours on L2 and L5, one rule area BGA_MCU (13.0, 20.5) - (17.0, 24.3), single
round pads (TP*, 0.5 mm on L1) as terminals. Everything on L1, travelling east (lane 0 = north).

  feed    FMC_D0 from TP1 (13.0, 4.5) east, then south-east on x - y = 12.5; it ends open.
  main    FMC_D0 | FMC_D1 | FMC_D2 | FMC_D3, path (6, 12) - (14, 12) - (16, 10) - (32, 10), D1 on the path, pitch 0.3;
          leg 2 gaps 0.1 / 0.3 / 0.3: D0's place is not kept (0.1 from D1), the lanes right of D0 step aside 0.2 from
          station 6.0 of leg 2 on (widen) and D0 JOINS there: span ((2, 6.0), 2); feed's line meets its lane at
          (22.4, 9.9), station 6.4 of leg 2.
          D1, D2 from TP2 / TP3 west to TP5 / TP6 east, D0 to TP4 east.
          D3 (south edge) joins inside leg 0 and leaves inside leg 2: span ((0, 4.0), (2, 10.0)), from TP7 (7.0, 13.6)
          (east 2.0, then north-east onto its lane at (10.0, 12.6)) to TP8 (29.0, 11.8) (south-east off its lane at
          (26.0, 10.8), then east 2.0).
  mix     FMC_D4 | FMC_D5 | VDD_X | FMC_D6, two track widths (SDRAM 0.1016, PWR 0.3048; clearance 0.127): path
          (6, 21) - (14, 21) - (16, 23) - (32, 23), D4 on the path; gaps per leg and pair: legs 0 and 2
          0.24 / 0.34 / 0.34 (a signal pair needs 0.1016 + 0.127 = 0.2286, a signal beside the power net
          (0.1016 + 0.3048) / 2 + 0.127 = 0.3302), leg 1 in the rule area 0.2 / 0.2 / 0.2 (0.09 + 0.09 there).
BUSROUTE_BENCH selects the variant: ok; and the cases that must fail: early (D0's span starts at 7.0, 0.6 after the
meeting point), reversed (D0's span ((2, 7.0), (2, 5.0))), beyond (D3's span ends at station 20 of the 16 mm leg 2),
cross (D2, an inner lane, leaves at station 8.0 of leg 2 to the south while D3 is still there), nowiden (D0 joins
without the widen: 0.1 from D1), mix_pitch (leg 0's gap D5 | VDD_X 0.32, 0.0102 short of 0.3302).
"""
import os
from Tools.KiCadDesignTools.routing.busroute import Bundle

VARIANT = os.environ.get("BUSROUTE_BENCH", "ok")
BOARD = "bench.kicad_pcb"
ORIGIN = (100, 100)
GROUP = "midleg"
VIEWS = [("midleg", 2.0, 3.5, 36.5, 25.5, 40)]
DRC_IGNORE = {"skew_out_of_range": "the project rule file matches FMC_D0-D7 as a byte lane; matching is not part of this benchmark"}
# terminal pads: reference -> (net, x, y)
PADS = {"TP1": ("FMC_D0", 13.0, 4.5), "TP2": ("FMC_D1", 4.0, 12.0), "TP3": ("FMC_D2", 4.0, 12.9), "TP4": ("FMC_D0", 34.5, 9.0),
        "TP5": ("FMC_D1", 34.5, 9.9), "TP6": ("FMC_D2", 34.5, 10.8), "TP7": ("FMC_D3", 7.0, 13.6), "TP8": ("FMC_D3", 29.0, 11.8),
        "TP9": ("FMC_D4", 3.0, 19.7), "TP10": ("FMC_D5", 3.0, 20.68), "TP11": ("VDD_X", 3.0, 21.58), "TP12": ("FMC_D6", 3.0, 22.6),
        "TP13": ("FMC_D4", 35.0, 21.7), "TP14": ("FMC_D5", 35.0, 22.6), "TP15": ("VDD_X", 35.0, 23.58), "TP16": ("FMC_D6", 35.0, 24.5)}
AREA = ("BGA_MCU", (13.0, 20.5, 17.0, 24.3))


def routes(job):
    bus = job.bus()
    feed = Bundle("feed", ["FMC_D0"], "L1", path=[(15.0, 4.5), (17.0, 4.5), (20.0, 7.5)], pitch=0.3)
    bus.add(feed, start={"FMC_D0": "TP1"})

    span = {"FMC_D0": ((2, 6.0), 2), "FMC_D3": ((0, 4.0), (2, 10.0))}
    if VARIANT == "early":
        span["FMC_D0"] = ((2, 7.0), 2)
    if VARIANT == "reversed":
        span["FMC_D0"] = ((2, 7.0), (2, 5.0))
    if VARIANT == "beyond":
        span["FMC_D3"] = ((0, 4.0), (2, 20.0))
    end = {"FMC_D0": "TP4", "FMC_D1": "TP5", "FMC_D2": "TP6", "FMC_D3": "TP8"}
    if VARIANT == "cross":
        span["FMC_D2"] = (0, (2, 8.0))
        end["FMC_D2"] = [(27.0, 12.0)]
    main = Bundle("main", ["FMC_D0", "FMC_D1", "FMC_D2", "FMC_D3"], "L1", anchor="FMC_D1",
                  path=[(6.0, 12.0), (14.0, 12.0), (16.0, 10.0), (32.0, 10.0)], pitch=0.3, gaps={2: [0.1, 0.3, 0.3]}, span=span)
    if VARIANT != "nowiden":
        main.widen(2, 6.0, None, after="FMC_D0", by=0.2, side="R")     # D1..D3 step aside where D0 comes in
    bus.add(main, start={"FMC_D1": "TP2", "FMC_D2": "TP3", "FMC_D3": "TP7"}, end=end)

    g = [0.24, 0.32 if VARIANT == "mix_pitch" else 0.34, 0.34]
    mix = Bundle("mix", ["FMC_D4", "FMC_D5", "VDD_X", "FMC_D6"], "L1", anchor="FMC_D4",
                 path=[(6.0, 21.0), (14.0, 21.0), (16.0, 23.0), (32.0, 23.0)], pitch=0.34, gaps={0: g, 1: [0.2, 0.2, 0.2], 2: [0.24, 0.34, 0.34]})
    bus.add(mix, start={"FMC_D4": "TP9", "FMC_D5": "TP10", "VDD_X": "TP11", "FMC_D6": "TP12"},
            end={"FMC_D4": "TP13", "FMC_D5": "TP14", "VDD_X": "TP15", "FMC_D6": "TP16"})
    return bus.routes()
