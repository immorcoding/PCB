# KiCadDesignTools

The workspace's own schematic and board tools: the index. Each tool's page in [manual/](manual/) says how to use it
(command, inputs, outputs, exit codes, settings, limits, pitfalls); arguments in detail are in each module's docstring;
the pitfalls by K number are [docs/tools.md](../../docs/tools.md).

    D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.<category>.<tool> <args>
    D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.build <board dir> <step> [--dry-run]
    D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.regress            (every benchmark, after any tool or rule change)

## Manual

| Page | Read it when |
|---|---|
| [build.md](manual/build.md) | running anything: the driver's steps, `build init`, `regress`, heavy runs, KiCad commands |
| [board-folder.md](manual/board-folder.md) | what a board folder holds, templates, the core block `core/` |
| [values.md](manual/values.md) | where a tool reads a rule's number |
| [rules-map.md](manual/rules-map.md) | which tool covers which rule of `docs/shape/` (规则对照) |
| [benchmarks.md](manual/benchmarks.md) | what each benchmark under `tests/` covers |
| [fanout/index.md](manual/fanout/index.md) | BGA fan-out (start with its [GUIDE.md](planning/fanout/GUIDE.md)) |

## Tools

`...` = `Tools.KiCadDesignTools`; run as `-m ...<module>`. "(lib)" = a library, no command.

