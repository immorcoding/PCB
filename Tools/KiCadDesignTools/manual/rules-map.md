# 规则对照：docs/shape 的每条规则由哪个工具覆盖

什么时候读这页：想知道某条规则（RUL-、LAY-、PWR-、RTE-、FIN-、PROC-）有没有工具查、查到什么程度，或改了工具要更新覆盖状态。

`docs/shape/` 的每条规则（2026-11-24 的各区域文件）对哪个工具、覆盖到什么程度。状态：**覆盖**（工具做了规则要的可算部分）、**部分**、**未覆盖**（没有工具；做法类、交流类的规则大多如此，不一定要有工具）、**不一致**（工具做的和规则说的相反）。规则正文点着已经不存在的路径时（RUL-2、PWR-6、RTE-8、PROC-15）在说明里注明，状态按工具算。规则里的数值在 `docs/rule-profiles/C-bga-065.md` 的“布局和走线的取值”和板子的 DESIGN.md，工具从哪里读见 [values.md](values.md)。

| 规则 | 工具 | 状态 | 说明 |
|---|---|---|---|
| RUL-1 从模板起；规则值只写在规则文档和规则文件 | `project.make_project`、`templates/C-bga-065/`、`project.spec_check` | 不一致 | 从模板起已覆盖；“别处不重复”和 DESIGN.md 的“本板取值”表、走线文件的 `TUNING` / `VIA_LIMIT`、`length_groups.json` 冲突（同一个数几处都有，由 `spec_check` 对着查），收件箱已记。工具代码里没有规则数值的副本：`escape_check`、`bga_power`、`power_ties`、`bga_grid` / `bga_fan`、`tune_sites` 从板子的 `.kicad_pro` / `.kicad_dru` 读（`cfg.rules()`；规则区外取最窄的网络类），平面的铺铜间距和最小宽度从 `copper.sketch` 读；没有另建规格档数据文件（规格档的这些数已经在模板生成的工程文件和规则文件里，再写一份就是副本） |
| RUL-11 方案阶段选规格档 | `board.toml [board] profile`、`spec_check` | 部分 | 选档是人定的；`spec_check` 按所选档的表查 DESIGN.md |
| RUL-12 BGA 按球距列计算表 | — | 未覆盖 | 计算表在规格档里手写；没有按焊盘和规则算余量的工具 |
| RUL-2 金丝雀、每条规则匹配到对象、基准板、改规则后跑回归 | `rules.dru_canary`、`rules.dru_match`、`rules.fixture`、`regress`；驱动的 `rules`、`checks` | 覆盖 | 正文点的 `scripts/dru_canary.py` 已不存在（收件箱已有改路径的提议） |
| RUL-3 按叠层算阻抗，用户在板厂计算器上核 | `rules.impedance` | 部分 | 叠层从 `data/stackups/<名>.toml` 读（含板厂计算器的铜厚、阻焊和蚀刻参数），层用途从 `board.toml` 的 `[layers] roles` 读，自己找每个信号层上下最近的平面，输出每层延时（ps/mm）；板厂计算器那一半是人做 |
| RUL-4 改 `.kicad_pro` 后在用户关 KiCad 后读回核对 | `core.heavy.kicad_lock`、驱动 | 部分 | 有锁文件就不写；“关掉之后读回核对”没有工具 |
| RUL-5 例外先问用户 | — | 未覆盖 | 交流类 |
| RUL-6 ERC 干净、网表逐网络核对、大芯片引脚对官方表 | `schematic.build`、`schematic.check`、`schematic.erc_gate` | 覆盖 | 意图对网表、`[schematic.pin_table]`、`[schematic.swap]`；ERC 关口（issue 205）：没有名单要求 0 条，有 `[schematic] erc_expected` 时和名单逐条一致；单引脚网络对 `[schematic] single_pin_nets` |
| RUL-7 连接器引脚分配对照布局草图 | `placement.layout_probe`（LCD 扇出） | 部分 | 只量直连线穿过哪些器件；引脚分配本身不算 |
| RUL-9 kicad-happy 原理图审查 | 驱动的 `sch`（`[schematic] review`） | 部分 | 自动跑分析脚本并计数；甄别是人做 |
| RUL-10 引脚和参数对规格书 PDF 核对 | — | 未覆盖 | 读规格书是子任务的事（`pdftotext`、`pdftoppm`） |
| RUL-8 文字不带换行、符号在 1.27 网格 | `schematic.kisch`（`text()` 转义）、`schematic.sheet`（网格单位） | 覆盖 | |
| LAY-2 去耦距离、出线通道、电源能否连成一块 | `placement.place_check`、`placement.escape_check`、`planning.fanout.check`、`copper.cu_sketch`、`copper.copper_table`、`copper.supply_check` | 覆盖 | 第三项跨层判（#52 的信号）：`copper.supply_check` 读填充后的板子，每个电源球经各层铜和过孔到板边的最窄切口，报几段（独立的路）、多宽（issue 78；失败线未定，只列出）；距离上限从 `board.toml [layout] decap_limit` 读；`escape_check` 的层、地网络、原点和线宽 / 间距 / 过孔 从板目录读（层用途、`[power] ground`、`cfg.rules()`）；`escape_check` 出线只按单个引脚判，没有容量，遇到 BGA 注明“容量不在此判”；BGA 的出线和通道容量由 `planning.fanout.check` 读板子判（issue 73，走线一步） |
| LAY-3 交审查前试走四类网络 | `placement.layout_probe`、`probes/routes_probe_*.py`（busroute 试走） | 部分 | `layout_probe` 量距离和直线，真正的试走要另写走线文件；以太网差分对这类没在探针里 |
| LAY-9 布局验收跑 kicad-happy `emc` | — | 未覆盖 | 驱动不跑 `emc` |
| LAY-6 封装禁布区和板边开槽 | `placement.place_check`（keepout、edge） | 覆盖 | |
| LAY-1 先画铜皮草图，器件围着摆 | `copper.cu_sketch check`、`views.sketch_view`、驱动的 `layout`（草图检查） | 部分 | 先后顺序是做法；工具只查草图本身 |
| LAY-4 阵列间隔够过一根线、大电容间放得下过孔 | `placement.place_check`（spacing，驱动传 `--rules`） | 覆盖 | 同一面相邻器件焊盘间的铜到铜间距小于一根线（线宽 + 2 × 间距，规则区内用区内值，区外用最窄的网络类）或大电容（`[layout] big_cap_min`，演示板 "0805"）旁小于一个过孔（过孔直径 + 2 × 间距）的对数；对着的焊盘同网络的、BGA 背面去耦区里的另列不计；只报数，不拦布局一步。H743 的 `board.toml` 没有 `big_cap_min`（板文件和数据都不动），那里只查线 |
| LAY-5 背面不压顶面焊盘；BGA 背面小封装贴过孔 | `place_check`（under、`--allow-under`）、`copper.bga_power`、`planning.bga_fan`、`copper_table`（短线长度） | 覆盖 | 封装大小（0402）不由工具查；背面短线上限、电容自己的地过孔距离（0.7 / 1.0）在 `board.toml [power.bga]`（`stub_max`、`gnd_via_max`；`copper_table` 也读后者），还没有规则说它们归规格档（收件箱已记） |
| LAY-7 焊盘坐标从板文件读 | 全部读板的工具（`planning.bga_dump`、`views.place_view dump`）；`gap_from = "balls"` 的球区：`placement.place` 从板上的封装读，`views.sketch_view` 从板文件指名的封装文件读，转向和翻面同一处（`placement.ball_field`，issue 141） | 覆盖 | |
| LAY-8 排针测试点旁留丝印位置 | `place_check`（silk） | 覆盖 | 只报，不判失败 |
| LAY-10 大动开 try 分支，两边同一张表对比 | `analysis.compare_runs`（驱动 `compare`）、`analysis.board_diff` | 部分 | 分支和选择是人做 |
| PWR-1 网络分成走线类和铜皮类，列表给用户 | `board.toml [copper.table] nets`、网络类 `PWR` 的匹配 | 部分 | 分类表是数据；确认是人做 |
| PWR-2 铜皮类不进布线器、不先拉线 | 驱动的 `copper` 一步在 `route` 之前，电源组（`routes_power*.py`）只写焊盘到铜皮的短线和过孔 | 覆盖 | |
| PWR-3 铜皮外形手工定，只用 0/45/90 | `copper.cu_sketch check` | 覆盖 | |
| PWR-4 按草图分块，不自动分割 | `copper.cu_sketch apply` | 覆盖 | 没有自动分割的工具 |
| PWR-7 草图是文本，检查通过才生成，手改后先读回 | `copper.cu_sketch check/apply/read` | 覆盖 | |
| PWR-8 电源层块间缝是草图参数，数值在规格档 | `copper.cu_sketch`（`gap`）、`spec_check` | 覆盖 | 平面层是板子层用途里的地层和电源层，个数不限；规则区内另有最小铜宽的写成草图的 `area`（区内的窄处按它查、伸进区内的铺铜区按它写；issue 77） |
| PWR-5 地：整层加外层和内层信号层铺地，禁铺区，清碎铜，每片有地过孔；地不走线 | `finishing.finish`（`pours`、`clean`、`stitch`、`pieces`）、`copper.bga_power` / `power_ties`（焊盘旁打孔）、`planning.fanout.geometry`（球区内每球的过孔和狗骨、同网络相邻球的“井”字连线） | 覆盖 | “井”字连线只画一种宽度（`fan.toml` 的 `tie`），离异网络的铜不到间距的那一条不画并列出；“线宽按两侧过孔的网络取”没有做成两种宽度 |
| PWR-6 连没连上以 KiCad 填充为准；`pour_islands` 补孔 | 驱动（`kicad-cli ... --refill-zones`）、`copper.pour_islands`、`copper.copper_table`（pcbnew 连通） | 覆盖 | 正文点的 `scripts/pour_islands.py` 已不存在（收件箱已有提议） |
| PWR-9 铺铜焊盘连接沿用规则文件；插件焊盘整个包住 | `copper.cu_sketch check`（th-pad，`th_margin`） | 覆盖 | `th_margin` 0.3 是工具作者定的草图参数默认值（信号已记） |
| RTE-5 约定量化进 DESIGN.md；过孔数上限只给有时序要求的线；换参考面配地过孔；平面槽不设上限 | `busroute`（`VIA_LIMIT`、换层地过孔、换层过孔阵的槽）、`analysis.route_table`、`copper.plane_slots`、`planning.bga_fan` | 覆盖 | 过孔上限和地过孔覆盖；槽长各处只报不判（`slot_mark` / `slot_list` / `report`；`busroute` 的 `metrics.json` 里 `slots`）。两处上限可选、缺省不限：`busroute` 换层过孔阵的 `SLOT` 检查（`Profile.slot_max` 缺省 `None`，走线文件 `PROFILE` 设了才查），`planning.bga_fan` 的 `bga_block.toml [block] slot_max`（不写就不加槽的约束）；H743 的 3.0 留着只为复现 2026-11-23 的 `bga_fan.json`（文件里注明），`planning.bga_plan`（try/fanout-first 的模型）仍要一个值 |
| RTE-6 走完第一个区域就给局部图 | `busroute` 的图、`views.*` | 部分 | 出图有；什么时候给是做法 |
| RTE-1 线序当迭代问题，位置、转向、出线层、可交换位当变量 | `placement.place --rot`、`busroute --sketch`、`planning.bga_plan` | 部分 | 线序分配脚本 `line_order.py` 已删（T1 搁置），换位要手写进 `swap.csv` 和走线文件 |
| RTE-2 按量预留补线空间、公式、块两头直线、长度窗口规则、长度表每次构建 | `busroute.tune`（`--tuning-budget`）、`routing.tune_sites`、`planning.*`、`rules.len_rules`、`route_table` | 覆盖 | `tune_sites` 的块两头直线、间距、摆幅、腿距、余量、各字节组的 spread 和地址窗口 读总线走线文件的 `TUNING`（和 busroute 补线的目标一致），最短直线读 `[route.table] straight` |
| RTE-7 圆弧蛇形、半径为腿距一半、按类别的腿距和摆幅、单侧、块内等高、不留矮尾弯 | `busroute.tune`、`planning.serp`、`spec_check`（`TUNING` 对 DESIGN.md） | 覆盖 | 数值在走线文件 `TUNING`；每一项都必填（`busroute.tune` 缺项报错） |
| RTE-15 按时序窗口等长，时钟也补，超窗列出 | `busroute.tune`（`ref` 组先补基准）、`busroute.metrics`、`route_table` | 覆盖 | |
| RTE-13 线序草图一步定四样（BGA 出线、线序、等长区域、其余总线），合格条件算出来 | `busroute --sketch`、`routing.fan_plan`、`planning.bga_fan`、`planning.fanout.assign` / `geometry` / `draw` / `read` / `check`、`copper.bga_power`、`planning.plan` / `check` / `measure`、`placement.escape_check` | 部分 | (1) BGA 出线在板上由 `planning.fanout.check` 判（线头出规则区、电源地球有过孔、差分对同层同出、通道容量、孔到线；只在走线一步跑）；四样各有工具，没有一条命令出“一起合格”的结论；(2) 线序由确定性脚本分配没有通用工具（`line_order.py` 已删） |
| RTE-14 先算时序预算；按接口分组；数值写 DESIGN.md | `length_groups.json` + `rules.len_rules`、`spec_check` | 部分 | 时序预算本身没有工具 |
| RTE-8 DRC 未连接为 0；`track_shape` 达标 | 驱动的 DRC、`analysis.track_shape`、`route_table` | 覆盖 | 正文点的 `scripts/track_shape.py` 已不存在（收件箱已有提议） |
| RTE-9 线形清单每处看图再下结论 | `analysis.track_shape`（逐处坐标）、`views.layer_view` | 部分 | 看图是人做 |
| RTE-10 1–2 mm 短线摆件对齐走一段直线 | `copper.power_ties`（直线或一个 45° 弯）、`track_shape`（crowded） | 部分 | 器件对齐由摆位数据决定，没有专门检查 |
| RTE-11 分叉只在焊盘中心；T/Y 分叉和过孔处 90° 改掉或解释 | DRC `corner_angle`、`busroute.checks`（VIATURN 列出）、规格档 C 的例外 `corner_shared_via` 和 `planning.fanout.draw` / `check` 的 `fanout_shared_via*` 组 | 部分 | 只列出，不判失败；共用过孔处两条狗骨成 90°（用户 2026-12-02 定不算违例）由例外放行，只认扇出工具成组的狗骨，组不在共用过孔上时扇出检查判失败（issue 128，K68） |
| RTE-3 局部电路逐根写坐标 | `busroute`（`routes_local*.py` 写坐标） | 覆盖 | |
| RTE-4 默认不用自动布线器；扇出、总线、零散线都由脚本 | `busroute`、`routing.fan_plan`、`planning.bga_fan`、`planning.fanout.assign` / `geometry` / `draw`；例外 `third_party.*` | 覆盖 | 新扇出：分配由求解器给，几何由确定性代码画，产物入库、不手改，走线一步重画比对 |
| RTE-12 手改之后受影响的自动走线重跑 | 驱动的 `route`（剥掉全部组再按顺序重建）、`core.boardtext strip/orphans` | 覆盖 | |
| RTE-20 整齐度自查（试行）：看图按清单查；线距波动、线带宽度一致性、占地面积比只列出 | `busroute.band_metrics`（`busroute.metrics` 的 `[线带]`，每个线束每层一行；`compare_runs` 的试行项）、`views.layer_view` | 部分 | 看图八条是走线子任务做；三项指标只列出，不判失败；手写走线（没有 Bundle）的组没有线带行，要用命令行给线带 |
| FIN-1 位号全留或全不留，放 Fab 层 | `finishing.silk` | 覆盖 | |
| FIN-2 功能标注；3D 渲染查遮挡 | `finishing.silk`（`silk.toml` 的标注）、驱动 `finish` 的渲染、`views.finish_view` | 部分 | 遮挡是人看图 |
| FIN-3 丝印字号由 Claude 定，以板厂下限为限 | `silk.toml [sizes]` | 部分 | 没有对 `design-rules.md` 丝印下限的检查 |
| FIN-4 收尾顺序（铺地 → 地过孔 → 丝印 → 泪滴 → 渲染）；带一致性的 DRC、金丝雀、甄别 kicad-happy | 驱动的 `finish`（`finishing.finish`、`teardrops`、`dru_canary`） | 覆盖 | 顺序一致；kicad-happy 在收尾不重跑，甄别是人做 |
| PROC-1 阶段顺序 | 驱动的步骤 | 部分 | 驱动的 `layout` 一步先按 `place.toml` 摆全部器件、再在副本上建线序草图；“草图在摆其余器件之前”只在设计过程里成立，重建时没有单独的草图一步 |
| PROC-2 每阶段可算的完成标准，不达标不进下一步 | 各步的表和退出码、`spec_check`（layout 前） | 部分 | 驱动不拿上一步的结论挡下一步（`spec_check` 除外） |
| PROC-3 两轮无改善就停；轮数上限 | `route_table`（`ROUND`）、`compare_runs` | 部分 | 上限的式子没有工具算 |
| PROC-7 先做小一档 | — | 未覆盖 | 做法类（演示板是工具的小一档） |
| PROC-8 DESIGN.md 定稿，数据另存，可算判据 | `project.spec_check`、`templates/demo_board/DESIGN.md` | 部分 | 判据逐条报是人做；本板取值表的“待定：阶段 N”由 `spec_check` 列出，没写阶段的、`--stage` 到期仍待定的不通过（issue 131）；只查这张表，别节的待定格子不查 |
| PROC-9 阶段之间交用户审查 | — | 未覆盖 | 交流类 |
| PROC-10 守不住当场说 | — | 未覆盖 | 交流类 |
| PROC-11 交付附审查清单 | `views.publish`（图） | 部分 | 清单手写 |
| PROC-12 提交前核对走线数和未连接数 | `route_table`、`finish` 的 DRC 报告 | 部分 | 没有提交前自动核对 |
| PROC-13 改脚本不改文件；手改后先问 | 板目录只放数据、`core.uuids`、写板前查锁文件 | 部分 | 没有手改检测（backlog T10） |
| PROC-14 图片只定性；数从文件算 | `views.*` 只出图，数都在表里 | 部分 | 甄别和抽查是人做 |
| PROC-4 每步一张指标表，两次构建对比，变差的标出来先解释 | `copper_table`、`route_table`、`place_check`、`compare_runs` | 覆盖 | 布局、铜皮、走线各一张表；`compare_runs` 给有方向的项（未连接、DRC 按类、`track_shape`、有上限的组每根的过孔、等长组的 spread、去耦超限、没有过孔的铺铜碎片、没匹配的规则：越少越好；布出的网络、能出线的球：越多越好；长度这类测量值没有方向）标“变差”，列在最前，有就退出 1 |
| PROC-5 写新工具前先调研 | — | 未覆盖 | 做法类 |
| PROC-6 全量 ≤ 10 分钟、快速 ≤ 1 分钟；一次一个重进程 | 驱动（分步、计时、`core.heavy` 的锁和低优先级）、`busroute --fast` | 部分 | 重进程的限数（`core.heavy`，现为全机 3 个）已覆盖；H743 的全量（`all`）超过 10 分钟（2026-11-24 的 `route` 一步 691 s，`finish` 约 500 s），工具只报时间 |
| PROC-15 原型转正重写、配基准、一条命令回归 | `Tools/KiCadDesignTools/`、`tests/`、`regress` | 覆盖 | 正文还写 `scripts/`（收件箱已有提议）；`plane_slots`、`copper_table`（通用部分）、`finishing.pour` 的回流报告和 `finishing.stitch` 的过孔位由 `tests/copper_planes` 覆盖；`planning.bga_*`、`power_ties`、`layout_probe`、`tune_sites`、`finishing.*` 的其余部分、`views.*` 仍没有自己的基准（清单在 [docs/tools-skills-backlog.md](../../../docs/tools-skills-backlog.md) 的 T12；`finishing.*` 和多数步骤由 `regress --board demo` 整板覆盖） |

合计（65 条）：覆盖 26、部分 28、未覆盖 9（RUL-12、RUL-5、RUL-10、LAY-9、LAY-4、PROC-7、PROC-9、PROC-10、PROC-5）、不一致 2（RUL-1、RTE-5）。
