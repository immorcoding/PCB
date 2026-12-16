# BGA fan-out: big supplies under the BGA (blocks, neck, pad blocks, the plan step)

什么时候读这页：a big supply must stay connected out of the ball field: writing `[[bga.<ref>.supply]]` or
`[[bga.<ref>.block]]`, reading `neck` failures, using `planning.fanout.plan` and its corridors, or a pad block is cut
into pieces.

Why this comes first: the supplies' ways out are planned before the fan-out is solved, as constraints; the copper itself
is poured after most routing (GUIDE §2). If the via sites and channels are not held now, signals take them and the
supply cannot connect later. Rule RTE-21, PWR-5; copper rules [docs/shape/power-copper.md](../../../../docs/shape/power-copper.md).

## Blocks and `neck` (issue 196)

- `[[bga.<ref>.block]]`: a supply's copper region under the BGA: `rects` (several rectangles), `poly`, or `outline` +
  `holes`; `layer` (default the one power layer); `gap` (each of two blocks sharing an edge keeps half off it); `neck`.
- A net's entries on a layer are one region, cut at the field's edge (the rectangle through the outermost row of via
  sites). `planning.fanout.neck` gives each of the net's vias its widest way out through that region to the field's
  edge, the other nets' vias holed out (pad + clearance or hole + hole to copper, the larger), on the half-pitch lattice
  (exact for gaps between vias); its bottleneck's width, place and the two holes or edges beside it. A via whose pad
  reaches its block joins it. Blocks are closed to other nets' tracks, and `neck` counts their tracks (K215, K216).
- Listed by the assignment (`fan_assign.json` "power", a report line per supply), failed by the geometry step's
  self-check and the fan-out check (`neck`), kept by the fill.
- `neck` in the solve (issue 213): pinch pairs in the models (a via of the net and another net's via that alone pinch
  its way below `neck`) and a guard after the solve. `[solve] pinch = "hard"` (default): such pairs never stand together
  in any model (on the RK3568 copy 55 parts, not 58); `"cost"`: in the placing model with the parts such a pair costs a
  quarter of `[cost] cap` (a part is never given up for it). `[solve] neck_rounds` (3): the guard's solves after the
  first. A guard that bans sites as the ticket first wrote it made things worse on crowded boards (K220); the neck only
  measured afterwards broke whenever a via moved (K219).
- `[solve] neck_by = "ball"` (issue 204, recommended): a supply ball has its way out when any via it reaches on the
  pad layer has one (its own, one it shares, and on a lattice net every via of its lattice piece), as the official
  boards do; the products give both counts. `"via"` (default): every via its own way out. With `"ball"` all five rails
  of the RK3568 copy reached 0.75 (K265).
- `[[bga.<ref>.channel]] mode = "one_side"` + `net`: one of the two rows of via sites beside the channel is kept free of
  other nets' vias, the side picked by the solver; refused when both sides hold a ball that needs them; the channel
  record has `free`, `held`, `left_beside`. A one-sided channel does not open the core's way out: the bottleneck is
  between the ground vias in the core (K192, K193).
- On an even-column array the via sites fall on multiples of the pitch, so a draft's block edge runs through them
  (K191).

## Block shapes (`planning.fanout.outline`, issue 223)

A net's block shapes on one layer (`rect`, `rects`, `poly`, `outline` + `holes`) are merged into one polygon per
connected piece, as copper is drawn: the exact union on the 1e-4 grid, only 0 / 90 degree edges. Two parts meeting at
a corner only are bridged by a square of twice the zone's minimum width; an edge shorter than the minimum width
(`MIN_WIDTH` 0.25, what the draw step writes) between two perpendicular edges is closed (a step, a notch filled, a tab
cut); every closing listed. A shape with 45 degree edges stays as it is and is refused when it touches another of its
net. The draw step writes one zone per piece. Benchmark `tests/fanout_blocks`.

## Pad blocks (on the back-side parts' layer)

A `[[bga.<ref>.block]]` on the capacitors' layer with `vias` is a pad block: the supply pad stands on it, drawn as a
zone. No other net's pad stands by a pad block, unless the block yields: `yield = true` (issue 216) lets other nets'
parts stand in it, the block cut back round them stays one piece of 0.35 mm between its vias and pads (the product
reports the cuts, the draw step keeps the pour out of them); several parts cutting it together are judged after the
solve, not one candidate at a time (K264). A pad block is not a block for `neck` and cannot keep its own balls' via
sites inside it (K212); its self-check also looks at other nets' pads and clearance (K213, K217). Neighbouring pad blocks of two supplies cut each other's copper when drawn (#253; fixed in
the pour stage). The official boards pour the L6 supply after the parts (K263).

## The plan step (`planning.fanout.plan`, issue 204 part two)

The big supplies' plan before the assignment, from the ball map and `[[bga.<ref>.supply]] net, exit (, neck 0.6, gap
0.2)`; no solver. Command and products: [commands.md](commands.md); read with `[solve] plan = "file"`.

- **Piles**: balls of a supply within 2 pitches. Per pile, most balls first, a **corridor**: the cheapest way over the
  via sites (a row or column kept free: 0.75 between the vias beside it at 0.65 pitch; a 0.6 corridor does not fit,
  K268) from a corner of its balls to the outermost row of sites on an exit side; a site costs the balls that still want
  it; another supply's pile and corridor, a ball's only site and another net's `reserve` closed; the lanes' matching
  refuses a way that leaves a ball or a `[[plane]]` net short. A ball of the pile not joined to the corridor gets a
  spur. Every site of a corridor or spur is reserved for the net (K272).
- **Territory** on the power layer: ball cells, cells round the corridors, the eight round each ball, then each supply
  spreads into its sector (towards its exit sides), the rest ground (K269, K270); then half-pitch cells, one piece per
  supply, out to the rule area on the exit sides; `[[block]]` rects with gap, neck, margin 0.22.
- **Pad block** per pile on the capacitors' layer: the squares between four ball positions with two or more of its
  balls (`yield = true`).
- Checked by ball with every other site holding another net's via (`neck.judge`). Exit 1: a supply short of its way.

On the RK3568 copy: parts 60 / 63 with the planned territory (K271), all low-priority balls and five rails out once the
corridors were reserved (K272). Benchmark `tests/fanout_plan`, `tests/fanout_neck`. Pitfalls:
[fanout-blocks](../../../../docs/tools/fanout-blocks.md), [fanout-corridors](../../../../docs/tools/fanout-corridors.md).
