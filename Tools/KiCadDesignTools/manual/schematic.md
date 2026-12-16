# schematic: kisch, sheet, swap, table_symbol, generate, build, check, erc_gate, pad_to_die, net2pcb

什么时候读这页：writing a board's schematic pages (`sch/<page>.py`), building and checking the schematic (the `sch`
step), making multi-unit symbols from a pin table, writing package lengths, or updating the board from the netlist.

**原理图一步**（驱动 `sch`）：`schematic.build`（生成 → 升级到 KiCad 10 格式 → ERC → 网表 → PDF），再加 ERC 关口（`schematic.erc_gate`，`out/sch/erc_gate.txt`）、网表对意图、对 `pins.csv`、对 `swap.csv` 的检查（`schematic.check`）和 kicad-happy 审查，约 18 秒。这一步的退出码取 `sch_check` 和 ERC 关口里先不为 0 的那个。改了 `[schematic] single_pin_nets` 先跑 `project` 再跑 `sch`。单独试几页：`schematic.build <板目录> <输出目录> --page <页名>`（只写输出目录，不动板目录）。

## 原理图分页（`schematic/kisch.py`）

`Design(project)` 加 `design.page(name, title)`，每页的画法和单张的 `Sch` 相同，另有 `glabel()` 写全局标号；`design.save(目录)` 写一个只放图纸符号的根图 `<工程>.kicad_sch` 和每页一个 `<工程>_<页名>.kicad_sch`。KiCad 没有真正的多文件平铺设计，这是它的标准做法（相当于 AD 里不放端口、网络标号全局有效的平铺工程）。

- 网表里的网络名：全局标号是裸名（`FMC_D0`），电源符号是符号值（`+3V3`），子页上的本地标号是 `/<页名>/<标号>`（改页名就改网络名），单张图的本地标号是 `/<标号>`。跨页的网络用全局标号；规则文件按裸名写。
- 电源轨上不要再放全局标号（全局标号会顶掉电源名）。
- 根图是第 0 页，页面从 1 起。ERC 的违规按整份报告数，不按页数（有两类违规会被记到根图名下）。
- 每页的画法（短线接电源符号或全局标号、按页编号的位号、网格单位）在 `schematic/sheet.py`，页面内容在板目录的 `sch/<页名>.py`。
- 大 BGA 按引脚表生成多单元符号（`schematic.table_symbol`，`board.toml [[schematic.table_symbols]]`，issue 136），页面用 `sh.table_part(符号名, 位号, 球→网络表, i, j, per_page=n)` 放全部单元，一页放 n 个，其余自动排到 `<页名>_2`、`_3`……；同一个位号每个单元各出现一次（AD 里多部件元件的 Part A、B……）。

## Tools

