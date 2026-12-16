# BGA fan-out: back-side capacitors and other parts under the BGA

什么时候读这页：the fan-out places the decoupling capacitors (and other small parts) on the back under a BGA:
declaring them, choosing `[caps]`, reading why a part was not placed or why a ball was lost to a part.

Goal (GUIDE §7): every part placed; a part not placed is listed with what blocks it. A part not placed does not
change the assignment's exit code: read the report.

## Declaring them

- `fan.toml [[bga.<ref>.cap]]` (`refs`, `balls`, `within`, `signal`): the parts and the balls they serve. These parts
  are left to the fan-out: `placement.place` neither places nor parks them, and a position in `place.toml` for one is
  refused.
- The footprints come from `geo.json` `parts` (`planning.bga_dump`); the draw step places them (side, orientation,
  position, each pad checked against the product) and takes parts not placed off the back (K159). Back-side pads are the
  footprint flipped in y (K82, K154).
- A reference-voltage part may stand on its signal ball's via (`[[cap]] signal = true`): that ball then leaves by it or
  is left (K177).
- A part with no pad on ground returns on the plane net of its other pad.

## How they are placed

The placing model is part of the power level (with `[solve] levels = "three"`, level 2; see [settings.md](settings.md)):

1. **Candidates** (`planning/fanout/parts.py`, issue 232, step 1, topology): a supply via site x a ground via site x an
   orientation (0 / 90 / 180 / 270; 45 degrees between two diagonal sites, never an 0603, `diagonal_sites`) x a body
   centre on the quarter-pitch grid, valid when each pad is within reach of its via's copper (`reach_supply` 0.8,
   `reach_ground` 1.3, pad edge to via edge; `stub_max` is an alias of `reach_supply`). Pruned per site pair (the two
   Pareto ends), per supply site (`grounds_max` 6 ground sites, first one per 45 degree sector: `ground_sectors`) and per
   part (round-robin over its supply sites up to `cands_max` 60). The prune itself bounds the count (K171); widening it
   all at once makes the model 2–10 GB (K173).
2. **The placing model** with the supply and ground vias and every ball that leaves by a via (one site at least; the
   required low-priority balls as a gain), so no part takes a ball's last site (issue 220). Two levels: supply vias
   first, then the parts (K158). Counted most parts first (`[caps] solve = "count"`, the bound reported), weighted per
   package (`[caps] weight`, the lightest part gives way first), then a neighbourhood search from the last solution; the
   types left short widened; other positions tried before a part gives way. `[caps] order = "size"`: the larger package
   on the via, the 0201s on stubs, a core rail's 0603 at its field's edge.
3. **Clashes exactly** (`[caps] part_gap`, issue 229; user 2026-12-11: bodies at least 0.30 apart, other nets' pads at
   least 0.28, K320): no two courtyards overlap, no two pads nearer than `part_gap`, a stub the clearance from another
   net's pads and stubs, two stubs into one via at 135 degrees or more (`caps.clash`; clique rows where boxes meet,
   pair rows otherwise).
4. **Step 2, geometry**: the chosen parts' centres free within `nudge` (half a grid step), an LP per cluster (reach,
   courtyards and pads apart, stubs clear, pads clear of every site another net's via may stand on), least move then
   stub length; stubs drawn from the final places (`parts.stub_path`), then the exact check. An LP without a solution or
   an exact clash becomes a lazy row "not all of these together", at most `rounds_max` 8 rounds; the rest taken out,
   lightest first (K310–K313). `parts.realise` gives the main model and the product the settled geometry.
5. **Back-off** after the main solve: a ball lost to a part bans that part's candidate (or penalises a best-effort
   track's culprit, `model.BEST_EFFORT_PEN`, K321), and a round places the parts again with those near the lost ball
   and its culprit free to move (`[caps] backoff_free = "near"`, `backoff_radius` 2.5 pitches; `"none"` holds every
   other part; K326). Banning only the one culprit candidate lets the part move next door and block again (K181). The
   back-off has a wall-clock budget counted from the end of the first placing model; HiGHS's own limit is not trusted
   (K184). A yielding pad block is judged for two parts together (`caps._yield_pairs`).
6. A count the held sites hang on that stopped at its time limit is retried, and stops the step when still unproven
   (`_low_count`, `_count_proven`, K318; `[solve] unknown`).

`[caps] first = true` (issue 204): the parts go before the lanes and are held after them. The placing model's time:
`[solve] cap_time` (120 s per solve). HiGHS's presolve can call a feasible placing model infeasible; it is then solved
again without presolve (K285).

## Sharing vias and pad blocks

- Two parts may share one ground via (`[caps] pair = true`, with `gap` and `per_via` ground 2; issue 216): their ground
  pads and stubs meet at it, everything else the gap apart, judged exactly per two candidates; stubs into a shared via
  meet at 135 degrees or more (DRC's corner_angle). The official boards do this routinely (K260).
- Two parts on one supply via only as the last resort (`per_via` rail 2, `per_via_free` 1, `[cost] cap_share`; listed
  with their reasons, `rail_shared`).
- A part's pad over another via of its net (`caps._touch`) counts for `[caps] per_via` at that via; an 0603 pad may stand
  over two or four via sites of its net.
- A pad block may yield to other nets' parts (`yield = true`; [power.md](power.md)).
- `[caps] diagonal = { angles = [45, 135], packages = [...] }`: the parts solved straight first, then with the 45 degree
  turns from that result; the second kept only when balls, low-priority balls and parts are each no fewer.

## Products

`fan_assign.json` `capacitors` (per part its place or why not: `alone` and `blockers`; `two_step` with step 1's counts,
sites, reach, kinds, move, the feedback and the stubs; `weights` = { supply, ground, diag }); the report counts the
ground vias by parts. The geometry draws the parts and stubs; the fan-out check's items `caps` and `courtyard`
([check.md](check.md)).

Reference (RK3568, GUIDE §7): 61 / 64 parts at #249's R2; all parts is #252's goal (pending). Benchmark
`tests/fanout_caps` (`synthetic232`, `parts232.py`, `--only232`). Pitfalls:
[fanout-caps](../../../../docs/tools/fanout-caps.md), [fanout-parts](../../../../docs/tools/fanout-parts.md).
