# 工具用法和已知的坑

事实和命令，不是规则。"该怎么做"在 [shape/](shape/) 里；这里只回答"用什么、怎么跑、哪里会坑"。

## 位置

- KiCad 10.0.8：`D:\KiCad\bin\`（`kicad-cli.exe`，带 pcbnew 的 `python.exe`），不在 PATH 上。
- 本工作区自己的工具：`Tools/KiCadDesignTools/`（原来的 `scripts/` 和各板目录里的脚本，2026-11-24 合并进来）。
- KiCadRoutingTools（自动布线）：`Tools/KiCadRoutingTools/`，独立 git 仓库，已 gitignore。它的脚本假定 cwd 是该目录，用 `.venv/Scripts/python.exe -X utf8` 运行。
- kicad-happy（审查 / EMC / BOM / JLC）：项目级插件，见 `.claude/settings.json`。SPICE 暂不可用（未装独立 ngspice）。

## 命令

每个工具的命令、什么时候用、对应的规则编号、基准和相关的坑，列在 [Tools/KiCadDesignTools/README.md](../Tools/KiCadDesignTools/README.md)；参数的细节在各模块开头的说明里。全部从仓库根以模块运行，任何文件都不改 `sys.path`：

```
D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.<类别>.<工具> <参数>
D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.build <板目录> <步骤> [--dry-run]     （一块板的一步）
D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.regress                               （全部基准，PROC-15；锁被占时排队，K72）
```

- 构建驱动（`Tools/KiCadDesignTools/build.py`）读板目录的 `board.toml`，步骤是 `project`、`rules`、`sch`、`pcb-update`、`layout`、`copper`、`route`、`finish`、`checks`、`publish`、`all`、`compare`，新板用 `init`（默认从骨架 `templates/skeleton/` 起，只有文件结构和必填项；`--from <板目录>` 整份复制那块板，如演示板；之后 `all` 依次跑 project 到 finish；H743 板的 `all` 由 `[build] all` 定为 rules、sch、route、finish）；每步的内容和耗时见驱动开头的说明。`--dry-run` 只打印命令。每一步动手之前先查板子的数据缺不缺它要的键和文件（`build.py` 的 `NEEDS`），缺的一次列全、退出 2、什么都不跑（`--dry-run` 也查；`all` 先查全部步骤）。板目录只放数据（`board.toml`、`place.toml`、`silk.toml`、`rules_cases.py`、`routes_*.py`、`sch/<页>.py` 等），`stm32h743_sdram/build.sh` 只是转给驱动的薄壳。
- 包里每次启动 kicad-cli 或 KiCad 的 python 都经过 `core/heavy.py` 的 `run`（`kicad_cli`、`kicad_py`）：子进程低于正常优先级、四核，持有全机的重活锁（可重入：持锁进程的子进程凭环境变量 `PCB_HEAVY_TOKEN` 不等自己的父进程），两次之间停顿 `heavy.GAP`（2 秒，上一条更短就停它跑的时长；`PCB_HEAVY_GAP` 可改），锁被别的任务占着时排队等（见 K72），并检查退出码：没跑成（退出码不对、超时、该写的报告没写）就报 `HeavyError`。不管从驱动、regress 还是手工直接启动工具都一样。驱动的每一步遇到没跑成的子进程就停，返回它的退出码。工具自己进程里的 pcbnew 工作在第一次重活调用前仍是启动它的优先级，所以手工跑长命令仍从 Git Bash 这样跑：`cmd //c "start /low /affinity F /wait /b D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.<...>"`。
- 两块旧板（`stm32f411_minsys/`、`steval_fcu001v2/`）仍用各自目录里的脚本（`steval_fcu001v2/build_pcb.sh`：`place.py` → `route.py` → `silk.py` → 泪滴，顺序不能换）。它们的 `gen_sch.py` 从包里导入 `kisch`，只能从仓库根按模块跑（`D:\KiCad\bin\python.exe -m stm32f411_minsys.gen_sch`，`schematic.build <板目录> <输出目录>` 就是这样调它）；当普通文件跑（`python stm32f411_minsys\gen_sch.py`）找不到包。

### 各步和工具的事实

以前的命令表（2026-11-24 合并前）里的事实，命令换成现在的模块名；耗时是 H743 板上实测的。模块名省略前缀 `Tools.KiCadDesignTools.`。

