# BGA 扇出求解器使用说明

本文件每次用求解器都先读：前提、词表、管什么、流程、准备数据、命令、参考设置、现象 → 键、怎么看结果、求解之后推荐做的事、运行注意。每一项板子数据**怎么定**在 [GUIDE-data.md](GUIDE-data.md)（新板子第一次准备数据时从头读一遍，第 2 节的流程在每一步指到它的小节）；键的说明在 [GUIDE-keys.md](GUIDE-keys.md)（改键、排查时读）；整跑的历史和数字、拆分估算的参照点、球区铜皮的试做、删掉的键、待补项在 [GUIDE-records.md](GUIDE-records.md)（估时间、换芯片、查某个数的来历时读）。

状态：定稿草案（[#242](https://github.com/immorcoding/PCB/issues/242)）。键名、缺省值、报错原文按 `integration/fanout-tools` 的 297a76d 核对过（`data.py` 的载入检查、`build.py` 的 `fanout` 一步为准；含 #259、#261、#263–#268、#270、#272、#275、#276、#278–#280、#285）；297a76d 还没合进 `main`。每个键的完整含义在 `data.py` 开头，逐项历史在 `Tools/KiCadDesignTools/README.md`，踩过的坑在 `docs/tools.md`（K 编号）。

读者是从零开始的 agent。照第 5 节的参考设置起步（新板子按第 5.1 节），按 [GUIDE-keys.md](GUIDE-keys.md#judge) 判断要改的键，出了问题查第 6 节。

<a id="premise"></a>
**前提**：BGA 扇出是新板子最早的几步之一，在任何走线之前、在 BGA 周围的器件最终摆定之前做；之后布局去迁就扇出，不是扇出迁就布局。所以：
- 扇出之前要知道的只有高优先级接口往哪个方向出：它们的对端器件（存储、晶振）将来站在 BGA 的哪一边，不要确切位置。这就是 `[[group]]` 的 `sides` 和 `peer` 写的东西。不需要：别的器件的摆位；低优先级球的对端去哪里（它们往有空的地方出）。
- 板上还没有走线组，线头的位置（规则区边外 `stub`）上也没有东西；工具不看规则区外的器件和铜，也不打算看。
- 扇出的线头是后面各走线组的起点；其余布局在扇出之后做，跟着线头走。
- 数据已经是后面阶段的板子（有 `[[route.group]]`、`place.toml` 摆了全部器件，例如演示板 `templates/demo_board`）不是这个工具服务的情形：在那样的板子上跑，规则区外的冲突（线头落在器件的焊盘上、和别的组的线交叉）是那块板的布局问题，不是扇出的。演示板复制出来（`build init <名字> --from templates/demo_board`）时板上没有铜，让它成为后面阶段的板子的是它的数据。

**仅供参考**：本指南的用时、内存数字都在一台电脑上测得（Ryzen 7 8745H、8 核，睿频关闭，重任务低优先级、每个 4 个逻辑核），换机器会变；只作量级参考，不作承诺或阈值。球数、器件数、过孔数、占比是结果，不是性能数字。整跑的数字都在 [实测记录](GUIDE-records.md#runs)。

## 0. 词表

本说明里一个概念只用一个词。

| 词 | 指什么 |
|---|---|
| 球 | BGA 的一个焊球 |
| 高优先级球 | 第 1、2 级解的球：存储接口和晶振的信号球（第 1 级），加电源的球（第 2 级：地、大电源、小电源，去耦器件接到的球，电源的反馈线）。写法：`[bga.<ref>.low]` 列出其余全部信号球（[GUIDE-data 8](GUIDE-data.md#priority)）。产物和标准输出的 `high-priority balls a / b` 只数要线头或要过孔的高优先级球（信号球、小电源、只要过孔的球），不数地和大电源的球（它们看过孔，第 7 节） |
| 低优先级球 | `[bga.<ref>.low]` 列出的信号球，第 3 级解 |
| 差分对 | `board.toml [pairs]` 声明的一对球，作为一个单元出线 |
| 平面网络 | `board.toml [power]` 的地和电源网络里没有被 `[[track]]` 点名的：地和大电源，也包括只要一个过孔的电源（如 VCAP） |
| 大电源 | `[[bga.<ref>.supply]]` 列出的平面网络，`planning.fanout.plan` 给它定块和出路 |
| 小电源 | `[[bga.<ref>.track]]` 写了 `width` 的条目的球，以线出去 |
| 线带 | 给一组小电源预留的一条路（过孔位、层、格点），`lanes.py` 铺 |
| 必保线带 | `must = true` 的小电源组的线带 |
| 尽量档线带 | 其余小电源组的线带，可以变细或放开 |
| 器件 | `[[bga.<ref>.cap]]` 列出的背面器件（电容等），扇出摆 |
| 孔位 | 过孔可以站的位置（四个球之间的中心） |
| 角孔位 | 一个球四个角上的孔位 |
| 有自己过孔的球 | 球能配到一个带着它被分配的狗骨、且不记给别的球的过孔（两球同孔只算一个；器件的多出过孔和补孔都不算）。原文 `data.OWN_TEXT`，[GUIDE-data 4](GUIDE-data.md#vias) |
| 多出过孔 | `[caps] more_vias` 加的、球自己的过孔以外的过孔，只给器件用 |
| 补孔 | 所有线画完、展宽之后给平面网络的空孔位加过孔（`[[plane]] fill`） |
| 级 | 三级求解的第 1 / 2 / 3 级（[三级各做什么](GUIDE-keys.md#levels-steps)） |
| 摆位模型 | 摆器件的整数模型（第 2 级里） |
| 退让 | 器件挡了球时撤掉或挪动器件的轮次 |
| 计数 | 只求“最多出几个球”的求解 |
| 严格计数 | 带差分对单元规则的计数 |
| 代价求解 | 球数钉住后求最少过孔、最少用贵层的求解（least）；时限内没有解时自动按 2 × 2 方块再解（[GUIDE-keys 第 5 节](GUIDE-keys.md#least-squares)） |
| 窗口 | `small_window` 一步：按区域重解尽量档小电源 |
| 0.2 占比 | 小电源在球区内宽度 ≥ 0.2 mm 的长度 ÷ 小电源在球区内的总长 |
| 求解类、速率表 | 一次求解的类名（如 `parts.count`；第 1 级加 `l1.`）；`data.NODE_RATE` 是每类的节点 / 秒，只在 `limit = "nodes"` 时用（[GUIDE-keys 第 3 节](GUIDE-keys.md#rate-table)） |
| 名义秒、墙钟秒 | `limit = "nodes"` 时预算读的虚拟钟秒数；实际经过的秒数 |
| 证明 | 求解器的上界等于解（产物和日志里的 proven） |
| 整跑 | 从 `assign` 到 `geometry` 不中断地跑完一次 |
| 重放 | 用 `PCB_FANOUT_DUMP` 存下的输入只重跑一步 |
| 副本 | 板子目录的拷贝，试参数只在副本上做 |
| 产物 | `fan_plan.toml`、`fan_assign.json` / `.txt` / `.log`、`fan_geom.json` / `.txt` |
| 进度行、跟踪行 | worker 写到 stderr 的 `[lanes HH:MM:SS] …` 行（`assign` 存进 `fan_assign.progress.log`，不入库）；`FANOUT_TRACE` 非空时多写的行 |
| 几何发现 | `geometry` 自检列出的问题条目（只管规则区内） |
| 球区、规则区 | 一颗 BGA 的规则区（`place.toml [rule_areas]`，例：RK3568 SoC 的 `BGA_SOC`）；工具只管它里面 |
| 线头 | 一根线在规则区边外 `stub` 处的终点，后面的走线从这里接 |
| 领地 | 一路大电源在一层上的 `[[bga.<ref>.block]]` 矩形的并（`fan_plan.toml`） |
| 走廊 | 规划工具为一路大电源留空的孔位（`fan_plan.toml` 的 `[[bga.<ref>.reserve]]`），让它的铜到得了球区边 |
| 垫块 | 背面器件那一层上一路大电源的小块铜（`layer` 为器件层的 `[[bga.<ref>.block]]`），画成铺铜区 `fanout-pad:<网络>` |
| 出边 | 线或大电源的铜离开球区的那一边（N / E / S / W，N 是板子的 −y） |
| 线组 | 一个 `[[group]]` 条目：同组的线同几层、同几边出 |
| 只要过孔的球 | `[[bga.<ref>.via_only]]` 点名的信号球：一个过孔，没有线头 |
| 不用的球 | `[bga.<ref>] unused` 列出的球：完全不管 |
| 厂商指南、官方板 | 芯片厂的硬件设计指南（RK3568：HDG、HS、CHK）；芯片厂的参考板（RK3568：LP4X 模板板、EVB1） |

用词约定：**必须** = 不这样做工具报错或结果不能用；**可以** = 允许，不做也对；**不得** = 禁止。

## 1. 它管什么

给一颗正交球阵的 BGA 定下来：每个球的过孔位、走哪层、从哪边出；小电源的线带；大电源必须连通的通道；背面器件的位置。结果画成规则区内的短线和过孔，线头停在规则区外 `stub` 处（缺省是规则值的 `extend`），后面的布线从线头接着走。

边界：求解器不做完整的电源平面规划，只规划必要的连通性（每个电源的球、过孔、器件之间有路）和必要的垫块（用户 2026-12-18）。它不看规则区外的器件、铜和走线（第 0 节前提）。

不管：规则区外走线、等长、大面积铺铜。不支持：错列球阵、盲埋孔、盘中孔（`[bga.<ref>] via_at = "pad"` 是预留值，写了退出 2）。

<a id="flow"></a>
## 2. 流程：从空板到球区铜皮

**前提**（前面的阶段做完、用户批过）：
- 新板子从骨架起：`build init <名字>`（`templates/skeleton/`，只有格式和必填项），不从演示板起。再用构建入口跑到能导出几何（`python -m Tools.KiCadDesignTools.build <板> <步>`）：`project`（项目文件、规则文件）→ `rules`（规则生效的检查，可以晚做）→ `sch`（原理图、网表）→ `pcb-update`（网表进板）→ `layout`（按 `place.toml` 摆件）。
- 扇出阶段的 `place.toml [parts]` **只有 BGA**（摆在它的规则区里，`place.toml [rule_areas]`）。高优先级对端（存储、晶振）要的是方向，不是位置：方向写进 `[[group]] sides`、`peer`（第 0 节前提），对端器件不进 `place.toml`。`layout` 一步把 `place.toml` 里没有的器件摆到板框下面一排排停着（`placement.place` 的 park），所以线头那里没有东西。
- `[[bga.<ref>.cap]]` 点名的器件由扇出摆（`fanout` 的 `draw` 子步）：不得在 `place.toml [parts]` 里给它们位置，否则摆件一步拒绝：`place.toml: [parts] gives C3 a position, but fan.toml [[bga.<ref>.cap]] has the fan-out place it (issue 76): take it out of [parts]`。
- `board.toml` 里没有 `[[route.group]]`（走线组在扇出之后才写）。`fanout` 的预检不查这一条（写着也不拒绝），由准备数据的人保证。
- `board.toml [power] nets` 写好（GUIDE-data 3）：不写，电源球都成了信号球。
- 叠层和层用途（`board.toml [layers] roles`、`DESIGN.md` 第 3 节）；规则文件由 `make_project` 写过。`project` 一步若报 `warning: <板>.kicad_dru has no rule corner_shared_via, corner_lattice of the template's rule file (templates/…)`：板子的规则文件少了模板里这两条例外。少了它们，扇出画的共用过孔的狗骨（90°）和 `mesh = "lattice"` 的格网（45°）在 DRC 里报 `track_angle`；板上有共用过孔或格网时就要照模板补上（规则文件的改动按规则阶段的做法由用户批），没有就无所谓。

<a id="back-to-fanout"></a>
**从后面阶段的板子数据退回扇出阶段**（例如拿演示板的数据试）：`place.toml [parts]` 只留 BGA，其余器件删掉（或注释掉），`[[cap]]` 点名的器件一定去掉；`board.toml` 的每个 `[[route.group]]` 删掉（或注释掉）；`[power] nets` 列全电源网络；然后 `layout`、`fanout`。

整个扇出阶段用构建入口的一步跑：`python -m Tools.KiCadDesignTools.build <板> fanout`（第 4 节）。它按次序跑七个子步 `dump`、`plan`、`assign`、`geometry`、`draw`、`drc`、`check`，每个只在过期时跑；下表第 3、6、8–12 步就是这些子步。“怎么定”一栏指到 [GUIDE-data.md](GUIDE-data.md) 的小节：那一步要做的每个决定都在那里，按问题、判据、依据、谁定、写法、RK3568 的例子、常见错法讲。

| 步 | 做什么 | 命令（子步） | 读 | 写出 | 怎么定 |
|---|---|---|---|---|---|
| 1 | 地、电源网络；差分对和它们的类 | 手写 | 原理图、`DESIGN.md` 第 4、6、8 节 | `board.toml [power]`、`[pairs]`、`[[pairs.class]]`、`[[pairs.group]]` | [GUIDE-data 3](GUIDE-data.md#power)、[7](GUIDE-data.md#pairs) |
| 2 | 规则区的区内值、最短线段系数 | 改了 `[rule_areas]` 就跑 `build <板> project`（`fanout` 的预检要规则文件和 `place.toml [rule_areas]` 一致） | `place.toml [rule_areas]`、规格档 | 规则文件 | [GUIDE-data 2](GUIDE-data.md#rules) |
| 3 | 导出几何 | `build <板> fanout --only dump`（`dump`；先要有一个 `fan.toml`，至少 `[bga.<ref>]`） | `board.toml`、`place.toml`、工程和规则文件、sch 一步的网表；板文件（KiCad 的 python） | `geo.json`（`fan.toml` 的 `geo`，缺省 `out/plan/geo.json`）、`out/fanout/dump.log` | — |
| 4 | 写 `fan.toml` 的板子数据 | 手写 | `geo.json`、`DESIGN.md`、wiki | `[bga.<ref>]` 和它的子表、`[[group]]`、`[[pin]]`、`[caps]` 的板子数据、`[pairs]`、`[reference.<ref>]` | [GUIDE-data 1–11](GUIDE-data.md#bga) |
| 5 | 抄设置块 | 手写 | 第 5 节 | `[solve]`、`[caps]` 的参考键、`[[plane]] fill` | [GUIDE-data 12](GUIDE-data.md#settings) |
| 6 | 规划大电源 | `build <板> fanout --upto plan`（`dump`、`plan`；没有 `[[bga.<ref>.supply]]` 时 `plan` 不跑） | `fan.toml`、`board.toml`、`geo.json` | `fan_plan.toml`、`.txt`、`.png`、`out/fanout/plan.log`；`plan` 退出 0（每路都有出路）才往下 | [GUIDE-data 3](GUIDE-data.md#power) |
| 7 | 用户看规划 | — | `fan_plan.png`、`fan_plan.txt` | —（#204：人看过以后才开始求解；看什么见 [GUIDE-data 3](GUIDE-data.md#plan-review)） | [GUIDE-data 3](GUIDE-data.md#power) |
| 8 | 求解 | `build <板> fanout`（从这里起跑到底；`assign`） | `fan.toml`、`board.toml`、`.kicad_pro`、`geo.json`、`fan_plan.toml` | `fan_assign.json`、`.txt`、`.log`、`.progress.log`（在 `fan.toml` 旁边）、`out/fanout/assign.log` | 第 7 节、第 6 节；[GUIDE-data 13](GUIDE-data.md#after) |
| 9 | 画几何并自检 | 同上（`geometry`） | 同上，加 `fan_assign.json` | `fan_geom.json`、`.txt`、`out/fanout/geometry.log`；几何发现 0 条 | [GUIDE-data 13](GUIDE-data.md#after) |
| 10 | 写进板子 | 同上（`draw`：去掉填充、拆掉 `fanout` 组的铜、重画一遍和产物比、写进板子、摆背面器件） | `fan.toml`、`board.toml`、`geo.json`、`fan_assign.json`、`fan_geom.json`、板文件 | 板文件、`out/fanout/draw.log`、`out/fanout/redraw/` | — |
| 11 | 填充、DRC | 同上（`drc`：重新填充、存盘、DRC、再写一遍工程文件） | 板文件、工程和规则文件 | 板文件、`out/fanout/drc.json` | 第 7 节（硬错误） |
| 12 | 扇出检查 | 同上（`check`） | `fan.toml`、`board.toml`、工程和规则文件、板文件、`place.toml`、`fan_plan.toml` | `out/fanout/fanout_check.txt`、`.json`；`out/fanout/summary.json` | 第 6 节检查项表 |
| 13 | 球区的大电源铜皮（推荐） | 第 8 节 | 产物、`fan_plan.toml` | 副本上的铺铜区和报告 | 第 8 节 |
| 14 | 交用户审查 | — | — | 审查清单（PROC-11，[模板](#review)） | — |

第 4 步之前把 [GUIDE-data.md 末尾的清单](GUIDE-data.md#checklist)逐项填完；标“用户定”的项没有用户的答复不得开始第 6 步。有了走线组以后，扇出由 `build <板> route` 随走线组一起画（第 4 节）。

在整块板里，扇出之后是其余器件的布局（跟着线头）、规则区外布线、等长；**大部分布线完成后再铺大面积铜皮**，那时才看得出剩多少空间。

大电源的宽度分两次定：第 6 步只保底线（每路连得通，留得出厂商指南要求的总宽），铺大面积铜皮时再按剩余空间尽量铺宽，并按厂商指南的总宽验收。底线满足后，求解不再为大电源多占孔位。

第 6 步不得省：走廊和孔位现在不占住，会被信号用掉，最后想铺也连不通。第 10、11 步画出来的铜皮面积不作验收，只看线、孔、焊盘、间距。（用户 2026-12-16）

已知问题：第 10 步画垫块时，相邻电源的垫块会互相挖掉铜（[#253](https://github.com/immorcoding/PCB/issues/253)），铺铜阶段修。

<a id="review"></a>
第 14 步的审查清单（每项一行：结果、数字、产物里在哪；用户逐项勾）：
1. 高优先级球、差分对全出（`assign` 的 `high-priority balls a / b`、`pair` 行）。
2. 每个电源、地网络有自己过孔的球够数，比厂商要求少的逐个列出（产物 `own_via`）。
3. 低优先级球全出、上界证明（`low-priority balls a / b (bound c, proven)`）。
4. 器件全部摆上（`capacitors.not` 为空），没摆上的列出原因。
5. 几何发现 0 条；扇出检查的不过项逐条列出（第 6 节的检查项表）。
6. DRC 填充后没有硬错误类（第 7 节的定义），预期内的类各几条。
7. 用到的层和板子的层计划一致（每层出几根，`fan_geom.txt` 按层的数，对 `DESIGN.md` 第 3 节）。
8. 小电源 0.2 占比（没有小电源时写“不适用”）。
9. 和官方板对照的数（`[reference]`，只并列）。
10. 产物以外的改动（手写的钉住项、规划的例外）和要用户定的事。
<a id="pictures"></a>图（都是 KiCad 的 python，要 pcbnew，经 `core.heavy`；从仓库根目录）：
- 每层一张：`python -c "from Tools.KiCadDesignTools.core import heavy; heavy.kicad_py('Tools.KiCadDesignTools.views.layer_view', '<板文件>', '<输出.png>', '<层>', '<x0>', '<y0>', '<x1>', '<y1>', '<比例>')"`。参数按位置读（`sys.argv`，没有选项解析，所以 `--help` 会被当成板文件、因参数不够而报错退出，不是工具坏了）：板文件、输出的 png、KiCad 的层名（`F.Cu`、`In1.Cu` … `B.Cu`）、窗口的局部坐标（板坐标 − `[board] origin`，mm）、比例（像素 / mm，缺省 60）。只画这一层的线、焊盘和全部过孔，不画铺铜的填充。
- 填充图：`python -c "from Tools.KiCadDesignTools.core import heavy; heavy.kicad_py('Tools.KiCadDesignTools.views.copper_view', '<板子目录>', '<板文件>', '<输出目录>', 'L1', 'L6', '--window', '<x0>', '<y0>', '<x1>', '<y1>', '--name', 'u1', '--scale', '40')"`。层按叠层顺序叫 `L1`、`L2` …（不写就用 `board.toml [copper_view] layers`；`[copper_view]` 这一节必须有），`--window` 局部坐标 mm，`--name` 加在文件名后，`--scale` 像素 / mm（缺省 14），另有 `--via-labels`；输出 `<输出目录>/<层><_name>.png`。画的是 KiCad 存下的填充，所以先跑过 `drc` 子步（它填充并存盘）。

<a id="data"></a>
## 3. 准备数据：写在哪

每项数据写在哪、谁决定；怎么定见最后一栏（[GUIDE-data.md](GUIDE-data.md) 的小节）。

| 数据 | 写在哪 | 谁决定 | 怎么定 |
|---|---|---|---|
| 球和网络、焊盘、规则值、器件封装和容值 | `planning.bga_dump` 从板子导出 `geo.json` | 板子 | — |
| 规则区的区内值、最短线段系数 | `place.toml [rule_areas]`（`areas`、`min_seg_k`） | 规格档；例外由用户批 | [2](GUIDE-data.md#rules) |
| 几何值（`wide`、`bone`、`tie`、`stub`、差分对线宽间隙、`[geometry] space`） | `fan.toml [bga.<ref>]`、`[geometry]` | 官方板、厂商指南 | [2](GUIDE-data.md#rules) |
| 哪些是地、哪些是电源 | `board.toml [power]` | 原理图 | [3](GUIDE-data.md#power) |
| 大电源还是小电源 | `[[bga.<ref>.supply]]` / `[[bga.<ref>.track]]` | 用户（官方板、厂商指南作依据） | [3](GUIDE-data.md#power) |
| 大电源从哪边出、最窄出路、领地间的缝 | `[[bga.<ref>.supply]]` 的 `net`、`exit`、`neck`、`gap` | `exit`：布局（稳压器在哪边）；`neck`、`gap`：用户 | [3](GUIDE-data.md#power) |
| 小电源的线宽档、是否必保 | `[[bga.<ref>.track]]` 的 `width`、`must`、`thin` 等 | 档宽：官方板；必保：用户确认 | [3](GUIDE-data.md#power) |
| 每个电源、地网络有几个球要有自己的过孔 | `[[bga.<ref>.plane]]`、`[[bga.<ref>.track]]` 的 `own_via`（或整除的 `ratio`），**按网络**；`[[plane]]` 条目必须写（不写退出 2），`[[track]]` 条目缺省 `"all"` = 每球一个 | 厂商指南加仿真；最保守：只有地共用 | [4](GUIDE-data.md#vias) |
| 地和大电源的过孔怎么连 | `[[bga.<ref>.plane]]` 的 `per_via`、`reach`、`mesh`、`link`、`thin`、`fill`；`[share]` | 厂商指南、官方板 | [4](GUIDE-data.md#vias) |
| 器件 | `[[bga.<ref>.cap]]` 的 `refs`、`signal`；`[caps]` 的板子数据 | 原理图、参考设计；间距由用户定 | [5](GUIDE-data.md#parts) |
| 可用层、出边、线组 | `fan.toml [bga.<ref>]`、`[[group]]`、`[[pin]]` | 层用途；高优先级对端的方向 | [1](GUIDE-data.md#bga)、[6](GUIDE-data.md#groups) |
| 差分对 | `board.toml [pairs]`、`[[pairs.class]]`；`fan.toml [pairs]` | 接口要求；线宽间隙由用户定 | [7](GUIDE-data.md#pairs) |
| 低优先级球 | `[bga.<ref>.low]`、`unconnected` | 推荐配置（存储、晶振、电源以外都低）；例外由用户定 | [8](GUIDE-data.md#priority) |
| 只要过孔的球、不用的球 | `[[bga.<ref>.via_only]]`、`[bga.<ref>] unused` | 原理图；不用的球由用户定 | [9](GUIDE-data.md#via-only) |
| 人工指定 | `[[pin]]` | 尽量少用，写明理由 | [10](GUIDE-data.md#pins) |
| 官方板对照 | `[reference.<ref>]` | wiki 里的官方板数 | [11](GUIDE-data.md#reference) |
| 设置块和权重 | `[solve]`、`[caps]`、`[cost]` | 第 5 节；`[cost] layer` 按本板的层名 | [12](GUIDE-data.md#settings) |

`fan_plan.toml`、`fan_assign.json`、`fan_geom.json` 都是产物，不得手改；要干预就改 `fan.toml` 再重跑。官方板的坐标不得抄进来，只用它的规则和统计数对照。

## 4. 命令

从仓库根目录跑：`python -m Tools.KiCadDesignTools.build <板> <步>`。调用的 Python 只要能导入这个包（任一 Python ≥ 3.11，或 KiCad 的 `D:\KiCad\bin\python.exe`）；每个子步用什么解释器由这一步自己挑（见下），子进程都经 `core.heavy`。

<a id="fanout-step"></a>
**`build <板> fanout`：扇出阶段**（issue 276，`build.py` 的 `step_fanout` / `FanStage`；README 的 “Since 2026-12-20 (issue 276)” 一段；K362）。给还没有 `[[route.group]]` 的板子用。

| 子步 | 做什么 | 解释器 | 输入（判过期用） | 产物 | 日志 |
|---|---|---|---|---|---|
| `dump` | `planning.bga_dump` 导出几何 | KiCad 的 python | `board.toml`、`place.toml`（和核心块的）、工程和规则文件、sch 一步的网表；**不含板文件** | `geo.json` | `out/fanout/dump.log` |
| `plan` | `planning.fanout.plan`，只在有 `[[bga.<ref>.supply]]` 时 | 求解的 Python | `fan.toml`、`board.toml`、`geo.json` | `fan_plan.toml`（和 `.txt`、`.png`） | `out/fanout/plan.log` |
| `assign` | `planning.fanout.assign` | 求解的 Python | `fan.toml`、`board.toml`、`.kicad_pro`、`geo.json`、`fan_plan.toml`（`plan = "file"` 时） | `fan_assign.json`（和 `.txt`、`.log`、`.progress.log`） | `out/fanout/assign.log` |
| `geometry` | `planning.fanout.geometry` | 求解的 Python | 同 `assign`，加 `fan_assign.json` | `fan_geom.json`（和 `.txt`） | `out/fanout/geometry.log` |
| `draw` | 去掉填充、拆掉 `fanout` 组的铜，`planning.fanout.draw --check`（先重画一遍和产物逐字节比，不同就停，退出 3；再写进板子，背面器件在这里摆） | KiCad 的 python | `fan.toml`、`board.toml`、`geo.json`、`fan_assign.json`、`fan_geom.json`、板文件 | 板文件 | `out/fanout/draw.log`、`out/fanout/redraw/` |
| `drc` | 重新填充、存盘、DRC（和 route 一步同样的参数），再写一遍工程文件 | kicad-cli | 板文件、工程和规则文件 | `out/fanout/drc.json` | 同左 |
| `check` | `planning.fanout.check` | KiCad 的 python | `fan.toml`、`board.toml`、工程和规则文件、板文件、`place.toml`、`fan_plan.toml` | `out/fanout/fanout_check.json` | `out/fanout/fanout_check.txt` |

“求解的 Python”= `PCB_SOLVER_PY`，否则调用的解释器（有 scipy 时），否则 PATH 上的 `python`（要 numpy、scipy；`.png` 要 matplotlib）。`fan_*` 产物写在 `fan.toml` 旁边，其余都在 `out/fanout/`。

**只跑过期的**：一个子步在这些时候跑——没有产物；上次没跑完；或某个输入比它的产物新**且内容和它上次读到的不同**（`out/fanout/state.json` 记着每个输入的 sha256；没有这个记录时只看时间）。别的情况它说 `== <子步>: up to date (…)` 和为什么。这一步自己写的文件（`draw`、`drc` 写板文件，`drc` 之后写工程文件）记在写它的子步和它之前的子步名下，所以不会让求解过期；之后的子步照样看到变化。`dump` 不拿板文件当输入（画上扇出以后板子就不是求解时的样子）：在 KiCad 里手改了板子，用 `--from dump`。

**选项**：
- `--upto <子步>`：跑到这个子步为止（仍只跑过期的）。`--upto plan` 用来在求解前把规划给用户看（#204）。
- `--only <子步>`：只跑这一个，过期不过期都跑（不能和 `--from` / `--upto` 同用）。
- `--from <子步>`（可加 `--upto`）：从这个子步跑起，范围里的都跑。
- `--force`：范围里的每个子步都跑。
- `--dry-run`：只打印每一步的判断（跑 / up to date / 为什么）和命令，什么都不写。
- `--no-wait`：拿不到 `core.heavy` 的名额就退出 75，不排队。

**断了以后**（硬复位、关窗口）：再跑一次同样的命令就接着做：做完的子步 up to date，没做完的重跑；写板的子步做到一半断了，记录里有 `writing`，再起来时把板上现状当作那一步自己写的，那一步重跑（`== the last run was broken off in <子步> …`）。

**输出和退出码**：每个子步一行 `== <子步>: runs (…)` / `up to date (…)` / `not run: …`，接着它的几行输出；最后是总结：

```
fanout step: <秒> s; dump … s exit 0, plan … s exit 0, assign … s exit 0, …; exit N (<子步>, the first sub-step that failed)
U1: balls a / b out (high …, low …), pairs x / y, back-side parts p / q placed, own_via <网络> have / need met|(k short), …, geometry findings n
DRC: hard types …; others …; unconnected N (apart); fan-out check: holds | N failures (<项> n, …)
```

同样的数在 `out/fanout/summary.json`。退出码是**第一个不过的子步的码**（全过才是 0；up to date 的子步按它上次记下的码算）。子步以裁决退出（`plan` 1、`assign` 1 / 3、`geometry` 1、`drc` 1 = 有硬错误类、`check` 1）时产物照写，后面的子步照跑；没跑完的子步（别的码，或报错的 traceback）挡住需要它产物的后面的子步（`== <子步>: not run: … did not run through`），下次重跑。`draw` 以 0 以外的码或 traceback 结束（试跑见过一次 pcbnew 的 `GetEnabledLayers` 报错，没有复现）：再跑同一条命令，它接着做；又出现就带着 `out/fanout/draw.log` 报告。只跑一段（`--upto plan`、`--only`）时，总结里范围外的子步那几行数（U1 一行、`DRC:` 一行）读的是以前留下的产物，不是这一次的。`drc` 的硬错误类按 `build.py` 的 `DRC_SOFT`：`silk_over_copper`、`silk_overlap`、`skew_out_of_range`、`track_dangling`、`via_dangling`、`length_out_of_range` 以外的每一类，未连接另列（和第 7 节的口径相同）。

预检：要有 `fan.toml`（板子目录或核心块 `core/` 里）、`place.toml [rule_areas]`、和它一致的规则文件（不一致就先跑 `project`）；它不要、也不查 `[[route.group]]`。

例（演示板，K362，2026-12-20）：一遍 86 s；U1 20 / 20 球、背面器件 6 / 6、`own_via` 都满足；第二遍全部 up to date，2 s。退出 1，第一个不过的是 `drc`：硬错误类 `clearance`、`solder_mask_bridge`、`track_width`（那时 `length_out_of_range` 也算硬错误，#280 起是预期内；`track_width` 是晶振线，#279 起用 `[[bga.<ref>.width]]` 解决，[GUIDE-data 2a](GUIDE-data.md#signal-width)），扇出检查不过 `pad_block`、`reserve`（`reserve` #278 起不再由补孔造成）。演示板的数据是后面阶段的板子（有走线组、`place.toml` 摆了全部器件），不是这个工具服务的情形（[前提](#premise)）：线头落到了摆好的器件上（例：NRST 的线头落在晶振 Y1 的焊盘上，`clearance`、`solder_mask_bridge`）。碰到这样的数据，总结就是这个样子；按 [退回扇出阶段](#back-to-fanout) 改数据。

子步也可以单独调它的工具（`python -m Tools.KiCadDesignTools.planning.fanout.<…>`，README 的工具表列着），只在排查时用。

**`build <板> route`：有走线组的板子**（`step_route`）：拆掉每个 `[[route.group]]` 和 `fanout` 组的铜，再删掉不属于任何组的铜（`[route] orphans`，缺省 true，列在 `out/route/orphans.txt`）→ 摆件 → 铺铜草图 → 画扇出（同 `draw` 子步）→ 按次序重建每个 `[[route.group]]` → 长度规则 → 重新填充并存盘、DRC（`out/route/drc.json`）→ 量铜、碎铜、扇出检查（`out/route/fanout_check.txt`）→ 图、摆件检查、走线表。它的预检要 `[[route.group]]` 至少一条（缺了 `step route: missing board.toml [route] group`），扇出阶段的板子用 `fanout`。最后一行 `route step: … fanout_check exit N …`，子步的裁决码不让它停。

`assign` 的选项（单独调时）：`--fan FILE`（别的数据文件）、`--out DIR`、`--time S`（覆盖 `[solve] time`）、`--share never|auto|always`（覆盖 `[share] mode`）、`--capacity`（只数能出几个球）。

各工具的退出码（`fanout` 的子步就是这些码）：
- `assign`：0 全部出来；1 有东西没做到（有球没出来、电源球没过孔、某个网络有自己过孔的球少于 `own_via` / `ratio` 要的数、必保小电源没到档宽、差分对不成对；产物照写）；2 数据有问题；3 产物自查不过（`  CHECK …` 行）。
- `geometry`：0 干净；1 有漏画或有问题；2 数据有问题。
- `plan`：0 每路都有出路；1 有一路没有（列出）；2 数据有问题。
- `draw`：0 写了；2 数据（没有产物、板上不是这颗件、KiCad 开着）；3 `--check` 时产物不是几何一步给的；别的码或 traceback：再跑同一条命令（`fanout` 接着做），又出现就带着 `out/fanout/draw.log` 报告。
- `fanout.check`：0 成立；1 有不过项；2 数据有问题。
- 器件没摆上**不影响** `assign` 的退出码，要看产物 `capacitors.not`。

输出在哪里：
- `assign` 的输出（`fanout` 里在 `out/fanout/assign.log`，也打在屏幕上）：每颗 BGA 一行 `U1: N / M out (…), vias …, shared …, no via …; solve …, … s`，再有 `  high-priority balls … (bound …); low-priority balls … (bound …, proven|not proven; …)`、每个平面网络一行 `  <网络>: N balls, M with a via of their own (at least K[, J short]), V vias, …`、小电源网络差了时 `  <网络>: … at least K: J short (…)`、`  fill <net>: N vias added (a -> b), …`、`  pair …: …`、`  left: …`、`  CHECK …`。
- 进度行和跟踪行写在 worker 的 stderr；`assign` 把它们写进产物旁的 `fan_assign.progress.log`（成功、失败都写）。本说明里引用的进度行原文是给读这个文件时对照用的，判断时先看产物字段。

<a id="concurrency"></a>
**同时跑几个**（[#260](https://github.com/immorcoding/PCB/issues/260) 是让这些可设置的票，已开、搁置）：
- `core.heavy`（所有 KiCad 和求解的子进程）：全机最多 3 个同时跑（`SLOTS`），每个 4 个逻辑核、低于正常优先级；名额满了**排队**，最多等 `WAIT` = 3600 s（`PCB_HEAVY_WAIT`），到时退出 75（`no heavy lock after …`，什么都没跑）。
- `build <板> fanout`：拿一个名额，排队，和 `core.heavy` 一样；别的任务的 `kicad-cli` 在跑也不停。
- 其余构建步骤（`route` 等）：拿到名额以后只要机器上有任何 `kicad-cli.exe` 在跑，**立刻退出 2、不排队**：`a KiCad process is running already (…): one at a time`。要等那个进程结束再起。

<a id="reference-settings"></a>
## 5. 参考设置

代码缺省和下面的参考设置不一样（例如代码缺省 `lanes = "must"`、`unknown = "stop"`、`small_window` 关），缺省不会改（#259 的决定），所以**必须**把下面整块抄进 `fan.toml`。写了已删掉的键 `assign` 退出 2，报错给出现在的做法（对照表在 [GUIDE-records](GUIDE-records.md#gone)）。行尾标 `[按板子]` 的行按注释判断，其余行不得省掉。

```toml
[solve]
plan = "file"          # [按板子] 有 [[bga.<ref>.supply]] 时写（读 planning.fanout.plan 写的 fan_plan.toml）；没有大电源的板子不写
small_first = "lanes"
lanes = "choose"
limit = "seconds"      # [按板子] 新板子必须 "seconds"（"nodes" 的速率表只在 RK3568 上量过，第 5.1 节）
unknown = "go"
plane_move = "all"     # [按板子] 只在有背面器件（[[bga.<ref>.cap]]）时起作用；没有时写不写产物相同
lanes_back = "count"
small_window = "C"
# [按板子] 新板子先用这三个值起步（RK3568 副本的值，那里是名义秒；"seconds" 时是墙钟秒），按第 5.1 节的读法再调
time = 360
cap_time = 90
route_time = 300
# 不写 node_rate（只在 limit = "nodes" 时读，GUIDE-keys.md）

[caps]                 # 只在有 [[bga.<ref>.cap]] 时起作用
more_vias = true
one_more = true
corner_rows = false

# 每个 [[bga.<ref>.plane]] 条目里加一行：
# fill = true
```

设置块之外，每个 `[[plane]]`、`[[track]]` 条目的 `own_via` 是必须想过的板子数据：`[[plane]]` 条目不写 `own_via` 也不写 `ratio` 时退出 2（#280）；`[[track]]` 条目不写 = `"all"`（每个球都要有自己的过孔），有 `join = "ball"` 的不写会被拒；做不到要的数时 `assign` 退出 1（[GUIDE-data 4](GUIDE-data.md#vias)）。

每一行的含义和为什么在 [GUIDE-keys.md](GUIDE-keys.md#reference)；`limit`、`plane_move`、三行时间在 [按板子判断](GUIDE-keys.md#judge)。已验证范围：RK3568 副本（基线 J12，集成 dc23cab；[实测记录](GUIDE-records.md#runs)）。这组设置配 `limit = "seconds"` 的整跑、别的芯片：未验证。

<a id="new-board"></a>
### 5.1 新板子的步骤

“新板子”= RK3568 副本以外的任何板子。都在副本上做。

1. 准备数据（第 2 节的第 1–7 步，逐项按 [GUIDE-data.md](GUIDE-data.md)）：`build <板> fanout --only dump` 导出几何，写好 `fan.toml` 以后 `build <板> fanout --upto plan` 规划，把 `fan_plan.txt` / `.png` 给用户看。规划工具自己放开不影响任何一路电源宽度的预留孔位（#261），`fan_plan.toml` 不手改。
2. 把上面的块抄进 `fan.toml`：`limit = "seconds"`，不写 `node_rate`；没有大电源就不写 `plan`。
3. 没有背面器件的板子：参考设置没有在这种板子上验证过。`small_first = "lanes"` 在没有 `[[cap]]` 器件时不给尽量档小电源铺线带（夹具 fanout_small，`CLEANUP-259.md` Batch 2 first try）；#188 的小电源一级（`small_first = true` 等）是给这种板子留的做法，没在实板上量过。照抄前先带着这两条问用户。
4. 大板子先做计时试跑（[拆分判断](GUIDE-keys.md#split)）。
5. `build <板> fanout` 跑完其余子步（中途断了，同一条命令接着做），看最后三行总结，再按第 7 节的顺序看结果。另外读这几处，判断结果是否可能随机器负载变：
   - `fan_assign.txt` 的 `三级求解（[solve] levels = "three"）：` 段（键已删，报告仍印这个标题），每级一行 `… s，N 次求解（K 次撞时限），最大模型 V 变量 / C 约束`；K > 0 的级可能不可重复；
   - 产物 `bga.<ref>.levels`（每级 `at_limit`、`largest`）；
   - `out/fanout/assign.log` 里的 `low-priority balls a / b (bound c, proven|not proven; …)`。
6. K 都是 0：没有求解撞时限，留在 `"seconds"`。各步的总预算（如 `route_time`、退让）仍读墙钟：产物 `route_cut` 非空、或 `capacitors.not` 里有 `why` 为 `"time"` 时，那一步也可能随负载变。
7. K > 0 且需要可重复：现在没有办法。`"nodes"` 要有本板、本机量的速率，而标定工具还没有（[#262](https://github.com/immorcoding/PCB/issues/262)）。继续用 `"seconds"`，在报告里写明哪一级撞了时限。不得写 `limit = "nodes"` 去借 RK3568 的表（不写 `node_rate` 就是借它）：速率 0 的类在别的板子上整类不解，器件可能一颗都不摆（[速率表](GUIDE-keys.md#rate-table)）。
8. 若已经写了 `"nodes"` 而出现第 6 节“器件为 0 或明显偏少”那一行的现象，改回 `"seconds"` 重跑。

`[caps]`（`part_gap`、`per_via` 等）、`[cost]`、`[[plane]]` 的其余键是板子数据和权重，不在参考设置里（[GUIDE-data 5](GUIDE-data.md#parts)、[12](GUIDE-data.md#settings)）。

## 6. 现象 → 键

先确认是不是在副本上、参考设置是否整块抄了（第 5 节），再查下表。表里引的 `assign` 输出行（`high-priority balls …`、`low-priority balls …`、`  CHECK …`、`  <网络>: …`）在 `out/fanout/assign.log`，`geometry` 的在 `out/fanout/geometry.log`；进度行在 `fan.toml` 旁边的 `fan_assign.progress.log`；DRC 在 `out/fanout/drc.json`；要重跑某一段用 `--from <子步>`。“先查”一栏的链接指到 [GUIDE-keys.md](GUIDE-keys.md) 的小节。

| 现象 | 判据（原文或字段） | 先查 | 依据 |
|---|---|---|---|
| **数据被拒** | | | |
| 写了删掉的键 | `assign` 退出 2，`fan.toml: <路径>: key(s) or value(s) of an old way, gone (issue 259; take them out): [solve] levels: …` | 删掉那一行（[对照表](GUIDE-records.md#gone)） | `data.GONE` |
| 写错键名 | `fan.toml: <路径>: [solve] unknown key(s) [...]` | 对照 [GUIDE-keys.md](GUIDE-keys.md) | `data.load` |
| `ratio` 除不尽 | `… ratio = … asks each net for balls / ratio balls …; for N of its nets that is not a whole number, and the tool does not round it` | 改写 `own_via`，报错里给了每个网络的两个整数 | #267 |
| `[[plane]]` 条目没写过孔数 | `… [[bga.U1.plane]] entry N (nets = […]) writes neither own_via nor ratio: how many balls of each net must have a via of their own is not implied (issue 280; "all" is no longer the default). …` | 按报告里列的写法给每个网络写数（[GUIDE-data 4](GUIDE-data.md#vias)） | #280 |
| 构建一步起不来（`fanout` 以外的步骤） | `a KiCad process is running already (…): one at a time`（退出 2） | 不是数据：等那个 KiCad 进程结束再起；`fanout` 不会这样，它排队（[同时跑几个](#concurrency)） | `build.py`、#260 |
| route 一步缺走线组 | `step route: missing board.toml [route] group` | 扇出阶段的板子用 `build <板> fanout` | `build.py` NEEDS |
| `fanout` 预检不过 | `step fanout: missing …`：没有 `fan.toml`、`place.toml [rule_areas]`，或 `a rule file in step with place.toml [rule_areas]: …` | 先写 `fan.toml`；规则文件不一致就跑 `build <板> project` | `build.py` |
| 某个子步没跑 | `== <子步>: not run: <前面的子步> did not run through` | 先看那个前面的子步的日志（`out/fanout/<子步>.log`），修好以后同一条命令重跑 | `FanStage` |
| 改了东西却说 up to date | `== <子步>: up to date (… newer but with the content it read)` 或板子是在 KiCad 里手改的 | 内容没变就不重跑；手改了板子用 `--from dump`；想全部重跑用 `--force` | K362 |
| **结果不对或不可重复** | | | |
| 器件为 0 或明显偏少，摆位的求解很快结束 | `capacitors.not` 里 `why` 为 `"time"`、`text` 为 `a free position was left (the placing model stopped at its limit)`；`fan_assign.log` 里求解步 `"status": 1`、`"seconds": 0.0`、没有 `objective`，或 `"message": "node limit 0"` | [`limit`](GUIDE-keys.md#key-limit) 改 `"seconds"`；[速率表](GUIDE-keys.md#rate-table)（0 = 不解） | `CLEANUP-259.md` Batch 1b |
| 两次运行结果不同 | `limit = "seconds"` 且三级求解行 `（K 次撞时限）` 的 K > 0（产物 `levels.<n>.at_limit`）；`limit = "nodes"` 时产物 `limit.safety` 非空 | [`limit`](GUIDE-keys.md#key-limit)；第 5.1 节第 7 步；机器是否被别的作业占着 | K339 |
| **球或过孔不够** | | | |
| 有自己过孔的球不够 | `assign` 退出 1；标准输出 `  <网络>: … (at least K, J short)`；产物 `own_via.<网络>` 的 `short`、`lacking`（`shares` / `tied` / `none` / `left`） | 数据：[`own_via`](GUIDE-data.md#vias) 的数有没有出处；不是加时间 | #267 |
| 低优先级球少一两个、没证明 | `low-priority balls a / b (bound c, not proven; …)`；`  CHECK <ref>: the low-priority level stopped at its time limit: …` | [`time`](GUIDE-keys.md#key-time)（看重试后是否证到）；[`unknown`](GUIDE-keys.md#key-unknown) | K340 |
| 前一步说能出，路径一步丢 | 产物 `path_rounds` 非空；`fan_assign.log` 的 `split_why` | 不是键：先看丢的是哪个球、谁占了它的路，不要先加时间 | K288、K340 |
| 低优先级球被尽量档线带挡住 | 进度行 `lanes put back: <线带> full (R3 round), R 3: no (status …)`；`fan_assign.txt` 的线带段 | [`lanes_back = "count"`](GUIDE-keys.md#key-lanes-back)；[`lanes = "choose"`](GUIDE-keys.md#key-lanes) | K343、K345、K349 |
| 退让撤了器件，第 3 级球却全出 | `capacitors.not` 里 `why` 为 `"ball"`、`text` 为 `given way to ball X` | [`plane_move = "all"`](GUIDE-keys.md#key-plane-move) | K349 |
| 第 3 级挪了平面过孔后差分对拆开 | 差分对记录 `fail` 有 `room` / `join` / `far`，并有 `moved`、`moved_count` | [`plane_move`](GUIDE-keys.md#key-plane-move)；看点名的过孔 | #263、#270 |
| 第 3 级用退让的平面过孔集不够 | 进度行 `low-priority level: N out with the back-off count's moved plane vias (M), the count had K: every plane via free` | 正常回退，不改键；这一批会变慢 | K349 |
| 退让前的计数没有结果 | `  CHECK <ref>: the low-priority count before the parts found nothing in its time ([solve] unknown = "go"): …` | [`cap_time`](GUIDE-keys.md#key-cap-time)、[`time`](GUIDE-keys.md#key-time) | issue 228 |
| 差分对不同出 | `  pair <名> (…): …` | `[pairs] join`、`uncoupled`（板子数据） | issue 222 |
| 层用得和层计划不一样 | `fan_geom.txt` 按层的数；`DESIGN.md` 第 3 节 | 线组的 `layers` 只是允许，不是安排：高优先级线要哪组走哪层用 [`[[pin]]`](GUIDE-data.md#pins) 钉；低优先级球少用哪层用 [`[cost] layer`](GUIDE-data.md#settings)（按本板的层名） | [GUIDE-data 6](GUIDE-data.md#groups) |
| **器件放不满** | | | |
| 某类器件缺 | `capacitors.not` 里 `why` 为 `"site"` / `"room"` | [`more_vias = true`](GUIDE-keys.md#key-more-vias)；[`one_more = true`](GUIDE-keys.md#key-one-more) | K346、K349 |
| `one_more` 没多摆上 | 产物 `capacitors.one_more.asked[]` 的 `why`：`"no solution"`、`"left"`（找到但丢球）、`"not proven"`、`"kept"` | `"no solution"`：不放宽规则；`"left"`：工具自己加行再问，三个半径都不保留时保持原状态；`"not proven"`：[`time`](GUIDE-keys.md#key-time) | K346、K349 |
| 器件为球让路 | `capacitors.not` 里 `why` 为 `"ball"` | [`plane_move`](GUIDE-keys.md#key-plane-move)；[`corner_rows`](GUIDE-keys.md#key-corner-rows) 保持 `false` | J5 |
| 器件超时 | `capacitors.not` 里 `why` 为 `"time"` | [`cap_time`](GUIDE-keys.md#key-cap-time)；[`engine`](GUIDE-keys.md#key-engine) | K339 |
| **太慢** | | | |
| 某一级特别久 | `第 N 级 … s，K 次求解（J 次撞时限），最大模型 V 变量` | [拆分判断](GUIDE-keys.md#split)；根节点不受节点上限约束 | K339 |
| 第 3 级慢 | 进度行出现 `… every plane via free` | 正常回退的代价（[`plane_move`](GUIDE-keys.md#key-plane-move)） | K349 |
| `one_more` 很久 | `capacitors.one_more.asked` 的条数和 `seconds` | 上限估算：3 个半径 × 最多 3 轮 × 300 名义秒，另加每个找到的解一次严格计数（`model.ONE_MORE_*`） | 代码 |
| 路径一步久 | 跟踪行 `clock route_time: spent` | [`route_time`](GUIDE-keys.md#key-route-time) | issue 196 |
| **几何、板上、DRC** | | | |
| 小电源线上的短段 | `fan_geom.txt` 的 `short` | 不是键：`small_window = "C"` 时窗口规则随它（产物 `thin_back`） | K348、K349 |
| 小电源细段 A 类不为空 | `fan_geom.json` 的 `small_line.thin` 里 `class` 为 `"A"` 的段，看 `left` | 不是键（[小电源的通道内微调](GUIDE-keys.md#small-line)）；短于一个折：[`min_seg_k`](GUIDE-keys.md#key-min-seg-k) | #265、#266 |
| 小电源一直细、窗口没留 | `fan_assign.json` 的 `small_window.windows[]` 每个窗口的 `kept` 和 `why`；`small_window.unlaid`（没铺上的线和挡它的东西）；`small_window.nominal_s` / `budget_s` | `why` 的原文（`window.keep_why` 和 `run_all`）：`no line left`、`no solution`、`no line laid`、`hand-over failed`（窗口没有结果）；`the field's 0.2 length did not rise (a -> b mm)`、`the field's 0.2 gain … mm not above the thin growth … mm`（全场 0.2 长度没升，或升得不比细段（< 0.12）的增长多）；`a thin stretch grew without more 0.2 on its line (<球>)`（这个窗口铺的线细段变长、自己的 0.2 没涨）；`a released line's thin stretch grew more than 1.0 mm (<球>)`（重试里放回的线细段涨过 1 mm，之后按卡住它的长度再解一次）；`a ball or pair lost …`、`geometry findings grew …`、`must lanes' share at class width dropped …`。预算用完（`nominal_s` 到 `budget_s`）还有没铺上的线：[`small_window_budget`](GUIDE-keys.md#key-small-window)；某根线每次都被同一条守卫拒：不是键，报告列出（版本 G 的 Y20） | #258、#272 |
| 信号线在规则区内不够宽 | DRC `track_width` 在规则区内的信号线上（如晶振线）；几何发现 `width`（`must` 的线画窄了）；`fan_geom.json` 的 `widths` | 这个网络在规则区内要自己的线宽：[`[[bga.<ref>.width]]`](GUIDE-data.md#signal-width)；不得放宽规则 | #279 |
| 线头落在规则区外的器件上 | DRC 的 `clearance`、`courtyards_overlap` 等在规则区边外 `stub` 处；几何发现 0 条、扇出检查成立 | 不是扇出的问题：那颗器件挡在扇出的路上，挪器件（布局由用户定，第 0 节前提） | 前提 |
| 碎铜 | DRC `isolated_copper`，在内层电源平面上 | `own_via = "all"` 加 `fill` 让很多别的网络的过孔穿过内层电源平面，平面被切碎（演示板试跑 23 条）；先确认是这个原因，再按 [GUIDE-data 4](GUIDE-data.md#vias) 看过孔数 | 演示板试跑 |
| 相邻垫块互相挖铜 | 板上检查 | 不是键 | #253 |

<a id="check-items"></a>
扇出检查（`check` 子步，`out/fanout/fanout_check.txt`；有走线组的板子是 `out/route/fanout_check.txt`；每项一行 `[项] 标题：无 | N 处`，下面逐条列出位置）。检查读板上的铜，和求解无关；画的一步写的是产物，所以一项不过多半是板上的铜和产物不一样（别的走线组、手改、旧的画）或产物本身就差了。

| 项 | 意思 | 常见原因 | 怎么办 |
|---|---|---|---|
| `no_exit` | 信号球（或以线出的小电源）没有线头到规则区外 | 产物就没出（`assign` 的 `left`，例 J11 的 C5）；别的组的铜把它拆了 | 先看 `assign` 的 `left` 和退出码；产物出了就查板上是谁动了它 |
| `no_via` | 地或电源的球从焊盘顺着铜到不了过孔（有 `reach` 时数连线步数） | 产物里没过孔（`no via`）；连线被拆 | 看产物 `no_via`、`own_via.lacking` |
| `pair` | 差分对不同层、不同边、线头隔得远、中间夹着别的、单独走超过 `[pairs] uncoupled` | 产物就拆开了（差分对记录 `fail`）；`uncoupled` 太小 | 看产物的差分对记录；`uncoupled` 按官方板量 |
| `capacity` | 一条通道里的线比它的容量多 | 规则区内有不是扇出画的铜（别的组、手画） | 找那条通道里多出来的线 |
| `hole_track` | 过孔的孔离别的网络的线近于孔到铜 | 别的组的线进了规则区；规则值改了而 `geo.json` 没重新导出 | `build <板> fanout`（规则文件改了，`dump` 过期会重跑）；不是扇出的线就挪那条线 |
| `exception` | `fanout_shared_via*` / `fanout_lattice*` 组里有不该有的东西 | 手改了画的一步写的 KiCad 组 | 重画：`build <板> fanout --from draw` |
| `corner` | 同一平面网络的两条线在焊盘和过孔外交叉或成 90° 以内 | 手画的连线；画的一步的缺陷 | 不是数据：重画后还在就记成工具问题 |
| `steps` | 一根线的线宽变了不止一次 | 几何一步的缺陷，或手改 | 同上 |
| `own_via` | 有自己过孔的球不够 | 产物就差了（`assign` 退出 1）；板上少了过孔 | 见第 6 节“有自己过孔的球不够” |
| `per_via` | 一个过孔接的球多于 `per_via` | 手改；别的组的铜接上了 | 查那个过孔 |
| `via_only` | 只要过孔的球没接过孔 | 产物没给它孔；板上被拆 | 看产物里这个球 |
| `reserve` | 规划留给某网络的位（`fan_plan.toml` 的 `[[bga.<ref>.reserve]]`）上有别的网络的过孔 | 补孔已经不放在留给别的网络的位上（#278：补孔的拒绝理由 `reserve`，报告的“没补上的”写“留给别的网络的位 n”），所以这一项不应出现；出现了就不是补孔放的：看那个过孔是谁的（产物的 `own_via`、第 3 级的 `room.at`、别的组的铜） | 查出是哪一步放的，报告 |
| `plan_only`、`plan` | （`unconnected = "low"` 时）板上的铜和只规划的球的计划冲突 | 别的组的铜进了计划的孔位或路径 | 挪那段铜，或让这些球有网络 |
| `lattice` | `mesh = "lattice"` 的网络有正交的球到球线或断头 | 手改；画的一步的缺陷 | 重画 |
| `caps` | 背面电容的焊盘没接过孔、外框里有别的网络的线或过孔、离别的铜太近、外框相交 | 器件画后被挪；摆件一步摆了它（`place.toml` 里有它） | 从 `place.toml [parts]` 去掉，`build <板> fanout --from draw` |
| `fill` | 补的过孔板上没有、离别的铜太近、在器件外框里，或板上留着不是这次的过孔（`stale`） | 板子在旧的产物上画过 | `build <板> fanout --from draw`（它先拆再画） |
| `neck` | 电源块里有过孔到球区边的最宽通路不到 `neck`，或块里有别的网络的线 | 别的组的线进了块；产物就窄（`power[].least`） | 看产物 `power`；不是扇出的线就挪 |
| `pad_block` | 垫块里有别的网络的线或焊盘；一路垫块分成了不该分的几块 | RK3568 每次都有一处（VDD_LOGIC 在 L6 上 2 块，#248） | 记下；#248 修之前接受，报告里列出 |
| `courtyard` | 两颗背面器件的外框重叠或相接，或焊盘近于 `part_gap` | 器件画后被挪；`part_gap` 和板厂能力不符 | 查那两颗 |
| `corridors`、`practice` | 只列出，不判（空球走廊的过孔和通路；和官方板对照的数） | — | 写进审查清单的对照项 |

排查时设 `PCB_FANOUT_DUMP=<目录>`（[调试用](GUIDE-keys.md#debug)），只重放出问题的那一步。两轮没到目标就停下来找原因，不得继续加时间或调权重。规则按厂商资料和官方板的做法定，不得为了某几个没摆上的器件单独放宽。

## 7. 怎么看结果

按这个顺序看，前面的不过就不看后面：

1. 高优先级球、差分对：必须全出。
2. 每个平面网络和小电源网络有自己过孔的球够数（产物 `own_via`，`short` 为 0）。
3. 低优先级球：必须全出；看上界是不是 proven，没证明的丢球可能只是没解完。
4. 器件：全部摆上；没摆上的，`capacitors.not` 列出原因和挡它的东西。
5. `geometry` 自检 0 条。几何发现只管规则区内：0 条不说明线头外面没有冲突。
6. 小电源 0.2 占比（`fan_geom.json` 的 `bga.<ref>.practice.small_first.all.at_02`，报告里 `0.2 及以上 …%`）：目标 83 % 左右（K348）；和前几条冲突时它让步。`small_line.thin` 里 `class` 为 `"A"` 的段应为空。没有小电源的板子：不适用，审查清单里写“不适用”。
7. 写进板子、填充、DRC、检查（`fanout` 的 `draw`、`drc`、`check` 子步；总结的 `DRC: hard types …; fan-out check: …` 一行，详细在 `out/fanout/drc.json`、`fanout_check.txt`）：硬错误为 0，扇出检查成立（第 6 节检查项表）。每次阶段合并前都做。

<a id="hard-errors"></a>
**硬错误**（口径来自 RK3568 的扇出评审，板子分支 `review/stage4o/counts.md`）：扇出阶段**预期会有**的类是 `silk_over_copper`、`silk_overlap`、`skew_out_of_range` 和 `length_out_of_range`（还没走线的线上的长度规则）、`track_dangling`、`via_dangling`（线头和过孔还没接东西），和未连接（`unconnected_items`：器件之间、没接平面的地孔）；**其余每一类都算硬错误**，例如 `clearance`、`shorting_items`、`tracks_crossing`、`hole_clearance`、`track_width`、`courtyards_overlap`、`solder_mask_bridge`、`isolated_copper`、`starved_thermal`。`own_via = "all"` 配 `fill` 会让很多别的网络的过孔穿过内层电源平面，出 `isolated_copper`（见第 6 节），判之前先确认原因。`build <板> fanout` 的 `drc` 子步按 `build.py` 的 `DRC_SOFT` 判，有硬错误类时退出 1；那张表和这里的口径相同。

注意：
- KiCad 每类最多列 199 条，看到 199 要当成“至少 199”。
- 产物 `capacitors.totals` 有两个间隙数：`pad_gap_min`（`part_gap` 管的焊盘对）和 `shared_pad_gap_min`（同网共孔、豁免的焊盘对）。拿 `pad_gap_min` 和 `[caps] part_gap` 比。
- `fan_geom.json` 有 `bent`（L1 网格到格外过孔的连线）和 `small_line`（小电源的微调和细段），读法在 [GUIDE-keys.md 第 4 节](GUIDE-keys.md#geometry-fixed)。

参考量级：RK3568 的基线 J12（[实测记录](GUIDE-records.md#runs)）。

<a id="copper"></a>
## 8. 求解之后推荐做的事

推荐（不是必须的步骤）：扇出画进板子之后，让 LLM 按产物把球区的大电源铜皮画一遍，看每路大电源的球和过孔连不连得上、最窄处多宽，再往后做。在副本上试过一次（RK3568，2026-12-18）；那次的原样命令、结果表和偏差在 [GUIDE-records.md](GUIDE-records.md#copper-trial)。只在副本上做，板子目录的文件不动。

**范围**：只画 SoC 大电源的领地，在领地所在的层上、球区内。不画：小电源线头以外的部分、地平面、球区外的铜皮（用户 2026-12-18）。产物里没有领地的芯片什么都不画；判据：`fan_assign.json` 的 `bga.<ref>` 没有 `outlines`，且 `fan_plan.toml` 没有 `[[bga.<ref>.block]]`。

**形状从哪来**：产物只有领地的数（`bga.<ref>.outlines` 每个（网络、层）只有 `area`、`pieces`、`holes`、`closed`），没有多边形。多边形必须从 `fan_plan.toml` 重建：取该层每个 `[[bga.<ref>.block]]` 的 `rects`，每个网络用 `planning.fanout.outline.pieces(本网络的 rects, 别的网络的 rects)` 求并（与 `planning.fanout.neck` 的调用相同）；重建的面积必须等于产物的 `area`。坐标：产物和规划文件是以 BGA 中心为原点的 mm；草图是板子局部 mm，草图写 `origin`（= `board.toml [board] origin`，板坐标 = 草图坐标 + origin）；规划坐标 = 局部坐标 − BGA 中心的局部坐标，BGA 中心从板子读。旋转不为 0 的 BGA：未试过。

**相邻领地之间的间隙**：规划工具的 `gap`（`[[bga.<ref>.block]]` 的 `gap`）只在它的模型里起作用：共用一条边的两块领地各让一半（`neck.py` 的 `Region`），领地本身是贴着的；画成铜皮必须把间隙画出来：每块领地从别的网络的领地退半个间隙（方形膨胀，边保持 0 / 90°）；T 字和角上剩下的窄处由后一个网络切掉角上的小方块。切角是产物以外的改动，必须逐个列出。**球区内取 0.2 mm**：规格档 C“电源层块间的缝”一行（球区外 0.5 mm，BGA 球区内 0.2 mm，用户 2026-12-18，main 069f414）。

**草图参数**（和工具缺省不同的，都写理由）：`gap` = 上面的间隙；`minedge 0.1`（缺省 0.2：退半个间隙后，规划工具 0.325 mm 的矩形台阶上留下 0.100 / 0.125 mm 的边；不磨平，磨平就改了形状）；`area <规则区> minwidth=<本板取值> layers=<层>`；`planes` 必须与 `board.toml [layers]` 的角色一致，所以草图必须放在板子目录里；`plane_clearance` 留缺省 0.127。

**步骤**（构建入口没有这一步，逐个调模块，都是 KiCad 的 python，经 `core.heavy`，一次一个）：

1. 文字规划（PWR-7）：每个多边形的顶点，要连的本网络过孔和球，里面的别的网络过孔。
2. `copper.cu_sketch check <草图>`，再加 `--board <板>`：0 错误。
3. 在副本上重新填充 + DRC（`build <副本> fanout --only drc`，报告 `out/fanout/drc.json`），记下“之前”。
4. `copper.cu_sketch apply <草图> <板>`：写成铺铜区。它清掉板上**所有**铺铜区的填充（垫块的也清），必须接着重新填充。
5. 重新填充 + DRC（同上），按类和“之前”比。
6. `copper.cu_sketch measure <板> --drc <DRC json> --json <out>`：每个铺铜区的填充面积、块数、碎片、最窄连接。
7. 图：`views.copper_view`（画填充），命令见第 2 节的 [图](#pictures)。`views.layer_view` 不画填充。

哪个数从哪来：填充面积、块数、最窄连接 = `cu_sketch measure`；DRC = `kicad-cli`；本网络过孔连上几个、球连上几个，工具里没有，试做用自己的脚本（板子分支 `copper_trial/scripts/conn_l3.py`）。这一步不用 `copper.supply_check`（它量每个球到**板边**的最窄截面；停在球区的铜皮到不了板边，每个球都读 0）和 `copper.copper_table`（要 `board.toml [copper.table] nets`；没有时拒绝：`<板子目录>\board.toml: copper.table.nets is missing`）。

**报告**，每路大电源一行：领地 / 铺铜区 / 填充面积（mm²），填充后块数，本网络过孔连上 / 总数，球连上 / 总数，最窄连接（mm，位置）；DRC 按类前后、未连接前后、有没有新类型和硬错误类型；切角、参数改动、两个别的网络过孔之间没填上铜的通道逐条列出。面积不作验收（第 2 节）；最窄连接和厂商指南的球附近铜宽不是同一个量，只并列。

## 9. 运行注意

- 求解单独跑，期间不要让电脑睡眠；整跑用时见 [实测记录](GUIDE-records.md#runs)（仅供参考，RK3568 约 2–3 小时）。开始整跑前至少留 6 GB 空闲内存（用户定的运行约束）。
- 重任务经 `core.heavy`（`assign` 自己就走它），不得绕开；同时跑几个见第 4 节 [同时跑几个](#concurrency)。
- 在副本上试参数，正式板只放最后一次。
- 改了工具先跑 `python -m Tools.KiCadDesignTools.regress`。
- 键名写错、写了删掉的键、值不合法：`assign` 退出 2，原文见第 6 节“数据被拒”。
