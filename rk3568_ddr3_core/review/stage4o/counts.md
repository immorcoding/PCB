# Stage 4o counts: version F (U1 = RK3568, U2 / U3 = DDR3L; issue 99)

- **F** = this run: tools `8a7fce1` (`integration/fanout-tools`, merged into the board branch as `c838eaf`);
  `core/fan.toml` with the settings of the scratch run J8 (`c5dc52e`); **`core/fan_plan.toml` is the planner's file
  with 14 reserved sites removed by hand, as in J8, not the planner's plain output** (`OPEN.md` #84, issue 261: once
  261 is done, F is run again with the tool-written file); pre-draw board `d72e924` (= J8's board file), fresh
  `bga_dump` (`abf16fa`, `752bc49`).
- **Expected** = the numbers of J8 (scratch copy `tmp/join/J8`, products `tmp/join/runs/J8`, drawn copy `tmp/join/J8g`)
  as the coordinator's brief gave them.
- Every number of the F column is read by `scripts/counts_F.py` from `core/fan_assign.json`, `core/fan_geom.json`,
  `core/fan_geom.txt` and `logs_F/` (`assign.out`, `run.log`, `draw.log`, `drc.json`, `fanout_check.txt`).
  `counts.csv` holds the same table.

| Item | Expected (J8, from the brief) | Version F |
|---|---|---|
| SoC high-priority balls out | 119 | 119 / 119 (bound 119) |
| SoC pairs out as a unit | 48 | 48 of 48 |
| SoC low-priority balls out | 253 / 253 (bound 253, proven) | 253 / 253 (bound 253, proven) |
| SoC back-side parts placed | 64 / 64 | 64 / 64 |
| U2 / U3 balls out | 52 / 52 each | 52 / 52; 52 / 52 |
| Small supplies, field length at >= 0.2 mm: before the windows -> geometry | 73.2 -> 94.0 % | 73.2 -> 94.0 % (assign: 152.23 of 207.94 mm; geometry report) |
| GND vias before -> after the fill | 136 -> 181 | 136 -> 181 |
| Assign time | about 7900 s (J8 7895 s) | 8384 s (2 h 19 min) |
| Geometry findings (U1 / U2 / U3) | 0 | 0 / 0 / 0 (13 s) |
| Drawn: parts / segments / vias | 64 / 3138 / 572 | 64 (64 refs listed) / 3138 / 572 |
| DRC violations (refilled) | 768 | 759 |
| DRC silk_over_copper | 168 | 168 |
| DRC silk_overlap | 199 | 199 |
| DRC skew_out_of_range | 3 | 3 |
| DRC track_dangling | 199 | 199 |
| DRC via_dangling | 199 | 190 |
| DRC hard types (anything else) | none | none |
| DRC unconnected | 310 | 309 |
| Fan-out check: failing items | 1: [pad_block] VDD_LOGIC on L6 is 2 zones (issue 248) | 1: [pad_block] 1 处 — VDD_LOGIC（26.8000, 25.5000）：the pad block on L6 is 2 zones, its vias in them 1 group(s) (3 pitches): a piece more than it needs |
| Solves stopped by the time safety (limit.safety) | — | low 372.3 s (limit 60); low 375.6 s (limit 60) |

## Notes

- **The product repeats J8.** `scripts/cmp_products.py` (times left out): `fan_geom.json` equal; `fan_assign.json`
  20 differences, all `small_window.windows[i].s` (a window's seconds). The reports `fan_assign.txt` differ in times
  only (64 lines), `fan_geom.txt` not at all (`logs_F/cmp_J8.txt`). Before the run the loader's whole problem
  equalled J8's (`logs_F/input_equal.txt`, sha256 `6ff942ae…`).
- **DRC 759 / 309 against the expected 768 / 310:** J8's DRC (`tmp/join/J8g/out/J8_drc.json`) was taken on its drawn
  board without a refill (no filled polygon in that board file); F's DRC refills and saves first (`scripts/drc.py
  --refill`, as version E). With the pad-block zones filled (6 zones written by the draw step), 9 fewer vias dangle (`via_dangling` 199 -> 190) and one
  unconnected item (310 -> 309). A copy of J8's drawn board refilled the same way gives exactly 759 / 309
  (`logs_F/drc_J8g_refill_copy.log`); F's board and that copy differ only in KiCad's fill polygons (30 lines, sorted
  without uuids) and the order of the pad-block cut areas (`logs_F/board_vs_J8g.txt`). `track_dangling` and
  `via_dangling` are capped at 199 per type by KiCad's report.
- **Time safety:** two `low` solves were stopped by the wall-clock safety (372.3 s and 375.6 s on a 60 s nominal
  limit; product `limit.safety`). The tool says such a run "may not repeat"; this one repeated J8 (whose two safety
  stops were 375.6 s and 360.8 s). On a busier machine the result could differ there.
- **Assign 8384 s** against J8's 7895 s (+6 %; level 2 3694 s against 3412 s); the node limits make the result,
  not the time.
