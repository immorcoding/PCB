# Benchmarks (`tests/`)

什么时候读这页：a benchmark failed and you need to know what it covers, you change a tool and look for its benchmark,
or you add a fixture. How to run them: [build.md](build.md) (`regress`).

Each benchmark is a folder under `tests/` with a `check.py`, run by `regress`; "demo" = the whole-board bench
`regress --board demo`. A fixture folder is named after the case it stands for (ball pitch, layer count, topology),
never after a board (PROC-17). The BGA fan-out's benchmarks (`fanout*`, `shared_via_angle`) are listed on
[fanout/commands.md](fanout/commands.md).

Tools without a benchmark of their own: `planning.bga_*`, `power_ties`, `layout_probe`, `tune_sites`, most of
`finishing.*` and `views.*` (the list is T12 in [docs/tools-skills-backlog.md](../../../docs/tools-skills-backlog.md);
`finishing.*` and most steps are covered by `regress --board demo`).

## Core, text and reports

- `board_diff`, `boardtext`, `compare_runs`, `uuids`: small texts in a temp folder.
- `heavy`, `lock_wait`: the heavy lock (its own `PCB_HEAVY_LOCK`).
- `band_metrics`: issue 88's three fixtures drawn by pcbnew, five lines 0.30 apart (straight, one pulled aside, a nested
  detour) against the numbers by hand; a rule area, a pour keep-out, two lines, one line, concentric arcs, the build's
  bundles; no DRC, about a second.

## Rules and project

- `drc_tools`: canary, matching (a `'B.Cu'` layer clause kept, a real B clause dropped), probes, length windows.
- `rule_reading`: `rules.condition`, `busroute.profile` and `dru_match`'s probe condition, pure Python: in-area values
  read beside outside-area rules written with negated area terms, five unclear conditions refused (issue 132).
- `len_rules`: the length convention against DRC, the `length_groups.json` fields, pair rules, must-fail data; a
  reference pair with stubs only gets no window, below the DRC report's 499 unconnected items and over it (626; issue
  158); fixture `6layer_pairs_die/`.
- `impedance`: closed forms, published numbers, layer purposes and delay; fixtures named by layer order
  (`6layer_sgpsgs/`).
- `make_project`: stackup table; small boards in a temp board folder; the pair classes' `diff_pair_via_gap`.
- `init`: the skeleton and `init --from`, the driver's pre-flight on every step, rule areas from `place.toml` into the
  rule file's block and the rule fixture with three areas of its own names; about 2 minutes, `--full` or
  `INIT_FULL=1` adds the fixture without rule areas.
- `area_values` (issue 130): fixture `three_areas_6layer/`, three areas in three groups; make_project's groups and the
  bytes without values, the reader's per-area values, a stale rule file, busroute's per-area widths / vias /
  clearances, the rule fixture with the profile's per-area cases and the ticket's table t1 .. t7 in each area,
  `area_at`; the board has a core block; about 6 minutes.
- `spec_check`: fixture `profile_c_6layer/` with its `routes_bus.py`.
- `footprint` (issue 143): fixture `chip2_grid065_grid080/`, three two-pad chips with Rockchip's land patterns, a
  636-ball 0.65 mm grid with 148 empty positions and a 96-ball 0.8 mm grid, made by make_project and checked by hand
  and as pcbnew reads them; the 636 against the hand-drawn one in `ref/`, the 96 against KiCad's FBGA-96; silk
  "sides"; `fp_find` with and without a match; eight must-fail tables; `fp_view`'s seven pictures into
  `out/regress/footprint/`; about 10 s.

## Schematic

- `kisch`, `sheet`.
- `table_symbol` (issue 136): fixture `bga16_3units/`, a 4 x 4 BGA in three units on two pages, ERC 0, the netlist by
  hand; must fail: a pad missing from the table, an empty type, two balls' nets swapped; about a minute.
- `erc_gate` (issue 205): copies of the same fixture: no list; three single-pin nets with both lists; each kind of
  mismatch fails naming it; the driver's sch step runs the gate and its pre-flight names a missing list file; about
  40 s.
- `pad_to_die`: the same fixture's footprint and lengths written as KiCad writes them, the same bytes twice, a changed
  / deleted / stray length and a ball without a pad; DRC's `length` and `core.netlength` on a board placed from it.

## Placement, copper, views

- `place`: place, place_check's beside item and the driver's layout step; fixture `main_mem_west_north/`;
  `gap_from = "balls"` placed and judged; the outline with `corner_r = 0` (no arc, DRC 0 `invalid_outline`); about a
  minute.
- `place_check`: place_check and escape_check.
- `sketch_balls` (issue 141): `placement.ball_field.box` against pcbnew's own flip and turn (3 footprints x 4
  rotations x 2 sides); `views.sketch_view`'s positions against the placement step's to 0.001 mm (fixture
  `core_back_a1/`); the must-fail cases of `file_field`; the placement picture of a board without a copper sketch;
  about 8 s.
- `core_block` (issue 71): fixture `block_bga5x5_mem_east/`, a core block built on two boards with different
  `[core] origin`: placement, bga_dump, the fan-out's geometry and drawing, busroute, len_rules; every item on the
  second board the first's moved to the nanometre; must fail: rotation, mirror, an angle in origin, `core/` without
  `[core]` and the reverse, a part / `fan.toml` / length group in both places; about a minute; `--store` rewrites the
  block's fan-out products.
- `cu_sketch`.
- `copper_planes` (issue 77): a six-layer board in a temp board folder with two ground planes and a power plane,
  ground net VSS, a rule area with its own minimum width 0.1: the sketch checked and six must-fail variants, the
  zones' minimum widths, KiCad's fill and the measure, plane slots and a block's neck on L3, the copper table's general
  part, the pour report's return paths, four stitching via sites, the copper step without power groups; about 15 s.
- `supply_check` (issue 78): a 5 x 5 array of 0.65 mm pitch on a six-layer board, three rails with an L3 zone each,
  one kicad-cli refill: two balls tied on L1 (2 ways each), a rail cut off by a row of ten vias (listed, exit 0), a
  0.15 corridor of L3, three balls in a neck (0.30 on L3, named with its place); widths by hand to 0.02 mm; exit 2
  cases; the route step's call (dry run); about half a minute.
- `pour_islands`, `finishing` (fiducials, teardrops, silk_refs), `views`.

## Routing and length planning

- `busroute`: `check.py` with `bench_routes`, `bench_tune`, `bench_ties`, `bench_obstacles`, `bench_multipad` (nets
  with three pads: daisy chain, fork at a via, must-fail forks and gaps, origin from `board.toml`), `bench_midleg`
  (issue 150: lanes joining and leaving inside a straight leg, a bundle of two track widths; DRC clean, every corner 45
  degrees; six must-fail cases); fixture `bga065_bga080_6layer/`.
- `pair_check`: five pairs of a real 0.65 mm BGA (the RK3568's ball positions and in-package lengths) drawn as the pair
  prototype of #37: ears, a via-pair layer change, a pair serpentine; the uncoupled prediction against DRC, the budget,
  four must-fail cases (an ear inward, ears on the longer line, a skew rule missing one line, P and N on different
  layers); fixture `bga065_pairs_6layer/`, two DRC runs.
- `planning`: measure, check, serp, plan; fixture `6layer_split_clock/`.
- `track_shape`: fixture `6layer_empty/`.

## Whole board

`demo_board/expected.json` for `regress --board demo` (see [build.md](build.md)): step exit codes, the rule fixture,
the schematic checks, the final DRC with schematic parity by type, unconnected items, the byte lane's spread and the
address window. About 12 minutes; not part of the default run.
