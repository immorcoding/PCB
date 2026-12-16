# rules: fixture, dru_canary, dru_match, condition, drc_probe, len_rules, impedance

什么时候读这页：checking that a rule file is loaded and every rule matches, writing length-window and pair rules,
reading what a rule condition means, or computing trace impedance and delay.

How to write `.kicad_dru` rules (ours): [docs/design-rules.md](../../../docs/design-rules.md) "规则文件的写法"; how
KiCad behaves: [docs/wiki/kicad-rules-drc.md](../../../docs/wiki/kicad-rules-drc.md); the pitfalls:
[docs/tools/kicad-drc.md](../../../docs/tools/kicad-drc.md).

**规则一步**（驱动 `rules`）：工程文件、规则基准板（`rules.fixture`）、金丝雀、规则匹配、等长窗口。规则基准板约 4 分钟（演示板约 2 分钟）。规则匹配慢，`rules`、`route` 加 `--skip-match` 跳过（报告里写“skipped”），最后单独跑一次驱动的 `checks`。

## `fixture`

    -m ...rules.fixture <board dir> <out>

Every rule breaks and passes on a fixture board. Cases: the profile's `templates/<template>/rules_cases.py`, then the
board's own `<board dir>/rules_cases.py` through its hooks `widths` / `cases`. The rule areas are the board's
(`place.toml [rule_areas]`; none: no area case); a case's net of a class comes from `f.class_net(<class>)` (the
fixture's own pattern in its project file), a KiCad group from `f.group(name, items)`. Run by the `rules` step.
Rule RUL-2. Benchmarks `tests/init`, `tests/area_values` (a board with a core block); demo. Pitfalls K1, K12, K57 (a
copy of the board's `.kicad_dru` must drop `len_rules`' generated block), K67, K85.

## `dru_canary`

    -m ...rules.dru_canary <board>

规则文件是否生效：输出 `OK`。A syntax error makes KiCad drop the whole file silently (K1), so run it after every edit.
Rules RUL-2, FIN-4. Benchmark `tests/drc_tools`.

## `dru_match`

    -m ...rules.dru_match <board> [--json F]

每条规则是否匹配到对象：空匹配的规则标 `EMPTY`（RUL-2）。每条规则单独跑一次 DRC（K13），31 条规则的空板约 1 分钟，真板上整套按约 30 分钟算（驱动的 `checks`）。A clause that names the object B is dropped from the probe ("A side
only"); a quoted layer name such as `'B.Cu'` is not B (issue 132, K74). Benchmarks `tests/drc_tools`,
`tests/rule_reading`. Pitfalls K13, K14, K74.

## `condition` (library)

What a rule condition says, from its structure, not its text (issue 132):

- `area_scope`: "in" (an area term must hold), "out" (every area term must be false, `!A.intersectsArea(..) && ..`),
  "unclear" with the reason (neither, an area term in a comparison, an unknown `*Area` function, `&&` and `||` at one
  level without parentheses);
- `objects` (A / B outside quoted strings), `requires` (an equality that must hold, e.g. `A.Type == 'Via'`),
  `required_props` (the properties held to one value), `area_names` (the areas a condition names, issue 130).

Used by `busroute.profile` (`cfg.rules()`), `make_project` and `dru_match`. A rule it cannot classify that sets a
width, clearance or via stops the reading, naming the rule. Rules RUL-1, RUL-2. Benchmarks `tests/rule_reading`,
`tests/area_values`. Pitfall K74.

## `drc_probe` (library)

DRC on a copy with another rule file, report parsing, net lengths by probe rules, the corners of `track_angle`
violations (net, layer, position from the two tracks' uuids: `corners`). Rule RUL-2. Benchmarks `tests/drc_tools`,
`tests/shared_via_angle`. Pitfalls K13, K14, K24 (at most 499 unconnected items listed), K31, K73, K150 (at most 199
per violation type).

## `len_rules`

    -m ...rules.len_rules <board> [--check]

等长窗口规则：读板子旁边的 `length_groups.json`（有核心块时先读 `core/length_groups.json`）和 `board.toml` 的 `[[pairs.group]]` 差分对声明，改写 `.kicad_dru` 末尾两行标记之间的生成段（生成段必须在文件最后）；只在内容变了时写。

- `--check` 只报告是否过期；过期或某个长度和超限时退出 1。数据写错（不认识的键、`ref` 和 `ref_pair` 同时写、一对只找到一根等）退出 2，什么都不写，驱动的这一步停下。
- 基准长度按 `core.netlength` 的口径在板上算（和 DRC 一致）。基准网络在板上没连成一片（按 pcbnew 读存盘的板子算连通，含已存的填充；不跑 DRC，K103）时，这一组不写窗口，注释和报告里写“has unconnected ends”。
- `length_groups.json` 的组字段：`ref`（网络相加）或 `ref_pair`（一对 P、N 的平均），`lo` / `hi`（工作目标）、`cap`、`limit`（电气上限，写进注释和报告）、`source`、`why`、`same_layer`、`by_path`（不写 KiCad 规则，由按路径量长度的工具判）、`branch`（`max`、`diff`，只用于 `by_path`）。
- 差分对声明生成 `<名>_skew`（`skew (within_diff_pairs)`）和 `<名>_gap`（`diff_pair_gap` 只写下限：限定到单层的 `diff_pair_gap` 规则命令行 DRC 一条也不报，K61；每层的间隙由 `busroute.pair_check` 自己查）。
- 窗口按走好的基准线量，所以驱动的 `rules` 和 `route` 两步都跑它（`route` 在各组建完、填充和 DRC 之前跑；`route --upto` 时不跑）。

Rules RTE-2, RTE-14, RTE-16, RTE-19. Benchmarks `tests/len_rules`, `tests/drc_tools`. Pitfalls K15, K24, K57, K61,
K103.

## `impedance`

    -m ...rules.impedance layers|z0|diff --board <board dir>|--stackup <name> [--layer L] --width W|--target Z

走线阻抗和延时：`layers --board <板> --target 50` 每个信号层一行（上下最近的平面和距离、线宽、Z0、eeff、ps/mm）；`z0` / `diff --layer L` 单层。介质从板子 `[board] stackup` 指的叠层文件读（板厂计算器的铜厚、阻焊、蚀刻参数在它的 `[impedance]` 表），平面按 `[layers] roles` 找；`--stackup <名>` 不带层用途时按计算器的习惯以相邻铜层为参考。二维场解；结果是计算值，以板厂计算器为准（RUL-3）。Benchmark `tests/impedance` (closed forms, published numbers, layer purposes and delay).
