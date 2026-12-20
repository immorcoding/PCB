# Stage 4n: stage 4 re-run on the board, version E (issue 99)

| Version | Tools | Board commit | Tag | Branch |
|---|---|---|---|---|
| C (stage4m) | `3addedf` (PR #219) | `cfb4ff4` | `stage4-verC` | (previous board head) |
| E (this run) | `8b807a9` (`origin/integration/fanout-tools`, merged as `f54d30e`) | `57e26b7` | `stage4-verE` | `probe/rk3568-tools` (**board head**) |

Inputs of E: the board data of issues 222 / 226 / 229 / 232 as in the confirmation copy `i232/r6` (`ff53ef5`),
`[caps] best_effort = "ban"`, `min_segment` above the rule-area block; pre-draw board `5d41e82`, then `sch` +
`pcb-update` (R3 now `RK_0201`), `make_project`, and the courtyards set to body + 0.15 mm by `scripts/patch_crt.py`
on the library and the placed parts (no generator option for it then: OPEN #83, closed by issue 285) (`d72e924`). One heavy job at a time,
all KiCad work through `core.heavy` (`hpy.py`, `hrun.py`, `drc.py`) or the build entry.

## Commands

`T` = job temp `C:\Users\22137\.claude\jobs\bf26d5cb\tmp\stage4n` (scripts copied to `scripts/`), `B` = the board folder.

1. `build rk3568_ddr3_core sch` (netlist with R3 0201; regenerated pages differed only in pin order, restored), `build
   rk3568_ddr3_core pcb-update` (version E then ran `scripts/patch_crt.py B` for the courtyards; since issue 285
   `make_project` writes them from `board.toml`, `courtyard = { from = "body", margin = 0.15 }`: not run any more).
2. `python hpy.py Tools.KiCadDesignTools.planning.bga_dump B` (fresh `out/plan/geo.json`; see "first run" below).
3. `sh scripts/runE.sh <log>`: assign (solver worker through `core.heavy`), geometry, then `acc.py`; `sh scripts/postE.sh
   <log>`: draw, refill + DRC (`drc.py --refill`), fan-out check. Geometry exits 1 on its one finding (the known
   VDD_LOGIC pad block), so draw / DRC / check ran from `postE.sh`. Logs: `logs_E/`.
4. Dump + normalise E (`dump.py` through `hrun.py`, `norm.py`), then `count2.py C E evb1 lp4x`, `extra.py`,
   `chk_small.py` (> `raw/small.txt`), `detour.py C E`, `tables.py` (> `counts.csv`, `raw/counts_table.md`,
   `unplaced_E.md`), `pics3.py` (> `01`-`09`). C's dump and products are stage4m's (`T/../s4m`), the officials'
   `T/../cmp_final/data`.
5. `sh scripts/l3.sh E`: stage4l's `zones_proposed.sketch` poured on a copy of E and measured (as stage4m step 6 for
   C) > `raw/l3_E.log`, `raw/measure_l3E.json`, `raw/l3cu_E.json`.

**First run (not used):** the products were first made from the stale `out/plan/geo.json` (8 Dec; R3 0402, old
courtyards; r6 used the same file). They matched r6 exactly (52 / 64 parts), but the draw step refused them (R3 is
0201 on the board). Logs in `logs_E0/`. The result is the rerun after `bga_dump`.

## Files

- `01`-`07`: same framing as stage4m, columns official EVB1 | C | E. `08_analog_cluster_L6.png`: the analog small
  supplies on L6 (V17-Y21, R20-U21), official | E, part references, one colour per small-supply net.
  `09_south_mipi_L1_L6.png`: the south edge where the MIPI pairs leave, L1 (top) and L6 (bottom), EVB1 | C | E.
- `counts.md` / `counts.csv`: the table EVB1 / LP4X / C / E, notes, the unplaced parts of E (`unplaced_E.md`).
- `comment_99.md`: comment draft for issue #99 (Chinese), not posted.
- `logs_E/`, `logs_E0/`, `scripts/`, `raw/`.
