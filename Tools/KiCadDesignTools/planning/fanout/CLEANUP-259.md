# Issue 259, step 0: inventory of the fan-out keys (working file, removed in the last batch)

Base `origin/integration/fanout-tools` 8a7fce1, branch `tools/259-cleanup`. No code changed in this step.

- "J8" = the reference run on 8a7fce1 (64 / 64 parts, every ball out). Its `fan.toml`, `fan_plan.toml`, products
  (`fan_assign.json` / `.txt`, `fan_geom.json` / `.txt`), `fan_assign.log` and `run.log` are copied outside the repo to
  `E:\Projects\claude_workspace\PCB-issue259-baseline\` (the "before" run of the ticket).
- Readers were found by an AST scan of every `P.solve` / `P.caps` / `P.geometry` / `P.share` / `P.pairs` / `P.cost`
  subscript, `.get()`, `in` test and local alias (`cp = P.caps` ...) in `Tools/KiCadDesignTools/**.py`, then by hand for
  the indirect ones (`getattr(P, "solve", None)`, attributes set from a key such as `B.neck_by`, `B._fix1["mode"]`,
  `B.ext_empty`, `nodes_mode()`). `data.py:load` / `_caps_table` / `_bga` (the checks) read every key and are not repeated
  per row. Line numbers are 8a7fce1's.
- Fixtures: grep of the key and its old values over `tests/fanout*` (Python that writes the fan.toml text, the stored
  `rk3568/fan.toml` copies, and Python that sets `P.solve[...]` / `P.caps[...]` directly). "del" = the case tests only the
  old way and goes; "rewrite" = it must be kept and changed to the present way (or re-baselined).
- Line estimates are estimates (± 50 %): code removed in `planning/fanout/*.py` incl. the `data.py` checks and the
  `data.py` docstring lines of the key; fixtures counted apart.
- Classes: **判断** keep, per-board judgement · **定论** fixed, old branch and key deleted · **调试** kept for debugging.
- "new default" follows the ticket's default-flip rule (the J8 value); a "?" marks the rows where that rule is in doubt
  (board data rather than a way of working, see question Q2).

## Decisions 2026-12-18 (main session, on this inventory)

- **Q2 (the rule for all others)**: the default flip applies to *method switches* only. Board data keeps its present
  default or absence unchanged: `clear`, `per_via`, `per_via_free`, `weight`, `far`, `[geometry] space`, `[pairs]`,
  `[share]`, all of `[cost]` (incl. `layer`), the gaps. No behaviour change there; nothing optional today is made
  required, except as Q1 says.
- **Q1**: the one-step parts model (no `part_gap`) is obsolete and goes, with `prune` / `[caps] diagonal` where they
  serve only it, as its own batch **3b**, the last code batch. `part_gap` is board data: no default; with `[[cap]]`
  entries and no `part_gap` the loader reports an error naming the key. The board's number is 0.30 (issue 232 close-out);
  no number changes. If 3b's fixture rewrite looks like more than a day: stop and report before starting it.
- **Q3**: `join_tie`, `prune_by` (with `per_part`, `cands_max`, `grounds_max`) and the table form of `order` stay as 调试.
- **Q4**: `[[track]] wide = "unit"` with fanout_wide, its rk3568 copy and `[cost] thin`'s reader: deleted in batch 2. The
  `[cost] thin` key stays listed as "no reader" unless removing it is one line with its check.
- **Q5**: `[solve] plan` stays as it is, default absent; class 判断 (a board with `[[supply]]` writes "file").
- **Q6**: `one_more` keeps its switch, default becomes true; a fixture that needs it off writes `one_more = false`.
  `corner_rows` stays 调试, default false.
- Disagreements 1–11 (section 7): all accepted as proposed (incl. `lanes_back` + `plane_move` together in batch 2, only
  the switches go, the old batch-1 solve stays as the fallback; `best_effort` fixed at "ban").
- Reserved key: `[bga.<ref>] via_at = "corner" | "pad"`, "pad" refused "not supported yet, issue 259"; batch 5.
- Product comparison at the end: `capacitors.values` (the written keys) is a declared exception, compared after removing
  it; fields that become constant stay in the products.
- Progress lines: `fan_assign.progress.log` as planned, its name added to `.gitignore` (it carries times); batch 4.
- `B.ext_empty` and fixtures that set keys in Python: handled in the batch where they arise. A fixture whose expected
  numbers change for any reason other than "it tested the deleted way": stop and report, never re-baseline silently.
  Batch 1b (`limit`) is the foreseen exception: list every fixture whose numbers change, old and new.

## Decisions 2026-12-18, after the re-sort (main session, on section 12)

- The sharper criterion: a way goes only if it lost against the present way in the same situation; a way that serves
  another board situation stays as 判断 with that situation written down.
- Section 12 accepted with these rulings: `spacing` "courtyard" **kept** (判断; situation: an assembler that checks the
  footprints' courtyards); `rings` "ban", `large`, `diagonal_sites` false, `PCB_FANOUT_PAIR_FLOW` kept as proposed.
- **Default flips: none.** A default changes only where the old default itself lost in the same situation (today only
  `best_effort`, by its deletion: "cost" → "ban"). `unknown`, `one_more`, `more_vias`, `pair`, `rounds`, `angles`, `time`,
  `cap_time`, `route_time` keep their defaults; a board's fan.toml writes its values (J8 already does). **This departs
  from the ticket's default-flip addition and withdraws Q6's "one_more default true"** (a decision of the main session,
  reported to the user by it).
- The pair split with `plane_move` is issue 263 (not fixed in this ticket).
- Batch 3 as re-sorted, with the two additions (a) `capacitors.one_more` and (b) `pad_gap_min` over the pad pairs
  `part_gap` applies to, `shared_pad_gap_min` for the exempt ones (reporting only).

## 1. `[solve]` (35 keys; also the refused `small_window_layers`)

| key | allowed values | default now | J8 | class | new default | functions that read it | fixtures | est. lines | note / doubt |
|---|---|---|---|---|---|---|---|---|---|
| `seed` | int | 1 | 1 | 判断 (ticket) | 1 | model: `_place_count`, `_place_lanes`, `_route_layer`, `_small_solve`, `assign`, `place`; window: `diagnose`, `solve` | caps/parts232.py, choose/units.py, the two `rk3568/fan.toml` | 0 | K338: HiGHS 1.2 ignores seed and threads; in fact a no-op (could be 调试) |
| `threads` | 1..4 | 4 | 4 | 判断 | 4 | same as `seed` | same as `seed` | 0 | see `seed` |
| `time` | s | 300 | 360 | 判断 | 360 | assign.run; model: `_route_limit`, `main`; `data.cap_time` (cap) | nearly all solving fixtures write `time = 60` | 0 | |
| `prove` | count / all | count | count | 调试 (ticket batch 4: delete?) | count | model.assign (gap) | fanout/check.py, caps/check.py, the rk3568 copies | 2 if deleted | **disagree**: "all" is not an old way (prove the costs too), 1 line of code; keep |
| `cap_time` | s > 0 / absent | None (→ min(time, 120)) | 90 | 判断 | 90 | data.cap_time (callers: model `_caps*`, `_lanes_first`, `_one_more` ...); data.load | caps/check.py, nodes/check.py | 0 | |
| `small_first` | false, true, after_count, guided, must, lanes | false | lanes | 定论 | (key deleted; lanes) | check.check_bga; data: `_bga` (`B.ext_empty`), `_track_entries`; geometry.`_draw_bga`; model: `_high.one`, `_low_more`, `_low_room`, `_low_tail`, `_route_layer`, `assign`; indirectly every reader of `b.small` / `B.small_first` / `B._small` | small/check.py (404 lines: true / after_count / guided / must cases: del, the geometry cases row/thin/exit/join/balls: rewrite to lanes), lanes/check.py `plain` (must: del), levels/check.py `must` refusal (del), retry/probe.py, tie, choose, more, window, prefer (write lanes: rewrite to absent) | ≈ 520 (small level: `_small_rows` 43, `_small_layer` 75, `_lane_z` 8, `_small_solve` 70, `_small_paths` 28, `small_keys` 4 (already unused), `lane_weights` 11, `small_fix` 30, `_guided` 55, `_must_level` 58, `_high.one` branches ≈ 45, `assign` smode / small_tight ≈ 60, `_route_layer` ≈ 15, data ≈ 25, docstring ≈ 30) | **entangled**: with only "lanes", a `[[track]]` `wide = "unit"` entry (issue 178) can no longer be written (refused with small_first) → the whole issue-178 machinery is dead (`_wide` 48, `b.unit` in 6 files ≈ 300, `[cost] thin`, fanout_wide 252 lines + its rk3568 copy). Not in the ticket: Q4. `B.ext_empty` (data.ext_side) becomes true for every BGA: a behaviour change for fixtures without lanes |
| `route_time` | s > 0 / absent | None | 300 | 判断 | 300 | model: `_after_route`, `route`; window.record | wide/check.py `budget` | 0 | |
| `pinch` | hard / cost | hard | (hard) | 定论 | (key deleted; hard) | model: `_neck_pairs` (via `B._pinch`), `place`, `solve_bga` | none | ≈ 35 (`_neck_pairs` soft / parts / fixed / must, `place` branch, `NECK_SOFT`, `solve_bga` part filter, the guard's `part` field, docstring 7) | |
| `neck_by` | via / ball | via | ball | 定论 | (key deleted; ball) | neck: `blocks` (sets `B.neck_by`), `pinches`, `apply`, `geometry_item`, `check_item`; model.`_neck_low` | neck/check.py case 10 (ball); cases 1–9 and `guard` run on the default "via" → rewrite / re-check | ≈ 25 (+ docstring 8) | `neck.judge` must still give the per-via numbers: the products record both counts (`power`, check item `neck`) |
| `lanes` | must / all / choose | must | choose | 定论 | (key deleted; choose) | lanes.Planner: `__init__`, `_result` (product `scope`); model: `_solve_bga`, `_low_level`, `low_batch`, `_lanes_give`, `_lanes_first`, `_low_count`, `_low_count1`, `_lane_give_seconds`, `_caps_loop`; window.solve | choose/check.py (`absent` cases: del), choose/units.py, choose/one_more.py | ≈ 60 (guards made unconditional, `lanes == "all"` in `_lanes_first`, data check) | the non-choose branches of `_lanes_give` (≈ 35) and `low_batch` stay as fallbacks where `B._lane_layouts` / the lane record is absent (no part, no best-effort group): not deletable. Product field `lanes.scope` becomes constant: keep it |
| `lane_choices` | int ≥ 1 | 12 | (12) | 调试 | 12 | model.`_lanes_first` | choose/check.py (refusal) | 0 | |
| `plan` | absent / file | None | file | **判断** (ticket: 定论) | ? (Q5) | data.load (+ `_plan_file`, `_with_plan`) | plan/check.py `file`; check/check.py, geom/prefs.py, more/units.py, retry/probe.py, fanout/planes.py | 0 | **disagree**: absent is the only way for a board without `[[supply]]` (no fan_plan.toml), and `planning.fanout.plan` itself loads with `use_plan=False`; deleting it, or flipping the default to "file", makes every fixture without a fan_plan.toml fail |
| `neck_rounds` | int ≥ 0 | 3 | (3) | 调试 | 3 | model.solve_bga | neck/check.py | 0 | |
| `least_at_limit` | discard / use | discard | use | 定论 | (key deleted; use) | assign.run (timeout); model: `_low_tail` (2), `assign` | least/check.py `absent` / `discard` (del), nodes/check.py (writes use) | ≈ 15 (+ docstring 10) | |
| `least_nodes` | int ≥ 1 / absent | None | – | 调试 | None | model.assign | least/check.py (refusal) | 0 | benchmarks only |
| `least_gap` | 0 < x < 1 / absent | None | – | 调试 | None | model: `assign`, `_low_tail` | least/check.py `gap` | 0 | its check "only with use" goes with `least_at_limit` |
| `unknown` | stop / go | stop | go | **调试** (ticket: decide) | go | model: `_pair_guard`, `_low_count1` (2), `_low_soft` (sets and restores it) | retry/check.py + probe.py (stop / go / limited_stop), pairs/guard232.py (sets `P.solve["unknown"]`), pairs/check.py | 0 (≈ 15 if deleted) | "stop" is a fail-fast guard of three solves (FanError, exit 2) – useful while tuning; with the flip, retry's `stop` cases must write `unknown = "stop"` |
| `path_rounds` | int ≥ 0 | 2 | (2) | 调试 | 2 | model.`_path_rounds` | pairs/guard232.py, nodes246.py (set directly) | 0 | |
| `path_fix` | window / ban | ban | (ban) | 定论 (not in ticket) | (key deleted; ban) | model.`_path_rounds`; `B._int_win` in `_flows`, `assign`; `_window` | pairs/guard232.py (window case: del) | ≈ 40 | K324: "window" did not help, default stayed ban |
| `path_window` | int ≥ 1 | 3 | (3) | 定论 (with path_fix) | (deleted) | model.`_path_rounds` | none | (in path_fix) | |
| `unit_nodes` | absent / hard | None | hard | 定论 | (key deleted; hard) | model.assign (`nodes_on`) | pairs/nodes246.py (None case: del; sets `P.solve` directly) | ≈ 5 (+ docstring 7) | the `pre` exception (no rows in the count before the parts) stays |
| `join_tie` | bool | false | (false) | **调试 or 判断** (ticket: delete if unused) | false | data: `_bga` (`tie_joins`), load; via `B.tie_joins`: lanes.tie_layouts, `_tie_in`, model.assign / route, product, geometry | tie/check.py `tie`, `data` | ≈ 120 if deleted (est.) | **flag**: J8 does not use it, but it is an independent option (the official boards' V17 + V18 tie, K346), not an old way: Q3 |
| `engine` | scipy / highspy | scipy | (scipy) | 判断 | scipy | model.`_place_count` (2) | more/check.py `engine` | 0 | with limit = nodes the class parts.count has rate 0: J8's placing count is "not solved" with scipy |
| `engine_nodes` | int ≥ 1 / absent | None | – | 判断 / 调试 | None | model.Lp.`_solve1` | more/check.py | 0 | |
| `plane_move` | absent / all | None | all | 定论 | (key deleted; all) | model: `_plane_move`, `low_batch` (2), `_low_count1` | more/units.py (sets `P.solve`), more/check.py, choose/check.py `plane` | ≈ 15 | **entangled** with `lanes_back` (both in `low_batch` / `_low_count1` / `B._count_ref`): same batch (the ticket has them in 2 and 4) |
| `lanes_back` | absent / count | None | count | 定论 | (key deleted; count) | model.`low_batch` (2) | choose/check.py `batch` (del), `back` (keep) | ≈ 8 | **disagree** on scope: the old batch-1 solve is still the fallback when `_count_holds` says no or the count was not strict; only the switch goes, not "the old batch 1 and its swap pass" |
| `small_window` | false / A / B / C | false | C | 定论 | (key deleted; C) | model.`_after_route`; window.run_all (variant) | window/check.py `current`, `B`, `A` (del or rewrite to C), case.py | ≈ 120 (window.py variants A / B and the non-frozen relay; est.) | product `small_window.variant` / `paths` become constant: keep the fields |
| `small_window_hold` | bool | true | false | 定论 | (deleted; false) | window.solve | none | ≈ 5 | |
| `small_window_thin` | bool | false | (false) | 定论? (not in ticket) | (deleted; false) | window.solve | none | ≈ 5 | issue 258's retry with a thin start passes its own `thin` and stays; the key itself is a step-7 trial; low doubt |
| `small_window_frozen` | bool | true | true | 定论 | (deleted; true) | window: `solve`, `run_all` | none (default) | ≈ 40 (the "whole field laid again" relay) | |
| `small_window_lines` | bool | false | true | 定论 | (deleted; true) | window: `solve`, `run_all` (sets P2); geometry: `draw_bga`, `_draw_bga.attempt` (via getattr) | window/case.py `leave_return` (sets it) | ≈ 30 | geometry reads it too: the geometry step's own behaviour flips |
| `levels` | two / three | two | three | 定论 | (key deleted; three) | model.`_solve_bga` (+ `B._fix1` read by `cost_bound`, `place`, `assign`); data.power_level | levels/check.py `two`, `absent` (del), `data` (rewrite), choose/check.py | ≈ 15 | |
| `level1` | pin / site | pin | site | 定论 | (key deleted; site) | model.`_solve_bga`; `B._fix1["mode"]` in `cost_bound`, `place`, `assign` | levels/check.py `three` (pin: del), `site` | ≈ 20 | |
| `limit` | seconds / nodes | seconds | nodes | **判断** (ruling 2026-12-18; was 定论) | seconds (unchanged) | assign.run (hash seed, timeout); model.`nodes_mode` → `now`, `Lp._solve1`, `main`; window.run_all | nodes/check.py (absent / seconds / nodes) | 0 | a board writes "nodes" once its rates (`data.NODE_RATE`) are calibrated; batch 1b (deleting "seconds") was withdrawn, see the log |
| `node_rate` | {class: rate ≥ 0} | None | – | **判断** (with `limit`) | None | data.node_rate (`Lp._solve1`) | nodes/check.py | 0 | the rates are one board's calibration (rate 0: class not solved); how rate-0 classes behave is a separate ticket |
| *(refused)* `small_window_layers` | – | – | – | – | – | data.load (exit 2) | prefer/check.py | – | moves into the batch-5 table of deleted keys |
| *(new, reserved)* via-in-pad | corner / pad | – | – | 判断 | corner | data.load only | new refusal case | +10 | see section 9 |

## 2. `[caps]` (44 keys)

| key | allowed values | default now | J8 | class | new default | functions that read it | fixtures | est. lines | note / doubt |
|---|---|---|---|---|---|---|---|---|---|
| `stub_max` | mm / {rail, ground} | 1.0 (0.4 with part_gap) | (→ reach 0.8) | 判断 | as now | caps.build; data `_bga` (`within`), `_caps_table` (alias of reach_supply) | caps/check.py, caps rk3568 | 0 | |
| `stub_width` | mm | 0.254 | (0.254) | 判断 | 0.254 | caps: `build`, `build.make`; product.cap_records | caps rk3568 | 0 | |
| `in_pad` | bool | true | (true) | 判断 | true | caps: `_make_two`, `build.make` | the rk3568 copies | 0 | back-side parts' via in their pad (≠ the reserved ball via-in-pad) |
| `angles` | list / table | [0, 45, 90, 135] | [0, 90] | 判断 | [0, 90] | data.cap_angles (caps `make`, parts) | caps/check.py `diag` and many cases write it | 0 | fixtures that rely on the default 4 turns: re-check |
| `per_via` | {rail, ground} | {1, 2} | {2, 3} | 判断 | {2, 3} ? | caps: `build`, `pairs`; check.caps_item; model: `_blockers`, `_place_caps`, `_rail_shared`, `cap_result`; window.solve | many write it | 0 | board fact (official boards) |
| `signal_rings` | int ≥ 0 | 4 | (4) | 判断 | 4 | caps: `_cost`, `_judge`; check.caps_item; product.`_report_caps` | caps/check.py | 0 | |
| `rounds` | int ≥ 0 | 3 | 8 | 调试 | 8 | model: `_caps`, `_caps_loop` | caps/check.py, pairs (guard232, nodes246) | 0 | |
| `prune` | {pair, rail, ground} | {2, 6, 2} | – | 调试 / 定论 with Q1 | as now | caps.build (`make`, `widen`) | none | ≈ 10 | read only by the one-step model (no part_gap); goes with it if Q1 = delete |
| `solve` | one / count | one | count | 定论 | (key deleted; count) | model: `place` (2), `_caps` (overlap) | caps/check.py issue-76 cases (default "one": del or rewrite), fanout/check.py, planes.py, most fixtures write count | ≈ 30 | |
| `backoff` | overlap / path / local | None (local with count) | (local) | 定论 | (key deleted; local) | model: `_caps`, `_caps_diag`, `_caps_loop` (record) | caps/check.py `path` cases (del), parts232.py | ≈ 115 (`_caps` overlap ≈ 100, path ≈ 15) | product `capacitors.backoff` becomes constant: keep the field |
| `culprits` | int ≥ 1 | 3 | (3) | **调试** (ticket: delete) | 3 | model.`_culprit` | caps/check.py | 0 | **disagree**: "local" (J8) calls `_culprit` too; not only the old path's |
| `per_via_free` | {rail, ground} | = per_via | {1, 3} | 判断 | {1, 3} ? | model: `_place_caps`, `_rail_shared` | none | 0 | |
| `rings` | cost / ban | cost | (cost) | 定论 | (deleted; cost) | caps: `_make_two.one`, `build.make` | the rk3568 copies (cost) | ≈ 6 | low doubt: "ban" is an independent option, tiny |
| `gap` | mm / table | None (= part_gap) | (0.30 via part_gap) | 判断 | as now | caps: `_make_two.one`, `build`, `build.make`; check.caps_item; model: `_caps`, `_caps_path`, `_place_count`; product.cap_records | many | 0 | |
| `clear` | mm | None | 5.2 | 判断 | None ? (board data) | data.`_bga`; product.cap_records | caps/check.py | 0 | RK3568's own number |
| `pair` | bool | false | true | 判断 | true | caps.pairs; product.cap_records | caps/check.py and others | 0 | needs gap and per_via ground ≥ 2 |
| `weight` | {package: n} | None | {"0603" = 2} | 调试 | {"0603" = 2} ? | caps.build; data.weight_of | caps/check.py, parts232, choose | 0 | |
| `first` | bool | false | (false) | 定论 | (deleted; false) | model.`_lanes_first` (2) | small/check.py (4), others only in docstrings | ≈ 25 (incl. `KEEP_BONUS` use) | |
| `diagonal` | {angles, packages} | None | – | 定论? (not in ticket) | (deleted) | data.cap_diag (caps one-step `make`); model.`_caps` → `_caps_diag` (41) | caps/check.py issue-220 cases (`jam220`, `yield220`) | ≈ 70 | issue 220's 45° parts in the one-step model; the two-step model has `diagonal_sites`; goes with Q1 |
| `part_gap` | mm | None | 0.30 | 判断 | 0.30 ? (Q1) | caps.build; check.caps_item; data `_cap_parts`, `_caps_table`; product.cap_records | caps (parts229/232, check), more, tie | 0 / ≈ 350 with Q1 | the brief says "part_gap 0.28 is the user's"; J8 writes **0.30** (issue 232 close-out, two solder-mask bridges at 0.280); fixtures write 0.28. Absent = the whole one-step model (Q1) |
| `far` | {package: n} | None | {3, 2, 1} | 调试 | J8's ? | data.far_of (caps `make`) | fanout/check.py, caps, yield220 | 0 | |
| `cands_max` | int ≥ 1 | None (parts.CANDS_MAX 60) | 120 | **调试** (ticket: delete if old-only) | 120 | caps.build (dead branch, see note); parts.options | none written | 0 | **disagree**: J8 does not set prune_by, so cands_max / grounds_max are what J8 uses. Note: `caps.build`'s `elif C.exact:` (issue 229 without two_step, `cap_cands` 30 lines) is already unreachable (two_step is set whenever exact): delete as dead code |
| `reach_supply` | mm > 0 | None (0.8) | (0.8) | 判断 | 0.8 | parts.options | caps, parts232, more | 0 | |
| `reach_ground` | mm > 0 | None (1.3) | (1.3) | 判断 | 1.3 | parts.options | parts232 | 0 | |
| `nudge` | mm ≥ 0 | None (half the grid) | – | 调试 | None | parts.options | caps, parts232 | 0 | |
| `grounds_max` | int ≥ 1 | None (parts.GROUNDS_MAX) | – | **调试** (ticket: delete if old-only) | None | parts.options | none | 0 | **disagree**, as cands_max |
| `rounds_max` | int ≥ 1 | None | – | 调试 | None | parts.options | parts232 | 0 | |
| `weights` | {supply, ground, diag, diag_off} | None | – | 调试 | None | parts.options | none | 0 | |
| `diagonal_sites` | true / false / diagonal | true | (true) | 定论 | (deleted; true) | parts.options (2) | none | ≈ 8 | |
| `order` | size / far / table | size | (size) | 定论 for "far"; **flag** the table | size | caps.`_make_two` | fanout/check.py `order` is [[group]]'s (not this); tie/check.py table case | ≈ 8 ("far") | the table form (issue 252) is an independent option J8 does not use: Q3 |
| `crt_margin` | mm ≥ 0 | 0.0005 | (0.0005) | 调试 (not in ticket) | 0.0005 | caps.build | none | 0 | a rule margin |
| `ground_sectors` | bool | true | (true) | 定论 | (deleted; true) | parts.options | none | ≈ 10 | |
| `spacing` | body / courtyard | body | (body) | 定论 | (deleted; body) | caps.`_keep_box` | geom/check.py, geom/prefs.py (check what they write) | ≈ 10 | |
| `body_gap` | mm ≥ 0 | 0.30 | (0.30) | 判断 | 0.30 | caps.`_keep_box` | none | 0 | the user's number: stays |
| `best_effort` | cost / ban | cost | **ban** | 定论 | (deleted; **ban**) | model.backoff_action (callers `_caps_loop`, parts232.py) | caps/check.py, parts232.py (cost cases: del) | ≈ 25 (penalty path, `BEST_EFFORT_PEN`) | the ticket's 现值 is J8's "ban": this deletes the **current default** "cost" |
| `backoff_free` | near / none | near | (near) | 定论 | (deleted; near) | model.backoff_hold | parts232.py (sets `P.caps` directly; none case: del) | ≈ 3 | |
| `backoff_radius` | pitches > 0 | 2.5 | (2.5) | 调试 (not in ticket) | 2.5 | model.backoff_hold | parts232.py | 0 | |
| `prune_by` | absent / combo | None | **absent** | **flag** (ticket: 定论 combo) | absent ? | parts.options; caps.`_make_two` | tie/check.py `combo`, `data` | ≈ 60 if combo deleted | **disagree**: J8 does not write it, so the reference is the old pruning (cands_max / grounds_max); "combo" is the unused one (issue 252, K346): Q3 |
| `per_part` | int ≥ 1 | None (parts.PER_PART 60) | – | with prune_by | None | parts.options | tie/check.py | 0 | |
| `more_vias` | bool | false | true | 判断 | true | caps.build; data `_bga` (`B.no_floor`); model: `_after_route`, `assign`, `place`, `route`; window.solve | more/check.py (off cases: write false), window/case.py (sets it) | 0 | flips `[[plane]]` without ratio to "no via count" |
| `large` | {from, reach} | None | (commented out) | 定论 (ticket, K349) | (deleted) | caps `_make_large`, `build.make`; data `_cap_parts` | more/check.py `large` (del) | ≈ 40 | not an old way, an option that did not help |
| `corner_rows` | bool | false | (false) | 调试 (ticket) | false | model.place | none | 0 | `one_more` turns the corner rows on inside its own question regardless |
| `one_more` | bool | false | true | 定论 (fixed on, key deleted) or 调试 off switch: Q6 | (on) | model `_caps_path` (2) (+ `place(one_more=)`, `_place_count`) | choose/one_more.py, more/one_more.py (set `P.caps`), more/check.py, choose/check.py | ≈ 4 | forced on, every caps fixture with a short type runs the extra question (time; results to re-check) |
| `body` | {package: [l, w]} | None (caps.BODY) | – | 判断 | None | caps.`_keep_box` | none | 0 | |

## 3. `[geometry]`, `[[bga.<ref>.plane]]`, `[share]`, `[pairs]`

| key | allowed values | default now | J8 | class | new default | functions that read it | fixtures | est. lines | note / doubt |
|---|---|---|---|---|---|---|---|---|---|
| `[geometry] space` | mm > 0 | None | 0.1016 | 判断 | 0.1016 ? | data `_bga` → `B.space` (geometry, `_track_entries` k) | caps/geom rk3568, geom/check.py, prefs.py | 0 | the official boards' gap: board data? (Q2) |
| `[geometry] lane_shift` | 0..0.05 | 0.005 | – | 调试 | 0.005 | data `_bga` → `B.lane_shift` (geometry) | none | 0 | |
| `[geometry] fill` | absent / last | None | last | 定论 | (deleted; last) | geometry.`_draw_bga` (via getattr); check.check_bga (2); fill.overlay (`drawn`) | fill/check.py `last` + the cases on the old order (rewrite), neck/check.py | ≈ 30 | |
| `[[plane]] nets` | patterns | – | ["GND"], 5 supplies | 判断 (data) | – | data `_bga` → `B.planes`, `b.policy` | many | 0 | |
| `[[plane]] ratio` | ≥ 1 | 1.0 | (not written) | **判断** (ticket: delete the floor "if no longer used") | 1.0 | data `_bga` (`B.no_floor` with more_vias); model (`_policy`, place / assign floors); product report | fanout/*.toml, caps rk3568, check/check.py | 0 | **disagree**: written, it is still the handbook's 1-per-1.5 rule; not an old way |
| `[[plane]] per_via` | ≥ 1 | 1 | 4, 4 | 判断 | 1 | data `_bga`; model, geometry, check | many | 0 | |
| `[[plane]] reach` | 0..2 | 0 | 1, 1 | 判断 | 0 | data `_bga` (ties, diag) | many | 0 | |
| `[[plane]] mesh` | false / true / lattice | false | lattice | 判断 | false | data `_bga`; geometry (`_lattice`, mesh pass); check | fill, planes.py, geom, neck | 0 | mesh = true (issue 161's orthogonal "井") is superseded on the RK3568 by lattice; old way or a per-board choice? (low priority, not in ticket) |
| `[[plane]] link` | bool | false | true | 判断 | false | data; geometry | geom | 0 | |
| `[[plane]] thin` | list / false | [] | list / false | 判断 | [] | data; geometry `_lattice` | geom/lattice.py | 0 | |
| `[[plane]] fill` | bool / N | false | true | 判断 | false | data; fill.py; geometry | fill/check.py | 0 | |
| `[share] mode` | never / auto / always | auto | never | 判断 | never ? | assign.run; model.main (2 passes) | many (fanout/*.toml, rk3568 copies, choose, geom, least, levels, neck ...) | 0 | the RK3568's handbook rule (Q2); flipping it changes every fixture's pass count |
| `[share] balls` | ≥ 2 | 2 | (2) | 判断 | 2 | model.`_high` | many (the grep hit is mostly the word "balls") | 0 | |
| `[share] max` | int / absent | None | – | 判断 | None | model.assign; product.verify | geom, prefs, tie | 0 | |
| `[pairs] join` | mm > 0 | 1.0 | 1.0 | 判断 | 1.0 | data `_bga` (`B.join`); product.report | many | 0 | |
| `[pairs] uncoupled` | mm > 0 | 1.0 | 1.67 | 判断 | 1.67 ? | model: `assign`, `_route_layer`, `why_split` | check, geom/pairs, pairs, the rk3568 copies | 0 | measured on the official boards for this SoC: board data (Q2) |

## 4. `[cost]` (not classified, as asked)

Every one of the 25 keys has a reader at 8a7fce1 (`model.cost_bound` and the rest); none is unread now.
Unread **after** the batches: `small_tight` (only small_first = "must": `assign`, `_route_layer`) – delete with batch 2;
`thin` (only `[[track]] wide = "unit"`) – goes if Q4 = delete. Still read after: `lane_site` (lanes.Planner,
plan.Planner), `joined` (lanes), `cap` (`_place_caps`). J8 writes six `[cost]` values that the default-flip rule would
also flip if it applies to `[cost]`: `cap_share` 100, `ring_out` 0.5, `plane_via` 30, `tie_gain` 0.2, `layer` { L4 = 1 }
(a layer name of this board), `ring` [10, 10] (Q2).

## 5. The other tables the loader reads (board data, all 判断 unless noted; no default flip)

| table | keys (allowed) | read by | note |
|---|---|---|---|
| top level | `geo` | data.load | an unknown top-level table is not refused today (only noted) |
| `[bga.<ref>]` | `layers`, `sides`, `via` ("through" only), `wide`, `bone`, `tie`, `stub`, `pair_gap`, `pair_width`, `track_min`, `unconnected` (skip / low), `outward`, `empty_sites`, `corridor_sites`, `corridor_len`, `unused`; refused: `width`, `clearance`, `via_size` (OLD_KEYS), `[[pair]]` | data.`_bga` → B attributes (geometry, model, check) | J8 does not write `empty_sites` (false) – with small_first = lanes `B.ext_empty` gives ext_side anyway |
| `[[bga.<ref>.track]]` | `nets`, `balls`, `layers`, `width`, `wide` (unit), `exit_width`, `join`, `thin`, `settle`, `exit_from`, `beside`, `must`, `prefer`, `weight` | data `_track_entries`, `_small_entry` → Ball (`small`, `unit`, `thin` ...) | **`wide` = "unit" dies with small_first** (Q4); `join = true` (issue 178 form) too |
| `[[bga.<ref>.plane]]` | section 3 (+ `mesh`, `link`, `thin`, `fill`) | data `_bga` | |
| `[[bga.<ref>.channel]]` | `from`, `to`, `mode` (closed / avoid / one_side), `net` | data `_bga`; neck.one_side | J8 none (corridors found from the footprint) |
| `[[bga.<ref>.block]]` | `net`, `rect`, `rects`, `poly`, `outline`, `holes`, `margin`, `layer`, `gap`, `neck`, `vias`, `yield` | neck.blocks | J8: from fan_plan.toml |
| `[[bga.<ref>.reserve]]` | `net`, `rect` | data `_bga` | J8: from fan_plan.toml |
| `[[bga.<ref>.via_only]]` | `nets` | data `_bga` | |
| `[[bga.<ref>.cap]]` | `refs`, `balls`, `within`, `signal` | data `_bga`, `_cap_parts` | |
| `[[bga.<ref>.supply]]` | `net`, `exit`, `neck`, `gap` | data `_supplies` (plan.py only) | |
| `[bga.<ref>.low]` | `nets`, `netclasses`, `balls` | data `_low` | |
| `[[group]]` | `name`, `bga`, `nets`, `layers`, `sides`, `target`, `order`, `peer`, `swap`; refused `spare` | data `_bga` | |
| `[[pin]]` | `bga`, `balls`, `nets`, `rings`, `layer`, `site` | data `_bga` | |
| `[reference.<ref>]` | `boards`, `edge_vias`, `ring1_blocked`, `track_gap`, `tol`, `rings`, `planes` (vias, pieces, largest, on_lattice, ortho, thin_mm, block_centres), `caps` (placed, in_pad, touch, stub, pad_via), `small` (in_field, exit, share, edge04) | data `_reference` → check / product reports | compared only, never fails |
| fan_plan.toml `[bga.<ref>]` | `block`, `reserve` | data `_with_plan` | |

## 6. Environment variables the fan-out code reads

| variable | read in | class | note |
|---|---|---|---|
| `PCB_SOLVER_PY` | assign.solver_python | 判断 (machine) | also copper/supply_check |
| `PCB_HIGHSPY_PY` | highs.py | 判断 (with engine = highspy) | |
| `PYTHONHASHSEED` | assign.run (set to 0 for the worker with limit = nodes) | keep | becomes unconditional with the limit flip |
| `FANOUT_TRACE` | model (`_trace`, `Lp._solve1`, main) | 调试 | |
| `FANOUT_SOLVE_DUMP`, `FANOUT_SOLVE_DUMP_CLASS` | model (`Lp._solve1`, `assign`) | 调试 | replays |
| `PCB_FANOUT_DUMP`, `PCB_FANOUT_DUMP_STOP` | model.`_dump` | 调试 | replays (the J8 `dump/` folder) |
| `FANOUT_REPAIR_TRACE` | repair.py (4) | 调试 | |
| `PCB_FANOUT_PAIR_FLOW` | model (`PAIR_FLOW`, `unit_key`) | 定论 (not in ticket) | "class" = issue 160's first build, kept "for a measurement" (issue 164); ≈ 4 lines. Low doubt |

## 7. Disagreements with the ticket's rough sort

1. `prune_by`: the ticket keeps "combo" and deletes the old pruning; **J8 does not write prune_by**, so the reference
   is the old pruning (`cands_max` = 120, `grounds_max`); "combo" is the unused option. `cands_max` and `grounds_max`
   stay (调试).
2. `culprits`: not only the old back-off's – "local" calls `_culprit` too. Stays (调试).
3. `plan`: absent is not an old way – it is the only way for a board without `[[supply]]`, and the planner itself loads
   without the plan. Stays (判断); its default question is Q5.
4. `lanes_back`: only the switch goes; the "old batch 1" stays as the fallback of the present way.
5. `plane_move` belongs with `lanes_back` (batch 2), not batch 4: the same functions and the same `B._count_ref`.
6. `prove` (batch 4): "all" is not an old way and costs one line; keep (调试).
7. `[[plane]] ratio` (batch 4): written, it is the handbook's rule; keep (判断).
8. `unknown`: keep both values (调试), "stop" is a fail-fast guard; default flips to "go".
9. `join_tie`, `order` table: not used by J8 but independent options, not old ways (Q3).
10. `best_effort`: the ticket's "现值" is J8's "ban", which deletes the present **default** "cost" – fine by the rule,
    said so it is not a surprise.
11. Not in the ticket, proposed 定论: `path_fix` / `path_window` (K324), `small_window_thin`, `[caps] diagonal`
    (issue 220, with Q1), `PCB_FANOUT_PAIR_FLOW`, the dead `elif C.exact:` branch of `caps.build` (`cap_cands`).
12. Not in the ticket, entangled: `small_first` → `[[track]] wide = "unit"` (issue 178) and `[cost] thin` (Q4);
    `[caps] part_gap` default → the whole one-step capacitor model with `prune`, `diagonal` (Q1).
13. The skeleton and demo templates have **no fan.toml** today (only comments in `templates/skeleton/board.toml`):
    batch 5 has nothing to trim there; the ticket's "skeleton fan.toml keeps only board data" means writing one.

### Questions for the main session (the classifications I am least sure of)

- **Q1 `[caps] part_gap` absent.** Without part_gap the capacitors use the one-step model of issues 76 / 186
  (`caps.build.make`'s enumeration ≈ 270 lines, `prune`, `[caps] diagonal` / `_caps_diag`); J8 uses the two-step model
  (issue 232). Flipping part_gap's default to J8's 0.30 makes the one-step model unreachable – it is the old way, but most
  capacitor fixtures (caps/check.py's issue-76 / 186 / 220 cases, blocks, levels, choose, nodes `parts`, pairs) run on it.
  Delete it (≈ 400 lines, large fixture rewrite), or keep part_gap without a default (one-step = 调试)? And which number
  is the user's: 0.28 (the brief, the fixtures, the docstring) or 0.30 (J8)?
- **Q2 settings versus board data.** The flip rule gives `clear` 5.2, `per_via` {2, 3}, `per_via_free`, `weight`, `far`,
  `[geometry] space` 0.1016, `[pairs] uncoupled` 1.67, `[share] mode` "never" and `[cost] layer` { L4 = 1 } (a layer
  name) RK3568's numbers as tool defaults. Which of these are board data (no default; listed in the skeleton fan.toml)
  rather than a way of working? Does the flip apply to `[cost]` at all?
- **Q3 independent options J8 does not use**: `[solve] join_tie`, `[caps] prune_by = "combo"` (+ `per_part`), `[caps]
  order` as a table. Per the brief they are not deleted for being unused; the ticket deletes join_tie if unused and
  keeps combo as the decided way. Keep as 调试 (my proposal), or delete?
- **Q4 `[[track]] wide = "unit"` (issue 178).** Unreachable once small_first is only "lanes" (≈ 350 lines, fanout_wide
  and its rk3568 copy, `[cost] thin`). Delete in batch 2 (my proposal: it is the old way the small supplies' level
  replaced), or keep small_first = false as a "no small level" debugging value?
- **Q5 `[solve] plan`**: default absent (no fan_plan.toml read) or "file" with a way to say "no plan" for a board
  without `[[supply]]`? Deleting absent is not possible without a behaviour change.
- **Q6 `[caps] one_more`**: fixed on with the key deleted (the ticket), or kept as an off switch (调试: it costs time on
  every run where a type is short)?
- Lower doubt, said for completeness: `unknown` kept (调试), `prove` kept, `small_window_thin` deleted, `rings = "ban"`
  deleted, `[[plane]] mesh = true` left alone, `PCB_FANOUT_PAIR_FLOW` deleted.

## 8. Proposed batches (corrected)

| batch | keys | fixtures | est. lines (code + doc) | est. hours (edit + full regress) |
|---|---|---|---|---|
| 1a order and levels | `levels`, `level1`, `unit_nodes`, `least_at_limit`, `neck_by`, `pinch`, `path_fix` + `path_window` | levels (two / pin / absent: del; data: rewrite), least (absent / discard: del), pairs/nodes246 (None: del), pairs/guard232 (window: del), neck (cases on per-via: re-check / rewrite) | ≈ 230 | 2 + 1 |
| 1b limit | `limit` (+ `node_rate`'s check, `PYTHONHASHSEED` unconditional) | nodes (absent / seconds: del; data: rewrite); **every solving fixture re-baselined** (R1) | ≈ 40 | 2 + 2 (two full regresses: before / after, to tell a path change from a fault) |
| 2 small supplies | `small_first` (+ `[cost] small_tight`), `lanes`, `small_window` + `_hold`, `_thin`, `_frozen`, `_lines`, `lanes_back` + `plane_move`; Q3 `join_tie`; Q4 `wide = "unit"` (+ `[cost] thin`) | small (most cases: del; geometry cases: rewrite to lanes), lanes `plain` (del), window (A / B / current: del or rewrite), choose (absent / batch: del), more/units, prefer, tie, levels; with Q4: wide (whole, 252 lines + rk3568 copy), small `unit` refusal | ≈ 950; + ≈ 350 with Q4 | 5–6 + 1 |
| 3 back-side parts | `[caps]` `solve`, `backoff`, `rings`, `first`, `spacing`, `diagonal_sites`, `ground_sectors`, `best_effort`, `backoff_free`, `large`, `one_more` (+ addition a); dead `cap_cands` branch; Q1 one-step model (`prune`, `diagonal`); Q3 `prune_by` / `order` table | caps (issue-76 "one" / overlap / path cases: del; parts232 cost / none: del), more `large` (del), the one_more fixtures (assert the new record); with Q1: most of caps/check.py (1099 lines), blocks, levels, choose, nodes `parts`, pairs rewritten to part_gap | ≈ 330; + ≈ 400 with Q1 | 3–4 (+ 4 with Q1) + 1 |
| 4 fill and odds | `[geometry] fill`, `PCB_FANOUT_PAIR_FLOW`; addition b (progress lines) | fill (old-order cases: rewrite), neck | ≈ 45 | 1 + 1 |
| 5 close | the table of deleted keys (exit 2 naming the present way; absorbs `small_window_layers`, OLD_KEYS, `[[pair]]`, `spare`, `unconnected = "plan"`), the reserved via-in-pad key, `CAPS_186` / `caps_values`, `data.py` docstring, README fan-out part (≈ 60 lines name deleted keys), `docs/tools.md` (pointers only: K-items are history), the remaining default flips (Q2), skeleton note, regress check "manual table = code defaults" | a refusal case per deleted key (one table-driven check) | − ≈ 150 docstring, + ≈ 60 | 2–3 + 1 + the "after" full run 2 |

Order: 1a before 2 (the data checks `lanes = "choose"` ⇒ levels three / small_first lanes overlap); 1b on its own so
that its re-baselining is not mixed with deletions.

## 9. Two additions and the reserved key (plan only)

**(a) the `one_more` record reaches the product.** `B._one_more` (the rows of `_one_more`: R, round, kept / left,
rows asked) is set in `model._caps_path` and read by nothing. Plan: reset `B._one_more = None` with the other per-BGA
fields in `_solve_bga` (1 line); in `_caps_loop`'s record (`rec = {...}`, ≈ line 8177) add `"one_more"` when set (2);
`model.cap_result` copies it beside `backoff` (≈ line 5364, 2); `product.cap_records` adds it to the copied keys (≈ line
1163, 1) and `_report_caps` prints one line per question (≈ 4); the rows made JSON-able (`window.jsonable` exists) (1).
≈ 11 lines; the two one_more fixtures assert it (+ 4 each). Batch 3. The product gains a field: J8's product has none.

**(b) the assignment keeps its progress lines.** The worker's stdout and stderr are merged (`heavy.run(...,
stdout=PIPE, stderr=STDOUT)`) into `said`, which `assign.run` reads only on failure. Plan: on success write `said` to
`<out>/fan_assign.progress.log` beside `fan_assign.log` (≈ 4 lines in `assign.run` after the products are written, + 2
docstring lines). Note: `fan_assign.log` is "not for commit" by the docstring but not in `.gitignore`; the new file is
the same kind. Streaming the lines live would change `heavy.run`'s use: not proposed. Batch 4.

**Reserved via-in-pad key.** Proposed name: `[bga.<ref>] via_at = "corner" | "pad"` (per BGA, beside the existing
`via = "through"`, the via's kind; a board may put only one BGA's vias in the pads). The ticket's `[solve] ball_via` is
possible too, but **`ball_via` is already a word of the copper tools' sites file** (`copper/bga_power.py`
`self.ball_via`, `copper/copper_table.py`, `analysis/route_table.py` `[[route.table.ball_via]]`: ball → its via site),
so it would mean two things. Neither name collides with `[caps] in_pad` (bool, the back-side parts' vias in their pads)
or any fan.toml key. Check and error: in `data._bga` next to the `via != "through"` refusal (with `via_at`) or in
`data.load` next to the other `[solve]` checks (with `ball_via`): `"pad"` → `FanError("... via_at = \"pad\" (the via
in the ball's pad, no dog-bone; plated over, POFV) is not supported yet (issue 259) – not [caps] in_pad, the back-side
parts' vias")`, exit 2; other values refused. ≈ 6 lines + 6 docstring lines + one refusal case in a fixture. Batch 5.

## 10. Risks

- **R1 limit flip**: every fixture that solves runs on node limits afterwards (and the classes with rate 0 –
  `parts.count`, `parts.cost`, `least`, `l1.cost` – are not solved at all with scipy). Their expected numbers may move;
  this cannot be pinned by writing the old value (it is deleted). Re-baseline with a full regress before and after.
- **R2 the defaults flip all at once**: levels three, lanes choose, small_first lanes, unit_nodes hard, least use,
  more_vias, pair, angles [0, 90], rounds 8, share never, one_more on … move every fixture's path. A fixture that
  compares "absent" with "old written" inverts. The ticket's "write the tested value explicitly" works only for kept keys.
- **R3 products that echo settings**: `capacitors.values` (`data.caps_values`) lists the `[caps]` keys **written** in
  fan.toml – J8's lists `best_effort`, `one_more`, `solve` …; a cleaned fan.toml writes fewer, so the "same product" check
  of the last batch must exclude or redefine that field (a record change: ask). Fields that become constant
  (`small_window.variant` / `paths`, `limit.mode`, `capacitors.backoff`, `small_first.level.lanes.scope`, the `levels`
  record) should stay so that the before / after products compare byte for byte.
- **R4 shared helpers**: `_neck_pairs` (pinch) serves every model; `neck.judge` must keep the per-via counts the
  products record; `small_name` (route, window) and `_small_joins` (`_refill3`) stay while the other small-level helpers
  go; `small_keys` is already unused; `_low_soft` writes `P.solve["unknown"]` (keep with `unknown`).
- **R5 fallbacks inside the present way**: the old batch-1 solve (`low_batch`) and the non-choose branch of
  `_lanes_give` are reached by the present way when its preconditions fail – only their switches go.
- **R6 `B.ext_empty`** becomes true for every BGA (ext_side) once small_first is gone: fixtures with empty positions but
  no lanes change.
- **R7 fixtures that set keys in Python**, not in TOML: pairs/guard232.py (`unknown`, `path_rounds`, `path_fix`),
  pairs/nodes246.py (`unit_nodes`, `path_rounds`), caps/parts232.py (`P.caps = {"backoff_free" ...}`),
  window/case.py (`more_vias`, `small_window_lines`), more/units.py (`plane_move`), the two one_more.py (`one_more`).
- **R8 the data checks are linked**: lanes choose ⇒ levels three and small_first lanes; join_tie ⇒ lanes; least_gap ⇒
  use; small_window_lines ⇒ C and frozen; per_part ⇒ combo; large ⇒ more_vias; diagonal ⇒ local / path; backoff path
  ⇒ count. Each goes with the batch of the key it names.
- **R9 `geometry` reads `[solve] small_window_lines`** (two places): the geometry step changes with batch 2.
- **R10 docs/tools.md**: its K-items are history; add pointers, do not rewrite them.

## 11. Totals

| | now | after (this proposal) | note |
|---|---|---|---|
| `[solve]` keys | 35 | 18 + 1 reserved | 17 deleted (incl. `small_window_thin`, `path_fix`, `path_window`); `limit` stays (判断) |
| `[caps]` keys | 44 | 33 (31 with Q1) | 11 deleted; + `prune`, `diagonal` with Q1; `prune_by` / `per_part` / `order` per Q3 |
| `[geometry]` keys | 3 | 2 | `fill` |
| `[[plane]]` keys | 8 | 8 | |
| `[share]` / `[pairs]` keys | 3 / 2 | 3 / 2 | |
| `[cost]` keys | 25 | 24 (23 with Q4) | `small_tight`; `thin` with Q4 |
| env variables | 10 | 9 | `PCB_FANOUT_PAIR_FLOW` |
| `planning/fanout/*.py` lines | 32 484 | ≈ 30 900 (≈ 30 150 with Q1 and Q4) | removed ≈ 1 570 (+ ≈ 750); estimates; `limit` kept (≈ 25 lines not removed) |
| `tests/fanout*` lines (py) | 10 867 | ≈ 10 000 (≈ 9 300 with Q1 / Q4) | deleted cases; rewrites roughly even |

## Log

### Batch 1a (2026-12-18; commits 478eb84, 9f7abff and the next)

- Deleted with their old branches: `[solve] levels`, `level1`, `unit_nodes`, `least_at_limit`, `neck_by`, `pinch`,
  `path_fix`, `path_window` (8 keys; `[solve]` 35 → 27). A fan.toml that writes one: exit 2 from the table `data.GONE`
  naming the present way (a minimal version; batch 5 completes it).
- Not mechanical: `small_first = "must"` was refused only with `levels = "three"`; with the three levels the only way it
  is refused always (the must level makes level 1 impossible; the key's other values go in batch 2). `lanes = "choose"`
  now needs only `small_first = "lanes"`. `lanes.Planner`'s level-1 "pin" taking (`v1`) and `place`'s fixed level-1
  variables (`f1v`) went with "pin". `_neck_pairs` lost its `parts` / `soft` arguments. The product fields stay
  (`levels.1.mode` = "site", `path_rounds[].windows` = [], `window_nodes` = 0, the neck guard's `part` field); the
  report's line still prints "[solve] levels = "three"" / "level1 = site" (product text, unchanged on purpose).
- Fixtures: fanout_levels (two / pin / absent cases out; one run, every ball out, parts 2, the record), fanout_least
  (absent / discard out; use / none / gap checked against the counted assignment `least.before` instead of the absent
  run), fanout_pairs (guard232: `ban` out, `single` without the window round; nodes246: `off` / `rounds` out), fanout_neck
  (by-ball case writes no key), fanout_choose (the refusal case "no three" → "no lanes", fan.toml without levels),
  fanout_nodes (no least_at_limit; its byte comparison also strips the `levels` record's `solve_seconds`, a wall-clock
  number that every product now carries).
- `small_first = "must"` refused now: fanout_lanes' case `plain` (must) dropped; fanout_small's `must`, `tight`, `lane`,
  `empty` (all on a must supply) skipped with a note, to be rewritten or dropped with small_first in batch 2.
- Every product now carries the `levels` record, whose `seconds` / `solve_seconds` are wall clock: the byte comparisons
  of two runs strip them (fanout_nodes, fanout_lanes `same`, tests/fanout 8x8 "second run identical"; verified on the
  8x8: the two runs differ only in `levels.1.seconds` / `solve_seconds`).
- Lines: `planning/fanout/*.py` 32 484 → 32 353 (−131); `tests/fanout*` 10 867 → 10 804 (−63).
- Full regress (59 benchmarks): 57 pass after the fixes above; **tests/fanout fails on two items whose expected numbers
  changed for another reason than "it tested the deleted way" (not re-baselined, reported):**
  1. `RK3568 cut off at 3 s` (fan_1.toml, `time = 3`, capacity): exit 1, 342 left listed as before, but
     `solve.status` "optimal" (want "time limit") and the report lacks "到时限". With the three levels level 1 is the
     cut-off one (nothing found in 3 s); level 2 holds level 1's result (no site, no layer: each level-1 ball barred
     from every choice) and solves that trivial model to optimality, so the product's status is level 2's.
  2. `mesh plane_via 30` (planes.py, issue 167): GND vias 4, balls on ties 12, assigned pieces 4 as by hand, but 2
     diagonal ties instead of the measured 5 (`MESH_WANT["30"]`); the drawn mesh is still one piece of 16.

#### Batch 1a, the main session's rulings on the two items (2026-12-18)

- **Deliberate fix, `solve.status` of a cut-off level 1.** The expectation of tests/fanout's "RK3568 cut off at 3 s" is
  right, the product was wrong: with the three levels a level 1 that stops at its limit with balls of its own left hands
  level 2 a model that bars those balls from every choice, which level 2 solves to "optimal"; the product said
  "optimal" (and the report lacked 到时限) for a run cut off by its limit. Now `model._solve_bga` notes it
  (`B._level1_limit`: level 1's solve at its limit and out < balls), `_after_route` passes `level1_limit` in the raw
  result only, and `product.py` composes `solve.status` from it: "time limit" when level 1 ended at its limit and left
  balls of its own, else level 2's status as before. Nothing solved changes. J8 check (by the code path, no run): in
  `PCB-issue259-baseline/fan_assign.json` level 1 got every ball out on U1 (72 / 72), U2 (52 / 52) and U3 (52 / 52), so the
  flag is never set and `solve.status` stays "optimal" on all three, as in the baseline.
- **Re-baselined, `MESH_WANT["30"]` (tests/fanout/planes.py) 5 → 2 diagonal ties.** Measured on the fixture: the two-level
  code (8a7fce1) and the three-level code both end proven with the objective 1 999 960 (bound the same), no level-1 ball
  moved (no LEVEL1_MOVE term): an equal optimum, 4 GND vias, 12 balls on ties, 4 pieces unchanged.
- The run-twice comparisons now say in the fixture which fields are stripped and that nothing else may differ
  (fanout_nodes `strip`, fanout_lanes `same`, tests/fanout 8x8).
- tests/fanout, fanout_lanes, fanout_nodes: 3 benchmarks, 0 failed.

### Batch 1b (2026-12-18; commit ceb4499, reverted by f0238ae): WITHDRAWN

`[solve] limit` deleted (node limits the only way; `model.nodes_mode` true for every problem, the worker always with
PYTHONHASHSEED 0, every product carries `limit`), fanout_nodes rewritten (case "seconds" out). Lines: `planning/fanout/*.py`
32 359 → 32 354 (−5), tests 10 812 → 10 808 (−4); `[solve]` 27 → 26 keys. Full regress: **59 benchmarks, 7 failed** (fanout, fanout_caps, fanout_choose,
fanout_geom, fanout_least, fanout_levels, fanout_pairs). The cause is not the cut-off as such but the node rates
calibrated on the RK3568 copy (`data.NODE_RATE`): the classes with rate 0 are *not solved at all* (`parts.count`,
`parts.cost`, `least`, `l1.cost`, `parts.lanes.whole`), and on the small fixtures those solves used to end proven within
their seconds. Old (seconds) → new (nodes), worse in every case:

| fixture / item | old (by hand / before) | new | why worse |
|---|---|---|---|
| fanout_caps pkg, diag0, diag1, sig, bound, path1, pathpin, local1, noshare | parts placed (1–2 each), bound proven | 0 placed, "the placing model stopped at its limit" | `parts.count` rate 0: the placing count not solved |
| fanout_levels | parts 2 | parts 0 | same |
| fanout_choose room / back | both lanes laid, both parts | parts 0, lanes not laid, C5 left | same |
| fanout_pairs | every pair a unit, DC out | DC left; RC, W "not one unit: room"; assign / geometry exit 1 | level-1 cost solve (`l1.cost` 0) not solved: level 1 keeps its count solution, level 2 holds those layers |
| fanout_least use / gap | "time limit, used" (cost solve's solution checked and used) | "time limit, windows from the count solution used" | `least` rate 0: the cost solve not solved, only the squares |
| fanout_geom 96 balls | ends / L4 / L6 = 52 / 18 / 11 | 52 / 22 / 14 | more vias: the cost solves not run |
| tests/fanout 8x8 | L1 16 / L4 2, byte inversions 3 → 1, order D0 D1 D3 DM … | L1 15 / L4 3, inversions 5 → 3, C3 on L4 by a via | `l1.cost` 0 |
| tests/fanout planes b, c_reach0, c_reach2 | cost 20 / 0 / 40 (= enumeration) | 320 / 300 / 340 (an edge via, [cost] edge_site 300) | same: the solver no longer reaches the enumerated optimum |
| tests/fanout mesh plane_via 0 / 30 | (16, 0, 0, 16) / (4, 12, 2, 4) | (12, 4, 0, 12), drawn 3 pieces / (4, 12, 4, 4) | same |
| tests/fanout tie_gain mesh 1, sx 0.05, sx 1 | ties 33 / 27 / 27 | 24 / 16 / 12, signals changed layer | same |
| tests/fanout ring [1, 10], [1, 1, 10] | B3 L1 / C3 L1 | both L4 | `least` rate 0 |
| tests/fanout issue 161 outward on | L1 4 / L4 1 | L1 3 / L4 2 | same |
| tests/fanout RK3568 per ring (ring 5) | 9 | 8 | same |

Fixtures that pass unchanged under node limits: fanout_blocks, fanout_check, fanout_corridor, fanout_fill, fanout_lanes,
fanout_more, fanout_neck, fanout_nodes, fanout_plan, fanout_prefer, fanout_repair, fanout_retry, fanout_small, fanout_tie,
fanout_wide, fanout_window and every non-fan-out benchmark.

**Ruling (main session, 2026-12-18): batch 1b withdrawn.** `[solve] limit` is not an old way: the node rates
(`data.NODE_RATE`, rate 0 = class not solved) are a calibration of one board on one machine; as the only way, a small or
different board loses solves that end proven within seconds (the table above is the evidence). ceb4499 reverted whole by
f0238ae (nothing of it kept: its other changes were comment tidies tied to the key). `limit` and `node_rate` are 判断,
default unchanged ("seconds"); a board writes `limit = "nodes"` once its rates are calibrated. How rate-0 classes behave
is a separate ticket.

After the revert (f0238ae): fanout, fanout_caps, fanout_choose, fanout_geom, fanout_least, fanout_levels, fanout_pairs and
fanout_nodes: 8 benchmarks, 0 failed, their expectations as after batch 1a.

### Batch 2, first try (2026-12-18; 01e76e7, 8df1600, 6eef412; reverted by d30e693, b4126dc, bf1e881): WITHDRAWN

Code done (pushed, work in progress): `[solve] small_first`, `lanes`, `small_window`, `small_window_hold`, `_thin`,
`_frozen`, `_lines`, `lanes_back`, `plane_move` deleted (`[solve]` 27 → 18; data.GONE refuses them); the small level of
issue 188 (`_small_rows`, `_small_layer`, `_small_solve`, `_guided`, `_must_level`, `small_fix`, small_tight's flows, ...),
the lanes' "must" / "all" scopes, the window variants "A" / "B" and the relay, issue 178's wide units (`[[track]] wide`
refused; `_wide`, `_wide_feeds`, `why_thin`, the paths' wide rounds, product / geometry / check records, embed's weight),
`[cost] thin` (one line; `small_tight` kept, no reader). fanout_wide (and its rk3568 copy) deleted. Lines: py 32 359 →
31 012 (−1 347); tests 10 812 → 10 424 (−388, fanout_wide's 1 693 lines of py / toml / json not all counted there).

Full regress: **58 benchmarks, 6 failed**: fanout, fanout_geom, fanout_least, fanout_pairs, fanout_small, fanout_window.
Old (before batch 2) → new, and why:

| fixture / item | before | now | cause | worse? |
|---|---|---|---|---|
| fanout_pairs | RC a unit; `behind` via_need D6 | RC "not one unit: room" (assign exit 1); via_need None | lanes_back / plane_move always (the low-priority level's plane vias move) | **worse** (a split pair) |
| fanout_small row / thin / exit / join | 0.2 side by side, thin -> 0.2 -> 0.45, B1 joined on one via | thin pieces (0.2 / 0.09 / 0.2 / 0.45), not side by side, join not made (2 vias) | small_first lanes: best-effort supplies without a [[cap]] part are not laid by the planner (lanes "choose" chooses only with parts); the small level did lay them | **worse** |
| fanout_small empty | (must case, skipped since 1a) | without empty_sites 0 thin steps, with them widths 0.18 / 0.4 / ... | rewritten to a lane | not comparable |
| fanout_window jog | the thin stretch runs on: no 0.2 piece | [0.2, 0.09, 0.2, 0.45] | the fixture uses fanout_small's array (a best-effort supply, see above) | **worse** |
| fanout_window current / more / layers / shared | B / A break 0 rows; more off south held; layers VA on L3; shared must free 1 | "C": 18 rows broken by the hand-made state; south held both; VA on L4; must free 0 | the cases used the deleted variants "B" / "A" as their means | test data, not comparable |
| fanout_geom issue 161 width beside / 173 width, lanes / 177 track | [0.09]; [0.09 x3, 0.2 x2]; all 0.09; 1 change | [0.09, 0.2]; [0.2, 0.09, 0.09, 0.2]; [0.2, 0.09 x5]; 2 changes | a [[track]] width is a small supply now (issue 161's plain "width where clear" went with small_first) | different meaning; 177's extra change worse |
| tests/fanout two levels t_gnd / t_tie | the low level leaves the high-priority vias; counts 5 + 3 / 5, 4 + 0 / 2 | B4 / A2's GND via moved by the low level; counts the same | plane_move always | not worse (same counts) |
| fanout_least use | 4 cost solves, each "time limit, used" | 1 cost solve (gain 14 493 against 7 626 ...), count 126 the same | lanes_back / plane_move change the low level's batches | not worse; the fixture's "at least 2 solves" no longer holds |

Questions for the main session: (1) lanes_back + plane_move always split RC in fanout_pairs — keep them as switches
(判断 / 调试, default off) or accept and look into the pair loss? (2) small_first = "lanes" on a board without back-side
parts leaves best-effort small supplies unlaid (no choice model): keep `small_first` for such boards (e.g. the old small
level as 调试), lay best-effort groups without parts, or accept? (3) the window fixture's hand-made state was built for
"B" / "A": rebuild it for "C" or drop those cases? (4) fanout_geom's issue 161 / 173 / 177 [[track]] width cases: drop
(their meaning went) or move to a small supply's expectations?

**Rulings (main session, 2026-12-18) on the first try.** The criterion for the whole ticket is now: a way is deleted
only if it is a rejected alternative *for the same situation* (tried against the present way and lost). A way that
serves another board situation (no back-side parts, a plain wide track, a small model, limits by seconds) is not old:
its key stays as 判断 with the situation written down. The reference settings are those of one board with back-side
parts; the tool keeps working for the fixtures' other situations.
1. `lanes_back` / `plane_move`: both switches stay, defaults unchanged (off). The split pair RC and the lost via need in
   fanout_pairs with both on: a possible defect of the present way (the RK3568 board runs with both on): investigated
   below ("finding, not fixed").
2. `small_first` and `lanes` stay (the small level of issue 188 serves boards without back-side parts; "must" stays
   refused with the three levels, as since 1a). Class 判断, situation: with / without `[[cap]]` entries.
3. `[[track]] wide = "unit"` and issue 161's plain width meaning stay; `[cost] thin` with them.
4. Batch 2 is narrowed to the window variants (below).

### Batch 2, narrowed (2026-12-18; 5fd60df)

- Deleted: `small_window = "A"` / `"B"` (refused through `data.GONE`-style check: "is gone (issue 259 ...); write \"C\",
  or leave the key out"), the "relay" (whole field laid again after each window), `window.solve`'s `variant` parameter,
  `THIN_START`, `HOLD_RELEASED`; keys `small_window_hold` / `_thin` / `_frozen` / `_lines` (in `data.GONE`, each naming
  its fixed value: hold false, thin false, frozen true, lines true). `small_window` stays: absent / false (no windows) or
  "C". The geometry step's issue-258 rule (a thin stretch runs to the end of its straight) now comes with
  `small_window = "C"` (it read `small_window_lines`, which needed "C"). Kept as ruled: `small_first`, `lanes`,
  `lanes_back`, `plane_move`, `[[track]] wide = "unit"`, `[cost] thin`.
- fanout_window: deleted (their subject was the variants): `current` (the state breaks no row in B / A; under "C" this
  hand-made state breaks 18 `cross` rows of issue 258's lines), `B` (plane vias free in the window), `A` (fixed), and
  `leave_return`'s rule-off case (the hand-over failing as in the RK3568 R3 window). Rebuilt for "C": `more` (with the
  key the more via (3, 1) is held as a pin, without none; VA at 0.2 either way — under B the flank (3, 2) was emptied,
  under "C" VA takes row 2, so the flank assertion went), `layers` (VA at 0.2 on a layer of its entry; "C" keeps L4 where
  A's fixed plane vias forced L3). Unchanged and passing: frozen, pairs, shared, one_ball, cross, retry, leave_return
  (kept / grown), jog, rim, jog control, short straights, product layers.
- Full regress: **59 benchmarks, 0 failed** (fanout_wide back; every other benchmark's expectations as after 1a).

### Pair finding (2026-12-18): finding, not fixed

fanout_pairs with `lanes_back` / `plane_move` on, fixture-sized solves only (`PCB-issue259-work/pairprobe.py`, products in
`PCB-issue259-work/pp/`):

| main case (5 pairs, no parts) | assign | RC | | `behind` case (1 part) | via_need | SX | low | units |
|---|---|---|---|---|---|---|---|---|
| neither | 0 | unit | | (regress) | D6 by via | L4 E | 15 / 15 | 7 |
| `lanes_back` only | 0 | unit | | `lanes_back` only | D6 by via | L4 E | 15 / 15 | 7 |
| `plane_move` only | **1** | **split, room** | | `plane_move` only | None | L4 E | 15 / 15 | 7 |
| both | **1** | **split, room** | | both | None | L4 E | 15 / 15 | 7 |

- **The key**: `plane_move = "all"` alone; `lanes_back` plays no part.
- **The step**: level 3 (`model._low_level` → `_plane_move(..., level3=True)`). In this fixture there is no back-off
  (no parts), so `B._plane_moved` (the narrow set of the back-off's last count) is None and level 3 frees *every* plane
  via: all 35 GND vias (`low.room.move` in fan_assign.log). Level 3 has two low-priority balls (DCP / DCN), its count is
  2 / 2 either way and its cost objective is 0, so nothing holds the vias where levels 1 / 2 put them: 24 of 35 move, among
  them D7 (7, 4) → (6, 3) and C6 (5, 3) → (5, 2) on RC's north side (RC: E5 / E6, vias (5, 4) / (6, 4), L6, leaving
  north). The level-3 model keeps the first levels' units as units (`fixed["coupled"]`) but has no row for a pair's room
  to its rim, which the paths step needs; the paths step (`model.route`) then finds no unit way: `split_why` E5 "room".
  Not proven which of the moved vias closes the way (that needs a hand-held via; not done within the hour), but RC is
  a unit with the vias where levels 1 / 2 left them and split with them moved, nothing else differing.
- **The tool's own checks**: yes, it is reported: assign exits 1; the product's pair record `fail: ["not one unit: room"]`;
  `fan_assign.log` `split_why`. But the report's sentence is wrong about the cause: "这些过孔位下没有成对出到规则区边的路
  （几何上不可能）" — it is possible with the plane vias as levels 1 / 2 left them. Nothing names the moved plane vias as
  the cause.
- **The lost via need (`behind`) is not a defect**: with plane vias free, the count before the parts already brings SX out
  (L4, east), so the pad-crosser mechanism (`via_need`) never arises; the outcome (15 / 15, 7 units, the part placed) is
  the same. The fixture asserts the mechanism, which this situation does not reach.
- Possible fixes (not in this ticket): a moved plane via pays a cost in level 3 (the fewest moved, as `MOVE_TIME`'s second
  solve does in the back-off's count); or level 3 frees only the vias near a low-priority ball when there was no back-off;
  or the pairs' room rows in level 3. The RK3568 runs with both keys on and has a back-off, so it takes the narrow set
  first; whether its split pairs (if any) come from this is not measured.

## 12. Re-sort of batches 3, 3b, 4 and 5 under the sharper criterion (2026-12-18)

Criterion (main session, 2026-12-18): a way goes only if it is a rejected alternative *for the same situation* (tried
against the present way and lost); a way that serves another board situation stays as 判断 with that situation written
down. Sources: `docs/tools.md` K-items, the issues' own text (gh), the code at this branch. "Lost" cites the measurement;
"serves" names the situation. Rows marked **changed** differ from section 8's plan.

### Batch 3 (back-side parts, `[caps]`; only boards with `[[cap]]` entries run any of it)

| key / value | proposal | the other value: lost (where) or serves (situation) |
|---|---|---|
| `solve` "one" | delete; "count" fixed, key goes | lost: issue 186 "为什么" — the one objective (count and cost together, issue 76) placed 50 / 59 on the RK3568 copy; "count first, then cost with the count held" is issue 186's fix for the same board |
| `backoff` "overlap" | delete | lost: K176 (its bans ate what the placing model gained, 54 → 50 parts, placeholders 268 → 266), K196 (741 of 839 s re-solving the whole placing model) |
| `backoff` "path" | delete; "local" fixed, key goes | lost on time for the same rule: K196 — "local" is "path"'s culprit search (K181 kept) with one count instead of the whole placing model (384 s against the whole model per round); `culprits` stays (local reads it) |
| `rings` "ban" | **changed: keep** (判断) | no measurement where it lost; serves a board whose outer-ring signals leave on the parts' layer and must not share it with any part (ban) rather than at `[cost] cap_ring` |
| `first` true | delete; key goes | lost: issue 204 part one (PR #218, comment of 2026-12-08): "器件先定" brought the parts to 54 / 63 against 55 without it; K266 (held hard: 0 parts). The same situation's present way is `lanes = "choose"` (issue 247: lanes and parts in one model) |
| `spacing` "courtyard" | delete; "body" fixed, key goes (**doubt** noted) | lost for the same situation: issue 232 round 2 F5 (the official boards violate our courtyards: EVB1 5, LP4X 7 overlapping pairs) and the user's decision 2026-12-11 (round 3 (4): body + `body_gap`). Doubt: a board whose assembler checks the footprints' courtyards; a package not named in `body` already keeps its courtyard, which may be enough for that board |
| `diagonal_sites` "diagonal" | **changed: delete the value only** | lost: K319 (45° wherever both pads reach: 61; only for two diagonal sites, round 2's rule: 60) |
| `diagonal_sites` false | **changed: keep** (判断), key stays with true / false | serves a board that wants every part straight: in the two-step model it is the *only* way to say "no 45°" (`caps._make_two` takes only `angles`' multiples of 90; 45 / 135 come from `diagonal_sites`); the user's rule of issue 186 ("横平竖直", no 0402 or larger at 45°) is such a board |
| `ground_sectors` false | delete; key goes | lost: K319 (ground sites per 45° sector: 59 against round 2's 56 on the same dump; issue 232 F4: the cheapest grounds all lay in one direction) |
| `best_effort` "cost" | delete; "ban" fixed, key goes (the default changes: say so in the batch) | lost: K321 (the penalty never moved a part, 62 → 57), K322 (r5: 52 / 64, the rounds used up on penalties); "ban" (round 2) lost 2 of that kind |
| `backoff_free` "none" | delete; "near" fixed, key goes | lost: K326 (the other parts held: C59, C95 not placed; near: 59 → 61 / 64) |
| `large` | **changed: keep** (判断) | not tried and lost: K349 — built, its fixture passes, the R3 numbers "do not depend on it". Serves a board whose large parts (≥ `from`) fit only on a more via beyond the normal reach |
| `order` "far" | delete the value; "size" and the table stay | lost: K319 (round 3's size order — larger package on the via, 0201s on the stubs — 60 against issue 229's far order 59 on the same dump) |
| `one_more` | keep the switch (Q6, unchanged) | its default flip is a batch-5 question (below) |
| dead `elif C.exact:` / `cap_cands` | delete (unreachable code, no key) | – |
| `prune_by` / `per_part` / `cands_max` / `grounds_max` / `culprits` | keep (调试, Q3, unchanged) | – |

### Batch 3b (the one-step parts model: `[[cap]]` without `part_gap`)

**Rejected alternative, not another situation.** What the code and the K-items show:
- Without `part_gap`, `caps.build` runs issue 76's squares (each part a set of small grid squares grown by `gap`, issue
  186 / 216) and issue 220's 45° (`[caps] diagonal`, `_caps_diag`); `prune` is read only there. With `part_gap` it runs
  issue 232's two steps (`parts.py`). The exact one-step variant of issue 229 (part_gap without two steps) is already
  unreachable (`two_step` is set whenever `exact`).
- It lost on the same situation (back-side parts under the RK3568's BGA, the only situation where either runs): issue
  229's table (measured on the board copy): least pad gap 0.21, 24 gaps under 0.3, **22 courtyard overlaps**, no part off
  a via, no shared supply via; K260: the squares do not tell the nets apart, so two parts never shared a ground via
  although `per_via` allowed it (the official boards: 9–14 shared). data.py's own note on `gap`: "the parts' courtyards
  still overlap in KiCad's DRC". Issue 232's two steps: courtyard overlaps 0 (round 2), 61 / 64 (round 3), 64 / 64 (J8).
- No other situation found: the two-step model needs the same inputs (the footprints' pads and courtyards from the
  board), and it runs on small synthetic arrays (fanout_caps parts229 / parts232, more, tie, choose). The fixtures that
  run on the one-step model do so because they were written before issue 229 (issues 76 / 186 / 216 / 220), not because
  a small array needs it. Size is no argument for it either: K313 (two steps 15.2 k rows against issue 229's 570 k).
- With it go: `prune`, `[caps] diagonal` (issue 220; the two-step model's 45° is `diagonal_sites`), the square-only parts
  of `gap` (the key stays: with `part_gap` it defaults to it and is read by the pairs and the check). Not deleted, noted:
  `angles`' 45 / 135 entries do nothing in the two-step model (only multiples of 90 are taken).
- Decision Q1 stands (an error naming `part_gap` when `[[cap]]` entries are written without it).

### Batch 4

| key / value | proposal | the other value: lost (where) or serves (situation) |
|---|---|---|
| `[geometry] fill` absent (issue 187's order) | delete; "last" fixed, key goes | lost on the same board (only `[[plane]] fill` entries run either): K349's J1 notes — fill after the widening on the drawn copper: GND 166 → 206 vias, VCC_DDR + 4, VDD_CPU + 3; the user 2026-12-17 (data.py: "issue 252, the user 2026-12-17") |
| `PCB_FANOUT_PAIR_FLOW` "class" | **changed: keep** (调试, env variable) | not lost: K116 — one flow per pair and one per class give the same pairs (38 / 49 and 11 / 11 on the copy); "class" is kept for a measurement (issue 164); a tie, not a rejected alternative |
| progress lines (addition b) | as planned | – |

### Batch 5

| item | proposal | note |
|---|---|---|
| `GONE` table, refusal cases, docstring, README, via_at reserved | as planned | no key decision |
| `[cost] small_tight` and the unreachable "must" code of `small_first` (`_must_level`, `tight_on`, ≈ 120 lines) | **new: delete** (dead since 1a: "must" is refused with three levels, and three levels is the only way) | lost anyway: K210 (small_tight made the best-effort small supplies zigzag, the geometry could not draw them); `small_first`'s other values stay (ruling 2) |
| default flips (Q2's method switches): `unknown` stop → go, `one_more` → true, `more_vias` → true, `pair` → true, `rounds` 3 → 8, `angles` → [0, 90], `time` 300 → 360, `cap_time` → 90, `route_time` → 300 | **question** | none of these deletes a way, but each sets the reference board's value as every board's default. Under the sharper criterion I would flip only where the old default is itself a rejected alternative (none of these is), keep the other defaults and have the board's fan.toml write its values (J8 already writes them). `pair` needs `gap` and `per_via` ground ≥ 2 (a check), `more_vias` / `one_more` act only with `[[cap]]`; `time` / `cap_time` / `route_time` / `rounds` are numbers (one board's budgets). Main session decides |

### Totals after the re-sort (against section 11)

| | now | section 11 | after the re-sort | difference |
|---|---|---|---|---|
| `[solve]` keys | 35 | 18 + 1 reserved | 23 now (after 1a and batch 2), 23 + 1 reserved at the end | batch 2 kept `small_first`, `lanes`, `lanes_back`, `plane_move`, `small_window` (5 more than planned); `limit` / `node_rate` kept (1b) |
| `[caps]` keys | 44 | 33 (31 with Q1) | 37 after batch 3, 35 after 3b | kept against the plan: `rings`, `large`, `diagonal_sites` (values true / false); `solve`, `backoff`, `first`, `spacing`, `ground_sectors`, `best_effort`, `backoff_free` go (7), `prune`, `diagonal` with 3b (2); values dropped from kept keys: `order` "far", `diagonal_sites` "diagonal" |
| `[geometry]` keys | 3 | 2 | 2 | `fill` |
| `[cost]` keys | 25 | 23 | 24 | `small_tight` only; `thin` stays (ruling 3) |
| env variables | 10 | 9 | 10 | `PCB_FANOUT_PAIR_FLOW` kept |
| `planning/fanout/*.py` lines removed | – | ≈ 1 570 (+ ≈ 750) | ≈ 200 (1a) + ≈ 150 (batch 2 narrowed) done; ≈ 290 (3) + ≈ 400 (3b) + ≈ 40 (4) + ≈ 120 (5) to come | estimates |

### Batch 3 (2026-12-18; 3fc2a93 and the next)

- **Gone through `data.GONE`** (exit 2 naming the present way): `[caps] solve` (count first, then cost), `backoff` ("local"),
  `first`, `ground_sectors` (per 45° sector), `best_effort` ("ban"), `backoff_free` ("near"). **Values refused**, naming
  the present way: `order = "far"` ("size" or a table stays), `diagonal_sites = "diagonal"` (true / false stay).
- **Code deleted**: `_caps`' "overlap" back-off (issue 76) and `_move_cap`; the "path" flag (`local`) through `_caps_path`,
  `_caps_diag`, `_caps_loop`, `_round_place` (always "local"; `BACKOFF_BUDGET` gone); the one objective's gains in `place`;
  `backoff_action`, `BEST_EFFORT_PEN` and the penalty branch / `_pen` reads; `first`'s `_first_fix`, `KEEP_BONUS`,
  `B._parts_first`, `C._keep`; `backoff_hold`'s "none"; parts.py's round-2 branches (the fields `ground_sectors` /
  `diag_any` stay constant true in `capacitors.two_step.options`); `caps.py`'s "far" order branch; the unreachable `elif
  C.exact:` with `cap_cands` and `caps.CANDS_MAX`. Product field `capacitors.backoff` stays (constant "local").
- **Additions**: (a) `model.one_more_record` → `capacitors.one_more` = {radii, rounds, kept, gained (parts, added less
  removed), added (refs), asked: [{R, round, free, parts, status, kept, why ("kept" / "no solution" / "not proven" /
  "left"), added, removed, high_left, low_left, seconds}]}, and the report's lines; `B._one_more` reset per BGA.
  (b) `capacitors.totals.pad_gap_min` over the pad pairs `part_gap` applies to, `shared_pad_gap_min` for two pads of one
  net on one via site (parts.py's exemption); reporting only. On J8's baseline product, computed from its records (no
  solver run): **0.300** (C40 / C57) and **0.175** (C94 / C95; 7 such pairs); before, one number 0.175.
- Lines: `planning/fanout/*.py` +174 / −414 (net −240, incl. the record and GONE);
  fixtures +78 / −74. README updated.
- **Fixtures**:
  - every `[caps] solve = "count"` taken out (24 places in 9 fixtures; the present way, no number moved by it);
  - fanout_caps `synthetic186b`: `path1`, `pathgone` deleted (the "path" back-off; local1 / localgone are the same cases
    on "local"); `pathpin`, `pathpingone` rewritten to "local" as `localpin`, `localpingone` (same results);
  - fanout_caps `parts232`: case `backoff` (best_effort "cost"'s penalty) deleted; `neighbours`' "none" deleted;
  - fanout_caps: a refusal case per gone key / value (8);
  - fanout_more `one_more`: asserts the new record (drop: kept 1, gained 1; lose: kept 0, every question "left";
    lose_once: "left" then "kept"; rounds = the questions asked);
  - **numbers that moved** (all in fanout_caps' issue-76 cases, which ran on the deleted one objective and "overlap"
    back-off by default; counts unchanged): `tight` both parts placed, courtyards apart, their supply sites
    [1, 2] [1, 1] → [1, 1] [1, 3] (the count-then-cost optimum, not the one objective's); `ballgone` the part still not
    placed and SX still out, reason `room` naming SX's via → `site` naming C3 (the pinned ball's exit kept from the start,
    as `localpingone`): expectation rewritten. Nothing got worse.
- **`best_effort` default "cost" → "ban"**: fixtures that ran on the old default with best-effort small supplies and parts
  (fanout_choose, fanout_levels, fanout_tie, fanout_more, fanout_window, fanout_pairs `behind`): every OK line identical
  to the run before (no back-off round of theirs hit a best-effort ball's culprit). No numbers changed.
- Full regress: 59 benchmarks, 2 failed (fanout_caps `ballgone` as above; fanout_more: my own new record assertion,
  `gained` counted refs; now the net count). Fixed, the two plus fanout_choose run again: **3 / 3 OK**; the other 57
  benchmarks' OK lines identical to the batch-2 run. Logs `PCB-issue259-work/regress_3_full.log`, `regress_3_rerun.log`.
- Note: the tip 399df5e itself had the three reruns only (no full regress on it; the edits after the full run touched
  the one_more record, the report line and the two fixtures). The next batch's full run covers it (main session).

### Batch 3b: fixture estimate (2026-12-18; not started)

Probe (not committed, reverted): `part_gap` defaulted to 0.28 (what the two-step fixtures write) when absent, then
fanout_caps, fanout_blocks, fanout_choose, fanout_levels, fanout_nodes, fanout_pairs run once
(`PCB-issue259-work/probe3b.log`): 6 benchmarks, 2 failed (fanout_caps 11 problems, fanout_pairs guard232).

| fixture / case | on the two-step model (probe) | fate |
|---|---|---|
| fanout_caps base, pinned, per_via, tight, sig, nosig, bound, limit, noshare, clear, clearpin, pair, pair0603, weight, weight0, yield, wayout, local1, localpin, ballok, 220b apart / cells jam / hard | pass | moves by adding `part_gap`, same subject; each checked for its subject and numbers listed |
| fanout_caps diag (angles = [45]), pkg (per-package angles, 0201 at 45) | pass | moves: with part_gap `angles` gives the straight turns only, 45° comes from `diagonal_sites`; `angles = [45]` still means "no straight turn", so the subject holds; to confirm |
| fanout_caps diag0 | pass | moves (45° between diagonal neighbours, no stub) |
| fanout_caps diag1 (`[cost] cap_diag` = 100 → straight) | fail (315°) | `[cost] cap_diag` is read only by the one-step model: the case is rewritten with `weights.diag` or deleted; **`[cost] cap_diag` becomes dead with 3b** (not in the plan: one more key) |
| fanout_caps gap (pad gap instead of courtyards) | pass | subject one-step only (the two-step model keeps courtyards apart): delete, or check what it still tests |
| fanout_caps diag216 (45° by the per-package angles) | fail (315°) | subject one-step only: delete (diag232 covers 45° in the two-step model) |
| fanout_caps wayout45 (`[caps] diagonal`) | fail (no record) | subject one-step only: delete with `[caps] diagonal` |
| fanout_caps 220b touch (the one-step candidates' touch sites) | fail | subject one-step only: delete |
| fanout_caps ballgone, localgone, localpingone ("not placed": SX's site kept) | fail: the part is placed (the two-step model finds another position) | parts placed rise, not drop; the subject (SX's site kept, SX out) needs an array where no other position exists: **redesign** (3 cases) |
| fanout_caps nopair (pair = false: one placed) | fail: 2 placed | the two-step model places both without sharing: **redesign** the array so sharing is the only way |
| fanout_caps pairbad (pair without gap refused) | fail: not refused | with part_gap `gap` defaults to it: rewrite to the other half of the check (per_via ground < 2) |
| fanout_caps padblock, padnear (issue 196 pad blocks) | fail: padblock none on the block; padnear both on the block | the two-step model treats a supply pad on a block differently (`parts.BLK`): **investigate**, then redesign or rewrite |
| fanout_caps refused, gone (data only) | – | add `part_gap` (else the new part_gap error comes first) |
| fanout_caps rk3568 (stored one-step product, fan.toml without part_gap) | pass with part_gap | **question**: the stored product was solved by the deleted model; storing a new one needs a solve of the RK3568 U1 copy (a board-scale run, not allowed here). Keep as a stored-product check with `part_gap = 0.30` written and a note, or delete |
| share_angles, jam220, yield220, parts229, parts232, synthetic229 / 232 | not affected (by hand, or part_gap already) | stay |
| fanout_blocks | pass; yield cut area 1.04 → 1.02 mm2, parts 2 | moves; list the number |
| fanout_choose, fanout_levels | pass, OK lines identical | move |
| fanout_nodes parts | pass; 39 → 34 solves, 14 → 1 stopped by their node limit | moves; check it still tests node-limited parts classes (one stop left) |
| fanout_pairs behind | pass | moves |
| fanout_pairs guard232 parts / back ("C1 gives way") | fail: C1 placed without blocking, no give-way | **redesign** the hand array so the part must give way |

Estimate: code deletion (caps.build's one-step enumeration `make` with `prune`, `[caps] diagonal` / `_caps_diag`,
`[cost] cap_diag`, the data checks, docstrings, README) 2–3 h; fanout_caps: 6 deletions, 4 rewrites, 4 redesigns,
padblock / padnear investigation, a subject check of every passing case 4–6 h; guard232 redesign 1–2 h; fanout_nodes
check 0.5 h; runs (fanout_caps ≈ 8.5 min a run, several rounds; the final full regress ≈ 75 min) 2–3 h. **Total ≈ 10–14
hours: more than a day.** Not started, per the main session's rule. Open question: the rk3568 stored product.

### Batch 4 (2026-12-18; f48104f)

- `[geometry] fill` gone (data.GONE): the [[plane]] fill and the supplies' neck item after the widening, a site judged on
  the drawn copper only, always. Code: geometry's old-order block, check.py's `drawn` switches, fill.py's old-order
  reasons (a reserved site, a courtyard, the plan-only sites / paths / strips, the strip room on other layers: `strips`,
  `_crosses`, the plan-only tables).
- Boards without `[[plane]] fill = true`: the fill finds nothing to do either way (fill.overlay returns at once, the
  `fill` item runs only with a fill record, `fill_idx` is empty). The one ordering change that reaches them: the neck item
  (`neck.geometry_item`, issue 196) now runs after `widen_small` (the small supplies' widening, small_first lanes) where
  before it ran before it; the full regress shows no number of theirs moved (see below).
- `PCB_FANOUT_PAIR_FLOW` stays (调试).
- Addition: `assign.run` writes the worker's merged output to `fan_assign.progress.log` beside the products, on success
  and on failure (before the exit-code check); `.gitignore` lists the name; nothing printed changes. fanout_pairs asserts
  the file is there and not empty after its main case.
- fanout_fill: cases 5 PLAN_ONLY and 6 PART deleted (they tested the old order's reasons `plan_only` and `part` for the
  courtyard); case 7's two runs (the same arrays, which tested "last") renumbered 5 without the key; 8 → 6.

### Batch 5 (2026-12-18)

- `[cost] small_tight` gone (data.GONE, K210) with the must level's code: `_must_level`, `lane_record`, the `tight` flows
  in `assign` / `_route_layer`, `small_keys` (unused since before). "must" stays refused, its message now in data.GONE.
  Dead since before and left alone: `model._refill`, `check._pad_seg`, `window.model_at02`.
- `data.GONE` is the one table of deleted keys and values (32 entries: 26 keys, 6 values), each with the present way and
  its issue or K-item, checked by `data.gone(fan)` at load (exit 2 naming each). The older scattered refusals moved into
  it: `[solve] small_window_layers`, `[bga.<ref>] width` / `clearance` / `via_size` (issue 130), `[[bga.<ref>.pair]]`
  (issue 75), `unconnected = "plan"` (issue 234), `[[group]] spare` (issue 234); the value refusals `small_first =
  "must"`, `small_window = "A" / "B"`, `order = "far"`, `diagonal_sites = "diagonal"`. fan.toml's `[pairs]` with keys other
  than join / uncoupled stays an unknown-key error (it names board.toml).
- Reserved `[bga.<ref>] via_at = "corner" | "pad"`: "corner" (default) today's way, "pad" refused "not supported yet (issue
  259); not [caps] in_pad"; documented in data.py next to `via = "through"`.
- Fixtures: fanout_caps' gone check is now table-driven over every GONE entry (32) plus via_at pad / corner.
- README: the issue-259 paragraph (GONE, via_at, the progress log), the remaining mentions of deleted keys marked;
  data.py docstrings; docs/tools.md: a pointer "（issue 259：…）" on each K-item that names a deleted key (14 more; K-items
  are history, not rewritten).
- CLEANUP-259.md stays in the branch (batch 3b pending the user's answer on 10–14 hours).

## 13. Totals after batches 1a–5 (3b pending)

| table | 8a7fce1 | now | gone |
|---|---|---|---|
| `[solve]` keys | 35 | 23 | 12: levels, level1, unit_nodes, least_at_limit, neck_by, pinch, path_fix, path_window, small_window_hold / _thin / _frozen / _lines; values: small_first "must", small_window "A" / "B" |
| `[caps]` keys | 44 | 38 | 6: solve, backoff, first, ground_sectors, best_effort, backoff_free; values: order "far", diagonal_sites "diagonal" (3b would take prune, diagonal) |
| `[geometry]` keys | 3 | 2 | fill |
| `[cost]` keys | 25 | 24 | small_tight (3b would take cap_diag) |
| `[share]` / `[pairs]` / `[[plane]]` keys | 3 / 2 / 8 | 3 / 2 / 8 | – |
| `[bga.<ref>]` | – | + via_at (reserved) | – |
| env variables | 10 | 10 | – (PCB_FANOUT_PAIR_FLOW kept) |
| `planning/fanout/*.py` lines | 32 484 | 31 901 | git diff 8a7fce1: +501 / −1 084 (the additions: GONE / gone(), one_more record, pad gaps, progress log, via_at) |
| `tests/fanout*` lines (py) | 10 867 | 10 795 | git diff 8a7fce1 (tests/fanout*): +282 / −354 |