- **规则一步**（驱动 `rules`）：工程文件、规则基准板（`rules.fixture`）、金丝雀、规则匹配、等长窗口。规则基准板约 4 分钟（演示板约 2 分钟），2026-11-24 整步 225 s（不含规则匹配）。`project.make_project` 还把已有板文件层表里的铜层行改成 `board.toml` 的 `[layers]`（只改这几行），并按 `place.toml [rule_areas]` 的区名重写规则文件里 `# >>> rule areas` 和 `# <<< rule areas` 之间那一段（规格档的区内规则；没有规则区时不写这几条），段外的手写规则不动。
- **规则是否生效**：`rules.dru_canary <板>` 输出 `OK`。**每条规则是否匹配到对象**：`rules.dru_match <板> [--json F]`，空匹配的规则标 `EMPTY`（RUL-2）；每条规则单独跑一次 DRC（K13），31 条规则的空板约 1 分钟，H743 真板上整套以前约 8 分钟，现在有两次重活之间的停顿，驱动说明按约 30 分钟算。所以 `rules`、`route` 加 `--skip-match` 跳过它（报告里写“skipped”），最后单独跑一次驱动的 `checks`。
- **等长窗口规则**：`rules.len_rules <板> [--check]` 读板子旁边的 `length_groups.json`（和 `board.toml` 的 `[[pairs.group]]` 差分对声明），改写 `.kicad_dru` 末尾两行标记之间的生成段（生成段必须在文件最后）；只在内容变了时写；`--check` 只报告是否过期，过期或某个长度和超限时退出 1；数据写错（不认识的键、`ref` 和 `ref_pair` 同时写、一对只找到一根等）退出 2，什么都不写，驱动的这一步停下。基准长度按 `core.netlength` 的口径在板上算（和 DRC 一致：过孔按跨过的层高、焊盘的 pad-to-die、盘内折线折算）。`length_groups.json` 的组字段：`ref`（网络相加）或 `ref_pair`（一对 P、N 的平均），`lo` / `hi`（工作目标）、`cap`、`limit`（电气上限，写进注释和报告）、`source`、`why`、`same_layer`、`by_path`（不写 KiCad 规则，由按路径量长度的工具判）、`branch`（`max`、`diff`，只用于 `by_path`）。差分对声明生成 `<名>_skew`（`skew (within_diff_pairs)`）和 `<名>_gap`（`diff_pair_gap` 只写下限，见 K61）。窗口按走好的基准线量，所以驱动的 `rules` 和 `route` 两步都跑它（R3 起 `route` 在各组建完、填充和 DRC 之前跑，第一次布通的板不用再跑一次 `rules`；`route --upto` 时不跑）。
- **走线阻抗和延时**：`rules.impedance layers --board <板> --target 50` 每个信号层一行（上下最近的平面和距离、线宽、Z0、eeff、ps/mm）；`z0` / `diff --layer L` 单层。介质从板子 `[board] stackup` 指的叠层文件读（板厂计算器的铜厚、阻焊、蚀刻参数在它的 `[impedance]` 表），平面按 `[layers] roles` 找；`--stackup <名>` 不带层用途时按计算器的习惯以相邻铜层为参考。二维场解；结果是计算值，以板厂计算器为准（RUL-3）。
- **铜皮区域草图**：`copper.cu_sketch check <草图> [--board <板>]`；`apply <草图> <板>` 按草图写铺铜区，只动它自己建的 `cu:` / `cu-whole:` 开头的区；`read` 从板读回草图（手改之后，PWR-7）；`measure` 量铜皮那组指标。草图格式见模块开头和 `stm32h743_sdram/copper.sketch`。
- **总线走线**（线束、BGA 扇出、蛇形等长）：`routing.busroute.build <走线描述.py> [--fast] [--sketch] [--out 目录] [--write-board]`。默认在 `--out` 下的板子副本上构建，加 `--write-board` 才写真板；`--fast` 只做几何检查（57 根不到 1 秒），完整构建含 DRC、长度、指标、图片（一组 7–14 秒，有重活停顿后更长）。描述文件的格式见 `routing/busroute/job.py` 开头；蛇形是 `TUNING` 加补线位置 `Bundle.slot` / `job.slot`，画法和限制在 `routing/busroute/tune.py` 开头；例子 `tests/busroute/bench_routes.py`、`bench_tune.py`。
- **等长预算**（只算不画）：同上加 `--tuning-budget`：每组的目标（组内最长 − 容差 + 余量）、每根的自然长度和要补多少、每个补线位置在摆幅 amp 和 amp_max 时按 RTE-2 的式子能补多少（不查间距），列出容量不够的网络，有不够的退出码 1；读板不写板，基准板上 0.1 秒。
- **对时钟的等长组**（基准分段相加）：`TUNING` 的组写成 `{"nets": [...], "ref": ["FMC_SDCLK", "FMC_SDCLK_R"], "lo": -20, "hi": 20}`（不写 `spread`）：先补基准到“最长成员 − hi + 余量”（几段的补线位置按写的顺序分摊），再按补到的基准把短的成员补到“基准 + lo + 余量”。DRC 一侧在 `length_groups.json` 写同样的窗口，`rules.len_rules` 生成规则。
- **蛇形避让后建的组**：走线描述里 `TUNE_OBSTACLES = <板>`，那块板上别的网络的线、圆弧、过孔也当障碍；驱动的 `route` 一步按 `[route] obstacles_group` 先拷一份去掉该组自己铜的板（`out/<route>/obstacles.kicad_pcb`），见 K52。
- **补线空间**：`routing.tune_sites <板目录> [<板>] [--natural <metrics.json>] [--json F]`：每根要补的线在规则区外的直线段两侧各能放一块多高、补多少、被谁挡住；在不带蛇形的构建结果上跑（构建时设 `NOTUNE=1`，跑它时不设）。
- **摆位**：`placement.place <板目录> [--pcb <副本>] [--rot 位号=角度 ...]`，`--pcb` / `--rot` 在副本上试别的转向（只给一个角度时转第一个“摆在另一颗旁边”的器件）。`place.toml` 里一颗器件可以写成摆在另一颗的东、西、北、南任一边（`west_of = "U1"`、`gap` 是两颗封装本体之间的距离、`along` 是沿那条边的偏移），个数不限（issue 70 起；以前只有“东边、中心对齐”一种）。**布局指标**：`placement.place_check`（摆进板框的个数、courtyard 重叠、安装孔周禁布、封装禁布区、连接器到板边、背面焊盘压顶面焊盘、每个电源脚到最近 100 nF 的距离、排针和测试点旁的丝印位置；`--place` 时逐个核对“摆在另一颗旁边”的器件在板上是否在写明的那一边、转角和沿边偏移是否一致，本体间距和球区间距只列出；几秒）。**出线通道**：`placement.escape_check`（每个焊盘单独查能否走出去，最多两个过孔，不算容量；两颗 BGA 加 40 mm 窗口约 15 秒）。驱动的 `layout` 一步把这些和线序草图、铜皮草图检查、`layout_probe` 连起来，约 70 秒；线序草图（`[layout] sketch`）、铜皮草图（`[copper] sketch`）和 `[probe]` 没有时跳过，出线检查改在摆好的板上跑。
- **电源与铜皮一步**（驱动 `copper`）：摆位 → 铺铜区 → 各电源组写真板 → 填充 → 同样的组写线序草图副本、填充、平面开槽 → 出线检查 → 图 → `out/copper/table.txt`；约 3.5 分钟。
- **走线一步**（驱动 `route`）：剥掉全部组、摆位、铺铜区，按 `[[route.group]]` 的顺序重建（加一组 = 在 `board.toml` 加一个 `[[route.group]]`，`in_report = true` 的进表），等长窗口，填充、DRC、平面开槽、`pour_islands.txt`、图、布局检查，`analysis.route_table` 出 `out/<route>/table.txt`；2026-11-24 实测 697 s。
- **收尾一步**（驱动 `finish`）：`route` 之后，可重复：剥掉上次收尾写的东西 → 光学定位点 → 内层铺地和禁止铺铜区 → 窄铜和小碎片加禁止铺铜区（最多两轮）→ 缝合地过孔两轮 → 没处放过孔的内层碎片加禁止铺铜区 → 铜皮报告 → 丝印 → 泪滴 → 带原理图一致性的 DRC、金丝雀、渲染图；2026-11-24 实测 496 s。`FINISH_BOARD=<副本>` 在副本上跑：副本目录里要有同名的 `.kicad_pro`、`.kicad_dru`，查原理图一致性还要原理图（根图和各页）和库表（`sym-lib-table`、`fp-lib-table`）；这时不看锁文件、不重写工程文件。`--no-render` 不出 3D 图。
- **发布用图**（驱动 `publish`，`views.publish <板目录> [--rest 20] [--stage all/dump/svg/png] [--only L1,L3,silk,all_layers,signal_layers]`）：板子拷到 `[publish] work`（`out/publish_work/`）只读；pcbnew 取线、圆弧、过孔、焊盘、铺铜填充，`kicad-cli pcb export svg --theme _builtin_default` 取层颜色和丝印，模块画 SVG 并加网络名，无头 Edge 按 ≤ 4000 px 分块截成 PNG 再拼。输出 `[publish] out`（`<板目录>/publish/`：每层整板 100 px/mm、MCU / SDRAM 局部 250 px/mm、叠层图，说明见那里的 `README.md`）。重活一次一个、低优先级四核、间隔 `--rest` 秒，约 15 分钟（每张 PNG 约 50 s）。不出 3D 图（3D 渲染在 `finish` 一步，或用户在 KiCad 的 3D 查看器里手工截）。
- **原理图**：`schematic.build <板目录> <输出目录>`（生成 → 升级到 KiCad 10 格式 → ERC → 网表 → PDF）；单独试几页：加 `--page <页名>`（只写输出目录，不动板目录）。驱动的 `sch` 一步再加网表对意图、对 `pins.csv`、对 `swap.csv` 的检查和 kicad-happy 审查，约 18 秒。
- **线形检查**：`analysis.track_shape <板>`。
- **BGA 扇出（新工具，任意正交球阵）**：四步，前两步离线跑、产物入库、不手改（人工干预只写 `fan.toml` 的 `[[pin]]` 再重跑）。(1) `planning.bga_dump <板目录>` 出 `geo.json`；(2) `planning.fanout.assign <板目录>` 解每个球的层、过孔位和路径，写 `fan_assign.json` / `.txt`（先数出得去的球数，再带代价解一遍，带代价那一遍到时限还没达到这个数就保留数个数那一遍的分配；差分对只认 `board.toml [[pairs.group]]`）；(3) `planning.fanout.geometry <板目录>` 把它画成过孔、狗骨、出线、“井”字连线和线头，写 `fan_geom.json` / `.txt`，不到一秒，重跑逐字节相同，自查不过（间距、孔到线、短线段、拐角、格内排不开）逐处列出、退出 1；(4) 构建的 `route` 一步在摆位和铺铜之后、各组之前跑 `planning.fanout.draw <板目录> <板> --check <目录>`：先重画一遍和入库的 `fan_geom.json` 逐字节比对（手改过或过期就停），再写进板子（`busroute` 的组 `fanout`，不占网络）；最后同一步里 `planning.fanout.check` 读板子判。走线文件用 `planning.fanout.read`：`read.current(job.board).lead("U1", "AG24")` 给出这个球从焊盘到线头的走线片段，`stubs(...)` 按出线方向从左到右给线头。线宽、狗骨、“井”字、线头伸出量在 `fan.toml [bga.<位号>]` 的 `wide` / `bone` / `tie` / `stub`。基准 `tests/fanout`、`tests/fanout_geom`、`tests/fanout_check`。
- **差分对的检查和指标表**：`routing.busroute.pair_check <板目录> [<板>] [--routes <走线文件>] [--no-drc] [--json F]`：`board.toml [[pairs.group]]` 声明的每一对一行，分“失败”和“只列出”（失败项和读法见模块开头）；限值从走线文件的 `TUNING["pair"]` 读（`ear_max`、`ear_legs`、`amp_max`、`via_pitch`、`gnd_via`、`guard`），非耦合预算是 `[[pairs.group]]` 的 `uncoupled`（不写时只报告）。非耦合长度先按 KiCad 的算法预测（K66），再在副本上跑一次探针 DRC 对比，同一次 DRC 还查出每根线落在规则文件的哪条 `skew` / `diff_pair_gap` 规则下（只命中一根算失败，KiCad 会静默跳过）。驱动的 `route` 一步由 `analysis.route_table` 加这一节和 `pairs.json`。基准 `tests/pair_check`。

不属于哪个工具的命令：

