# BGA fan-out: differential pairs

什么时候读这页：a BGA has differential pairs: declaring and classing them for the fan-out, setting their width and
pitch in the ball field, or a pair is split, crosses another track, or is lost. Pairs outside the fan-out (routing,
rules, `pair_check`): [../pairs.md](../pairs.md).

## Which nets are pairs

- `board.toml [[pairs.group]]` (`bases`: `<base>_P` / `<base>_N`) is the one declaration every tool reads; a `fan.toml`
  that declares pairs is refused.
- `board.toml [pairs] detect = true` (issue 222) makes every differential pair of a BGA one unit: found by name (`_P` /
  `_N`, last letter P / N, `DP` / `DM`, `P_IN` / `N_IN`); `[[pairs.pair]]` adds one, `[[pairs.not]]` excludes nets.
- Each pair must belong to a `[[pairs.class]]`: width / gap from a net class's `diff_pair`, numbers, or the BGA's
  `pair_width` / `pair_gap`; layers by default the signal layers with ground and no power beside them; `uncoupled_l1`,
  `uncoupled_via`, `late`. A `late` pair is a unit like any other (strict among low-priority pairs; only its lone length
  is free).

## How a pair leaves (the assignment)

- A pair leaves as one **unit** where it can (issue 160): its two tracks each run alone at most `fan.toml [pairs] join`
  (lattice steps, at least one) to a node where they meet, from there one path of width 2 (two tracks of every strip,
  side by side, P and N in the order the meeting gives, an integral flow: K106), so the model moves vias off its way by
  itself. Each unit is a flow of its own (K110, K116). A class's layers only; a via pair on two adjacent sites (in line at
  right angles to the nearest side preferred, `[cost] pair_line`); a unit takes `pair_k` narrow tracks.
- A pair that does not leave as a unit costs `[cost] split` (far below a ball out); a way estimated longer than
  `[pairs] uncoupled` costs half of it. Every pair that is no unit carries why (join, room, far, ball with the balls
  named, time), from its layer solved again with it forced to a unit (K117). A pair leaves by one side; one whose two
  paths would part round a corner of the array gets a flow of its own (K71).
- The counting solve has no units; the low-priority level keeps them: low-priority pairs are units or nothing (the plane
  vias on their corners may move there).
- A pair track's lone way (start node to meeting node) must not be crossed by another track arriving at its lattice
  points. The paths step finds such a crossing only when the units are laid out (`product.unit_faults`, then `block`
  closes the node and the layer is solved again, which can lose a ball: K288). With `[solve] unit_nodes = "hard"`
  (issue 246, recommended) the levels' models carry that rule (`model._unit_nodes`, one row per ball of a unit and node
  on its ways); the model grows by one variable per node and can take longer to prove (K340).
- From a via on a line centre a pair's track runs one step more alone (`data.pair_steps`) and passes no other centre
  via's lattice point; its first cell needs no shortest-segment leg on the side it comes in by (K286, K290).
- A required ball whose pad-layer way out crosses pair units leaves by a via (`model._pad_crossers`; its site held in the
  placing model; K291).

## Width and pitch (the geometry)

- Pitch: the rule area's track + clearance; or `[bga.<ref>] pair_gap` + the track (`track_min`, else the area's
  narrowest); or `pair_width` + `pair_gap` (else + the clearance).
- `pair_width`: the two tracks' one width inside the rule area, from pad or via to the track end, units and split pairs
  alike; absent: `track_min`, else the narrowest; never `wide` (K144). It is not held to the rule area's width range:
  below its narrowest the rule file must allow the pairs' width (K125). A pair keeps one width (a change is a `steps`
  failure); its lanes at that width in every strip; a lane is not moved for it.
- A unit's two tracks run at the pitch in every strip of its way or in none; its two 45 degree pieces in a cell are at
  the pitch too (K133); with `pair_width` its width starts where the two first run side by side. A unit whose two tracks
  leave the field farther apart than its pitch closes up outside the field with one 45 degree piece. The ring-1 lead
  starts off its pad towards the partner (K107).
- Finding `pair_gap`: a segment of a unit whose gap to the other track's nearest parallel segment is more than 0.002
  below `pair_gap`, or above it where the two are within 1.1 pitches (K134).
- On the RK3568's 0.65 mm pitch a pair wider than 0.104 does not fit between two L6 vias (K278); class values that fit:
  K279, K280.

## Products and checks

The product's `pairs` and the report list every pair: class, layer, side, unit, meeting node, via sites, steps alone,
lone lengths as drawn (until the two stay within 1.1 pitches to the end), where they join, exit distance, what lies
between, nearest ground via, why not a unit, `widths`. The fan-out check's `pair` item: [check.md](check.md).

Benchmarks `tests/fanout_pairs` (`nodes246`, `guard232` ...), `tests/fanout_geom`, `tests/fanout_check`. Pitfalls:
[fanout-pairs](../../../../docs/tools/fanout-pairs.md) (K71–K152) and
[fanout-pairs-rk3568](../../../../docs/tools/fanout-pairs-rk3568.md) (K277–K340).
