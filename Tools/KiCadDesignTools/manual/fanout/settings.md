# BGA fan-out: settings and the order of the solves

什么时候读这页：choosing `fan.toml [solve]` and `[cost]` values, or reading the assignment's report to see which solve
decided what. What each key means: the header of `planning/fanout/data.py`; this page says what to set and when.

## Recommended set

The current recommendation is in [GUIDE.md](../../planning/fanout/GUIDE.md) §5 (from #249's full run R2). Two of its
keys are not on `integration/fanout-tools` yet: `[solve] limit` (#249) and `lanes = "choose"` (#244); here `lanes`
takes `"must"` (default) or `"all"` (trial only). Until #242 ends the defaults are not final.

- Comparing settings or code: make the run repeatable. `prove = "count"` gives the same product for the same data on
  any machine; a solve stopped by its time limit is not a result, only what was found by then (K63, K174: HiGHS on four
  threads gives different solutions at a time limit).
- Big boards: the time per solve is `[solve] time` (300), the placing model's `cap_time` (120), the paths' total
  `route_time` (absent: no limit; once spent, the rounds that redo a layer stop at the last result and the "why not"
  solves are skipped, listed in the product's `route_cut`). HiGHS's time limit does not count inside its presolve of a
  big model (K172), so a solve may run well past it.
- Use a copy of the board folder for trials; only the last run goes on the real board.

## What the assignment solves, in order

1. **The count, then the costs** (issue 75). Each BGA is solved for the number of balls out first, then with the costs;
   when the solve with the costs ends short of the count, the counting solve's assignment is kept (`solve.kept`).
2. **High-priority balls, then low-priority balls** (issue 156). The high-priority balls are solved as if the others
   were not there; then the low-priority balls alone, counted, with every high-priority ball's via site, layer and ties
   fixed (paths may move). The product has `solve.high` and `solve.low` (out, of, bound, proven, those left). Which balls
   are low priority: `[bga.<ref>.low]`; without a net: `unconnected = "low"` (plan-only) or `unused`.
3. **Three levels** (`[solve] levels = "three"`, issue 243; absent / `"two"`: steps 1–2 as they are). Level 1: the
   high-priority balls with the supply, ground and small-supply vias (mandatory), no part, no lane; only the signal
   balls' via sites and layers are kept. Level 2, the power level: lanes, supply and ground vias decided again,
   back-side parts and their back-off, with the signals held by `level1`: `"pin"` (site and layer; a ball that cannot
   stay is left and named) or `"site"` (layer kept, any of its own sites, `LEVEL1_MOVE` per moved ball). Level 3: the
   low-priority balls. Level 2's balls come from the data (`data.power_level`: ground and `[[plane]]` balls, `[[track]]`
   entries with width, a `[[cap]]` part's rail pad balls). Not with `small_first = "must"`. The product's `levels`: per
   level balls, out, seconds, solves, those at their limit, the largest model. On the RK3568 copy neither mode alone
   reached the two-level result (K337); GUIDE §5 uses `"site"`.
4. **The low-priority level's cost solve** (`least`, issues 167 / 169): with the count fixed, the fewest low-priority
   vias, then `[cost] ring` (weights per ring, ring 1 first) and `[cost] layer` (`{L4 = n}`; `{}`: fewest vias only;
   absent: no such solve). `[solve] least_at_limit = "use"` (issue 241): a solution found by its time limit, or within
   `least_gap`, is used once a check (the count with every low-priority ball pinned there gives the same number out)
   passes; with no solution in time it is solved again 2 x 2 square by square from the count solution. `"discard"` /
   absent: the counted assignment stays and later calls are skipped. `least_nodes` is for benchmarks. The product's
   `solve.low.least_log` lists every cost solve. RK3568 copy: low-priority vias 125 -> 112, in rings 1–2 20 -> 3 (K336).
5. **The low-priority level may move plane vias** off a low-priority ball's last way out (`model._low_room`, product
   `solve.low.room`), and solves once more with the ground / supply vias at the corners of a ball it left
   (`_low_more`); a required ball whose pad-layer way crosses pair units leaves by a via (`_pad_crossers`, K291).
6. **The paths** (the step after the levels, per layer): the flows laid out together; a cell whose bends do not fit is
   tightened and the layer solved again (`model._cell_rows`, the product's `cells`; K118, K276); pair units laid out
   (K288); a path round that is not kept gives back the parts it took (`parts_back`).
7. **Fill** ([planes.md](planes.md)) and the product's own check.

The small supplies (`small_first`), the back-side parts and the big supplies' neck each add their own steps inside
this order: [small-supplies.md](small-supplies.md), [caps.md](caps.md), [power.md](power.md).

## `[solve]` keys: when to change them

| Key | Set it when |
|---|---|
| `time`, `cap_time`, `route_time` | big BGAs; see above. `time` is per solve, not per run |
| `prove` | `"count"` normally; `"all"` only to make the costs minimal too (slow) |
| `seed`, `threads` | leave (threads at most core.heavy's four cores) |
| `levels`, `level1` | step 3 above |
| `least_at_limit`, `least_gap`, `least_nodes` | step 4 above |
| `unit_nodes = "hard"` | a BGA with pairs: the levels' models then know the paths step's rule for a pair's lone way (K340); see [pairs.md](pairs.md) |
| `unknown` | `"stop"` (default): a solve the later steps hang on that found nothing even at `model.RETRY` x its time stops the step (exit 2, naming it); `"go"` goes on without it and marks the product (a failure of its check). `tests/fanout_retry` |
| `small_first`, `lanes`, `small_window`, `small_window_frozen` | [small-supplies.md](small-supplies.md) |
| `neck_by`, `pinch`, `neck_rounds`, `plan` | [power.md](power.md) |

## Via sites (`[bga.<ref>]`, `[cost]`)

- **Edge row**: every via on the outermost row of via sites costs `[cost] edge_site` (300, on by default, above every
  other cost); the product's `edge` lists each with what holds its ball's other sites. Set above `split` it can make a
  pair cross and split (K111).
- **Outward sites** (`outward`, default true; issue 161): a ground or supply ball of ring 1 may take a via site one pitch
  beyond its pad, inside the rule area (offered only where the rule area leaves room). `[cost] ring_out` (default 0)
  nudges a ring-1 via to its outward site (K256).
- **Empty positions** (`empty_sites`, issue 206): an empty ball position as a via site for the balls straight beside it
  that need a via; a must track may then keep only the side beside two empty positions free. On the RK3568 copy it
  made the result worse (K223, K282); off by default.
- **Corridors in the footprint** (`corridor_sites`, default true; `corridor_len`; issue 226): straight runs of empty
  positions with balls on both sides (`data.find_corridors`) offer via sites on their line (each empty position's
  centre and the midpoint between two); the room each corridor position loses costs `[cost] corridor` per track and
  layer; the products list each corridor's via rows and room, the check has the item `corridors`. Benchmark
  `tests/fanout_corridor`.
- **Reserved rectangles** (`[[reserve]]`): the sites whose via meets a rectangle take that net's via or none (room for a
  back-side pad). **Channels** (`[[channel]]`): power channels hard, `mode = "avoid"` soft (`[cost] channel` per site
  with a via), `mode = "one_side"` ([power.md](power.md)).
- **Pins** (`[[pin]]`): fix a ball's layer or site by hand; use sparingly, with a reason (GUIDE §3).
- `track_min` (`[bga.<ref>]`, issue 171): the single tracks' width in the narrow places and the width the strips'
  capacity is counted at (track_min + clearance). The same assignment drawn with a wider track may not fit (K135).

## `[cost]`

Each weight's meaning: `data.py`. Two decisions that bind: a cost added to the objective, even one unrelated to some
balls, makes those balls move among equal solutions (K108, K123); compare runs with and without a weight on the same
data only. The objectives are lexicographic where it matters (the count before the costs; parts before corridor room,
K287), so a weight never buys back a ball or a part.