| Module | Does | Page |
|---|---|---|
| `build` | the build driver: one board, one step | [build](manual/build.md) |
| `regress` | every benchmark; `--board demo` the whole demo board | [build](manual/build.md) |
| `core.paths` (lib) | KiCad, Edge, repository paths | [core](manual/core.md) |
| `core.config` | read and check `board.toml`, rule values, the core block | [core](manual/core.md) |
| `core.heavy` (lib) | every KiCad launch: priority, machine-wide slots, exit codes | [core](manual/core.md) |
| `core.stackup` (lib) | a fab stackup file | [core](manual/core.md) |
| `core.netlength` (lib) | lengths as KiCad's DRC measures them | [core](manual/core.md) |
| `core.uuids` (lib) | deterministic uuids | [core](manual/core.md) |
| `core.boardtext` | text edits of a board: unfill, strip, orphans | [core](manual/core.md) |
| `project.make_project` | project file, empty board, footprints, rule-area block | [project](manual/project.md) |
| `project.footprint` (lib) | footprints made from data | [project](manual/project.md) |
| `project.fp_find` | a stock footprint with the same land pattern | [project](manual/project.md) |
| `project.fp_view` | footprint pictures, against a reference | [project](manual/project.md) |
| `project.spec_check` | `DESIGN.md` 本板取值 against the profile | [project](manual/project.md) |
| `rules.fixture` | every rule breaks and passes on a fixture board | [rules](manual/rules.md) |
| `rules.dru_canary` | the rule file is loaded | [rules](manual/rules.md) |
| `rules.dru_match` | every rule matches something | [rules](manual/rules.md) |
| `rules.condition` (lib) | what a rule condition says | [rules](manual/rules.md) |
| `rules.drc_probe` (lib) | DRC on a copy, report parsing, corners | [rules](manual/rules.md) |
| `rules.len_rules` | length-window and pair rules into `.kicad_dru` | [rules](manual/rules.md) |
| `rules.impedance` | impedance and delay per layer | [rules](manual/rules.md) |
| `schematic.kisch`, `sheet`, `swap` (lib) | schematic writer, page helpers, swapped memory | [schematic](manual/schematic.md) |
| `schematic.table_symbol` | multi-unit symbols from a pin table | [schematic](manual/schematic.md) |
| `schematic.generate`, `build` | the schematic; generate, ERC, netlist, PDF | [schematic](manual/schematic.md) |
| `schematic.check` | netlist against intent, pin table, lanes | [schematic](manual/schematic.md) |
| `schematic.erc_gate` | ERC messages against the expected list | [schematic](manual/schematic.md) |
| `schematic.pad_to_die` | package lengths into the footprint | [schematic](manual/schematic.md) |
| `schematic.net2pcb` | netlist into the board | [schematic](manual/schematic.md) |
| `placement.place` | parts, outline, rule areas from `place.toml` | [placement](manual/placement.md) |
| `placement.ball_field` (lib) | a placed part's ball field | [placement](manual/placement.md) |
| `placement.place_check` | placement metrics | [placement](manual/placement.md) |
| `placement.escape_check` | a way out for each fine-pitch pad | [placement](manual/placement.md) |
| `copper.cu_sketch` | copper sketch: check, apply, read, measure | [copper](manual/copper.md) |
| `copper.plane_slots` | plane slots and block necks | [copper](manual/copper.md) |
| `copper.copper_table` | the copper step's table | [copper](manual/copper.md) |
| `copper.supply_check` | supply balls' ways to the board edge | [copper](manual/copper.md) |
| `copper.pour_islands` | pour pieces without a via | [copper](manual/copper.md) |
| `routing.busroute.build` | routes files: bundles, serpentines, checks | [routing](manual/routing.md) |
| `routing.busroute.*` (lib) | profile, bundle, tune, checks, metrics ... | [routing](manual/routing.md) |
| `routing.busroute.band_metrics` | tidiness of a band (on trial) | [routing](manual/routing.md) |
| `routing.busroute.pair_check` | differential pairs: checks and table | [pairs](manual/pairs.md) |
| `routing.tune_sites` | room for serpentines | [routing](manual/routing.md) |
| `planning.measure`, `check`, `plan`, `serp` | length planning | [planning](manual/planning.md) |
| `planning.bga_dump` | a board as `geo.json` for the fan-out | [fanout/commands](manual/fanout/commands.md) |
| `planning.fanout.plan` | big supplies' blocks and corridors | [fanout/power](manual/fanout/power.md) |
| `planning.fanout.assign` | the fan-out's assignment (solver) | [fanout/commands](manual/fanout/commands.md) |
| `planning.fanout.fill` | plane vias filled in last | [fanout/planes](manual/fanout/planes.md) |
| `planning.fanout.geometry` | the assignment drawn and self-checked | [fanout/geometry](manual/fanout/geometry.md) |
| `planning.fanout.draw` | the fan-out onto the board | [fanout/commands](manual/fanout/commands.md) |
| `planning.fanout.read` (lib) | track ends for routes files | [fanout/commands](manual/fanout/commands.md) |
| `planning.fanout.check` | the fan-out judged on the board | [fanout/check](manual/fanout/check.md) |
| `planning.fanout.neck`, `outline` (lib) | supply blocks' ways out; block polygons | [fanout/power](manual/fanout/power.md) |
| `planning.fanout.lanes`, `window` (lib) | small supplies' lanes and windows | [fanout/small-supplies](manual/fanout/small-supplies.md) |
| `planning.fanout.caps`, `parts` (lib) | back-side parts | [fanout/caps](manual/fanout/caps.md) |
| `finishing.finish` | the finish step's sub-steps | [finishing](manual/finishing.md) |
| `finishing.pour`, `stitch`, `silk` (lib) | pours, stitching vias, silkscreen | [finishing](manual/finishing.md) |
| `finishing.teardrops`, `silk_refs` | teardrops; references on sparse boards | [finishing](manual/finishing.md) |
| `views.pcb_view`, `layer_view`, `copper_view` | board, layer and copper pictures | [views](manual/views.md) |
| `views.place_view`, `finish_view`, `sketch_view` | placement, silkscreen, sketch pictures | [views](manual/views.md) |
| `views.publish` | release pictures with net names | [views](manual/views.md) |
| `analysis.route_table` | the route step's table | [metrics](manual/metrics.md) |
| `analysis.track_shape` | track shapes DRC does not check | [metrics](manual/metrics.md) |
| `analysis.board_diff` | two board files item by item | [metrics](manual/metrics.md) |
| `analysis.compare_runs` | two builds number by number | [metrics](manual/metrics.md) |
| `third_party.auto_tracks`, `auto_clean`, `auto_tidy` | KiCadRoutingTools output (by exception) | [third-party](manual/third-party.md) |
| frozen with the H743 board: `placement.layout_probe`, `via_spots`, `copper.power_ties`, `bga_power`, `routing.fan_plan`, `planning.bga_fan`, `bga_plan`, `bga_grid` | not for new boards | [frozen-h743](manual/frozen-h743.md) |
