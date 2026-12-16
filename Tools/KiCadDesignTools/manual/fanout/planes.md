# BGA fan-out: plane nets (ground and big supplies on the pad layer)

什么时候读这页：setting `[[bga.<ref>.plane]]` for ground or a big supply: how many vias, which balls hang on ties, the
45 degree lattice on the pad layer, links between pieces, and the vias filled in last.

The rule for the ratio comes from the vendor (Rockchip's hardware design guide for the plane balls, HDG p.172 / 175);
the official boards are a cross-check (`[reference.<ref>.planes.<net>]`). Ground is `board.toml [power] ground`, the
supplies `[power] nets`.

## Vias and ties (the assignment)

`[[bga.<ref>.plane]]` per plane net (issue 153):

- `ratio`: at least ceil(balls / ratio) vias; a shortfall is listed and is exit 1.
- `per_via`: balls on one via (instead of `[share]`).
- `reach` 0 / 1 / 2: a ball without its own dog-bone joined by pad-layer ties to one with a dog-bone; a chosen tie takes
  the strip between the two balls and keeps other nets' vias off the two sites beside it. Costs: `[cost] tied` per ball
  on ties, `share` per extra ball on a via. Plane nets first need "reachable", then a way out: a wider reach can give
  fewer balls out (K94).
- `[cost] plane_via` (issue 167; written, 0 too): ties and vias in one model; a net with `reach` may also tie diagonal
  neighbours through the via site between them (no via there, one diagonal per site), each `[[plane]]` via costs
  `plane_via`. With `plane_via` above `tied` the vias go down to `ratio`'s floor and the rest hang on ties. Adding the
  diagonals changes which of equal solutions is found (K123).
- `[cost] tie_gain` (issue 169): a tie need not feed a ball and earns this; the low-priority level then leaves the ties
  free and its cost solve keeps as many as the low-priority balls leave. Keep it below `via` over the ties one
  pad-layer track can take. In one solve with the low-priority balls' cost it reached the time limit (K131).

The product's `planes` (per net: balls, vias, ratio, balls with a dog-bone, balls on ties by name, balls per via, per
ring, `pieces`, `largest`, `diagonal`), `ties`, `reserves`, the balls' `steps`. Even with the fewest vias the pad layer's
ground stays in many pieces: the ball map itself splits it (K126, K127); a single soft objective "one piece" did not
prove on the core board (K128). The official boards join ground through the positions without a ball (K129), which is
what the lattice and the links do.

## On the pad layer (the geometry)

- `mesh = true` (needs `tie`): diagonal ties through empty via sites after everything else, joins a ball to a via of
  its net at its own corners (role `mesh`, within `per_via`, grouped with that via's dog-bones as a shared via's); per
  net its pieces and why balls stay apart from the largest. One diagonal through a via site, never two (#68).
- `mesh = "lattice"` (with `thin`; issue 179): the official boards' 45 degree diamond lattice inside the ball field,
  after everything else: half-diagonals from the net's balls and the positions without a ball to the corner sites that
  are empty or hold a via of the net, at `tie` where clear, else each `thin` width, else the narrowest (`thin = false`:
  `tie` only); no orthogonal ball-to-ball tie (an assignment with one is refused), no loose end, no island; stars at the
  empty sites and positions. A ball's edge to another ball's via of the net is a dog-bone to it (within `per_via`). Its
  copper goes into a KiCad group `fanout_lattice_*` that the rule `corner_lattice` lets meet down to 44 degrees (K145).
  The lattice under per_via 1 leaves only the "V" at empty sites (K146); the plan-only balls' plan cuts it into more pieces (K147).
- `link = true` (needs `mesh`; issue 169): after the mesh pass, links (role `link`) join a net's pieces through the
  positions without a ball and the empty via sites, 45 degree and straight pieces turning by 45 at most, no branch,
  clear of other copper and of plan-only balls' planned paths and vias; with the lattice: thin straight lines along a
  row of via sites or a column of empty positions (one 45 degree bend at most) to the nearest copper of the net in
  another piece. A link ending on a via keeps more than 90 degrees to the net's tracks there and, from a ball, counts as
  that ball's dog-bone on the via. Three things must pass to put links on a board (K132).
- `mesh` per net in the product: share on the lattice, orthogonal ties, lengths per width, thinner than `tie`, stars,
  tracks per ball, pieces / largest, edges, loose ends and islands taken off, thin lines, balls apart
  (`geometry.plane_stats`, the official boards' measure). Once the lattice is one web the check's "a ball's own copper"
  walks the whole web (K148).

## Fill vias (`fill`, issue 187)

`[[bga.<ref>.plane]] fill = true` (every empty via site that can) or `fill = N` (up to N vias of the net on the BGA);
without the key nothing changes. Run last by the assignment, after everything else is decided; again alone by
`planning.fanout.fill` ([commands.md](commands.md)). Geometric and deterministic: the assignment drawn by
`geometry.draw_bga`, each candidate (an empty via site with a ball of the net at a corner) judged against that copper,
the first failing reason named:

`edge` (the outermost row), `channel` (beside a power channel, closed, avoid, or the free side of a one-sided one),
`part` (another net's `[[reserve]]`, a back-side part's courtyard unless on its pad of the via's net, another net's
part pad or stub too near), `block`, `neck` (a supply via would fall below its block's neck), `plan_only`, `track`
(another net's copper nearer than the clearance or hole to copper, a strip on another signal layer left too narrow, no
join of the net clear).

Order: 2 x 2 block centres first, more of the net's balls at the corners, nearer the centre. Joined on the pad layer by
the lattice's half-diagonals (a lattice track through the site is cut at the via, K178), else one dog-bone. The
product's `fill` (vias, per net before / after, blocks, block centres, reasons, untried, seconds); drawn with role
`fill`, held on the board by the check's item `fill`; `per_via` never counts a filled via. Sites beside power channels
are not filled (K179); what was left on the RK3568 copy and why: K180.

Benchmarks `tests/fanout` (planes), `tests/fanout_geom`, `tests/fanout_fill`. Pitfalls:
[fanout-planes](../../../../docs/tools/fanout-planes.md).
