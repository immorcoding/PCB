# BGA fan-out: start here

什么时候读这页：any work on a BGA's fan-out with `planning.fanout.*` (any orthogonal ball grid): to find which page
answers your question.

**Read first: [GUIDE.md](../../planning/fanout/GUIDE.md)** (the usage guide, draft for #242): what the fan-out decides,
where it sits in the board's flow, the data to prepare, the commands, the recommended `[solve]` set, how to read the
result and what to check first when something goes wrong.

The meaning of every `fan.toml` key is in the header of `planning/fanout/data.py` (one place; these pages give what to
set and when, not what each key means).

## What it is

Per BGA, decided offline and committed as products, never hand-edited (a human intervention is a `fan.toml` entry,
e.g. `[[pin]]`, then a rerun):

1. `planning.bga_dump` writes the board as `geo.json`;
2. `planning.fanout.plan` (optional, with `[solve] plan = "file"`): the big supplies' blocks and corridors,
   `fan_plan.toml`;
3. `planning.fanout.assign`: an integer program per BGA on its ball lattice decides each ball's layer, via site and
   path, the supply and ground vias, the small supplies, the pairs, the back-side parts, the fill vias:
   `fan_assign.json` / `.txt` / `.log`;
4. `planning.fanout.geometry`: the assignment drawn by plain geometry, with its own check: `fan_geom.json` / `.txt`;
5. the `route` step of the build: `planning.fanout.draw` puts it on the board (after comparing the product with a fresh
   drawing), routes files start from its track ends (`planning.fanout.read`), and `planning.fanout.check` reads the
   board and judges it.

Not done by it: routing outside the rule area, length matching, large pours. Not supported: staggered ball grids,
blind / buried vias. Rules RTE-13, RTE-4, LAY-2, PWR-5, RUL-12, RTE-16, RTE-21.

## Pages

| Page | Read it when |
|---|---|
| [commands.md](commands.md) | running a step: commands, inputs, products, exit codes, the solver's Python, benchmarks |
| [settings.md](settings.md) | choosing `[solve]` / `[cost]` values: the order of the solves (levels), time limits, what to change when |
| [check.md](check.md) | reading `planning.fanout.check`'s failures and lists on the board |
| [geometry.md](geometry.md) | the geometry step: widths, spacing, width changes, short segments, cells, the local repair, its findings |
| [pairs.md](pairs.md) | differential pairs inside the ball field: units, classes, pitch, lone lengths |
| [planes.md](planes.md) | ground and big-supply balls on the pad layer: via ratio, ties, lattice, links, fill vias |
| [power.md](power.md) | supply blocks under the BGA, `neck`, pad blocks, the plan step and its corridors |
| [small-supplies.md](small-supplies.md) | small supplies as wide tracks: classes, `small_first`, lanes, windows, `prefer` |
| [caps.md](caps.md) | back-side capacitors and other parts under the BGA |

Pitfalls, by topic (the index by number is [docs/tools.md](../../../../docs/tools.md)):
[solver](../../../../docs/tools/fanout-solver.md),
[levels and runs](../../../../docs/tools/fanout-levels.md),
[geometry](../../../../docs/tools/fanout-geometry.md),
[widths](../../../../docs/tools/fanout-widths.md),
[pairs](../../../../docs/tools/fanout-pairs.md),
[pairs on the RK3568](../../../../docs/tools/fanout-pairs-rk3568.md),
[planes](../../../../docs/tools/fanout-planes.md),
[blocks](../../../../docs/tools/fanout-blocks.md),
[corridors](../../../../docs/tools/fanout-corridors.md),
[small supplies](../../../../docs/tools/fanout-small.md),
[lanes](../../../../docs/tools/fanout-lanes.md),
[windows](../../../../docs/tools/fanout-window.md),
[capacitors](../../../../docs/tools/fanout-caps.md),
[parts](../../../../docs/tools/fanout-parts.md).

## Words

- **High-priority / low-priority balls** (issue 234, K327): two batches given by the data (`[bga.<ref>.low]`); every
  ball not named low is high priority. The low-priority balls are solved after the others and drawn as signals.
- **Plan-only balls**: balls without a net planned like low-priority signals (`unconnected = "low"`), never drawn.
  `unused = [balls]` leaves listed balls without a net out altogether.
- **Plane nets**: ground and the `[[plane]]` supplies (vias per ball, ties). **Small supplies**: `[[track]]` entries
  with a width (leave as wide tracks). **Via-only balls**: `[[via_only]]` (a via of their own, no track end).
- **Strip**: the gap between two neighbouring ball positions (pad layer) or via sites (other layers); **cell**: the
  square between four; **lattice point / node**: the assignment's graph.
- **Unit**: a differential pair that leaves as one flow of width 2 ([pairs.md](pairs.md)).

## Known limits and decisions that bind

- The products are committed and never hand-edited; the draw step refuses a product that a fresh drawing does not
  reproduce (exit 3).
- Derive, don't copy: the official reference boards are a cross-check (their numbers in `[reference.<ref>]`), never
  pinned coordinates.
- Two rounds without reaching the goal: stop and find the cause; do not add time or tune weights (GUIDE §8).
- A run of the assignment loads the geometry step's code mid-way: do not change the tools while a copy is being
  solved (K267).
- Neighbouring pad blocks of two supplies cut each other's copper when drawn (#253): fixed in the pour stage.
