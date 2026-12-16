# BGA fan-out: the geometry step (`planning.fanout.geometry`)

什么时候读这页：the geometry step reports findings or leaves something out, or you set the widths and spacing the
fan-out is drawn with (`wide`, `bone`, `tie`, `stub`, `track_min`, `[geometry] space`, `lane_shift`). Command and exit
codes: [commands.md](commands.md).

The step draws `fan_assign.json` by plain geometry (no solver, the same bytes every run) and checks what it drew. Its
product `fan_geom.json` / `.txt` is committed; the draw step refuses a product that a fresh drawing does not reproduce.

## What it draws

- A via at every via site the assignment uses, none anywhere else (outward sites and empty positions too, with their
  straight dog-bones).
- Dog-bones (a supply or ground ball's at `bone`).
- Each leaving ball's lead from its pad or via through the strips of its path to `stub` outside the rule area (default:
  the rule values' `extend` from `geo.json`, where busroute changes to the class width): square through every strip at
  its lane, one 45 degree piece between two strips, the 45 degree pieces of one cell spread to keep the clearance (a
  lead gives way inside its own pad or via).
- Ties between orthogonally adjacent balls of one plane net (`tie`), the lattice, links and fill vias
  ([planes.md](planes.md)); pair units ([pairs.md](pairs.md)); small supplies' widths ([small-supplies.md](small-supplies.md));
  back-side parts and pad blocks ([caps.md](caps.md), [power.md](power.md)).
- The track ends with layer, side, position, width and order along each side.

Not drawn, and listed: balls the assignment left, tracks it lists as crossing, plan-only balls (their plan still holds:
a planned via stands for the lanes, cells and moves as a drawn via does, and plane copper keeps off planned vias and
paths; finding `plan`). The assignment's plan is not seen by anything drawn after it unless the step takes it in
(K136).

## Widths and spacing (`fan.toml [bga.<ref>]`, `[geometry]`)

- The rule area's track width is the narrow width everywhere it is needed. `track_min`: the single tracks' width in the
  narrow places (lanes and signal dog-bones; supply and ground dog-bones and links keep the area's narrowest), within
  the area's width range, not above `wide`.
- `wide`: the width where a piece is clear at it (within the rule area's width range). A wide piece needs exactly
  wide + clearance from another lead and is at least three widths long (the tool's own).
- `bone`, `tie`: not below the area's narrowest width. A tie the assignment chose is drawn with `tie` (without `tie`:
  exit 2) and is a finding when not clear, never left out.
- `[geometry] space` (track to track where a strip or cell has room, the clearance where not; no effect where the
  area's clearance is that already). Order of preference in a strip: wide + space, track + space, track + clearance,
  the first that fits; a cell gives up its wide lanes before its space. Space gives way where it does not fit: a cell
  whose bends do not fit, or that leaves a segment below the shortest, takes that cell and the strips at its sides at
  the clearance, else the whole layer without space; no other layer changes. A piece is widened only where it keeps
  space from the other leads (K139: space before wide; K140, K141: judge a whole track, not piece by piece).
  The product's `spacing`: least gap, share at the clearance and below space, per layer all and in the ball field.
- Width changes: a track's width changes once at most, from its pad or via outward narrow up to its last tight place
  and wide from there (a pair unit's two at the same place). A strip whose end track misses its width at a pad or via
  by at most `[geometry] lane_shift` (default 0.005) moves that much where the other end has room; none at the sides of
  a cell that does not fit before any move (K328). Products `steps` (per layer and kind: tracks, changes, the most on
  one, the shortest run) and `lanes` (strips and tracks moved). The small supplies' own changes:
  [small-supplies.md](small-supplies.md).
- `narrow`: with `wide` or a `[[track]]` width, per layer the share narrower than wanted and the median distance from
  the last narrow point to the rule area's edge.

## Cells, short segments and the repair

- A cell whose bends do not fit (three bends in one 0.8 mm cell, K99) moves the tracks of one strip at its sides, then
  of two, within their room, the smallest move first, and keeps the move only when the cells and the tracks through
  them are clear; what still does not fit is listed with what is missing. The assignment tightens such cells and solves
  the layer again before this step (`model.cell_jams`, the product's `cells`; K118, K276); the step's code is the one
  the assignment calls (K138).
- Shortest segment: inside the rule area every piece is at least `min_seg_k` x its own width (from the rule values,
  default 1.0, user 2026-12-11; K300); wholly outside it the rule file's `min_seg` as well. The rule file has matching
  `bga_min_segment` rules in the rule-area block (made by `make_project`). Cells are laid with each track's own width; a
  piece the width steps left too short is narrowed to a width it is long enough for (`fit_short`).
- The local repair (`planning/fanout/repair.py`, pure Python, K301): wherever the copper as drawn breaks a rule
  (short, clearance, hole, pair_gap), the tracks round it keep their topology and directions, each line's offset is
  the variable, the rules linear rows, the least total move (an LP); a straight piece out of a via before the first 45
  degree piece is tried when it has no solution; kept only when that neighbourhood is clean and nothing new breaks
  (`repair` in the product), else reported. A `cell` finding is dropped where the copper drawn there breaks no rule.
  Its numbers are the tool's own: `MOVE_MAX` 0.15 mm, `WINDOW` 1.5 pitches, `PIVOTS` 400, `MAX_ROWS` 300. Benchmark
  `tests/fanout_repair`.

## Self-check findings (exit 1, each with its place)

Clearance between copper (with the balls on both sides), hole to track, shortest segment, 45 degree corners (the 45
degree pieces keep 1 um more than the clearance), strip room, `cell` (bends that do not fit), `tie` (a chosen tie not
clear), `corner` (ties or dog-bones of one net crossing or meeting at 90 degrees or less outside their pads and vias),
`pair_gap` ([pairs.md](pairs.md)), `plan` (a track or via nearer to a planned via than the rules, plane copper nearer to
a planned path than the clearance), `lattice`, `fill`, `neck` ([power.md](power.md)), `steps`. Measure gaps in the
product on the 0.1 um grid (K101); a "just short" lane is mostly the 0.1 um judging margin (K142).

Rules RTE-13, RTE-4, PWR-5, RTE-16, RUL-12. Benchmarks `tests/fanout_geom`, `tests/fanout`, `tests/core_block`,
`tests/fanout_wide`, `tests/fanout_small`, `tests/fanout_repair`. Pitfalls: [fanout-geometry](../../../../docs/tools/fanout-geometry.md)
(K68–K138) and [fanout-widths](../../../../docs/tools/fanout-widths.md) (K139–K328), notably K70, K99, K113, K114
(`space` is one value for the whole board), K121, K135, K137, K143, K290, K292, K303.
