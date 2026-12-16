# Differential pairs: declaration, rules, `busroute.pair_check`

什么时候读这页：declaring differential pairs, writing their skew and gap rules, or checking routed pairs (skew,
uncoupled length, gap, ears, via pairs). Pairs inside a BGA's fan-out: [fanout/pairs.md](fanout/pairs.md).

## Where pairs are declared

One declaration, read by every tool: `board.toml [[pairs.group]]` (`name`, `bases`: the nets `<base>_P` / `<base>_N`,
`skew`, `limit`, `gap` {L: mm}, `uncoupled` (optional: without it the column is only reported), `source`). Read by
`rules.len_rules` (the skew and gap rules, [rules.md](rules.md)), `busroute.pair_check`, and the fan-out's assignment,
geometry and check. A `fan.toml` that declares pairs itself is refused. The fan-out may also find pairs by name
(`[pairs] detect`, see [fanout/pairs.md](fanout/pairs.md)).

The pairs' geometry limits are in the routes file's `TUNING["pair"]`: `ear_max`, `ear_legs` (x W), `amp_max`,
`via_pitch` [lo, hi], `gnd_via`, `guard`; every key required. Net class widths and gaps: `board.toml
[project.diff_pairs]` through `make_project` ([project.md](project.md)).

## `busroute.pair_check`

    -m ...routing.busroute.pair_check <board dir> [board] [--routes F] [--no-drc] [--json F] [--txt F]

The pairs of `[[pairs.group]]` read from the board, one row per pair, 失败 and 只列出 apart (spec #64 E, issue 81; the
items and how to read them: the module's docstring). Limits from the routes file's `TUNING["pair"]` (`--routes`, else
the `[[route.group]]` files holding one).

Fails on:

- intra-pair skew over `skew` (lengths by `core.netlength`);
- different via count or layer order;
- the uncoupled length over `uncoupled`, or its prediction off DRC's by > 0.001 mm;
- a parallel run's gap off the layer's nominal `gap` (> 0.0005 mm; ears, rule-area exits and via fans allowed); P / N
  segments meant to run side by side over 1e-5 rad apart;
- ears: inward, on the longer line, over `ear_max`, legs under `ear_legs` x W;
- a pair serpentine over `amp_max`; a via pair outside `via_pitch`;
- a skew or gap rule of the rule file that KiCad applies to one line of a pair only (KiCad skips it silently).

Lists: DRC lengths, nearest ground via (over `gnd_via`), guard missing per side, the length in rule areas, where
parallel running starts, the ears' span and how far they leave the rule area.

非耦合长度先按 KiCad 10.0.8 自己的耦合算法预测（模块开头，K66），再在副本上跑一次探针 DRC 对比，同一次 DRC 还查出每根线落在规则文件的哪条 `skew` / `diff_pair_gap` 规则下。`--no-drc` 不跑那次 DRC。驱动的 `route` 一步由 `analysis.route_table` 加这一节和 `pairs.json`（板子声明了差分对时）。

Rules RTE-16, RTE-19, PROC-4. Benchmark `tests/pair_check` (five pairs of a real 0.65 mm BGA drawn as the pair
prototype of #37; two DRC runs). Pitfalls K61 (a `diff_pair_gap` rule limited to a layer reports nothing in CLI DRC:
the per-layer gap is this tool's), K65 (KiCad measures arcs about its own snapped centre), K66, K54 (DRC's gap check
also takes parallel non-adjacent segments as coupled).