| 做什么 | 命令 |
|---|---|
| DRC | `kicad-cli pcb drc --refill-zones --severity-all`；收尾时加 `--schematic-parity` |
| 重新填充铺铜并存回板文件 | `kicad-cli pcb drc --refill-zones --save-board --severity-all --format json -o <报告> <板>`；之后的测量和出图直接读板文件里的填充，不在 pcbnew 里再填一次 |
| 检查本地 HTML 页面 | `"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --headless=new --window-size=1500,1900 --screenshot=<png> "file:///<路径>"`，再看截图 |
| 看原理图版面 | `pdftoppm -r 200 -png -x -y -W -H` 裁剪放大，看文字重叠 |

## 原理图分页（`schematic/kisch.py`）

2026-11-20 起：`Design(project)` 加 `design.page(name, title)`，每页的画法和单张的 `Sch` 相同，另有 `glabel()` 写全局标号；`design.save(目录)` 写一个只放图纸符号的根图 `<工程>.kicad_sch` 和每页一个 `<工程>_<页名>.kicad_sch`。KiCad 没有真正的多文件平铺设计，这是它的标准做法（相当于 AD 里不放端口、网络标号全局有效的平铺工程）。网表里的网络名：全局标号是裸名（`FMC_D0`），电源符号是符号值（`+3V3`），子页上的本地标号是 `/<页名>/<标号>`（改页名就改网络名），单张图的本地标号是 `/<标号>`。跨页的网络用全局标号；规则文件按裸名写。电源轨上不要再放全局标号（全局标号会顶掉电源名）。根图是第 0 页，页面从 1 起。ERC 的违规按整份报告数，不按页数（有两类违规会被记到根图名下）。每页的画法（短线接电源符号或全局标号、按页编号的位号、网格单位）在 `schematic/sheet.py`，页面内容在板目录的 `sch/<页名>.py`。2026-12-03 起（issue 136）：大 BGA 按引脚表生成多单元符号（`schematic.table_symbol`，`board.toml [[schematic.table_symbols]]`），页面用 `sh.table_part(符号名, 位号, 球→网络表, i, j, per_page=n)` 放全部单元，一页放 n 个，其余自动排到 `<页名>_2`、`_3`……；同一个位号每个单元各出现一次（AD 里多部件元件的 Part A、B……）。

## 指标表的列（PROC-4）

每次构建输出同一张，数字只从板文件和 DRC 报告取。现在分在三张表里：布局一步的 `placement.place_check` 和 `placement.layout_probe`，铜皮一步的 `copper.copper_table`（`out/copper/table.txt`），走线一步的 `analysis.route_table`（`out/<route>/table.txt`，总线组那部分来自 `routing/busroute/metrics.py`）；两次构建按数字比用 `analysis.compare_runs`（驱动的 `compare`）：有方向的项变差了列在最前（“变差 / worse”），有就退出 1，`--report-only` 只报。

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

## 用 KiCadRoutingTools 时（两块测试板上的做法）

- 内层只做平面时给它 `--layers F.Cu B.Cu`。
- 手工铜皮要锁住：工程的 `route.py --no-pour <副本>`（`stm32f411_minsys/`、`steval_fcu001v2/` 各有一个）写出的副本里手工铜皮是锁定的；另设 `KICAD_RIP_PREEXISTING=0 KICAD_FINALIZE_RIP=0`，加 `--keep-input-copper`。不这样它会拆掉手工走的差分对重走。
- 不让它缩尺寸：默认它会把过孔缩到 0.25 mm、线宽缩到 0.089 mm。用 `--escalation off --fab-tier standard`；`--same-net-pad-clearance 0.1` 禁止盘中孔。
- 0.5 mm 间距 IC 的扇出它在精确尺寸下过不了（四层板第一次 17/24）。把要换层的引脚用 0.45/0.2 过孔交错排成两三排，总线整组手工走，它只接过孔之后的长线。
- 分批跑，先走最受限的；一批失败的网络和它的邻居一起重跑（`--skip` 把它们从回放里去掉）。
- 结果抽成 JSON 由工程的 `route.py` 回放（`python -m Tools.KiCadDesignTools.third_party.auto_tracks`）；每次导入结果后跑 `third_party.auto_clean`，全部走通后跑 `third_party.auto_tidy --clearance 0.13`，再 DRC，再 `analysis.track_shape`。它会用一串 0.2 mm 竖线加 0.035 mm 斜线拼出非 45° 的斜线，逐段的角度检查查不出来。
- 它的线头常停在过孔中心旁边 0.05–0.25 mm 处（靠铜皮重叠连通，DRC 不报），重走时接到中心。
- 它的 `route_planes.py` 不用来铺铜和分割电源层（PWR-4，用户 2026-11-16 否决）。当时在占位板上试的是 0.24.0：一层分给多个网络写成 `--nets "A|B|C"`，一次约 10 秒；它会在同网络的球和过孔之间补短线，会往 `.kicad_pro` 里写值，没有外层局部铜皮的功能。

## 已知的坑

编号供 `Tools/KiCadDesignTools/README.md` 引用；新条目加在末尾，编号不复用。模块名省略前缀 `Tools.KiCadDesignTools.`。

