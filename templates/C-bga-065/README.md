# 规格档 C 的工程模板（0.65 mm 球距 BGA，六层）

规格档 C（[docs/rule-profiles/C-bga-065.md](../../docs/rule-profiles/C-bga-065.md)）的起点文件，相当于 AD 里的工程模板加一份导入好的 `.RUL`。新板在 `board.toml` 里写 `[board] template = "C-bga-065"`，就从这里起（RUL-1）。2026-11-24 从 H743 板（`stm32h743_sdram/`，本档第一块板）提出来：那块板原来从 `templates/common/` 起，C 档的数值写在它的 `board.toml` 里。

| 文件 | 内容 | `make_project` 怎么用 |
|---|---|---|
| `C-bga-065.kicad_pro` | 本档的板级下限（规则区内的值：线 0.09、间距 0.09、过孔 0.30 / 0.15、焊环 0.075；孔到铜 0.2；按层高算长度打开）、线宽表、过孔表，三个网络类 Default（0.2032，过孔 0.45 / 0.2）、PWR（0.3048，0.6 / 0.3）、XTAL（0.254），PWR 和 XTAL 的按名匹配；其余照 `templates/common/` | 每次都从它重新生成板子的 `.kicad_pro`：再加上 `board.toml` 的总线网络类、差分对、网络类匹配；`[project.floors]`、`track_widths`、`via_dimensions`、同名网络类只在这块板和本档不同时才写 |
| `C-bga-065.kicad_dru` | 本档不分板的 17 条规则：线宽（通用、PWR、晶振）、BGA 规则区的线宽 / 间距 / 小过孔、孔、插件孔间距、拐角和它的两个例外 `corner_shared_via`（共用过孔的两条狗骨在过孔上成 90° 不报；2026-12-03 加，issue 128；只认 `planning.fanout.draw` 放进 `fanout_shared_via*` 组的狗骨）和 `corner_lattice`（`mesh = "lattice"` 的格网在格点上的交叉和拐角，到 44° 为止不报；2026-12-05 加，issue 179；只认 `planning.fanout.draw` 放进 `fanout_lattice*` 组的线，组里的线是不是都在格点上相接由扇出检查判）、最短线段、铺铜连接；末尾是 `len_rules` 生成段的两行标记（空）。规则区的 4 条在 `# >>> rule areas` 和 `# <<< rule areas` 两行之间，条件里写的是占位 `{A.intersectsArea}` / `{A.enclosedByArea}`，不写任何板子的区名；`#:` 开头的是模板自己的注释 | 板子还没有规则文件时复制一份，规则区那一段按板子 `place.toml [rule_areas]` 的区名展开成 `(A.intersectsArea('<区>') \|\| ...)`（没有规则区时这 4 条不写，留一行注释）；某个区在 `place.toml` 里带了自己的区内值（`width = [最小, 最大]`、`via = [外径, 孔径]`、`clearance`，issue 130）时，取值相同的区并成一组，每条规则按组各写一遍：第一组用原名，其后各组加 `_g2`、`_g3`……，没写的项用这里的值；都不写时这一段和以前逐字节相同；以后文件是板子自己的，手改，不再覆盖，只有两行标记之间那一段每次按区名重写（区名或模板变了才写）。每次检查本档规则的名字在板子的规则文件里都还在，缺的列出来（警告，板子可能有意删掉）。H743 板的规则文件不是从这里生成的（没有这两行标记，`make_project` 不改它，只列出它没写到的区名），原来的 15 条和它同名的规则逐条相同，没有 `corner_shared_via`（演示板的规则文件也没有：`make_project` 列为缺的规则名，规则基准板上 k03、k04 按 `corner_angle` 报） |
| `C-bga-065.kicad_pcb` | 六层空板：层序信号 / 地 / 信号 / 信号 / 电源 / 信号（H743 板的层用途和层名），嘉立创 JLC06161H-3313E 的叠层真值 | 新板或 `--new-pcb` 时从它生成空板：铜层表换成 `board.toml` 的 `[layers]`，叠层换成 `[board] stackup` 的；已有的板只改铜层表 |
| `rules_cases.py` | 规则基准板（`rules.fixture`，RUL-2）上这 16 条规则和 Default 类间距的用例：每条一个违反、一个遵守，另有铺铜间距和焊盘连接的实测；例外 `corner_shared_via` 另有三个必须照报的反例（k05 规则区里和狗骨一样但交点没过孔、k06 不共用的过孔、k07 共用过孔上的第三条线）；例外 `corner_lattice` 有放行的 k08（组里两条线成 90°）和照报的 k09（一条不在组里）、k10（成 30°）。不写任何板子的名字：规则区按板子 `place.toml [rule_areas]` 的区名和顺序放（第一个区放全部区内用例，其后每个区放证明规则写到了它的 w12、w13、v06；没有规则区就不放区内用例，晶振的两例放到区外）；每个区的用例按该区自己的取值和规则名算（issue 130：线宽、过孔、间距用 `make_project.area_groups` 给的值，规则名带该组的后缀），线宽有范围的区多一例最宽的线（q01），第一组以外每组的第一个区多放 q02–q08（碰边的细线、两种间距、区内 PWR 0.3、区内晶振 0.2、两种小过孔），证明该组的四条规则都生效、它们之后的 `xtal_width` 仍然优先；PWR、XTAL 类的线用 `f.class_net(<类>)`，由基准板的工程文件按它自己的匹配放进该类 | 板子的 `[board] template` 是本档时，`rules.fixture` 先放这里的用例，板子自己的 `rules_cases.py` 只写本板规则的用例（总线线宽、差分对、长度、过孔数），由这里在固定位置调用它的 `widths`、`cases`；H743 板和演示板都这样 |
| `meta/info.html` | KiCad 模板选择器里的说明 | 不用；在 KiCad 里“从模板新建”时能看到 |

