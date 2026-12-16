# copper: cu_sketch, plane_slots, copper_table, supply_check, pour_islands (and the copper step)

什么时候读这页：drawing or applying a copper-region sketch, running the copper step, reading the copper table or plane
slots, judging whether core supply balls reach the board edge, or finding pour pieces without a via.

The rules: [docs/shape/power-copper.md](../../../docs/shape/power-copper.md) (sketch by hand, 45°/90° edges, zones by
script). Pitfalls of pours in KiCad: [docs/tools/kicad-files.md](../../../docs/tools/kicad-files.md).

**电源与铜皮一步**（驱动 `copper`）：摆位 → 铺铜区 → 各电源组写真板 → 填充 → 同样的组写线序草图副本、填充、平面开槽 → 出线检查 → 图 → `out/copper/table.txt`；约 3.5 分钟。没有电源组（`[[copper.group]]`）和线序草图（`[layout] sketch`）的板子也能跑：真板照样填充、量、查碎片，平面开槽和出线检查在真板上跑；铜皮指标表分通用部分（每块板都有）和电源组部分（只在有 `[copper.table] part_a` 时，K88）。

## `cu_sketch`

    -m ...copper.cu_sketch check <sketch> [--board <board>]
    -m ...copper.cu_sketch apply <sketch> <board>
    -m ...copper.cu_sketch read ...
    -m ...copper.cu_sketch measure ...

铜皮区域草图（PWR-3, 4, 7, 8, 9）：

- `check` 查草图本身（只有 0 / 45 / 90° 的边等）；没有板子时草图文本照样能过 `check`。
- `apply` 按草图写铺铜区，只动它自己建的 `cu:` / `cu-whole:` 开头的区。
- `read` 从板读回草图（手改之后先读回，PWR-7）。
- `measure` 量铜皮那组指标；地网络和平面层从板目录读（`[power] ground`），板目录外的板要写 `--ground`。
- 草图在板目录里时，平面层就是 `board.toml [layers] roles` 的地层和电源层（个数不限），`planes` 一行可以不写，写了就要一致。
- `area <规则区> minwidth=0.1 [layers=L3] x0,y0 x1,y1` 给规则区自己的最小铜宽（默认只管平面层）：区内的窄处按它查、伸进区内的铺铜区按它写最小宽度（一个铺铜区只有一个最小宽度，K87）；有板时核对板上同名规则区正好是这个矩形。
- 插件焊盘整个包住：`th_margin`（0.3，草图参数默认值）。
- 草图格式见模块开头和 `stm32h743_sdram/copper.sketch`。

Rules PWR-3, 4, 7, 8, 9, LAY-1. Benchmarks `tests/cu_sketch`, `tests/copper_planes`. Pitfalls K4 (`Simplify()` before
`Deflate`), K6, K20, K21, K23, K87.

## `plane_slots`

    -m ...copper.plane_slots <board dir> <refilled board> <out> [--window NAME x0 y0 x1 y1] [--layers L5] [--stem S] [--part-b F]

Plane slots (merged antipads) listed over `[copper.slots] report` on every plane of `ref_layers`, cut-off own-net vias,
the feed necks of the BGA blocks (`blocks`) on whichever plane layer holds them. Windows default to the whole board;
the edge rim is the rule file's copper-to-edge clearance + 0.05; part B optional. Report only: there is no slot length
limit (RTE-5; never under a BGA). Rule RTE-5. Benchmark `tests/copper_planes`. Pitfall K4.

## `copper_table`

    -m ...copper.copper_table <board dir> <board> <out>

The copper step's table (PROC-4), two parts. General, every board: the measure, copper-class connectivity by pcbnew on
the refilled board (every net's pieces, the pads apart named), per plane layer (roles) its nets and pieces, the ground
net's vias, DRC by type. Power-group part, only with `[copper.table] part_a`: this task vs part B, feed vias per rail,
ground vias, the sketch copy, part B (BGA balls, bottom decoupling against `[layout] decap_limit`; `[power.bga]
gnd_via_max`). Rules PROC-4, PWR-6, LAY-2. Benchmark `tests/copper_planes` (general part); demo. Pitfalls K24, K88.

## `supply_check`

    -m ...copper.supply_check <board dir> [board] [--json F] [--txt F] [--grid 0.0125] [--wide 2.0] [--dump F]

核心区供电检查（spec #64 D, issue 78; LAY-2, PWR-6）。KiCad's python; the flows in a Python with numpy and scipy
(`copper.supply_flow`: `PCB_SOLVER_PY`, else `python` on PATH), one process through `core.heavy`. Run on a board filled
by kicad-cli and saved; the `route` step runs it after its refill when `board.toml` has `[supply_check]`
(`<out>/route/supply_check.txt`, `.json`).

- For each pad of `[supply_check] refs` on `[supply_check] nets` (names or fnmatch patterns): the net's copper on every
  layer (zone fills, tracks, arcs, pads, via pads; a via joins the layers it has copper on and counts as wide as its
  hole's circumference) rasterised at `--grid` mm, a maximum flow from the pad to the board edge (8-neighbour
  Cauchy-Crofton weights: a cut costs its length at any angle).
- The minimum cut next to the ball in pieces (per layer a run of copper, or a via): 路 = the number of pieces
  (independent ways out at the narrowest place; 0 = cut off from the edge), 合计 and 最窄 in mm, each piece's layer and
  place.
- Two conventions of ours (accepted for issue 78): a ball's ways out are the pieces of the minimum cut from its pad, so
  a single ball is usually cut at its dog-bone; a via is as wide as its hole's circumference.
- Per net first two whole-rail rows (decision #52): one flow from all its balls' pads; one with the dog-bones and each
  ball's own vias uncuttable (the cut then in the plane and pour copper: a neck of L3 between via rows named with its
  layer, place and width).
- Copper wider than `--wide` mm that reaches the edge (within the copper-to-edge clearance + two cells of the outline)
  counts as the edge: a narrower cut is exact to a cell per piece, a wider one says ">= wide".
- Listed only, the failure lines not decided: exit 0 whatever the numbers; 2 data (a key missing, a ref not on the
  board, a pattern with no ball); 3 the worker failed.

Benchmark `tests/supply_check`. Pitfalls K90 (a fill does not run up to the edge-clearance line: its ends are rounded
by half the minimum width), K91.

## `pour_islands`

    -m ...copper.pour_islands <board> <zone> ... [--origin X Y]

Pour pieces without a via or through-hole pad (local coordinates: the board folder's origin). Connection is judged by
KiCad's fill (PWR-6); the route step writes `pour_islands.txt`. Benchmark `tests/pour_islands`. Pitfall K22 (an island
is judged by connectivity, not by pads alone).

## Frozen with the H743 board

`power_ties` and `bga_power`: [frozen-h743.md](frozen-h743.md).
