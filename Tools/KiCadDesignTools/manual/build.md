# Build driver, regress, heavy runs

什么时候读这页：building a board step by step (`build`), starting a new board (`build init`), running the benchmarks
(`regress`), or launching any KiCad job by hand.

Index of all tools: [../README.md](../README.md). The board folder's files: [board-folder.md](board-folder.md).

## Running anything

Everything runs from the repository root as a module, with KiCad's python (`D:\KiCad\bin\python.exe`, not on PATH;
`KICAD_BIN` overrides the folder, see `core/paths.py`). No file edits `sys.path`.

    D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.<category>.<tool> <args>
    D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.build <board dir> <step> [--dry-run]
    D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.build init NAME [--from DIR] [--parent DIR]
    D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.regress [--no-wait] [name ...]
    D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.regress --board demo [--keep]

Arguments in detail: each module's docstring. Several older tools read `sys.argv` when imported (script style): run
them only as commands.

位置：

- KiCad 10.0.8：`D:\KiCad\bin\`（`kicad-cli.exe`，带 pcbnew 的 `python.exe`），不在 PATH 上。
- KiCadRoutingTools（自动布线，只作例外）：`Tools/KiCadRoutingTools/`，独立 git 仓库，已 gitignore；用法见 [third-party.md](third-party.md)。
- kicad-happy（审查 / EMC / BOM / JLC）：项目级插件，见 `.claude/settings.json`。SPICE 暂不可用（未装独立 ngspice）。子任务里调不了它的 skill（K17）。

## `build`: one board, one step

    build <board dir> <step> [--out DIR] [--skip-match] [--upto GROUP] [--stage N] [--no-render] [--dry-run] [--no-wait]
    build <board dir> compare <out A> <out B>
    build init NAME [--from DIR] [--parent DIR] [--dry-run]

Reads `<board dir>/board.toml`; reports go to `<out>/<step folder>/` (`<out>` = `<board dir>/out` unless `--out`).
Every tool it starts runs under KiCad's python. The step list and what each does is the docstring of `build.py`; the
short form:

| Step | Does | Page |
|---|---|---|
| `project` | project file, derived and made footprints, layer table | [project.md](project.md) |
| `rules` | project, rule fixture, canary, rule matching (`--skip-match` leaves it out), length windows | [rules.md](rules.md) |
| `sch` | schematic, ERC gate, netlist checks, kicad-happy review | [schematic.md](schematic.md) |
| `pcb-update` | netlist into the board (KiCad's "Update PCB from Schematic") | [schematic.md](schematic.md) |
| `layout` | `spec_check`, placement, line-order sketch copy, placement / escape / sketch checks, probes | [placement.md](placement.md) |
| `copper` | placement, pours, power groups, refill, measures, slots, table | [copper.md](copper.md) |
| `route` | strip, place, pours, fan-out drawn, groups rebuilt, length windows, refill, DRC, checks, table | below |
| `finish` | fiducials, pours, stitching, silk, teardrops, final DRC with parity, canary, pictures | [finishing.md](finishing.md) |
| `checks` | every rule matches something (one DRC per rule, about 30 minutes) | [rules.md](rules.md) |
| `publish` | release pictures with net names | [views.md](views.md) |
| `all` | `board.toml [build] all` in order; default project .. finish | |
| `compare` | `compare_runs` on two out trees, `board_diff` on their board copies | [analysis.md](metrics.md) |

- Pre-flight: before a step runs anything (`--dry-run` too) the driver checks the board's data for what the step needs
  (`build.py` `NEEDS`) and stops with exit 2 listing everything missing; `all` checks every step first and runs none
  when one lacks something. A value a step's code needs and the list does not name stops the step with its name.
- Every step first looks for KiCad's lock files in the board folder (K2: KiCad overwrites the project file when it
  closes) and stops when one is there.
- A child that did not run through stops the step with its exit code.
- `--skip-match` on `rules` and `route`: the rule matching (slow) is left out, the report says "skipped"; run `checks`
  once at the end.
- `--upto GROUP` on `route`: only up to that group, no length windows.
- `--stage N` on `layout`: passed to `spec_check` (a pending value due by stage N fails).

**走线一步**（`route`）：剥掉全部组、摆位、铺铜区，有 `fan_geom.json` 时先重画比对再画扇出（`planning.fanout.draw --check`），按 `[[route.group]]` 的顺序重建（加一组 = 在 `board.toml` 加一个 `[[route.group]]`，`in_report = true` 的进表），等长窗口（`len_rules`，`--upto` 时不跑），填充、DRC、平面开槽、`pour_islands.txt`、出线检查、有 `fan.toml` 时扇出检查、有 `[supply_check]` 时核心区供电检查、金丝雀、图、布局检查，`analysis.route_table` 出 `out/<route>/table.txt`。H743 板上约 700 s。`[route] obstacles_group`：见 [routing.md](routing.md) 的蛇形避让（K52）。驱动的 `route` 不剥收尾写的铺铜区（K28）；没有组认领的铜不重建也不清（K51）。

`build init NAME`: a new board folder from the skeleton `templates/skeleton/` (every data file and `DESIGN.md`,
`OPEN.md`, `TOOLS.md` with their format and keys, each key a commented line, no part, net or coordinate); a step whose
keys are still missing lists them and runs nothing. `--from DIR` copies a board folder whole (`--from
templates/demo_board`: the demo board, which builds at once). Names in the data files are replaced by NAME, except the
core block `core/` (copied byte for byte). `--parent` must be inside the repository (board folders are imported as
packages).

## Heavy runs (`core.heavy`)

Every kicad-cli and KiCad-python launch of the package goes through `core.heavy.run` (`kicad_cli`, `kicad_py`),
whoever started the tool (driver, regress, by hand, another tool):

- the child below normal priority on four cores;
- at most `SLOTS` heavy runs on the machine at a time (3, issue 190, on trial; `PCB_HEAVY_SLOTS`), one slot held while
  it runs; re-entrant: a holder's children find the token in `PCB_HEAVY_TOKEN` and do not wait for their parent;
- another holder: queue up to `WAIT` s (`PCB_HEAVY_WAIT`), saying who holds it; still held at the limit (or
  `--no-wait`): exit `BUSY` = 75, never 1 (K72);
- a gap of `GAP` s after the previous heavy command (`PCB_HEAVY_GAP`);
- exit code checked: a command that did not run through (code, timeout, missing report) raises `HeavyError`.

Do not go round it (start `kicad-cli` directly, or change the environment to get a slot): the machine has hard-reset
under heavy load (K98). Never set `PCB_HEAVY_LOCK` for real work (it is the benchmark `tests/lock_wait`'s own lock).
The pcbnew work in the tool's own process runs at its starting priority until the first heavy call, so start a long
command by hand like this from Git Bash:
`cmd //c "start /low /affinity F /wait /b D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.<...>"`.
The Bash tool moves a foreground command to the background after 3 minutes (K30).

