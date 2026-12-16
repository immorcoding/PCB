# routing: busroute, band_metrics, tune_sites (bundles, serpentines, length budget)

什么时候读这页：writing or building a routes file (`routes_*.py`): bundles, layer changes, serpentines and their
budget, length groups against a clock, the build's checks and metrics; or measuring room for serpentines.

Differential pairs: [pairs.md](pairs.md). The BGA fan-out's track ends that a routes file starts from:
[fanout/commands.md](fanout/commands.md) (`planning.fanout.read`). Routing rules:
[docs/shape/routing.md](../../../docs/shape/routing.md). Pitfalls: [docs/tools/routing.md](../../../docs/tools/routing.md).

## `busroute.build`

    -m ...routing.busroute.build <routes.py> [--fast] [--sketch] [--out DIR] [--write-board] [--tuning-budget] ...

总线走线（线束、BGA 扇出、换层过孔阵、蛇形等长）：

- 默认在 `--out` 下的板子副本上构建，加 `--write-board` 才写真板。`--fast` 只做几何检查（57 根不到 1 秒）；完整构建含 DRC、长度、指标、图片（一组 7–14 秒，有重活停顿后更长）。
- Nets with three pads and more: a chain through the middle pads, or branches at a point of another chain; forks only
  at pads or vias (RTE-11).
- The origin from `board.toml [board] origin`, plus `[core] origin` for a routes file of the core block (`core/`: block
  coordinates; `BOARD` may be left out in a board folder and its block: the board folder's board).
- Per-net length, via and skew limits from rules on the net class or net name.
- 描述文件（routes file）的格式见 `routing/busroute/job.py` 开头；routes 的写法见 `busroute/routes.py`；线束的写法（腿、`gaps`、`widen`、`span`、`vias`）见 `routing/busroute/bundle.py` 开头。`span` 的一端可以写成 `(腿号, s)`，线在直腿中间进出（只许最外侧的线在同层进出，内侧的换层；issue 150）。
- 蛇形是 `TUNING` 加补线位置 `Bundle.slot` / `job.slot`，画法和限制在 `routing/busroute/tune.py` 开头；`TUNING` 的每一项都必填（`pitch`、`amp`、`amp_max`、`keep`、`end`、`clr`、`area_gap`、`radius`，缺项报错），差分对另有 `TUNING["pair"]`（[pairs.md](pairs.md)）。例子 `tests/busroute/bench_routes.py`、`bench_tune.py`。
- `busroute` 不在平面层上画线（K40）；在规则区内会把线宽改成区内的值（K41）。

Rules RTE-2, 3, 4, 5, 7, 13, 15. Benchmarks `tests/busroute`, `tests/core_block`. Pitfalls K25, K38, K40, K41,
K45–K49, K52, K53, K56, K58, K62, K95, K96.

**等长预算**（只算不画）：同上加 `--tuning-budget`：每组的目标（组内最长 − 容差 + 余量）、每根的自然长度和要补多少、每个补线位置在摆幅 amp 和 amp_max 时按 RTE-2 的式子能补多少（不查间距），列出容量不够的网络，有不够的退出码 1；读板不写板，基准板上 0.1 秒。

**对时钟的等长组**（基准分段相加）：`TUNING` 的组写成 `{"nets": [...], "ref": ["FMC_SDCLK", "FMC_SDCLK_R"], "lo": -20, "hi": 20}`（不写 `spread`）：先补基准到“最长成员 − hi + 余量”（几段的补线位置按写的顺序分摊），再按补到的基准把短的成员补到“基准 + lo + 余量”。DRC 一侧在 `length_groups.json` 写同样的窗口，`rules.len_rules` 生成规则（[rules.md](rules.md)）。

**蛇形避让后建的组**：走线描述里 `TUNE_OBSTACLES = <板>`，那块板上别的网络的线、圆弧、过孔也当障碍；驱动的 `route` 一步按 `[route] obstacles_group` 先拷一份去掉该组自己铜的板（`out/<route>/obstacles.kicad_pcb`），见 K52。

## `busroute.*` (library)

- `board` (board reader; K3, K12), `build` (the command), `bundle` (bundles, slots; a lane's span may start or end
  inside a straight leg, `span={net: ((leg, s), leg)}`), `checks` (geometry, via counts, lengths), `fanout` (BGA
  fan-out rules), `geom`, `job` (routes file loader and stages), `metrics` (the bus table, PROC-4), `band_metrics`
  (below), `pair_check` ([pairs.md](pairs.md)), `render` (pictures), `routes` (routes helpers), `tune` (arc
  serpentines, RTE-2 / RTE-7).
- `profile`: widths, clearances, vias from `.kicad_pro` / `.kicad_dru`. The in-area values only from rules whose
  condition holds only inside a rule area (`rules.condition`: a rule with negated area terms is an outside-area rule;
  one it cannot classify that sets a width, clearance or via stops the reading, naming the rule; K74). Per rule area
  by the names the condition gives: `area(name)` -> `AreaValues(w, w_max, clr, via)`, `area_at(x, y)`; the scalars
  `w_area` / `clr_area` / `via_area` only when every area has the same, else ConfigError. Bundles, fan-out pieces, via
  fields, the geometry checks and serpentines take the values of the area they are in; profile-C class defaults only
  as fallback. `slot_max` none by default: via-field slot chains only reported (metrics `slots`); a routes file's
  `PROFILE` may set a limit (RTE-5: no slot limit unless a board sets one).

Benchmarks `tests/busroute`, `tests/rule_reading` (`profile`).

## `busroute.band_metrics`

    -m ...routing.busroute.band_metrics <board> --band NAME:LAYER:NET1,NET2,... [...] [--json F]
    band_metrics(board, layer, nets)

Tidiness of a band (issue 88; RTE-20's trial: listed only, never a verdict), one row per band per layer:

- gap variation: max − min of the back-projected gap g over every pair of neighbouring lines (g's min / median / max
  listed);
- width consistency: max − min of g between the first and the last line (its median listed);
- area ratio: polygon of the first line and the last reversed, over median width x the mean octagonal end-to-end
  distance of the two.

A sample every 0.05 mm, arcs as chords at most 0.01 mm high, samples in a rule area dropped (not in a pour keep-out); a
first or last line in several pieces on the layer: no area, said in the row's notes. busroute's build adds a row per
bundle and layer (metrics.json `bands`, section `[线带]`); a group routed by hand (no Bundle) has none, give the band on
the command line. `compare_runs` lists a rise apart (lower is better, on trial). Benchmark `tests/band_metrics`. Pitfall
K96 (a bundle with lines joining or leaving inside a straight leg: its band numbers mean nothing).

## `tune_sites`

    -m ...routing.tune_sites <board dir> [board] [--spread S] [--window W] [--margin M] [--natural M] [--json F]

补线空间：每根要补的线在规则区外的直线段两侧各能放一块多高、补多少、被谁挡住。在不带蛇形的构建结果上跑（构建时设 `NOTUNE=1`，跑它时不设）。Values from the bus routes file's `TUNING` (the group of `[route.table] bus`) and
`[route.table] straight`, `[tune_sites]`. Rule RTE-2. No benchmark of its own.

## Frozen with the H743 board

`fan_plan`: [frozen-h743.md](frozen-h743.md).
