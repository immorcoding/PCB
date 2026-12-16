# Tools frozen with the H743 board (旧板专用)

什么时候读这页：rebuilding or reading the H743 board (`stm32h743_sdram/`, tag `h743-toolchain`), or when a tool below
turns up in old code. Never use these on a new board.

**旧板专用** = frozen as the H743 board's tools (tag `h743-toolchain`, decision #38, #64 A): kept for that board, not
generalised, not changed for new boards. The board itself no longer builds on `main`: check out the tag. The new
BGA fan-out ([fanout/index.md](fanout/index.md)) replaces the BGA planners below.

| Category | Tool | Command | What | Rules | Benchmark | Pitfalls |
|---|---|---|---|---|---|---|
| placement | `layout_probe` | `-m ...placement.layout_probe <board dir> [--pcb <board>] [--json <out>]` | measured trials: rails against the copper sketch, crystals, switcher loops, bus lengths, LCD fan (`[probe]`; every trial but the rails optional); the `layout` step runs it when `[probe]` is there | LAY-3, RUL-7 | demo | |
| placement | `via_spots` | `-m ...placement.via_spots <board> near X,Y[,R] ... --net NET` or `... grid PITCH --net NET` | legal via spots of the net NET (ignores footprint keep-outs, profile A note) | PWR-5 | | |
| copper | `power_ties` | (library) | the power group's site planner for `routes_power.py`: vias, ties, hops beside pads (`[power]`, layer roles) | PWR-2, PWR-5, RTE-10 | | K26 |
| copper | `bga_power` | (library) | BGA supply / ground fan-out and bottom decoupling for `routes_power_bga.py` (`[bga.<ref>]`, `[power.bga]`: via pitch, stub limit, own ground via distance, dog-bone / stub / VCAP widths, 90-degree sharing; `[bga.<ref>] parity`) | PWR-5, LAY-5 | demo | K26, K41, K42 |
| routing | `fan_plan` | (library) | a BGA block plan (`place.toml [fan]`, `bga_fan.json`) as busroute pieces for the routes files | RTE-13, RTE-4 | demo | K26 |
| planning | `bga_fan` | `-m ...planning.bga_fan <board dir> --geo <geo.json> --out <dir> [--slot-max] [--time] [--only] [--staged] [--fixa]` (system python: numpy, scipy) | offline BGA block plan (the H743's `bga_fan.json`): supply / ground vias, bottom decoupling, MCU signal fan-out, one MILP on the ball lattice (`bga_block.toml [block]`, `[fan]` incl. `novdda.drop`, `cap_bonus`; `[block] slot_max` optional: without it no slot limit, the chains only reported, RTE-5; the H743 keeps 3.0 only to reproduce its 2026-11-23 plan). Environment switches for experiments only (the module's docstring; a build sets none): `FAN_NOSUP`, `FAN_NOSIG`, `FAN_NOCAP`, `FAN_NOSIGSLOT`, `FAN_NOSTAIR`, `FAN_ROUNDS`, `FAN_UNALLOC`, `FAN_CAPOPT`, and the what-ifs `FAN_REACH`, `FAN_DROP`, `FAN_NOFEED`, `FAN_SIDES_FREE` | RTE-13, LAY-5, RTE-5 | | K29 |
| planning | `bga_plan` | `-m ...planning.bga_plan <board dir> dump/plan/check ...` (system python: numpy, scipy, scikit-image) | offline whole-BGA model with the SDRAM line order (`try/fanout-first`; reads `probes/line_order/balls_identity.json` through `bga_block.toml`); still needs a slot limit | RTE-13 | | K29 |
| planning | `bga_grid` | (library) | exact clearance fields on a 0.025 mm grid, via sites, plane-slot chains, grid escapes (layers from `board.toml`, rule values from the geo's dump of the rule files, plane clearance and minimum width from the copper sketch) | | | |

`bga_grid` / `bga_fan` read the one set of rule-area values (`w_area` ...): when the rule areas differ, `cfg.rules()`
raises ConfigError for them and `bga_dump` leaves the set out of the geo, so they stop instead of using a wrong number.
`analysis.route_table`'s `[route.table.pairs]` exists only on this board.