## `regress`

    regress [--no-wait] [name ...]        every benchmark under tests/ (or the ones named)
    regress [--no-wait] --board demo [--keep]

Run it after a change to any tool or to a rule file (PROC-15, RUL-2). Each check prints `OK ...` or `FAIL ...`; nothing
is written into the repository. Exit: 0 all passed, 1 one failed, 2 no such whole-board bench, 75 the heavy lock was not
had (nothing ran). What each benchmark covers: [benchmarks.md](benchmarks.md).

`--board demo` (not in the default run, about 12 minutes) copies `templates/demo_board` with `build init` into
`out/regress/` (git-ignored, inside the repository), runs the steps of `all` one driver run each (project, rules
--skip-match, sch, pcb-update, layout, copper, route --skip-match, finish --no-render) and checks step exit codes, the
rule fixture, the schematic checks, the final DRC with parity by type, unconnected items, the byte lane's spread and
the address window against `tests/demo_board/expected.json`. The copy is deleted unless `--keep`.

## 不属于哪个工具的命令

| 做什么 | 命令 |
|---|---|
| DRC | `kicad-cli pcb drc --refill-zones --severity-all`；收尾时加 `--schematic-parity` |
| 重新填充铺铜并存回板文件 | `kicad-cli pcb drc --refill-zones --save-board --severity-all --format json -o <报告> <板>`；之后的测量和出图直接读板文件里的填充，不在 pcbnew 里再填一次（K20） |
| 检查本地 HTML 页面 | `"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --headless=new --window-size=1500,1900 --screenshot=<png> "file:///<路径>"`，再看截图 |
| 看原理图版面 | `pdftoppm -r 200 -png -x -y -W -H` 裁剪放大，看文字重叠 |

这些命令手工跑时也要经过 `core.heavy`（见上），不要直接起 `kicad-cli`。DRC 报告的读法和上限：K14、K24（未连接最多 499 条）、K150（每类最多 199 条）。

## The older boards

The two older boards (`stm32f411_minsys/`, `steval_fcu001v2/`) keep their own scripts
(`steval_fcu001v2/build_pcb.sh`: `place.py` → `route.py` → `silk.py` → teardrops, in that order, K7). Their
`gen_sch.py` imports `Tools.KiCadDesignTools.schematic.kisch`, so it runs only in module form from the repository root
(`D:\KiCad\bin\python.exe -m stm32f411_minsys.gen_sch`; `schematic.build <board dir> <out>` calls it so); as a plain
file the package is not found. The H743 board is frozen at tag `h743-toolchain` and no longer builds on `main`
(its `sch`, `layout` and `finish` steps stop on keys that became required): check out the tag to rebuild it; its own
tools are on [frozen-h743.md](frozen-h743.md).