不在模板里的（按板定，写进板子的 `DESIGN.md` 和数据文件）：总线网络类、差分对的线宽和间距、长度和等长规则、过孔数规则（`board.toml`、规则文件）、规则区的名字和范围（`place.toml [rule_areas]`）、例外（RUL-5）。

## 本板取值和数据源

规格档“布局和走线的取值”表里的每一项，每块板在 `DESIGN.md` 的“本板取值”表里给出值或“不适用”（样板：[templates/demo_board/DESIGN.md](../demo_board/DESIGN.md) 第 8 节）。`python -m Tools.KiCadDesignTools.project.spec_check <板目录>` 检查这张表齐不齐；“数据源”一栏写了文件的，再把 DESIGN.md 的值和文件里的值对一遍，不一致就失败。要后面的阶段才定的值写“待定：阶段 N”：`spec_check` 把它们连同等的阶段列出来，没写阶段号的不通过，`--stage N`（构建入口原样传下去）按阶段 N 做完来查，到期仍待定的不通过。构建的 layout 一步先跑它，退出 1 就停。`DESIGN.md` 早于这张表的板（H743）在 `board.toml` 写 `[board] spec_table = false`，只警告。

同一个数在 DESIGN.md 和数据文件里各有一份，只能有一个为准，另一份由 `spec_check` 对着查。原则：DESIGN.md 为准（PROC-8：文件为准，用户批的是它），数据文件是工具读的副本；规则文件管的数例外，以规则文件为准（RUL-1：规则值写在规则文件里），DESIGN.md 那一行是抄给人看的。逐项：

| 项目 | 为准的一份 | `spec_check` 对着查的副本 | 说明 |
|---|---|---|---|
| 信号层数（各层用途） | DESIGN.md | `board.toml:layers.roles` | `make_project` 和所有工具按 `roles` 认层 |
| 小去耦到电源球的距离上限 | DESIGN.md | `board.toml:layout.decap_limit` | 驱动把它传给 `place_check --limit`（2026-11-24 起必填，代码里不再有默认值），`copper_table` 也读它 |
| BGA 背面去耦的封装 | DESIGN.md | — | 原理图页按它选封装，没有单独的数据 |
| 蛇形腿中心距（每类一行） | DESIGN.md | 走线文件 `TUNING.pitch`（`default` 是数据线，按网络名的是时钟） | busroute 的蛇形按 `TUNING` 画 |
| 蛇形起始摆幅 | DESIGN.md | 走线文件 `TUNING.amp` | |
| 蛇形块两头的直线 | DESIGN.md | 走线文件 `TUNING.keep` | |
| 数据线组内等长（每组一行） | 规则文件 `<组>.skew.max` | DESIGN.md | 规则 `sdram_lane0` 一类；走线文件 `TUNING` 里的 `spread` 是排线目标，不是容差，不比 |
| 地址命令对时钟 | `length_groups.json` 的窗口 `lo` / `hi` | DESIGN.md；走线文件 `TUNING.groups.addr.hi` | `len_rules` 按 `length_groups.json` 生成规则文件里的窗口规则 |
| 过孔数上限：哪些线 | 规则文件（`sdram_via_max` 的条件） | — | 文字，不比 |
| 过孔数上限：个数 | 规则文件 `sdram_via_max.via_count.max` | DESIGN.md；走线文件 `VIA_LIMIT` | |
| 电源层块间的缝 | DESIGN.md | `copper.sketch:gap` | `cu_sketch` 按草图的参数生成铺铜区 |
| 外层铺铜最小铜宽 | DESIGN.md | `copper.sketch` 铺地区的 `minwidth`（和局部铜皮的默认 `minwidth`） | |
| 平面上过孔避让连成的槽 | DESIGN.md | — | “不设上限”；`[copper.slots] report`、`[route.table] slot_mark` / `slot_list` 只是列出的门槛，不是上限；`busroute` 换层过孔阵的 `SLOT` 检查和离线规划器 `planning.bga_fan` 2026-11-24 起缺省不限、只报槽长，板子要上限时才写（走线文件的 `PROFILE = {"slot_max": ...}`、`bga_block.toml [block] slot_max`） |
| 铺地里不带焊盘的小片，面积阈值 | DESIGN.md | `board.toml:finish.pour.island_min` | 收尾一步的 `finishing.pour` 按它删小片（KiCad 的孤岛面积） |
| 算作大电容的封装门槛（旁边要留一个过孔的位置） | DESIGN.md | `board.toml:layout.big_cap_min` | `placement.place_check` 的间隔检查（LAY-4）按它判哪一对要留过孔的位置 |

改值的顺序：先改为准的一份（DESIGN.md 里的值先问用户），再改副本，`spec_check` 通过才算改完。
