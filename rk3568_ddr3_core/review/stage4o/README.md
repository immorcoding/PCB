# Stage 4o: stage 4 on the board, version F (issue 99)

| Version | Tools | Board commit | Tag | Branch |
|---|---|---|---|---|
| E (stage4n) | `8b807a9` (merged as `f54d30e`) | `57e26b7` | `stage4-verE` | (previous board head) |
| F (this run) | `8a7fce1` (`origin/integration/fanout-tools`, merged as `c838eaf`) | `4ef30ea` (drawn), records after it | `stage4-verF` | `probe/rk3568-tools` (**board head**) |

Inputs of F: the settings of the verified scratch run J8 (`tmp/join/J8`): `core/fan.toml` as a tidy file with J8's
parsed content (`c5dc52e`; `tomllib` and `planning.fanout.data.load` give the same for both); **`core/fan_plan.toml`
= the planner's file with 14 reserved sites removed by hand, as J8 had it — not the planner's plain output**
(`OPEN.md` #84; the planner cannot write it yet, issue 261; F is to be run again with the tool-written file once 261
is done); the board file and `busroute.json` back to the pre-draw state `d72e924` (byte-equal to J8's board), then a
fresh `bga_dump` (`abf16fa`, `752bc49`). Before the long run the loader's whole problem equalled J8's
(`logs_F/input_equal.txt`; `input_check/` holds the check made before the plan file was decided).

## Commands

All from the worktree root, one heavy job at a time, KiCad and the solver only through `core.heavy` (the build entry
has no stage-4 step: no dump / assign / geometry step, and its `route` step refuses this board for the missing
`[route]` groups and copper sketch). No progress-line wrapper; no environment variable set.

1. `python scripts/hpy.py Tools.KiCadDesignTools.planning.bga_dump rk3568_ddr3_core` (`logs_F/bga_dump.log`).
2. `sh scripts/runF.sh`: `planning.fanout.assign` (its solver worker through `core.heavy`), then
   `planning.fanout.geometry` (`logs_F/run.log`, `assign.out`, `geometry.out`).
3. `sh scripts/postF.sh`: draw (`hpy.py ... planning.fanout.draw ... --check out/stage4o/F/drawcheck`), refill + DRC
   (`drc.py --refill`, board saved), fan-out check (`hpy.py ... planning.fanout.check`) (`logs_F/`).
4. `python scripts/cmp_products.py` on both products against J8's (`logs_F/cmp_J8.txt`); `drc.py --refill` on a copy
   of J8's drawn board (`logs_F/drc_J8g_refill_copy.log`, `board_vs_J8g.txt`).
5. `python scripts/views_F.py` (12 pictures, `views.layer_view` through `core.heavy`), `scripts/counts_F.py`
   (`counts.md` / `.csv`), `scripts/supply_table.py` (`supply_table.md` / `.csv`).

## Files

- `views/u1_L1.png` … `u3_L6.png`: each BGA region on L1, L3, L4, L6 (local board mm, 1 mm grid; U1 14.5–38.5,
  U2 x 0.5–13.5 y 10–29, U3 x 13.5–32.5 y 0.5–13.5). L2 / L5 hold no fan-out copper but vias (no pours before stage 5):
  not drawn.
- `counts.md` / `counts.csv`: every number of the run beside J8's expected one, with notes.
- `supply_table.md` / `.csv`: one row per supply net of the SoC.
- `comment_99.md`: comment draft for issue 99 (Chinese), not posted.
- `logs_F/`, `scripts/`, `input_check/`.
