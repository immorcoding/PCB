# placement: place, ball_field, place_check, escape_check (and the layout step)

什么时候读这页：placing parts from `place.toml`, putting a part beside another, checking a placement (overlaps,
decoupling distance, spacing, edges), or checking that fine-pitch pads have a way out.

**布局一步**（驱动 `layout`）：先 `project.spec_check`（DESIGN.md 的本板取值，`--stage N` 传下去；退出 1 就停），摆位（`placement.place`），在副本上建线序草图（`[layout] sketch`），布局、出线、铜皮草图检查，`layout_probe` 的实测（`[probe]`；这是随 H743 板冻结的工具，见 [frozen-h743.md](frozen-h743.md)）。必需 `[layout] decap_limit`、`[power] ground`；线序草图、铜皮草图（`[copper] sketch`）和 `[probe]` 可以没有，没有线序草图时出线检查在摆好的板上跑。约 70 秒。

## `place`

    -m ...placement.place <board dir> [--pcb <copy>] [--rot REF=ANGLE ... | --rot ANGLE]

- Every part, the outline, holes, rule areas and F.Cu no-pour areas from `place.toml`; unlisted parts are parked below
  the board.
- Outline: `[outline] corner_r` > 0 four lines and four quarter arcs; 0 four lines and no arc (an arc of radius 0 is an
  invalid outline, K84).
- A part may stand beside another on any side (`east_of` / `west_of` / `north_of` / `south_of`; `gap` between the two
  bodies, or with `gap_from = "balls"` between the outermost ball centres read from the board, turned and flipped by
  `ball_field`; `along` the offset along that side), any number of them.
- The core block's `core/place.toml` is moved by `[core] origin` (see [board-folder.md](board-folder.md)).
- The parts of `fan.toml [[bga.<ref>.cap]]` are left to the fan-out: neither placed nor parked, named in its line; a
  position in `place.toml` for one is refused (issue 76).
- `--pcb` / `--rot`: trials on a copy (`REF=ANGLE` per part; a bare angle turns the first part placed beside another).

Rules LAY-1, LAY-7, RTE-1, PROC-13. Benchmarks `tests/place`, `tests/core_block`, `tests/sketch_balls`, demo.
Pitfalls K3, K32 (`board.Remove()` only after every read), K33, K36, K79, K82 (a back-side part's pads are the file
flipped in y, not x), K83, K84.

## `ball_field` (library; used by `place` and `views.sketch_view`)

The ball field of a part placed with `gap_from = "balls"` (issue 141), one place for both steps:

- `box(centres, rot, bottom)`: the box of pad centres turned and flipped as KiCad does (a part on the back at rotation
  0 is mirrored in y, K82);
- `file_field(cfg)` reads the centres without pcbnew from the footprint file the board file names (`LIB:NAME`, K83):
  `<board dir>/<LIB>.pretty`, then for the board's own library a `[[footprints.made]]` table or a
  `[[footprints.derived]]` one's stock source, then KiCad's stock library. No file, no pads, no library name, a part
  not on the board or no board file: an error naming where it looked, never the body.

Rule LAY-7. Benchmark `tests/sketch_balls`. Pitfalls K82, K83.

## `place_check`

    -m ...placement.place_check <board> [--edge REF=SIDE ...] [--allow-under ...] [--not-supply ...] [--rules <board dir>]
        [--big-cap-min SIZE] [--place <board dir>] [--json F]

Values from `[layout]`, `[power] ground`, `[board] origin` of `--rules` or the board file's folder; options override.
Placement metrics:

- placed / parked, overlaps, hole and footprint keep-outs, edges, bottom pads under top pads;
- decoupling distance (each supply pin to its nearest small capacitor) against `--limit` (the driver passes
  `[layout] decap_limit`), room for silk beside headers and test points;
- beside (`--place`, passed by the driver): each part `place.toml` (and `core/place.toml`) puts beside another, on the
  board: on the declared side, the declared gap (bodies, or ball centres with `gap_from = "balls"`), rotation, offset
  along the side (fail); Fab body gap and the ball-field gaps of pad copper and centres (listed);
- LAY-4 spacing (`--rules`, passed by the driver): neighbouring pads on one side with less room than a track
  (w + 2 x clr of `cfg.rules()`: rule-area values inside, the narrowest class outside) or, beside a capacitor of at least
  `[layout] big_cap_min`, a via; one-net pairs and the BGA back-side field listed apart.

Spacing and silk are a report with a count, not a verdict: they do not change the exit code or stop the layout step.
Rules LAY-2, LAY-4, LAY-5, LAY-6, LAY-8. Benchmark `tests/place_check`. Pitfalls K35 (courtyard and Fab bounding boxes
include half the line width), K55 (courtyards exactly touching: DRC reports an overlap).

## `escape_check`

    -m ...placement.escape_check <board dir> <board> --ref U1 [--ref ...] [--window X0 Y0 X1 Y1] [--margin MM] [--layers L1 ...]
        [--plane NET ...] [--max-vias N] [--grid MM] [--origin X Y] [--json F] [--debug REF.PAD PNG]

A way out for each pad of fine-pitch parts (up to `[escape_check] max_vias` vias), on the line-order sketch copy
(`[[layout.escape]]`, `[[route.escape]]`). Layers, ground net, origin, the rule values and `[escape_check]` (margin,
max_vias, grid, plane_nets) from the board folder; options override; no value is built in (exit 2 when `board.toml` lacks
one). Each pad alone, no capacity: for a ball grid it says "容量不在此判"
(a BGA's fan-out is judged by `planning.fanout.check`, see [fanout/check.md](fanout/check.md)). Two BGAs with a 40 mm
window: about 15 s. Rules LAY-2, RTE-13. Benchmark `tests/place_check`. Pitfalls K37 (run it on the sketch copy in the
layout stage), K43 (it lets a single track pass through a BGA's ball field).

## Frozen with the H743 board

`layout_probe` and `via_spots`: [frozen-h743.md](frozen-h743.md).
