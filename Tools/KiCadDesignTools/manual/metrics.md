# Metrics tables and comparisons: route_table, track_shape, board_diff, compare_runs

什么时候读这页：reading a step's metrics table, checking track shapes DRC does not check, comparing two builds number
by number, or diffing two board files (the `analysis` category).

## 指标表的列（PROC-4）

每次构建输出同一张，数字只从板文件和 DRC 报告取。现在分在三张表里：布局一步的 `placement.place_check` 和 `placement.layout_probe`，铜皮一步的 `copper.copper_table`（`out/copper/table.txt`），走线一步的 `analysis.route_table`（`out/<route>/table.txt`，总线组那部分来自 `routing/busroute/metrics.py`）；两次构建按数字比用 `analysis.compare_runs`（驱动的 `compare`）。

| 组 | 列 |
|---|---|
| 连通 | DRC 未连接数、开路清单、其他 DRC 项按类型计数 |
| 线形 | `analysis.track_shape` 各项，加圆弧的几何检查 |
| 等长 | 每组在窗口内的根数、最差一根差多少、每根总长对上限、蛇形块数和补的总长、没补够的网络和差多少 |
| 过孔 | 每根过孔数的最大值和合计、超过约定上限的清单 |
| 线序 | 各线最短路径相差多少、同层交叉数 |
| 铜皮 | 每块的边数、不在 45° 格上的边数、碎片数、最窄连接和位置、不同网络最小距离、铜皮类未连接数、电源面块数 |
| 规则生效 | 金丝雀结果、空匹配的规则数 |
| 构建 | 耗时、当前第几轮 |

## Tools

| Tool | Command | What | Rules | Benchmark | Pitfalls |
|---|---|---|---|---|---|
| `route_table` | `-m ...analysis.route_table <board dir> <board> <out>` (env `ROUTE2_GROUPS`) | the route step's table: the bus group's lengths, serpentines, vias against the limit, order, copper, slots (listed over `[route.table] slot_list`, marked over `slot_mark`), escape; one row per routes file, gap crossings, pairs (`[[pairs.group]]`: `busroute.pair_check`'s section and `pairs.json`), placement (`[route.table]`) | PROC-4, RTE-5, RTE-8, PROC-12 | demo | K24, K28 |
| `track_shape` | `-m ...analysis.track_shape <board> [--origin X Y]`; `track_shape.run(board)` -> the report parsed (used by route_table, busroute metrics) | track shapes DRC does not check: non-45, steps, small chamfers, crowded bends, arcs; coordinates local to the board folder's origin (board-file mm outside one); the thresholds are [design-rules.md](../../../docs/design-rules.md) "走线形状" (the same for every board; `--bends`, `--within`, `--chamfer`) | RTE-8, 9, 10, 11 | `tests/track_shape` | K48, K59, K60 |
| `board_diff` | `-m ...analysis.board_diff <a> <b> [--json OUT] [--show N] [--fill-tol MM2] [--ignore KIND,...]` | two board files item by item, pure text: uuids dropped, numbers rounded to 1e-4 mm, items compared as multisets per kind, a zone's fill as its area per layer (over `--fill-tol`, default 0.01 mm², listed); exit 0 no difference, 1 differences, 2 a file not read | LAY-10, PROC-13 | `tests/board_diff` | |
| `compare_runs` | `-m ...analysis.compare_runs <out A> <out B> [--report-only]` | two builds' reports number by number (below) | PROC-4, LAY-10 | `tests/compare_runs` | K139, K141 |

`compare_runs` (the driver's `compare`): every `.json` / `.txt` report in the two trees, no list of names. Items with a
direction (lower / higher is better: the module's docstring) that moved the wrong way are listed first under 变差 /
worse, exit 1 when there is one (`--report-only`: 0). Items on trial (busroute's band metrics, RTE-20) are listed apart
and never worse. Directions worth knowing:

- lower is better: unconnected items, DRC by type, `track_shape`, vias per net where a limit is set, a length group's
  spread, decoupling over the limit, pour pieces without a via, unmatched rules;
- higher is better: nets routed, balls that get out;
- BGA fan-out: the share below `[geometry] space` per BGA and layer, all and in the ball field (`fanout_check.json`
  `practice.space.layers`, `fan_geom.json` `spacing.layers`): lower; width changes per BGA, layer and kind of track
  (`practice.steps.<layer>.<kind>.changes`, `fan_geom.json` `steps...`): fewer; pairs with a width change: fewer; pad
  layer pieces per plane net: fewer; share on the 45 degree lattice: higher (`practice.planes.<net>`, `mesh.<net>`);
  fan-out check failures: fewer, balls out: more;
- measurements such as lengths have no direction.
