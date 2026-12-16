# BGA fan-out: small supplies (wide tracks, `small_first`, lanes, windows)

什么时候读这页：a BGA has small supplies that leave the ball field as tracks (`[[bga.<ref>.track]]` with a width):
choosing their classes, `must`, `thin`, `join`, `[solve] small_first`, lanes or windows, or reading why one stayed
narrow.

The width classes come from the vendor guide and the official boards (GUIDE §3). Target in GUIDE §7: about 83 % of the
small supplies' length at 0.2 mm; it gives way when it conflicts with balls, pairs or parts.

## Wide tracks as units (issue 178)

A `[[track]]` entry with `wide = "unit"` and its `width`: each track takes k = ceil((width + space) / (track +
clearance)) narrow tracks' room in every strip, one integral flow per class and k (K161), so the model moves vias off
its way and it never passes between two vias that hold one narrow track. One that cannot leaves narrow at `[cost] thin`
(150); each narrow one has its reason (room, ball with the balls named, time, cost) from its layer solved again with it
forced wide. The counting solve counts them narrow. `layers` may name a `power` layer of `board.toml` (only those nets
have tracks there). `join = true`: two neighbours of one net may join (a track between their vias fills that strip, one
wide track out; the join closes the strip between the two vias, K164). Geometry: lanes and 45 degree pieces at their width, their width from
the via where clear (one change at most), `exit_width` from where the track has passed the outermost row of via sites
(else 0.05 less at a time down to its width: a second change, the only one allowed; K168); a joined ball's track from
its via to its lead's (role `join`). The product's balls carry `wide`, `thin`, `join`; the BGA `small`; the geometry and
the check `practice.small`. Benchmark `tests/fanout_wide`.

## `[solve] small_first` (issue 188)

The `[[track]]` entries with a width (selected by `balls` before `nets`) are the small supplies' own level, decided
after the count and kept for the solve with the costs, the low-priority balls and the paths: each in its own lattice
points, at its class width only through strips with the room, a thin start from the via (`thin`, `settle`), widened
near the field's edge (`exit_from`, `exit_width`), two side by side `beside` apart, joined on one via (`join = "ball"`,
needs a shared corner site, K205) or to the other's via (`"via"`). The low-priority balls it holds back are listed with
their blockers; `practice.small_first` in the geometry and the check; `[reference.<ref>] small = { share, edge04 }`.
The level's weights: `model.SMALL_W`.

Modes (meaning in `data.py`): `true`, `"after_count"`, `"guided"`, `"must"` (the `must = true` supplies in a level of
their own, the others best effort), `"lanes"` (below; GUIDE §5's choice). With `"must"` and `"lanes"` the geometry step
widens every small supply's pieces below its class width after everything is drawn, as far as the copper beside them
allows (`geometry.widen_small`: never narrower than drawn, no piece under 0.3 mm, must balls first; not on the
capacitors' layer); such a track may change width any number of times. `[cost] lane_site` (with `"must"`): weighs each
via site a must track's class width needs free by the other balls that want it, so must tracks on two layers share one
row of empty sites (its order against the thin starts: K222). `[cost] small_tight` made best-effort tracks zigzag (K210). Benchmark `tests/fanout_small`.

## Lanes (`small_first = "lanes"`, `planning.fanout.lanes`, issue 211)

The small supplies' via site, layer and way out of the ball field laid before the integer programs (before the placing
model and the parts), group by group (one ball, or two that `join` lets leave as one track; `must` first, the wider
class first, then by name), no solver, no random number (about 10 s on the RK3568 SoC):

- Each group: Dijkstra over (lattice point, direction, thin / class width, the side kept free) on its layers; a strip at
  class width needs via sites free (`data.max_vias`); cost = the sites newly kept free (`[cost] lane_site` times the
  balls that still want them; a site another lane keeps free costs nothing), plus length, bends, signal-layer points; a
  thin start is a prefix only and costs much more. Sites the parts used in a placement without lanes cost `PART_SITE`.
- Guards: a matching (every ball that needs a via keeps a site, each `[[plane]]` net its vias; a way that breaks it is
  searched again with those sites dearer, then closed), and no small supply still without a lane may lose its last way
  out (K242). Then each group is laid again with the others in place, two required groups that come close are tried the
  other way round (`_swap`, K253), and a group without a way has a neighbour moved.
- The solves take the plan as fixed (`B._small`: lane points closed to others, the sites kept free closed to every via,
  in the placing model too). Checked once against the same without lanes: a ball lost releases the nearest group (a
  best-effort one before a required one); a required group is never moved for a best-effort one.
- `[solve] lanes = "must"` (default) lays the required groups only; the others are tracks as without lanes. `"all"` is
  a trial only: it reached 95 % at 0.2 mm but cost about 20 parts (K244–K248).
- A best-effort lane may run thin on any stretch (`THIN_BEST`, `CHANGE`); the check, the parts' rounds and the
  low-priority level thin the best-effort lanes near a lost ball before a lane is released or a part gives way.
- A required (`must`) ball without a fixed lane or with a thin start is listed as short (exit 1).

Product `fan_assign.json` `small_first.level.lanes` (per group: layer, site, lattice points, thin steps, sites kept
free, cost, exit side; `short`, `released` with reasons, the expected share per tier) and `.check`. Benchmark
`tests/fanout_lanes`. Pitfalls: [fanout-lanes](../../../../docs/tools/fanout-lanes.md).

## Windows (`[solve] small_window`, issue 235) and `prefer`

After the paths' rounds the best-effort small supplies are taken window by window (`planning.fanout.window`; per side
the lines that leave by it, joined when their balls touch or their paths share a strip; the window their box to the rim,
two pitches wider), each solved again with the low-priority balls and the plane vias around it for the longest 0.2 run.
A line is laid (a lane of its own at 0.2 from its via to the rim) or released (it keeps its via, path and free flank
sites). A window's result is kept only when the geometry step, run on that BGA, measures more 0.2 on its lines and on
the field, nothing is lost and no finding is added.

- `"B"`: plane vias in a window free; `"A"`: fixed; `"C"` (GUIDE §5): nothing fixed inside a window (pairs kept or laid
  again as a unit, must lanes, via-only balls, passing tracks laid again from their entry, parts on another candidate).
- `small_window_frozen` (default true, with `"C"`): the window's own solution is used inside its box and everything
  outside stays (`window.frozen_got`); cells inside the box that do not fit are tightened and solved again
  (`CELL_ROUNDS`); false: the whole field laid again after each window (for comparison).
- A via site in the window model is a 0 / 1 "via here" of one net; two balls of one net without a join do not share a
  site there (issue 240).
- The values `G_02`, `LEN`, `BEND`, `THIN_START`, `SIDE_RULE`, `HOLD_RELEASED` live in `window.py`. The product's
  `small_window` and the report give each window (lines laid / released, vias moved, model size, seconds, kept or why).

`[[bga.<ref>.track]] prefer` (a best-effort entry): `layers` lists every layer the track may use, `prefer` the one (or
list) the assignment uses: the counts, solves, parts' placing, back-off and paths see only those; the windows see all.
It replaces `[solve] small_window_layers` (exit 2 names the new form). Do not open more layers by a cost instead: it
reached the counts and solves but not the placing model, which then landed elsewhere (K331, K332). Benchmarks
`tests/fanout_window`, `tests/fanout_prefer`. Pitfalls: [fanout-window](../../../../docs/tools/fanout-window.md),
[fanout-small](../../../../docs/tools/fanout-small.md).
