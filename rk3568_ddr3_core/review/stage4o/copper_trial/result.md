# Copper trial, step 4: numbers (filled copy, KiCad 10.0.8)

Board: the copy `E:/Projects/claude_workspace/PCB-copper-trial/rk3568_ddr3_core/rk3568_ddr3_core.kicad_pcb` after
`cu_sketch apply` and `scripts/drc.py --refill` (saved; committed here as `rk3568_ddr3_core_trial.kicad_pcb`).
`result.csv` holds the same rows. Which tool gives which number:

- **`cu_sketch measure`** (`logs/measure.json` / `.log`): filled area, pieces / fragments / pieces touching no anchor,
  and the *narrowest connection* = the widest strip w such that the fill shrunk by w/2 still holds all the zone's
  anchors (the net's vias in it) in one part; its place and the anchors that let go first.
- **`scripts/conn_l3.py`** (KiCad's python through `core.heavy`; `logs/conn_l3.json`): asked area (zone outline),
  filled area and pieces (pcbnew's filled polygons), vias of the net in the outline joined by the fill / total, U1's
  balls of the net joined (pad → its L1 fan-out tracks → a via the fill touches), passages between two other-net
  vias 0.65 mm apart inside the outline with / without copper at their midpoint.
- **`scripts/probe_passage.py`** (`logs/probe_passage.log`): the copper across such a passage, measured on the line
  between the two via centres in 1 µm steps.
- **`copper.supply_check`: not run.** It measures each ball's narrowest cross-section *to the board edge* and needs
  `board.toml [supply_check]` (absent on this board). The trial copper stops at the rule area `BGA_SOC`, nothing of
  these nets reaches the board edge, so every ball would come out 0 ways (cut off); it cannot measure ball → zone.
- **`copper.copper_table`: refused** (`logs/copper_table.log`): `E:\Projects\claude_workspace\PCB-copper-trial\rk3568_ddr3_core\board.toml:
  copper.table.nets is missing` (`Tools.KiCadDesignTools.core.config.ConfigError`, exit 1 from `config.need`). It also
  reads `<out>/measure.json` and `<out>/drc.json`. The board data was not changed to make it run.

## Per supply (U1, L3)

| Net | Territory (product) mm² | Zone asked mm² | Filled mm² (share) | Pieces after fill | Vias of the net joined / in zone (in `BGA_SOC`) | Balls joined | Narrowest connection mm (`measure`), at | Planner's least neck mm | Other-net vias inside | 0.65 passages with copper / empty | Cut off |
|---|---|---|---|---|---|---|---|---|---|---|---|
| VCC_DDR | 95.3794 | 93.9494 | 75.7347 (81 %) | 1 (fragments 0, unanchored 0) | 12 / 12 (12) | 14 / 14 | 1.03 at (122.577, 124.848) (lets go: via(126.47, 121.92)) | 0.75 | 74 | 82 / 1 | none |
| VDD_CPU | 86.0844 | 84.0144 | 67.7822 (81 %) | 1 (fragments 0, unanchored 0) | 9 / 9 (9) | 10 / 10 | 2.098 at (131.4, 120.575) (lets go: via(127.12, 123.22) via(127.45, 122.58) via(128.43, 123.22) via(127.78, 123.22) via(127.12, 123.88) via(127.12, 124.53)) | 0.7192 | 64 | 53 / 3 | none |
| VDD_LOGIC | 28.8356 | 26.2156 | 20.4254 (78 %) | 1 (fragments 0, unanchored 0) | 7 / 7 (7) | 10 / 10 | 0.746 at (125.825, 125.825) (lets go: via(127.78, 126.47) via(127.12, 125.83) via(127.12, 127.12)) | 0.7192 | 22 | 7 / 0 | none |
| VDD_GPU | 25.7725 | 25.0925 | 19.8038 (79 %) | 1 (fragments 0, unanchored 0) | 4 / 4 (4) | 5 / 5 | 0.906 at (125.389, 128.31) (lets go: via(124.53, 128.43)) | 0.7192 | 27 | 14 / 0 | none |
| VDD_NPU | 11.9356 | 10.2456 | 8.9533 (87 %) | 1 (fragments 0, unanchored 0) | 4 / 4 (4) | 5 / 5 | 1.483 at (132.7, 125.45) (lets go: via(129.07, 125.83) via(129.72, 125.17) via(129.72, 125.83) via(129.07, 125.17)) | 0.65 | 1 | 0 / 0 | none |

Notes:

- **Asked vs territory**: the zone is the territory less the half gap and the four corner squares (plan.md).
  **Asked vs filled** (78–87 %): the fill keeps clear of the other nets' vias inside (zone clearance) and of the
  outline's own edge.
- **Nothing is cut off**: every zone fills as one piece, every via of the net in `BGA_SOC` is in its zone and touched
  by the fill, every U1 ball of the five nets reaches its zone (14 + 10 + 10 + 5 + 5 = 44 / 44).
- **Copper between two other-net vias 0.65 apart is 0.094–0.096 mm wide** (`logs/probe_passage.log`, four samples
  in VCC_DDR's zone: copper from 0.278 to 0.372 mm along the 0.65 line), i.e. the via pad (0.15) + 0.127 on each
  side: the PWR net class clearance 0.127 governs the fill (the rule file's 0.09 in `BGA_SOC` excludes zones), not
  the planner's 0.09 / hole 0.2 (which leave 0.10). KiCad kept these 0.096 passages although the zone's minimum
  width is 0.1; no DRC item reports it. 4 passages filled empty (listed in `result.csv`, `empty_at`).
- **Narrowest between the balls and the vias**: on L1 the balls reach their vias over the fan-out tracks, not over
  the zone; their narrowest drawn width is the product's (`../supply_table.md`: VCC_DDR 0.1234, the other four
  0.254 mm). No tool here gives one number from ball to zone across layers (supply_check goes to the board edge).

## DRC (refilled, `--severity-all`), board level

Before = the copy before `apply` (byte-equal to version F's board; refill + DRC again on the copy: same counts as
`../logs_F/drc.json`, and the saved board stayed byte-equal, `logs/board_sha_before_apply.txt`). After = after `apply`.

| Type | Before | After |
|---|---|---|
| silk_over_copper | 168 | 168 |
| silk_overlap | 199 | 199 |
| skew_out_of_range | 3 | 3 |
| track_dangling | 199 | 199 |
| via_dangling | 190 | 189 |
| **violations** | **759** | **758** |
| unconnected | 309 | 308 |

No new type; no hard type (clearance, shorting, isolated_copper, starved_thermal: 0 before and after).

Item by item (type, description, items with positions):

- **Gone (real)**: via_dangling 过孔 [VCC_DDR] (F.Cu - B.Cu) at (125.825, 123.225).
- **Unconnected by net** where it changed: VDD_LOGIC 3 → 2; the five large supplies before → after: VCC_DDR 53 → 53, VDD_CPU 2 → 2, VDD_LOGIC 3 → 2, VDD_GPU 2 → 2, VDD_NPU 2 → 2.
  The item gone: VDD_LOGIC between the L1 tracks at (127.45, 125.5) and (125.5, 125.5) (the zone joins them).
- **"New" items that are not new**: 3 `skew_out_of_range` and 44 unconnected items differ from the before list only in
  which item of the same pair KiCad names (same nets, same skew numbers; the unconnected counts per net are equal
  but VDD_LOGIC's). `logs/drc_diff.txt` lists every changed line.
