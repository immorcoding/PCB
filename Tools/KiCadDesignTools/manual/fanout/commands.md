# BGA fan-out: commands, products, exit codes

什么时候读这页：running one of the fan-out's steps (dump, plan, assign, fill, geometry, draw, read in a routes file),
reading its products, or finding its benchmark.

All commands from the repository root, prefix `python -m Tools.KiCadDesignTools.`; `<board dir>` is the board folder.
`fan.toml` and the products live in the board folder or in its core block `core/` (there each BGA's recorded centre is
in the block's coordinates, the same bytes on every board; see [../board-folder.md](../board-folder.md)).

## `planning.bga_dump`

    planning.bga_dump <board dir> [board] [--out geo.json]          (KiCad's python)

The board as `geo.json` (pads, vias, tracks, zones, rule areas, keep-outs, stack, rule values with `area_values` per
rule area, `extend` (the default `stub`), `min_seg`, `min_seg_k`, the parts' footprints `parts`) for the planners. Rerun
it after the placement, the rule areas or the rule values change. Pitfalls K29 (`FromMM` takes no numpy float), K92.

## `planning.fanout.plan` (optional)

    planning.fanout.plan <board dir> [--fan F] [--out DIR] [--no-png]

The big supplies' plan before the assignment, from the ball map and `[[bga.<ref>.supply]]` (`net`, `exit`: the sides
the copper leaves by, a fact of the layout). No solver; the same data give the same bytes. Products next to `fan.toml`:
`fan_plan.toml` (`[bga.<ref>]` blocks and reserves; read by the assignment with `[solve] plan = "file"`, and then a
hand-written `[[block]]` / `[[reserve]]` beside it is refused), `fan_plan.txt`, `fan_plan.png` (matplotlib). Exit 0
every supply has its way, 1 one has not (listed), 2 data. What it plans: [power.md](power.md). Benchmark
`tests/fanout_plan`.

## `planning.fanout.assign`

    planning.fanout.assign <board dir> [--fan FILE] [--out DIR] [--time S] [--share never|auto|always] [--capacity]

Any Python >= 3.11 starts it; the solve runs in a Python with numpy and scipy (`PCB_SOLVER_PY`, else `python` on PATH),
one worker process through `core.heavy`. Offline, from `geo.json` and the nets alone, so it can run before the
placement is final (it judges the layer count). Fixed seed, at most four threads, a time limit per solve
(`[solve] time`, `--time`).

- One integer program per BGA on its ball lattice: each ball's layer, via site and the strips it passes; supply and
  ground vias; signals from the pad or through a via; pairs; supplies that leave as tracks; power channels and pinned
  items (`[[pin]]`) hard. The order of the solves and the keys that change it: [settings.md](settings.md).
- A shared via only when a pass without sharing left something; each one listed.
- Line groups (`[[group]]`): stubs pulled to each group's target, their order, inversions against the far end and the
  swap table reported. Tracks of two groups that cross change tails where both may leave by the other's side; the
  rest is listed in `crossings` and not drawn.
- A pin whose net KiCad names `unconnected-(...)` is a ball without a net (K64).
- At the time limit the best found is written and the balls left are listed. `--capacity`: count only (how many balls
  get out).
- At its end it runs the fill (below) and the product's own check (`fanout/product.py verify`).

Products: `fan_assign.json`, `fan_assign.txt` (the report), `fan_assign.log` (each model's size and time), BGA-centre
coordinates; committed, never hand-edited. A back-side part not placed does not change the exit code: read the report.

Exit: 0 every signal ball out and every supply ball with a via (or within reach over ties); 1 something left (a ball,
a supply ball without a via, a `[[plane]]` net short of its vias; the product is written); 2 data the tool cannot work
with (also a solve the later steps hang on that found nothing, with `[solve] unknown = "stop"`); 3 the product failed
its own check (a defect of the tool).

`PCB_FANOUT_DUMP=<folder>` pickles each BGA before the first placing model and before the paths, so that one step can
be replayed alone without a full run. A full run on the RK3568 (636 balls) takes about 50 minutes; leave at least 6 GB
of free memory and do not let the machine sleep (GUIDE §9). Try settings on a copy of the board folder.

## `planning.fanout.fill`

    planning.fanout.fill <board dir> [--fan FILE] [--assign FILE] [--out DIR]          (pure Python, seconds)

The plane nets' vias filled in last (issue 187); `assign` runs it at its end, the command does it alone again on an
existing `fan_assign.json` (a change of `fill` only, no new solve). What it fills and why a site is refused:
[planes.md](planes.md). Benchmarks `tests/fanout_fill`, `tests/fanout_neck`.

## `planning.fanout.geometry`

    planning.fanout.geometry <board dir> [--fan FILE] [--assign FILE] [--out DIR]          (pure Python)

`fan_assign.json` drawn by plain geometry, no solver, the same bytes on every run: vias, dog-bones, leads to the track
ends (`stub` outside the rule area), ties, lattice, links, fill vias, the back-side parts, pad blocks; then its own
check and the local repair. Product `fan_geom.json` + `fan_geom.txt` (BGA-centre mm on the 0.1 um grid, K101;
committed, never hand-edited). Exit 0 everything drawn and clean; 1 something left out or a finding (the product is
written; pin it in `fan.toml`); 2 data. Details: [geometry.md](geometry.md). The assignment also calls the geometry
step's code (`cell_jams`, K138).

## `planning.fanout.draw` (the route step runs it)

    planning.fanout.draw <board dir> [board] [--geom FILE] [--check DIR] [--ignore-lock]          (KiCad's python)

`fan_geom.json` into a board file as tracks and vias, by busroute's text writer, group `fanout` (owns no net: a rerun
replaces only its own copper; a routes file that owns a net replaces the fan-out's copper of that net with its own
route, which starts with `read`'s `lead`).

- Each BGA round the centre the product records (a core block's moved by `[core] origin`); refuses a part that does not
  stand there or is not the one the fan-out was made for.
- First places the back-side parts of `fan_geom.json` `capacitors` (pcbnew: side, orientation, position, each pad
  checked against the product; parts not placed are taken off the back, K159).
- The dog-bones of each shared via go into a KiCad group `fanout_shared_via_<ref>_<balls>`, which the profile-C rule
  `corner_shared_via` lets meet at 90 degrees (K68); a lattice net's pad-layer copper into `fanout_lattice_<ref>_<net>`
  (rule `corner_lattice`, down to 44 degrees; K145).
- A pad block is one zone per connected piece (`fanout-pad:<net>`, its holes as the zone's holes, minimum width
  written out); a second draw keeps the zones wanted as they are (their fill too) and adds missing ones before it
  removes the rest, so it changes no zone (K274).
- `--check DIR`: the geometry drawn again first and compared byte for byte; a product edited by hand or out of date
  stops it (exit 3, nothing written).

The route step runs it after placement and pours and before the groups, when the board folder has a `fan_geom.json`
(`<out>/route/fanout_draw.txt`). Exit 0 written; 2 data (no product, another part, KiCad's lock); 3 `--check` failed.
Benchmarks `tests/fanout_geom`, `tests/shared_via_angle`, `tests/fanout_caps`, `tests/fanout_blocks`. Pitfalls K51,
K68, K132, K145, K154, K159, K274.

## `planning.fanout.read` (library, in routes files)

    read.load(<board dir>[, board])          in a routes file: read.current(job.board)

The fan-out's track ends: `stub(ref, ball)`, `stubs(ref, side=, layer=, group=, nets=, pair=)` in busroute's lane order
(left to right going out), `net(ref, net)`, `lead(ref, ball)` (the ball's copper as busroute route pieces, pad to track
end), `track(ref, ball)` (as drawn, with widths), `vias(ref)`. The board folder's product or its core block's; local
board mm, or with a board given that board's frame (a routes file of `core/`: the block's); a board where the BGA does
not stand there is refused. Example: `read.current(job.board).lead("U1", "AG24")`. Pitfall K100.

## `planning.fanout.check` (the route step runs it)

Reads the board and judges the fan-out, independent of the solver: [check.md](check.md).

## Benchmarks

| Benchmark | Covers |
|---|---|
| `tests/fanout` | the assignment: a synthetic 8 x 8 array solved by hand in the docstring with variants; the real 636-ball package (`bga065_636ball_6layer/`, with pairs `..._pairs/`) against the survey's four cases: stored products checked (about 15 s); `--full` or `FANOUT_FULL=1` solves them again (about 5 minutes), `--full --store` rewrites them; planes (14 small arrays enumerated exhaustively), low-priority balls, `plane_via` |
| `tests/fanout_geom` | geometry step, draw and read: a 5 x 5 array drawn point by point, the stored RK3568 assignments drawn and checked, 0.8 mm memory, the H743's BGA, cells, pairs, `space`, links, width changes; about 110 s |
| `tests/fanout_check` | the check on a 5 x 5 array built by pcbnew with the profile-C rule files: one positive, negatives each failing on its own item |
| `tests/shared_via_angle` | the corner exception at shared vias: DRC with and without `corner_shared_via` |
| `tests/fanout_wide`, `tests/fanout_small`, `tests/fanout_lanes`, `tests/fanout_window`, `tests/fanout_prefer` | small supplies ([small-supplies.md](small-supplies.md)) |
| `tests/fanout_caps` | back-side parts (`synthetic232`, `parts232.py`, `--only232`) |
| `tests/fanout_pairs`, `tests/fanout_corridor` | pairs, unit nodes, corridors in the footprint |
| `tests/fanout_fill`, `tests/fanout_neck`, `tests/fanout_blocks`, `tests/fanout_plan` | fill, neck, block outlines, the plan step |
| `tests/fanout_levels`, `tests/fanout_least`, `tests/fanout_retry` | three levels; the low-priority cost solve at its limit; a solve not dropped on the wall clock (`unknown`) |
| `tests/fanout_repair` | the geometry step's local repair |
| `tests/core_block` | the products of a core block on two boards |