| Tool | Command | What | Rules | Benchmark | Pitfalls |
|---|---|---|---|---|---|
| `kisch` | (library) | schematic writer: one sheet or pages (`Design.page`), global labels (above); multi-unit symbols (`multi_box_symbol`: units not interchangeable, pins on the 2.54 grid) placed one unit at a time (`sym(..., unit=k)`: that unit's pins; a reference once per unit); `text()` escapes line breaks | RUL-6, RUL-8 | `tests/kisch`, `tests/table_symbol` | K18, K19 |
| `sheet` | (library) | page-drawing helpers for `sch/<page>.py`: stubs to power symbols or global labels, page-numbered references, grid units, two-pin parts (`[schematic]` power_symbols, footprints, power_copies; when needed `[power] ground`, `[schematic]` cap_sizes, `[schematic.defaults]`, `[schematic.link_ratings]`); `table_part(name, ref, nets, i, j, per_page)`: every unit of a table symbol from a ball -> net table (dict or csv `ball,net`; an empty net a no-connect mark), `per_page` units a page, the rest on new pages `<page>_2` ..., units in rows from (i, j), the paper as large as needed (A4 .. A0) | RUL-6, RUL-8 | `tests/sheet`, `tests/table_symbol`; demo | K18, K19, K78 |
| `swap` | (library) | the swapped memory part's ball map (the page's grid `BALLS`, `[schematic.swap]` columns, balls, nc_as) and swap table (`[schematic.swap] table`), for its page's `ball_map()` and `schematic.check` | RUL-6 | demo | |
| `table_symbol` | `-m ...schematic.table_symbol <board dir> [--out DIR]` (any Python >= 3.11) | multi-unit symbols from a pin table (`[[schematic.table_symbols]]` name, table `ball,name,unit,unit_name,type`, footprint, ref): one unit per `unit` in order of first appearance, named by `unit_name`; pins by `type` through `data/pin_types.toml` (KiCad electrical type and side: supply on top, ground at the bottom, the rest left and right in table order); stops listing every empty or unknown type, every ball twice, every ball without a pad and pad without a ball of the footprint (found as KiCad finds it: fp-lib-table, else `<lib>.pretty`, else the stock library); `generate` registers them; the command prints the units, `--out` writes them alone | RUL-6, RUL-8 | `tests/table_symbol` | K77 |
| `generate` | `-m ...schematic.generate <board dir> [page ...] [--out DIR]` | the multi-page schematic from `[schematic] pages`, project symbol library (with the table symbols), sym-lib-table | PROC-13 | demo, `tests/table_symbol` | K19 |
| `build` | `-m ...schematic.build <board dir> <out> [--page NAME ...]` | generate, upgrade, ERC, netlist, PDF; `--page`: some pages alone in `<out>`; a folder without board.toml runs its own `gen_sch.py` | RUL-6 | demo | K17 |
| `check` | `-m ...schematic.check <board dir> <netlist>` | netlist against the drawing's intent; the pin table (`[schematic.pin_table]`, or several `[[schematic.pin_table]]`; a file with the columns `ball,net` checks a part drawn by `table_part`: each ball on its net, each empty one unconnected, every other ball named); the SDRAM byte lanes (`[schematic.swap]`); item 4, the single-pin named nets: listed only, or with `[schematic] single_pin_nets` (csv `net,ref,pin`, ref and pin may be empty) the same as the list: a single-pin net the list lacks, a listed one with no pin or two and more, one the netlist lacks, one on another pin than its row: each a failure, named | RUL-6 | demo, `tests/table_symbol`, `tests/erc_gate` | |
| `erc_gate` | `-m ...schematic.erc_gate <board dir> <erc.rpt>` (any Python >= 3.11) | the ERC gate (issue 205; the sch step runs it, `<out>/sch/erc_gate.txt`): the text report's messages against `[schematic] erc_expected` (csv `type,ref,pin`: a row takes one message of its type naming `Symbol <ref> Pin <pin>`), one for one, each extra and missing one named (exit 1); without the key no message at all; with `single_pin_nets` `isolated_pin_label` is ignored by the project file, such messages left in the report say to run the project step; exit 2 when the report's stated count is not the messages read, or a row lacks a column | RUL-6 | `tests/erc_gate` | K230 |
| `pad_to_die` | `-m ...schematic.pad_to_die <board dir> [--check [board]]` (any Python >= 3.11) | package lengths (`[schematic.pad_to_die]` table `{ball: mm}`) into the board's own copy of a footprint (`footprint`, a `.kicad_mod`) as KiCad writes them, `(die_length mm)`; pads the table lacks keep none; the same bytes on a second run; `--check`: the footprint (and the parts placed from it on a board file) against the table, each pad off by 0.0005 mm or more, missing or extra named (exit 1); a note when KiCad loads that footprint from another file (fp-lib-table). Not into a `grid` footprint made by `project.footprint` (K81) | RTE-19 | `tests/pad_to_die` | K76, K77, K81 |
| `net2pcb` | `-m ...schematic.net2pcb <netlist> <board>` | netlist into the board (KiCad's "Update PCB from Schematic"; the driver's `pcb-update`): missing footprints added, changed ones replaced in place, values and pad nets refreshed, placed positions kept | | demo | K3, K12, K50 |

Pin data and parameters against the datasheet PDF (RUL-10) have no tool: a subagent reads the PDF (`pdftotext`,
`pdftoppm`; K11: a multi-column table's text layer can mix columns).
