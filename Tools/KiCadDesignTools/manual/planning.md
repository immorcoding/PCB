# planning: measure, check, serp, plan (length planning)

什么时候读这页：measuring net lengths on a board, planning lengths and serpentines on paper before routing, or checking
planned paths against the board's copper. The BGA fan-out (`planning.bga_dump`, `planning.fanout.*`) is
[fanout/index.md](fanout/index.md).

| Tool | Command | What | Rules | Benchmark | Pitfalls |
|---|---|---|---|---|---|
| `measure` | `-m ...planning.measure <board dir> [board] [--nets N ... \| --group G ...] [--json F] [--txt F]` | net lengths pad to pad (tracks, exact arcs, via heights; `core.netlength`), natural length, serpentine blocks, per layer; byte lanes, clock sum, address window; a core block's length groups with the board's | RTE-2, RTE-14 | `tests/planning` | K15, K45, K53 |
| `check` | `-m ...planning.check <board dir> [board] [--nets ... \| --group ...] [--free DATA.py] [--json F]` | exact clearance check of planned paths against the board's copper; `free_area` per region; serpentine limits from the `[plan] routes` file's `TUNING`, else `board.toml [plan.limits]` (every key, none built in) | RTE-2 | `tests/planning` | |
| `serp` | (library) | serpentine geometry of a plan (`busroute.tune`'s RTE-2 humps) and the block rules (end straights, height window, outside rule areas) | RTE-2, RTE-7 | `tests/planning` | K46, K47 |
| `plan` | `-m ...planning.plan <board dir> <plan data .py> [board] [--out DIR] [-v]` | a length plan on paper (`[plan]`; example `stm32h743_sdram/probes/plan50/plan_h743.py`) | RTE-2, RTE-7, RTE-13 | `tests/planning` | |

Benchmark fixture `6layer_split_clock/`. The length rules (RTE-2, RTE-14):
[docs/shape/routing.md](../../../docs/shape/routing.md).

Frozen with the H743 board: `bga_fan`, `bga_plan`, `bga_grid` ([frozen-h743.md](frozen-h743.md)).