- **K1 `.kicad_dru` 语法错误会让整个文件静默失效**，细节见 [KiCad 的规则和 DRC](wiki/kicad-rules-drc.md)，我们的写法见 [design-rules.md](design-rules.md) 的"规则文件的写法"。
- **K2 用户开着 KiCad 时改 `.kicad_pro` 会丢**：KiCad 关闭工程时用内存里的旧设置覆盖文件。工程目录下有 `~*.lck` 说明 KiCad 正开着（驱动每一步先查锁文件，`core.heavy.kicad_lock`）。
- **K3 pcbnew**：`board.Remove()` 之后，同一进程里 `board.Zones()`、`GetFootprints()` 等集合会返回无类型对象，访问即报错或崩溃。先读完需要的数据再删；删完还要继续读就另起一个进程（同一进程里重新 `LoadBoard` 也不行，参考 `steval_fcu001v2/silk.py` 的 `--strip`）。
- **K4 pcbnew：板文件里的铺铜填充是带切缝的**。孔洞用零宽的切缝连到外轮廓，`HoleCount()` 是 0。对填充做收缩（`Deflate`）之前先 `Simplify()`，否则会沿切缝断开，量出来的宽度偏小（铜皮原型上 1.57 mm 量成了 0.65 mm）。
- **K5 pcbnew：KiCad 10 的 `BOARD.GetBoardPolygonOutlines()` 要两个参数**，第二个是 `aInferOutlineIfNecessary`。
- **K6 对整层铺铜做收缩运算很慢**：一整层铺地带着几百个避让孔，收缩几毫米一次要几分钟。这类测量只对电源块和局部铜皮做。
- **K7 `route.py` 会清掉泪滴**（四层板 `steval_fcu001v2/route.py`），所以泪滴放在走线和铺铜定稿之后；H743 板上泪滴是收尾一步（驱动的 `finish`）的最后一项，重新走线后整步重跑。
- **K8 删掉封装自带的丝印外框、打开"允许阻焊桥"**，每个封装各多一条 `lib_footprint_mismatch`，在审查清单里说明。
- **K9 厂商网站对自动下载的限制**（2026-11 实测）：TI、Winbond、Vishay 的 PDF 用 `curl` 能直接下；ST 的 PDF `curl` 拿不到，用 WebFetch；ISSI 返回占位页（反爬），Micron 和 Winbond 的零件页是 JS 渲染、读不到；Microchip、Hirose、Würth（we-online）、sdcard.org 对 `curl` 和 WebFetch 都返回 403。拿不到的不绕过，列出官网地址请用户手动下载到板目录的 `datasheet/`（不提交）。2026-11-20 补：Abracon、ECS、Bourns、Same Sky、Keystone、onsemi、Coilcraft 的 PDF `curl` 能下；Vishay 要用产品页上的确切文件名（`vishay.com/en/product/<文档号>/`），猜的文件名返回 HTML；Murata、TDK、Nexperia、Phoenix Contact 拒绝 `curl`；ST 的 RM0433 超过抓取工具的大小上限。
- **K10 `kicad-happy:digikey` 需要 `DIGIKEY_CLIENT_ID` / `DIGIKEY_CLIENT_SECRET`**，环境里没有，在产状态和库存查不了。
- **K11 多列表格的 PDF 文字层会错列**（TI 订货表把 TPS62A02PDDCR 读成别的封装）：表格渲染成图读，`pdftotext` 只作核对（PROC-14）。ST 的 Altium 导出原理图，文字层里网络名和位号是乱的，同样处理。
- **K12 pcbnew 的 `SaveBoard` 会在板文件旁边写一个默认的 `.kicad_pro`**（板子是从没有工程文件的位置读进来时）：网络类和板级下限全部变回 KiCad 默认值，规则文件照常加载，表现是按网络类写的规则全部匹配不到东西。先存板，再拷工程文件。
- **K13 断言探针（`assertion`）每个对象只报一条**：几条断言规则匹配同一个对象时只有一条出现在报告里，所以 `rules.dru_match` 每条规则单独跑一次 DRC。断言只看单个对象，条件里的 `B.` 子句探不了。
- **K14 DRC 报告里规则名的写法不统一**：多数违规把规则名放在单引号里，差分对间隙（`diff_pair_gap_out_of_range`）是不带引号的裸名；网络类的间距违规引号里是网络类名（如 `Default`）。
- **K15 只接了一层的过孔不计入网络长度**（过孔高度按实际换层算），但 `via_count` 照样数它。
- **K16 过孔可以去掉未连接内层上的焊盘**：pcbnew 里 `via.SetRemoveUnconnected(True)` 加 `SetKeepStartEnd(True)`，板文件里是 `(remove_unused_layers yes) (keep_end_layers yes)`（界面：过孔属性的“焊环”选“起始、结束和已连接的层”）。DRC 认这个设置：该层上只按孔到铜查，不再按焊盘查间距（2026-11-20 实测）。
- **K17 kicad-happy 的 skill 在子 agent 和这类后台会话里调不了**，但分析脚本可以直接跑：`python ~/.claude/plugins/marketplaces/kicad-happy/skills/kicad/scripts/analyze_schematic.py <根图> --text --stage schematic`。它会在当前目录建 `analysis/`，所以先 `cd` 到输出目录（驱动的 `sch` 一步在 `[schematic] review = true` 时就这样跑它）。
- **K18 原理图里库符号横放的两脚件**（`Device:D`、`D_Zener`、`LED`）和竖放的（`R`、`C`）引脚方向不同：按“上面的脚接 a”这类位置判断之前要先转对方向，否则两个脚落到同一个网络上（H743 板当时的 `sch/common.py` 的 `two()` 第一版有这个错，三页各自绕开，靠网表核对发现；现在是 `schematic/sheet.py` 的 `two()`）。
- **K19 KiCad 的 `power` 库没有 `+3V3A`**（有 `+3V3`、`+3.3VA`）：H743 板在工程符号库里放了一个改名的副本（`board.toml` 的 `[schematic.power_copies]`）。电源符号的网络名取自它的 Value。
- **K20 读写板子时网络会被旧的铺铜填充带偏**：过孔落在别的网络的旧填充里、自己那块铜上又没有本网络的焊盘时，`LoadBoard` / `SaveBoard` 会把它改成填充的网络（加在旧 GND 填充里的 `+5V` 过孔存出来是 GND）。脚本往板上加铜之前先清填充（`zone.UnFill()`），`copper.cu_sketch apply` 就是这么做的。
- **K21 规则文件里的 `zone_connection` 压过铺铜区自己的焊盘连接设置**（10.0.8 实测：区设成花焊盘、全连接、不连接，填充结果相同）。
- **K22 孤岛按连通判定，不是只看焊盘**（2026-11-24 在 H743 板上实测修正；这里以前写“只有过孔不算”）：一块填充经过本网络的过孔、线、别的铜皮能连到焊盘就不算孤岛。L1 上一块 7.8 mm²、只有一个缝合地过孔（过孔连到 L2 整层地）的碎片在“总是移除”下留着；内层铺地里带地过孔的块 DRC 不报 `isolated_copper`，一个过孔都没有的块才报。所以内层铺地用“总是移除”会把没有过孔的块全删掉，缝合过孔来不及接；用按面积移除（`ISLAND_REMOVAL_MODE_AREA`，`SetMinIslandArea` 的单位是 nm²，2 mm² 写 `int(2e12)`）只删小于门槛的无连接块；有过孔连着的小块哪种模式都不删，要脚本去（`finishing.finish clean`，逻辑在 `finishing/pour.py`）。“总是移除”只在同一个区另有连通的块时才删。
- **K23 新建 `ZONE()` 的默认值**：间距 0.5 mm、最小宽度 0.25 mm、花焊盘间隙和辐条 0.5 mm、移除孤岛。脚本建区要逐项写明。
- **K24 `kicad-cli` 的 DRC 报告最多列 499 条未连接**：没布线的板子上别从报告里数某一组的未连接（H743 板 pcbnew 数出来是 633 条；`copper.copper_table` 因此用 pcbnew 的连通数）。
- **K25 KiCad 10 的板文件里走线和过孔按网络名记**（没有网络表），可以当文本增删；`busroute` 和 `core.boardtext` 就是这样写板的，其余内容逐字节不变。
- **K26 规则区内 0.30 / 0.15 的过孔，中心距至少 0.425 mm**：卡住的是孔到铜（0.075 + 0.15 + 0.2），不是焊盘间距。
- **K27 `pcbnew` 的 `GetLayerName` 返回的是自定义层名**（`L2_GND`），文件里是 `In1.Cu`。工具按 `board.toml` 的 `[layers]` 认层（`core.config`：`cfg.kicad("L5")`、`cfg.L("In4.Cu")`）。
- **K28 驱动的 `route` 一步不剥收尾写的铺铜区和禁止铺铜区**（`FIN_` 开头：L3 / L4 铺地、蛇形和碎铜的禁止区、光学定位点的禁止区；它们记在 `<板>.finish.json`，只有 `finish` 一步的 `finishing.finish strip` 剥）：`route` 的填充和表里会带着上一次收尾的内层铺地和旧位置的禁止区（缝合过孔被当无主铜删了，内层铺地的块会报 `isolated_copper`；`analysis.route_table` 不再把 `FIN_` 区当自己的规则区读，ef5d003）。`route` 之后总要再跑 `finish`，它先全部剥掉再按新走线重做。
- **K29 pcbnew 的 `FromMM` 不收 `numpy.float64`**（报 `TypeError`）：从 numpy 数组算出来的坐标先 `float()`。
- **K30 Bash 工具的前台命令过 3 分钟会被自动移到后台**（输出管到 `tail` 时文件里一直是空的，结束才有）：驱动的 `finish` 这类长步骤照样只跑一个、等它结束的通知再动下一步，不要以为它停了又起一个。
- **K31 `kicad-cli` 的控制台输出不是 UTF-8**：`subprocess.run(..., text=True)` 会在读线程里解码出错，按字节取。
- **K32 `placement.place` 这类脚本里 `board.Remove()` 要放在所有读取之后**：第二次运行时先删旧板框再遍历铺铜区会段错误（K3 的又一例）。
- **K33 工程文件已存在时 `SaveBoard` 照样重写 `.kicad_pro`**：填进 pcbnew 的默认值、重排网络类（规则值不变）。H743 板的工程文件由 `project.make_project` 生成（模板加 `board.toml`），`placement.place` 存板前读下工程文件的字节、存完写回（2026-11-21）；驱动在别的存板之后再跑一次 `project.make_project`。
- **K34 pcbnew：`LSET(层号)` 在 KiCad 10 的 Python 里报重载错误**：先 `ls = pcbnew.LSET()` 再 `ls.AddLayer(层号)`。
- **K35 pcbnew：courtyard 和 Fab 图形的 `GetBoundingBox()` 含线宽的一半**：按外形算距离、面积时取轮廓的顶点（`GetCourtyard(...).Outline(0)`），或把框缩回线宽的一半。
- **K36 背面两脚件的焊盘位置**：`placement.place` 先翻面再设方向，结果和顶面同一方向时焊盘位置相同（1 脚在 −x，转 90° 后在 +y），2026-11-21 实测。
- **K37 布局阶段的出线检查要在线序草图的副本上跑**：SDRAM 的走线只在副本里（`board.toml` 的 `[layout] sketch`，H743 板是 `out/sketch/rot0/`），真板文件里没有；驱动的 `layout` 一步就是这么跑的。
- **K38 Git Bash 会把 `/` 开头的网络名改写成路径**：传网络名的命令前 `export MSYS2_ARG_CONV_EXCL='*'`。
- **K39 Shell here-doc 会改写反斜杠和 `\n`**：补丁脚本用文件写，不用 here-doc。
- **K40 `busroute` 不在平面层上画线**（2026-11-23 起）：板文件层表里类型是 `power` 的铜层（层表由 `project.make_project` 按 `board.toml` 的 `[layers]` 写；H743 板 L2、L5）算平面层，走线描述里有线放在这些层上直接报错（`RouteError`）；其余铜层都能走线（H743 板 L1、L3、L4、L6）。
- **K41 `busroute` 在规则区内默认把线宽改成 0.09**：电源类的狗骨线、背面短线要保留给定线宽，在走线描述里写 `PROFILE = {"area_free_classes": ["PWR"]}`（规则文件 `bga_width_inside` 本来就不管 PWR 类）。
- **K42 DRC 的 `corner_angle` 也查在过孔中心相交的两段线**：两个球共用一个过孔、两条狗骨线成 90° 时报 `track_angle`；`copper.bga_power` 让第二条线停在过孔里、离中心每轴 0.05 mm（靠过孔铜连上，没有共同端点）。
- **K43 `placement.escape_check` 允许单根线从 BGA 球阵内部穿过去**：电源球的狗骨线和过孔会把这些路堵上，外圈球的"不打孔出线"可能因此变成"打 1 个孔"；对比前先看路径是不是从球阵内部走的（`--debug`）。
- **K44 在铺铜板的副本上做实验，先 `python -m Tools.KiCadDesignTools.core.boardtext <板目录> unfill <副本>`**：旧填充会在读板时改过孔的网络（K20），DRC 也会报一堆和旧填充的间距。
- **K45 KiCad 10 板文件里的走线圆弧**是 `(arc (start x y) (mid x y) (end x y) (width) (layer) (net "名") (uuid))`，`busroute` 和直线段一样按文本写入（写在直线段之后、过孔之前）。DRC 量网络长度按圆弧真长（三点定圆）：蛇形基准板上脚本算的长度和 DRC 量的最多差 0.0001 mm。
- **K46 RTE-7 的"半径 0.25"和数据线"腿中心距 0.3"不能同时成立**：弯顶、弯底是半圆，RTE-2 的 0.858·p 也是按半圆（半径 = p / 2）算的。`routing/busroute/tune.py` 取半径 = 腿间距 / 2（数据 0.15，时钟 0.5 时 0.25），`TUNING` 的 `radius` 只当上限，腿间距大于 2 × radius 报错。
- **K47 腿间距 0.5（半径 0.25）时摆幅 0.5–0.605 画不出**：腿长 a − 2r 落在 0 和 0.105 mm 之间，短于 `min_segment`（0.1 整在斜线上会被 DRC 量成 0.0999999）。`tune.py` 跳过这些高度，改用少一个弯、高一点的块（基准板上 3 个 0.5014 改成 2 个 0.6985）。
- **K48 `Bundle.slot(free=…)` 让位的折线要离下一个拐角够远**：外侧的线在 s1 之后再走 dV 加嵌套量才折回，离拐角近时报 `runs backwards` 或短于 0.1 的线段（蛇形基准板第一次 s1 离拐角约 0.6 mm 就报了）；折回段和拐角挤在 2 mm 内时 `analysis.track_shape` 报 crowded。
- **K49 蛇形和线束的线距**（2026-11-22，H743 板停点 6）：线束里 0.25 mm 线距的两根线边到边 0.148 mm，低于 `TUNING` 的 `clr` 0.19。`tune.py` 以前因此拒绝任何紧挨邻线的补线位置（弯朝另一侧也不行）；现在某个采样点离别的网络不比同一位置的原直线更近时不按 `clr` 查，所以弯这一侧仍要让出 `clr`（`Bundle.slot(free=…)` / `widen`），背面的邻线可以留在原线距。`tune.py` 不画规则区里的蛇形（`area_gap` 对区内一律不过）；线束里一根线的 jog 离前一个拐角不到 2 mm 时 `analysis.track_shape` 报 crowded（圆弧不算折弯）。
- **K50 挪了器件之后，压在新焊盘上的旧走线会被 pcbnew 改成那个焊盘的网络**（2026-11-22，停点 7：R102 转向后，`+5V_REG` 的旧线和过孔存出来成了 `FB_5V`，`SHARED` 组按网络和位置找自己的旧铜，找不到就留在板上造成短路）。改了摆位（`place.toml`）的构建先 `core.boardtext strip` 各组、再摆位（驱动的 `route` 一步就是这个顺序）。
- **K51 没有组认领的铜不会被重建，也不会被清掉**（2026-11-23）：`core.boardtext strip` 只删各组记录（`<板>.busroute.json`）里的铜；停点 5 留下的一个 `+3V3_MCU` 过孔和 0.57 mm 的 L6 短线（一个悬空线头）一直留在板上。驱动的 `route` 一步把所有组都剥掉之后跑 `core.boardtext orphans`（`board.toml` 的 `[route] orphans = true`），剩下的线、圆弧、过孔全删并列出（`out/<route>/orphans.txt`）。
- **K52 蛇形组先建、别的组后建时，蛇形看不到后建的铜**：SDRAM 组在剥光的板上先建，电源组和各局部组后建；不给 `TUNE_OBSTACLES`，蛇形会画到它们的线上（DRC 才发现）。驱动的 `route` 一步先把板子拷一份、去掉 SDRAM 组自己的铜（`[route] obstacles_group`，`out/<route>/obstacles.kicad_pcb`），SDRAM 组的蛇形就避开随后才重建的组。迭代时在带全部组的板子副本上（先 `core.boardtext <板目录> strip <副本> sdram`）用 `SDRAM_BOARD=<副本>` 跑 `routing.busroute.build ... --fast`，看到的空间和真板一样。
- **K53 DRC 量网络长度时，拐点落在焊盘里的那一段算短了**：线在焊盘里折一下再到中心，DRC 量出来比几何短 0.01–0.07 mm（停点 7：`ETH_TX_N` 0.064、`PHY_XO_R` 0.063、`CAN_TERM` 0.043）。有长度规则的线（差分对、等长组）把拐点放到焊盘外；`busroute` 的长度判定只对有长度规则的网络卡 0.002 mm，其余列为备注。2026-11-30 起长度口径（`core.netlength`，`busroute`、`planning`、`len_rules` 共用）照 DRC 的算法折算：从焊盘中心直线到出盘点（焊盘按 KiCad 的 ERROR_INSIDE 多边形），线头落在过孔圆里同样从过孔中心折算，基准 `tests/len_rules` 和 DRC 一致到 0.0001 mm；拐点放在盘外仍是好的做法，只是工具算的长度不再和 DRC 差这一截。
- **K54 差分对间隙检查把平行而不相邻的两段也当成耦合段**：`ETH_TX_P` 绕 RJ45 2 脚的 45° 小段和 `ETH_TX_N` 进 2 脚的 45° 斜线在投影上重叠 0.35 mm、相距 1.66 mm，报 `diff_pair_gap_out_of_range`（最大 0.8）。让两段的投影不重叠即可。
- **K55 两个封装的 courtyard 正好贴边，DRC 报 `courtyards_overlap`，`placement.place_check` 不报**（它按面积 > 0.001 mm² 算）：摆件留 0.02 mm 以上。
- **K56 `busroute` 的快速检查读封装里的禁布区，也把同号的第二个焊盘当障碍**（2026-11-22 起；以前 RJ45 的屏蔽片只认一个、`Shield-board contact area` 不读）。封装里的禁布区在发现里叫 `位号:区名`。
- **K57 基准板拷真板的 `.kicad_dru` 时要清掉 `rules.len_rules` 的生成段**（2026-11-23）：生成段的窗口是按真板量出的长度算的（`sdram_addr_window` 按真板 SDCLK 39.34 mm 卡 `FMC_A*` ≥ 19.34），基准板上同名的网络落在窗口外，busroute 基准的蛇形各例因此报 `length_out_of_range: 1`（`FMC_A3`）。`tests/busroute/check.py` 的 `bench_dru()` 和 `rules.fixture` 的静态阶段都只留手写规则、生成段置空；基准要窗口就自己写。
- **K58 蛇形块的弯数由补线位置的长度决定，要的量不到 n 个最矮的弯时会少画弯**（2026-11-24，H743 板 50 mil 等长）：`tune.py` 取“摆幅不低于 amp、正好补够”的最多弯数，要补 1.18 mm 时画一个 0.72 高的弯而不是两个 0.5 的（两个 0.5 的补 1.485）。规划里写了 n 个弯而量不够时，补线位置加 `humps=n`（`job.slot(..., humps=n)` / `Bundle.slot(..., humps=n)`，只用于单侧）：正好 n 个弯，摆幅按要补的量算、不低于 amp；不低于 amp 也多补时照画，多补多少记一条 NOTE（这根线会比目标长，DRC 的 skew 规则仍是判据）。基准 `tests/busroute/check.py` 的 humps 一例。
- **K59 `analysis.track_shape` 把同一直线上的两段（线宽变化处，规则区边外 0.3 mm）当成拐角**（2026-11-24 修正）：蛇形的第一个圆弧离线宽变化处不到 0.35 mm 时报 `sharp`。现在同向的两段不算拐角，基准 `tests/track_shape/check.py` 的 E 例。
- **K60 `analysis.track_shape` 以前遇到圆弧就断开走线**：拐点后 0.1 mm 接同向圆弧的地方报 0 处（RTE-8 的信号）。现在跟着圆弧走；四层板（有圆弧）只多一行 `arc-joint: 0`，其余各项不变，两块没有圆弧的板输出逐字相同（2026-11-22 对比）。
- **K61 限定了层的 `diff_pair_gap` 规则在命令行 DRC 里一条也不报**（2026-11-30，KiCad 10.0.8，`tests/len_rules` 的夹具板，issue 69）：同一对 DQS0 在 F.Cu 和 In2.Cu 上间隙 0.15，规则 `(constraint diff_pair_gap (min 0.2mm))` 不限层时两层都报；加 `(layer "In2.Cu")`、`(layer "L3_SIG")`（层的用户名）、`(layer inner)` 或在条件里写 `A.Layer == 'In2.Cu'`，都是 0 条；同样的 `(layer "In2.Cu")` 写在 `track_width` 上照常生效。所以差分对的间隙规则不能按层分：`rules.len_rules` 只写一条，下限取各层间隙里最小的，各层自己的间隙由差分对工具查。
- **K62 三条线交在一点：DRC 的 `corner_angle` 只比同一层上的线**（2026-11-30，KiCad 10.0.8，`tests/busroute` 的三焊盘夹具，issue 79）：L1 上主干拐点处再接出一条分支（三条线同层交在线上），`track_angle` 报 45° 的那一对（两个顺序各一条）；交点放一个过孔但三条线都在 L1，照样报 `track_angle`，另外报 `via_dangling`（过孔只连了一层）；主干在 L1 进过孔、两条分支在 L3 上从过孔反向（180°）出去，DRC 干净。所以 RTE-11 的过孔分叉要把两条分支放在另一层、彼此不成锐角；`busroute` 对线上的三向交点报 CORNER，对过孔上的分叉只列 NOTE。这块夹具上 DRC 量的整网长度和手算一致（T 型 13.5542：三个 L1–L3 过孔各 0.2572；菊花链 8.0299）。
- **K63 求解器到时限给出的数不是结论，只是当时找到的解**（2026-12-01，`planning.fanout.assign`，issue 74）：RK3568 摸底的第一种情形（电源地每球一孔）报 341 / 342、“120 s 到时限、上界 342”，重写后的分配步在同一个模型上 60 s 解出 342 并证到上界；把这个解的选择固定进摸底探针自己的模型，它也判 342 可行（27933 变量 / 13956 约束，0.3 s）。所以 341 是时限截断的现有解，U19 不是真的出不去。引用到时限的数要带上界和“未证明”。相关的三件事：`scipy.optimize.milp` 把不认识的选项原样交给 HiGHS（`threads`、`random_seed`、`mip_abs_gap` 这样传，只多一条 `RuntimeWarning`）；它没有热启动，时限内没找到解时 `x` 是 `None`（分配步这时只保留电源和地的过孔、把信号球全列为没出去）；KiCad 自带的 Python 没有 scipy，求解进程用系统 Python（`PCB_SOLVER_PY` 可指定），由 `core.heavy.run` 起。带代价（少打孔、靠近目标、线短）的目标比只数球数难解得多：同一封装只数球数 24–63 s，带代价的一遍约 114 s，另一遍 120 s 到时限时还差一个球。
- **K64 不接的引脚在板上有网络名 `unconnected-(<位号>-<引脚名>-Pad<编号>)`，不是空网络**（2026-12-01，KiCad 10.0.8，`planning.fanout.check`，issue 73）：H743 板（标签前的板文件，只读）上 U201 有 13 个、U301 有 5 个球带这种网络名；按“有网络就是信号球”算，它们全被报成没有线头出规则区。`placement.escape_check` 早就按 `unconnected` 前缀跳过；扇出的数据读取（`planning/fanout/data.py`，分配步和检查共用）从 issue 73 起把这个前缀当作没有网络。读板子按网络分类的工具都要这样处理。
- **K65 KiCad 量圆弧不是按过三点的精确圆**（2026-12-01，KiCad 10.0.8，issue 81，源码 `libs/kimath/src/trigo.cpp` 的 `CalcArcCenter`）：圆心用斜率公式按板文件的绝对 nm 坐标算，再在它自己估的误差范围内吸附到 100 nm（不行再 10 nm）的格点、取整；半径是起点到这个圆心的距离，角度也绕这个圆心量。DRC 的长度（`SHAPE_ARC::GetLength`）和 `PCB_ARC::GetLength` 都用它。半径 0.088 mm 的小耳朵圆弧上和精确弧长差到约 50 nm 一段，一根带 5 个耳朵（20 段弧）的线差 0.0002 mm，`core.netlength` 以前就和 DRC 差这么多。现在 `core.netlength.kicad_arc_centre` / `kicad_arc_length` 照抄这段（给了板文件原点时用，`Board.net_length`、`planning.measure` 都给）；在差分对夹具和 H743 板共 470 段圆弧上圆心逐个相同、长度差 0.000 nm。同一块板挪了位置，弧长会变（吸附看绝对坐标），所以长度一律在真实坐标上算。
- **K66 KiCad 怎样算差分对的耦合长度**（2026-12-01，KiCad 10.0.8 源码 `pcbnew/drc/drc_test_provider_diff_pair_coupling.cpp`，`tests/pair_check` 实测五对和预测一致到 0.0001 mm）：P 的每一段直线和 N 的每一段直线（同层、所在直线在 32 位 nm 范围内不相交，即平行，约 1e-4 rad 以内）只要投影重叠就都算一对，不只取最近的；耦合长度按 N 一侧的投影量；两段之间要“没有别的铜”：在 P 那段的起点一端连一条线，碰到除这两段外的铜就不算，碰到 4 个端点的线、弧、过孔不算阻挡，焊盘只在这两段有一段从里面出来时不算阻挡；圆弧只和圆心距小于线宽的圆弧配对（看两线中点的连线），按 N 的弧长计。总长 = max(P、N 所有线段和圆弧的画出长度，每段截到 1 nm)，不含过孔、pad-to-die、盘内折算；非耦合 = 总长 − 耦合。只写 `diff_pair_uncoupled` 的规则不带间隙窗口（`len_rules` 把间隙写在另一条规则里，所以间隙低于下限的段照样算耦合）。所以相隔很远的两段平行线也会算耦合，靠中间别的线挡住；`busroute.pair_check` 判间隙时只看每段最近的那一对。
- **K67 间距违规的说明里，网络类的名字只在规则文件有自己的间距规则时才写出来**（2026-12-01，KiCad 10.0.8，`tests/init` 的规则基准板，issue 119）：同样两根 Default 类的线间距 0.10，规则文件里有 `bga_clearance`（有规则区）时报 `(netclass 'Default' clearance 0.1270 mm; actual 0.1000 mm)`，没有任何自定义间距规则时（没有规则区，规格档的区内规则不写）只报 `( 间距 0.1270 mm; 实际 0.1000 mm)`，不写来源，`drc_probe.rule_of` 得到 None（板级 / 网络类）。原因是推断，只比了这两种规则文件。模板 C 的用例 c03、c05 按规则文件里有没有间距规则定预期。
- **K68 共用过孔的两条狗骨在过孔上成 90°，DRC 的 `corner_angle` 逐个报 `track_angle`；已开例外 `corner_shared_via`**（2026-12-02，KiCad 10.0.8，`planning.fanout.geometry`，issue 75；例外 2026-12-03，issue 128）：正交相邻的两个同网络球共用它们之间那个过孔位时，两条狗骨（各长 0.4596 mm）在过孔中心相交成 90°；规格档 C 的规则 `corner_angle`（最小 134°）对过孔上相交的同层两条线照样比较（K62）。RK3568 夹具第四种情形的 132 条是 66 处拐角、每处报两次（A、B 两个顺序，K73），正好是 83 个共用过孔里两条狗骨成 90° 的 66 个；另外 17 个是对角相邻的两个球共用，成 180°，不报。焊盘中心上“井”字连线和狗骨成 45° 不报。用户 2026-12-02 定：不算违例，开例外，不取消共用过孔。怎么写的：规则的条件只看拐角的两条线（K73），按线的属性（网络类、线宽、方向、在不在规则区）写的条件分不出交点上有没有过孔，实测把和狗骨每项都一样、只是交点没有过孔的两条线也放过了；所以 `planning.fanout.draw` 把每个共用过孔的狗骨放进一个 KiCad 组（`fanout_shared_via_<位号>_<球>_<球>`，和铜一起写、下次一起删，`core.boardtext strip` 也一起删），规格档 C 的规则文件在 `corner_angle` 之后加 `(rule "corner_shared_via" (condition "A.memberOfGroup('fanout_shared_via*') && B.memberOfGroup('fanout_shared_via*')") (constraint track_angle (min 89)))`：两条都在这种组里才放过，最低放到 89°（同 134 的理由），更尖的照报（报的是 `corner_shared_via`）。`planning.fanout.check` 查每个这种组正好是一个共用过孔的狗骨（只有线、至少两条、过孔的网络、从过孔中心到共用它的球的焊盘），不是就失败（`exception`），并列出狗骨没成组的共用过孔。改后第四种情形的 DRC 没有 `track_angle`；去掉这条规则再跑，132 条、66 处，逐处和 `fan_geom.json` 里两条狗骨成 90° 的共用过孔对上网络、层和位置（基准 `tests/fanout_geom`）。照报的反例（基准 `tests/shared_via_angle`，模板用例 k05–k07）：规则区里和狗骨一样但交点没有过孔的两条线、不共用的过孔上狗骨和另一条线成 90°、共用过孔上第三条线和狗骨成 90°。走线文件之后接管这个网络、重画了狗骨的，新线不在组里，夹角照报；规则文件写在这条规则之前的板子（H743 板、演示板）没有这条，`make_project` 列为缺的规则名。
- **K69 两个球之间的连线和下一个球的狗骨在那个球的焊盘中心首尾相接，按铜走会一路走到别人的过孔**（2026-12-02，`planning.fanout.check`，issue 75）：扇出检查原来从焊盘沿走线找“自己的过孔”，说明里写“碰到另一个焊盘就停”，实现只在走到焊盘这个对象时停；“井”字连线的端点正好是邻球狗骨的起点，线接线，绕过了焊盘。画了连线的板子上，没共用过孔的第一种情形被报成 139 处共用，没打孔的电源球也会被判成有过孔。现在线和线、线和过孔的接点落在同网络别的焊盘里时不再往下走；改后四种情形报 0 / 84 / 89 / 83 处，和分配步一致。读板子按铜连通分“谁的铜”的工具都要这样处理。
- **K70 分配步的通道计数看不见格内的折线**（2026-12-02，`planning.fanout.geometry`，issue 75）：容量只数“两个障碍之间过几根线”。0.65 mm 球距、焊盘 0.30、线和间距 0.09 时，同一格里一根从焊盘斜出的线和一根绕对角焊盘拐弯的线放不下：格对角线到焊盘中心 0.4596，要 0.15 + 0.09 + 0.09 + 0.09 + 0.045 = 0.465，差 0.005。RK3568 夹具的四种情形里，这样让位或被换道挤开的出线每种有 21–32 根（三层合计）。几何步的做法：斜出的那根先在自己的焊盘或过孔里沿格边走 0.1 mm（最短线段）再斜出，让出 0.07；让到自己焊盘半径还不够的，列成“格内的折线排不开”，退出 1，用钉住项改。同样，两个过孔之间的线换道（旁边并进来一根）时 45° 段要离过孔够远，也按这个算。顺带一条：一个障碍缺位的通道里两根线，靠障碍的那根放在通道中线上（另一根在外侧），这样它接着穿只容一根的通道时不用挪 0.005–0.04 mm（挪这么一点会出短于 0.1 的线段）。
- **K71 一对差分线在球阵拐角会从两条边出去**（2026-12-02，`planning.fanout.assign`，issue 75）：分配的模型只保证一对同层；每层的线是按线组合在一起的流，不知道谁和谁成对。96 球 DDR3 颗粒的 `DDR_CK`（J7、K7，在一块 3 × 16 球的角上）一根从东边、一根从南边出，扇出检查判“差分对不同出”。现在每层排完路径后看每一对的两个出口有没有共同的边，没有的给这一对单独一股流（两根线、只选一条边）重排这一层，直到没有分开的对；RK3568 的 49 对原本就同边，不受影响。相邻通道和过孔对称没有保证：几何步只报每对线头是否相邻（RK3568 第四种情形 44 / 49 相邻），不相邻的列出。
- **K72 重任务锁被占时 `regress` 和构建入口原来直接退出，退出码 1 和“有基准失败”一样**（2026-12-02，`core.heavy`、`regress`、`build`，issue 124）：并行的子任务只好各写重试循环，退出还可能被读成“跑过了”。现在默认排队：等 `heavy.WAIT`（3600 秒，`PCB_HEAVY_WAIT` 可改，和 `run()` 同一个值），一开始和之后每 `heavy.TELL`（60 秒）在 stderr 打一行 `waiting for the heavy lock (已等 / 上限 s): 任务名 (pid 进程号, since 时刻)`，锁放开就接着跑；到上限仍没拿到，最后一行 `no heavy lock after N s: ...; nothing ran (exit 75)`，退出 75（`heavy.BUSY`，什么都没跑，过会儿再来），和 1（有基准失败）、2（参数或数据不对）分开。`--no-wait` 立刻放弃，也是 75。持锁进程已经不在了的陈旧锁照旧直接接手，不等。子任务不要再自己写重试循环；看到 75 不是跑过了，也不是失败了。基准 `tests/lock_wait` 用自己的锁文件（`PCB_HEAVY_LOCK`，只给基准用），不碰全机的锁。
- **K73 `track_angle` 规则的条件里，A 和 B 是拐角上的两条线，两个顺序都试**（2026-12-03，KiCad 10.0.8，issue 128；源码 `pcbnew/drc/drc_test_provider_track_angle.cpp`，在一块小板上逐条实测）：DRC 对每条直线找同网络相连的直线（过孔、圆弧不参与），两段的交点上有同层焊盘就跳过，否则按 `EvalRules(TRACK_ANGLE_CONSTRAINT, 这条线, 那条线, 层)` 取规则，所以每处拐角从两条线各报一次。条件只写 `A.memberOfGroup('x*')` 时，两条线有一条在组里就放过（共用过孔上第三条线和成组的狗骨成 90°，两次报告都没了），可见条件也按 B、A 对调再试一次；要两条都在组里得写 `A.… && B.…`。条件里看不到交点上有什么（过孔既不是 A 也不是 B）；线没有长度属性（有 `Width`、`Start_X` / `Start_Y` / `End_X` / `End_Y` 等）；写成 `abs(A.Start_X - A.End_X) == 0.325mm` 的条件不报错，也什么都不匹配（文件照样加载，没分清是 `abs` 还是写法不认）。`memberOfGroup` 认通配符。板文件里组的成员 uuid 找不到时 pcbnew 照常读入，跳过那个成员，成员全没了的组留下（空的）。`rules.drc_probe.corners` 按两条线的 uuid 在板文件里找它们的公共端点，给出每处拐角的网络、层和位置（JSON 报告里没有标记的位置，只有两条线的起点）。
- **K74 工具按条件文本猜规则的含义会猜错：区外规则被当成区内值，`'B.Cu'` 被当成 B 侧**（2026-12-03，issue 132，RK3568 验证板的规则文件，分支 `probe/rk3568-tools`）：`busroute.profile`（`cfg.rules()`）原来只看条件里有没有 `intersectsArea` / `enclosedByArea` 这几个字，板子自己写的区外规则 `ddr3_via_clearance`（`... && !A.intersectsArea('BGA_SOC') && ...`，0.15）排在区内规则后面，就被读成区内间距，`clr_area` 0.15，应是 `bga_clearance` 的 0.09；同样，最后一条条件里有 `enclosedByArea` 且线宽上下限相等的规则会被当成区内线宽（区外按层的线宽规则用 `!(A.enclosedByArea(..) || ..)` 写时就是这样），`A.Type != 'Via'` 也算过孔规则，`A.Pad_Type != 'Through-hole'` 也算通孔规则。`rules.dru_match` 用正则 `\bB\.` 判“这一句有没有 B”，引号里的层名 `'B.Cu'` 也算，于是 `(A.Layer == 'F.Cu' || A.Layer == 'B.Cu')` 一句被当成 B 的子句从探针里去掉，报 “A side only”，层的那一半没被证明。现在两处都按条件的结构读（`rules.condition`：解析成表达式树）：区内 = 不管别的项怎样，总有一个区函数必须为真；区外 = 条件里每个区函数都必须为假（`!A.f(..) && !A.f(..)`、`!(A.f(..) || ..)`）；两样都不是（`A.intersectsArea(..) || A.NetClass == 'PWR'`、区函数放在比较里、不认识的 `*Area` 函数、同一层括号里 `&&` 和 `||` 混写）时，这条规则若设线宽、间距或过孔，`cfg.rules()` 报错并点名，不替它选边。KiCad 里 `&&` 和 `||` 谁先算没有实测，所以不加括号的混写不按任何一种优先级猜；规则文件里混写时都加括号。B 只认引号外的 `B.属性`。基准 `tests/rule_reading`（纯 Python）、`tests/drc_tools`（D1 在 B.Cu，`A.Layer == 'B.Cu'` 的规则探针命中 1 条，以前去掉层条件命中 4 条）。
- **K75 每个规则区各自的区内值：按组写成各自的规则，组与组互不覆盖，后面的规则照样优先**（2026-12-03，KiCad 10.0.8，issue 130）：区内值原来一块板只有一套（规则读取只认一套，`fan.toml` 只好按 BGA 覆盖）。现在 `place.toml [rule_areas]` 的区可带 `width = [最小, 最大]`、`via`、`clearance`，`make_project` 把取值相同的区并成一组，模板的四条区内规则每组各写一条（第一组原名，其后 `_g2`、`_g3`……），条件只写本组的区名，逐条排（`bga_width`、`bga_width_g2`、…、`bga_clearance_g3`），整段仍在 `xtal_width` 之前。基准板上实测（`tests/area_values`，三个区三组）：线、过孔、两线间距整个在某个区里时，只有本组的规则报（报的规则名带本组后缀，别组的同类规则不插手）；`xtal_width`、PWR 不受区内线宽限制、`corner_shared_via` 在后面的组里照样生效；24 条规则都匹配到对象、都被触发。没测的：同时碰到两组区的对象（两个区挨着），按“后写的规则优先”应取后一组，工具（`busroute.checks`、`planning.check`）取两区中较大的间距。读规则时区内线宽不再要求上下限相等（`bga_width_inside` 可以是 0.09–0.1016），条件只对一个网络类或网络成立的规则不算区内线宽。另外：读板子文件里规则区的文本解析器（`busroute.profile.area_rects`）第一次只读到隔一个的区——正则把上一个区的结尾换行吃掉了，下一个区开头的 `\n\t(zone` 就匹配不上；结尾改成向前看后三个区都读到。
- **K76 焊盘的 pad-to-die 长度在文件里是 `(die_length <mm>)`，DRC 的 `length` 和 `core.netlength` 都把它算进去**（2026-12-03，KiCad 10.0.8，issue 136）：用 pcbnew 给三个焊盘 `SetPadToDieLength`（6.5096、1.2345678、0）后存封装（`FootprintSave`）和板（`SaveBoard`）实测：两种文件里都是焊盘下单独一行 `(die_length 6.5096)`，在 `(layers ...)` 之后、`(uuid ...)` 之前；单位 mm，值是 pcbnew 里的整数 nm（`FromMM(1.2345678)` 得 1234567，存成 `1.234567`），去掉末尾的零；长度为 0 的焊盘不写这一行；存出的文件是 CRLF 换行。KiCad 读焊盘时子项的顺序不要紧。`schematic.pad_to_die` 照这个写法按文本写（在 `(uuid` 前插一行；一行写完的焊盘写在行内），写进 KiCad 自己存的封装时和 KiCad 存出的逐字节相同。计入长度：基准 `tests/pad_to_die` 把写好的封装用 `FootprintLoad` 放到板上（pcbnew 读回的每个焊盘的值和表一致），两根 10.0 mm 的直线，一根从带 1.2 的球出发：DRC 的 `length`（每个网络一条探针规则）量出 11.2 和 10.0，`core.netlength`（`Board.net_length`）同样 11.2 / 10.0、`die` 1.2 / 0；和 `research/kicad-length-rules` 那次实测（[wiki](wiki/kicad-rules-drc.md) 的 E01）一致。顺带：`pcbnew.FootprintSave(<新建的空 .pretty>, fp)` 报 `'NoneType' object has no attribute 'FootprintSave'`（按文件夹里的内容猜插件，空文件夹猜不出），改用 `pcbnew.PCB_IO_MGR.FindPlugin(pcbnew.PCB_IO_MGR.KICAD_SEXP).FootprintSave(...)`。
- **K77 板子自己的封装要放在 fp-lib-table 指的文件夹里，放别处 KiCad 和 `net2pcb` 都找不到**（2026-12-03，issue 136，分支 `probe/rk3568-tools` 的 RK3568 验证板，只读）：`fp-lib-table` 由 `project.make_project` 写，指 `${KIPRJMOD}/<[board] lib>.pretty`（板目录下，`make_project` 每次建这个文件夹并只写 `[[footprints.derived]]` 派生的封装，别的文件不动）；`schematic.net2pcb` 也只从 `<板目录>/<lib>.pretty` 找 `<lib>:` 的封装，找不到就退回 KiCad 自带库。那块板把 636 球的封装放在 `lib/rk3568_ddr3_core.pretty/`，所以 `<lib>.pretty` 是空的：到 `pcb-update` 时会停在“footprint rk3568_ddr3_core:BGA-636... not found”，写进那份副本的 pad-to-die 也到不了板上。不是工具的错，是数据放错了地方；但工具链没有说清楚“自己画的封装放哪”，`build init --from` 还把 `*.pretty` 当生成物不复制（`build.py` 的 `GENERATED`）。现在 `schematic.table_symbol` 按 KiCad 的找法（板的 fp-lib-table，没有时 `<lib>.pretty`，再没有时自带库）找封装，找不到就停下并说出它去哪找的；`schematic.pad_to_die` 在给的封装文件不是 KiCad 会为这块板加载的那个时打一行 `note:`。
- **K78 PWR_FLAG 要放在它的网络有别的引脚的那一页**（2026-12-03，KiCad 10.0.8，issue 136，`tests/table_symbol` 的夹具）：多单元器件的地单元被 `Sheet.table_part` 排到第二页 `main_2`，`GND` 的 PWR_FLAG（`sh.flag`）画在第一页 `main`：第一页上 `GND` 只有这个旗和它的电源符号，ERC 报一条 `pin_not_connected`（“Symbol #FLG008 Pin 1 [Power output]”），尽管电源符号跨页把网络连在一起、网表里是同一个 `GND`；同一页上 `+3V3`、`+1V8` 的旗（这两条轨的引脚在这一页）不报。旗改到第二页（`sh.more[0].flag("GND", ...)`）后 ERC 0 条。所以分页的器件，每条轨的旗放在有这条轨引脚的那一页。
- **K79 核心块搬板时三处会悄悄带上板子坐标或板名**（2026-12-03，issue 71，#60 决议 5–7）：(1) 扇出的两个产物（`fan_assign.json`、`fan_geom.json`）里每颗 BGA 的 `centre` 原来记的是几何文件（`bga_dump` 的 `geo.json`）的坐标，即本板的局部坐标，块原点一变产物就变字节，`core/` 就不再和验证板的逐字节相同；`read` / `draw` 也是从产物或从板上取中心。现在 `fan.toml` 在 `core/` 时产物写在它旁边、中心记成块坐标（局部坐标减 `[core] origin`），`draw` 和 `read` 按块原点加回去，板上 BGA 不在那里就拒绝（以前照着板上的位置画）。(2) “球区间距”是球心到球心：#34 的 7.5 mm 由 SoC 外圈球心 8.775、颗粒外圈球心 3.2 和颗粒中心 −19.475 算出（19.475 − 3.2 − 8.775 = 7.5），不是 `place_check` 一直列的“ball field”（焊盘铜到焊盘铜，同一摆法少两颗焊盘的半径）。`gap_from = "balls"` 按球心算；`place_check` 两种都列，判声明的那一种。(3) `build init --from` 会把板名换进所有文本数据文件，`core/` 里提到板名的注释也会被改；现在 `core/` 原样拷贝。另：busroute 用块原点读板时焊盘中心是 `ToMM(nm) − 原点` 的浮点数（5.299999999999997），靠 `routes._on_grid` 的 10 nm 吸附对上网格，块坐标里的点要在 0.1 µm 网格上。基准 `tests/core_block`。
