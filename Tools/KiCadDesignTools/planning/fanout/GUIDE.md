# BGA 扇出求解器使用说明

本文件每次用求解器都先读：词表、管什么、流程、准备数据、命令、参考设置、现象 → 键、怎么看结果、求解之后推荐做的事、运行注意。每一项板子数据**怎么定**在 [GUIDE-data.md](GUIDE-data.md)（新板子第一次准备数据时从头读一遍，第 2 节的流程在每一步指到它的小节）；键的说明在 [GUIDE-keys.md](GUIDE-keys.md)（改键、排查时读）；实测记录、拆分估算的参照点、球区铜皮的试做、待补项在 [GUIDE-records.md](GUIDE-records.md)（估时间、换芯片、查历史、做第 8 节时读）。

状态：定稿草案（[#242](https://github.com/immorcoding/PCB/issues/242)）。键名、缺省值、报错原文按 `integration/fanout-tools` 的 68d79e3 核对过（`data.py` 的载入检查为准；含 #259 清理、#263、#264–#268）；68d79e3 还没合进 `main`。每个键的完整含义在 `data.py` 开头，逐项历史在 `Tools/KiCadDesignTools/README.md`，#259 删了哪些键在代码旁的 `CLEANUP-259.md`，踩过的坑在 `docs/tools.md`（K 编号）。

读者是从零开始的 agent。照第 5 节的参考设置起步（新板子按第 5.1 节的步骤），按 [GUIDE-keys.md](GUIDE-keys.md#judge) 判断要改的键，出了问题查第 6 节。

**仅供参考**：本指南的用时、节点速率、内存数字都在一台电脑上测得，换机器会变；只作量级参考，不作承诺或阈值。那台电脑：Ryzen 7 8745H、8 核，睿频关闭，负载突变时硬复位过，重任务低优先级、每个只用 4 个逻辑核（第 9 节）。`limit = "seconds"` 时求解的时限是墙钟秒；`limit = "nodes"` 时是名义秒，节点上限让结果可重复，墙钟时间随机器变。球数、器件数、过孔数、占比是结果，不是性能数字。实测数字都是 8a7fce1 上的（[实测记录](GUIDE-records.md#runs)），68d79e3 上没有整跑过。

## 0. 词表

本说明里一个概念只用一个词。

| 词 | 指什么 |
|---|---|
| 球 | BGA 的一个焊球 |
| 高优先级球 | 第 1、2 级解的球：存储接口和晶振的信号球（第 1 级），加电源的球（第 2 级：地、大电源、小电源，和去耦器件接到的球）。写法：`[bga.<ref>.low]` 列出其余全部信号球（用户 2026-12-19，[GUIDE-data 8](GUIDE-data.md#priority)）。产物和标准输出的 `high-priority balls a / b` 只数要线头或要过孔的高优先级球（信号球、小电源、只要过孔的球），不数地和大电源的球（它们看过孔，第 7 节） |
| 低优先级球 | `[bga.<ref>.low]` 列出的信号球，第 3 级解 |
| 差分对 | `board.toml [pairs]` 声明的一对球，作为一个单元出线 |
| 平面网络 | `[[bga.<ref>.plane]]` 列出的网络：地和大电源 |
| 大电源 | `[[bga.<ref>.supply]]` 列出的平面网络，`planning.fanout.plan` 给它定块和出路 |
| 小电源 | `[[bga.<ref>.track]]` 写了 `width` 的条目的球，以线出去 |
| 线带 | 给一组小电源预留的一条路（过孔位、层、格点），`lanes.py` 铺 |
| 必保线带 | `must = true` 的小电源组的线带 |
| 尽量档线带 | 其余小电源组的线带，可以变细或放开 |
| 器件 | `[[bga.<ref>.cap]]` 列出的背面器件（电容等） |
| 孔位 | 过孔可以站的位置（四个球之间的中心） |
| 角孔位 | 一个球四个角上的孔位 |
| 有自己过孔的球 | 球能配到一个带着它被分配的狗骨、且不记给别的球的过孔（两球同孔只算一个；器件的多出过孔和补孔都不算）。原文 `data.OWN_TEXT`，[GUIDE-data 4](GUIDE-data.md#vias) |
| 多出过孔 | `[caps] more_vias` 加的、球自己的过孔以外的过孔，只给器件用 |
| 补孔 | 所有线画完、展宽之后给平面网络的空孔位加过孔（`[[plane]] fill`） |
| 级 | 三级求解的第 1 / 2 / 3 级（#259 起唯一的做法，[三级各做什么](GUIDE-keys.md#levels-steps)） |
| 摆位模型 | 摆器件的整数模型（第 2 级里） |
| 退让 | 器件挡了球时撤掉或挪动器件的轮次 |
| 计数 | 只求“最多出几个球”的求解 |
| 严格计数 | 带差分对单元规则的计数（#259 起各级模型总带这条规则） |
| 代价求解 | 球数钉住后求最少过孔、最少用贵层的求解（least）；时限内没有解时自动按 2 × 2 方块再解（[GUIDE-keys 第 5 节](GUIDE-keys.md#least-squares)） |
| 窗口 | `small_window` 一步：按区域重解尽量档小电源 |
| 0.2 占比 | 小电源在球区内宽度 ≥ 0.2 mm 的长度 ÷ 小电源在球区内的总长 |
| 求解类 | 一次求解的类名（如 `parts.count`、`least`；第 1 级加 `l1.`），速率表按它取速率 |
| 速率表 | `data.NODE_RATE`：每个求解类的节点 / 秒，在 RK3568 上量的；`limit = "nodes"` 时把秒数换成节点上限；0 = 这一类不解 |
| 名义秒 | `limit = "nodes"` 时预算读的虚拟钟秒数 |
| 墙钟秒 | 实际经过的秒数 |
| 证明 | 求解器的上界等于解（产物和日志里的 proven） |
| 整跑 | 从 `assign` 到 `geometry` 不中断地跑完一次 |
| 重放 | 用 `PCB_FANOUT_DUMP` 存下的输入只重跑一步 |
| 副本 | 板子目录的拷贝，试参数只在副本上做 |
| 产物 | `fan_assign.json` / `.txt` / `.log`、`fan_geom.json` / `.txt` |
| 进度行 | worker 写到 stderr 的 `[lanes HH:MM:SS] …` 行；`assign` 把 worker 的输出存进 `fan_assign.progress.log`（成功、失败都存，不入库） |
| 跟踪行 | 环境变量 `FANOUT_TRACE` 非空时 worker 写到 stderr 的行 |
| 几何发现 | `geometry` 自检列出的问题条目 |
| 球区 | 一颗 BGA 的规则区（RK3568 SoC：`BGA_SOC`） |
| 领地 | 一路大电源在一层上的 `[[bga.<ref>.block]]` 矩形的并（`fan_plan.toml`，`planning.fanout.plan` 写） |
| 铺铜区 | KiCad 的 zone；`cu_sketch apply` 按草图写 |
| 走廊 | 规划工具为一路大电源留空的孔位（`fan_plan.toml` 的 `[[bga.<ref>.reserve]]`），让它的铜到得了球区边 |
| 垫块 | 背面器件那一层上一路大电源的小块铜（`fan_plan.toml` 里 `layer` 为器件层的 `[[bga.<ref>.block]]`），画成铺铜区 `fanout-pad:<网络>` |
| 规划 | `planning.fanout.plan` 一步和它的产物 `fan_plan.toml` |
| 出边 | 线或大电源的铜离开球区的那一边（N / E / S / W，N 是板子的 −y） |
| 线组 | 一个 `[[group]]` 条目：同组的线同几层、同几边出 |
| 只要过孔的球 | `[[bga.<ref>.via_only]]` 点名的信号球：一个过孔，没有线头 |
| 不用的球 | `[bga.<ref>] unused` 列出的球：完全不管 |
| 厂商指南 | 芯片厂的硬件设计指南（RK3568：HDG、HS、CHK，见 wiki 各页的资料表） |
| 官方板 | 芯片厂的参考板（RK3568：LP4X 模板板、EVB1） |

用词约定：**必须** = 不这样做工具报错或结果不能用；**可以** = 允许，不做也对；**不得** = 禁止。

## 1. 它管什么

给一颗正交球阵的 BGA 定下来：每个球的过孔位、走哪层、从哪边出；小电源的线带；大电源必须连通的通道；器件的位置。结果画成规则区内的短线和过孔，线头停在规则区外 0.5 mm 左右，后面的布线从线头接着走。

边界：求解器不做完整的电源平面规划，只规划必要的连通性（每个电源的球、过孔、器件之间有路）和必要的垫块。（用户 2026-12-18）

不管：规则区外走线、等长、大面积铺铜。不支持：错列球阵、盲埋孔、盘中孔（`[bga.<ref>] via_at = "pad"` 是预留值，写了退出 2）。

<a id="flow"></a>
## 2. 流程：从原理图和摆位到球区铜皮

前提（前面的阶段做完、用户批过）：原理图和网表；BGA 和对端器件摆好，每颗 BGA 有规则区（`place.toml [rule_areas]`）；叠层和层用途（`board.toml [layers] roles`、`DESIGN.md` 第 3 节）；规则文件由 `make_project` 写过。命令都带前缀 `python -m Tools.KiCadDesignTools.`（第 4 节）。“怎么定”一栏指到 [GUIDE-data.md](GUIDE-data.md) 的小节：那一步要做的每个决定都在那里，按问题、判据、依据、谁定、写法、RK3568 的例子、常见错法讲。

| 步 | 做什么 | 命令 | 读 | 写出 | 怎么定 |
|---|---|---|---|---|---|
| 1 | 地、电源网络；差分对和它们的类 | 手写 | 原理图、`DESIGN.md` 第 4、6、8 节 | `board.toml [power]`、`[pairs]`、`[[pairs.class]]`、`[[pairs.group]]` | [GUIDE-data 3](GUIDE-data.md#power)、[7](GUIDE-data.md#pairs) |
| 2 | 规则区的区内值、最短线段系数 | 改了 `[rule_areas]` 才跑 `project.make_project <板>`（构建的 `project` 一步） | `place.toml [rule_areas]`、规格档 | 规则文件 | [GUIDE-data 2](GUIDE-data.md#rules) |
| 3 | 导出几何 | `planning.bga_dump <板>`（KiCad 的 python） | 板文件、规则文件 | `out/plan/geo.json` | — |
| 4 | 写 `fan.toml` 的板子数据 | 手写 | `geo.json`、`DESIGN.md`、wiki | `[bga.<ref>]` 和它的子表、`[[group]]`、`[[pin]]`、`[caps]` 的板子数据、`[pairs]`、`[reference.<ref>]` | [GUIDE-data 1–11](GUIDE-data.md#bga) |
| 5 | 抄设置块 | 手写 | 第 5 节 | `[solve]`、`[caps]` 的参考键、`[[plane]] fill` | [GUIDE-data 12](GUIDE-data.md#settings) |
| 6 | 规划大电源 | `planning.fanout.plan <板>` | `fan.toml`、`geo.json` | `fan_plan.toml`、`.txt`、`.png`；退出 0（每路都有出路）才往下 | [GUIDE-data 3](GUIDE-data.md#power) |
| 7 | 用户看规划 | — | `fan_plan.png`、`fan_plan.txt` | —（#204：人看过以后才开始扇出） | [GUIDE-data 3](GUIDE-data.md#power) |
| 8 | 求解 | `planning.fanout.assign <板>` | `fan.toml`、`fan_plan.toml`、`geo.json` | `fan_assign.json`、`.txt`、`.log`、`.progress.log` | 第 7 节、第 6 节；[GUIDE-data 13](GUIDE-data.md#after) |
| 9 | 画几何并自检 | `planning.fanout.geometry <板>` | `fan_assign.json` | `fan_geom.json`、`.txt`；几何发现 0 条 | [GUIDE-data 13](GUIDE-data.md#after) |
| 10 | 写进板子、板上检查 | `build <板> route` | 产物 | 板文件、扇出检查报告；KiCad DRC 先重新填充（第 7 节） | [GUIDE-data 13](GUIDE-data.md#after) |
| 11 | 球区的大电源铜皮（推荐） | 第 8 节 | 产物、`fan_plan.toml` | 副本上的铺铜区和报告 | 第 8 节 |
| 12 | 交用户审查 | — | — | 审查清单（PROC-11） | — |

第 4 步之前把 [GUIDE-data.md 末尾的清单](GUIDE-data.md#checklist)逐项填完；标“用户定”的项没有用户的答复不得开始第 6 步。

在整块板里，扇出之后是规则区外布线、等长；**大部分布线完成后再铺大面积铜皮**，那时才看得出剩多少空间。

大电源的宽度分两次定：第 6 步只保底线（每路连得通，留得出厂商指南要求的总宽），铺大面积铜皮时再按剩余空间尽量铺宽，并按厂商指南的总宽验收。底线满足后，求解不再为大电源多占孔位。

第 6 步不得省：走廊和孔位现在不占住，会被信号用掉，最后想铺也连不通。第 10 步画出来的铜皮面积不作验收，只看线、孔、焊盘、间距。（用户 2026-12-16）

已知问题：第 10 步画垫块时，相邻电源的垫块会互相挖掉铜（[#253](https://github.com/immorcoding/PCB/issues/253)），铺铜阶段修。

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
| 每个电源、地网络有几个球要有自己的过孔 | `[[bga.<ref>.plane]]`、`[[bga.<ref>.track]]` 的 `own_via`（或整除的 `ratio`），**按网络**；缺省 `"all"` = 每球一个 | 厂商指南加仿真；最保守：只有地共用 | [4](GUIDE-data.md#vias) |
| 地和大电源的过孔怎么连 | `[[bga.<ref>.plane]]` 的 `per_via`、`reach`、`mesh`、`link`、`thin`、`fill`；`[share]` | 厂商指南、官方板 | [4](GUIDE-data.md#vias) |
| 器件 | `[[bga.<ref>.cap]]` 的 `refs`、`signal`；`[caps]` 的板子数据 | 原理图、参考设计；间距由用户定 | [5](GUIDE-data.md#parts) |
| 可用层、出边、线组 | `fan.toml [bga.<ref>]`、`[[group]]` | 层用途；布局（对方器件在哪边） | [1](GUIDE-data.md#bga)、[6](GUIDE-data.md#groups) |
| 差分对 | `board.toml [pairs]`、`[[pairs.class]]`；`fan.toml [pairs]` | 接口要求；线宽间隙由用户定 | [7](GUIDE-data.md#pairs) |
| 低优先级球 | `[bga.<ref>.low]`、`unconnected` | 按用户 2026-12-19 的规则（存储、晶振、电源以外都低）；例外由用户定 | [8](GUIDE-data.md#priority) |
| 只要过孔的球、不用的球 | `[[bga.<ref>.via_only]]`、`[bga.<ref>] unused` | 原理图；不用的球由用户定 | [9](GUIDE-data.md#via-only) |
| 人工指定 | `[[pin]]` | 尽量少用，写明理由 | [10](GUIDE-data.md#pins) |
| 官方板对照 | `[reference.<ref>]` | wiki 里的官方板数 | [11](GUIDE-data.md#reference) |
| 设置块和权重 | `[solve]`、`[caps]`、`[cost]` | 第 5 节；`[cost]` 照 RK3568 | [12](GUIDE-data.md#settings) |

`fan_plan.toml`、`fan_assign.json`、`fan_geom.json` 都是产物，不得手改；要干预就改 `fan.toml` 再重跑（已知例外：验证过的整跑用的 `fan_plan.toml` 是手改过的，见第 5 节的已验证范围）。官方板的坐标不得抄进来，只用它的规则和统计数对照。

## 4. 命令

都带前缀 `python -m Tools.KiCadDesignTools.`，参数是板子目录。

| 步骤 | 命令 | 产物 |
|---|---|---|
| 导出 | `planning.bga_dump <板>`（KiCad 的 python） | `geo.json` |
| 大电源规划 | `planning.fanout.plan <板>` | `fan_plan.toml`、`.txt`、`.png` |
| 求解 | `planning.fanout.assign <板>` | `fan_assign.json`、`.txt`、`.log`、`.progress.log` |
| 画几何并自检 | `planning.fanout.geometry <板>` | `fan_geom.json`、`.txt` |
| 写进板子、板上检查 | `build <板> route`（里面调 `draw` 和 `check`） | 板文件、检查报告 |

`assign` 的选项：`--fan FILE`（别的数据文件）、`--out DIR`、`--time S`（覆盖 `[solve] time`）、`--share never|auto|always`（覆盖 `[share] mode`）、`--capacity`（只数能出几个球）。

退出码：
- `assign`：0 全部出来；1 有东西没做到（有球没出来、电源球没过孔、某个网络有自己过孔的球少于 `own_via` / `ratio` 要的数、必保小电源没到档宽、差分对不成对；产物照写）；2 数据有问题；3 产物自查不过（`  CHECK …` 行）。
- `geometry`：0 干净；1 有漏画或有问题；2 数据有问题。
- 器件没摆上**不影响** `assign` 的退出码，要看产物 `capacitors.not`。

输出在哪里：
- `assign` 的标准输出：每颗 BGA 一行 `U1: N / M out (…), vias …, shared …, no via …; solve …, … s`，再有 `  high-priority balls … (bound …); low-priority balls … (bound …, proven|not proven; …)`、每个平面网络一行 `  <网络>: N balls, M with a via of their own (at least K[, J short]), V vias, …`、小电源网络差了时 `  <网络>: … at least K: J short (…)`、`  fill <net>: N vias added (a -> b), …`、`  pair …: …`、`  left: …`、`  CHECK …`。
- 进度行和跟踪行写在 worker 的 stderr；`assign` 经 `core.heavy.run` 起 worker，把它的输出写进产物旁的 `fan_assign.progress.log`（成功、失败都写，#259）。本说明里引用的进度行原文是给读这个文件时对照用的，判断时先看产物字段。

<a id="reference-settings"></a>
## 5. 参考设置

代码缺省和下面的参考设置不一样（例如代码缺省 `lanes = "must"`、`unknown = "stop"`、`small_window` 关）；#259 决定不改缺省（`CLEANUP-259.md` 的 Decisions after the re-sort），所以**必须**把下面整块抄进 `fan.toml`。#259 删掉的键（`levels`、`level1`、`unit_nodes`、`least_at_limit`、`neck_by`、`small_window_hold` / `_frozen` / `_lines`、`[caps] solve`、`best_effort`、`[geometry] fill` 等）现在是固定做法，写了 `assign` 退出 2（[删掉的键](GUIDE-keys.md#gone)）。行尾标 `[按板子]` 的行按注释判断，其余行不得省掉。

```toml
[solve]
plan = "file"          # [按板子] 有 [[bga.<ref>.supply]] 时写（读 planning.fanout.plan 写的 fan_plan.toml）；没有大电源的板子不写
small_first = "lanes"
lanes = "choose"
limit = "seconds"      # [按板子] 新板子必须 "seconds"。J4–J8、F 写 "nodes"：只因速率表是在 RK3568 上量的（第 5.1 节）
unknown = "go"
plane_move = "all"     # [按板子] 只在有背面器件（[[bga.<ref>.cap]]）时起作用；没有时写不写产物相同（#263）
lanes_back = "count"
small_window = "C"
# [按板子] 下面三行的值是 J4–J8 副本写的，那里是名义秒（limit = "nodes"）；"seconds" 时是墙钟秒；新板子的值：无数据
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

设置块之外，#267 起每个 `[[plane]]`、`[[track]]` 条目的 `own_via` 是必须想过的板子数据：不写 = `"all"`（每个球都要有自己的过孔），做不到时 `assign` 退出 1；有 `join = "ball"` 的 `[[track]]` 条目不写会被拒（[GUIDE-data 4](GUIDE-data.md#vias)）。

来源：RK3568 副本的整跑 J4–J8；J8 是这组设置在 8a7fce1 上的一次不中断整跑（[实测记录](GUIDE-records.md#runs)）。那时的块还多写了 #259 删掉的键，值就是现在的固定做法；和 J4–J8、F 的差别只有 `limit` 一行（它们是 `"nodes"`）。每一行的含义和为什么在 [GUIDE-keys.md](GUIDE-keys.md#reference)；`limit`、`plane_move`、`time` 等三行在 [按板子判断](GUIDE-keys.md#judge)。

已验证范围：RK3568 副本 J4–J8，和板子分支上的正式整跑 F（8a7fce1，标签 `stage4-verF`，产物与 J8 相同），都是 `limit = "nodes"`，都在 #259、#263–#268 之前。68d79e3 上这组设置的整跑：未验证。J9（9ae1270，即分支 `tools/261-plan-release` 的头：8a7fce1 加 #261，没有 #259、#263–#268）整跑 RK3568，`assign` 退出 3、`geometry` 退出 1，两处缺陷由 #268 修（K360）；修后没有整跑记录。F 的 `fan.toml` 在 68d79e3 上被拒：它写了 11 个删掉的键（按 `data.gone` 核对过），`[[track]]` 条目 1、6 有 `join = "ball"` 而没写 `own_via`。这组设置配 `limit = "seconds"` 的整跑：未验证。这几次用的 `fan_plan.toml` 都**不是** `planning.fanout.plan` 直接写出的：手删了 14 个预留孔位（93 → 79）；这 14 个是在一份做完的分配上量出来的（被占后本路电源的宽度不降），规划工具在分配之前没有这份数据，重复不了（K351，[实测记录](GUIDE-records.md#runs)）。规划工具写出的规划文件配这组设置：未验证（[#261](https://github.com/immorcoding/PCB/issues/261)）。别的芯片：未验证。

<a id="new-board"></a>
### 5.1 新板子的步骤

“新板子”= RK3568 副本以外的任何板子。都在副本上做。

1. 准备数据（第 2 节的第 1–7 步，逐项按 [GUIDE-data.md](GUIDE-data.md)），跑 `planning.fanout.plan`。68d79e3 的规划工具有一个已知缺陷：一条走廊的预留可能关掉旁边的线上孔位，读回后有球没有孔位（K350；修复在分支 `tools/261-plan-release`，未合并）。
2. 把上面的块抄进 `fan.toml`：`limit = "seconds"`，不写 `node_rate`；没有大电源就不写 `plan`。
3. 没有背面器件的板子：参考设置没有在这种板子上验证过。#259 的记录：`small_first = "lanes"` 在没有 `[[cap]]` 器件时不给尽量档小电源铺线带（夹具 fanout_small 的线变细、没并线，`CLEANUP-259.md` Batch 2 first try）；#188 的小电源一级（`small_first = true` 等）是给这种板子留的做法，没在实板上量过。照抄前先带着这两条问用户。
4. 大板子先做计时试跑（[拆分判断](GUIDE-keys.md#split)）。
5. 跑 `assign`、`geometry`，按第 7 节的顺序看结果。另外读这几处，判断结果是否可能随机器负载变：
   - `fan_assign.txt` 的 `三级求解（[solve] levels = "three"）：` 段（键已删，报告仍印这个标题），每级一行 `… s，N 次求解（K 次撞时限），最大模型 V 变量 / C 约束`；K > 0 的级可能不可重复；
   - 产物 `bga.<ref>.levels`（每级 `at_limit`、`largest`）；
   - 标准输出 `low-priority balls a / b (bound c, proven|not proven; …)`。
6. K 都是 0：没有求解撞时限，留在 `"seconds"`。各步的总预算（如 `route_time`、退让）仍读墙钟：产物 `route_cut` 非空、或 `capacitors.not` 里有 `why` 为 `"time"` 时，那一步也可能随负载变。整跑两次是否逐字相同：未验证。
7. K > 0 且需要可重复：现在没有办法。`"nodes"` 要有本板、本机量的速率，而标定工具还没有（[#262](https://github.com/immorcoding/PCB/issues/262)），手工量法没有验证过。所以继续用 `"seconds"`，在报告里写明哪一级撞了时限、结果可能随负载变。不得写 `limit = "nodes"` 去借 RK3568 的表（不写 `node_rate` 就是借它）：速率 0 的类在别的板子上整类不解，器件可能一颗都不摆（[速率表](GUIDE-keys.md#rate-table)）。
8. 若已经写了 `"nodes"` 而出现第 6 节“器件为 0 或明显偏少”那一行的现象，改回 `"seconds"` 重跑。

`[caps]`（`part_gap`、`per_via` 等）、`[cost]`、`[[plane]]` 的其余键是板子数据和权重，不在参考设置里；RK3568 J4–J8 写的值列在 [板子取值](GUIDE-keys.md#board-values)。参考设置没写的 `[solve]` 键（`seed`、`threads`、`prove`、`engine` 等），J4–J8 副本要么没写、要么写的就是代码缺省。

## 6. 现象 → 键

先确认是不是在副本上、参考设置是否整块抄了（第 5 节），再查下表。“先查”一栏的链接指到 [GUIDE-keys.md](GUIDE-keys.md) 的小节。

| 现象 | 判据（原文或字段） | 先查 | 依据 |
|---|---|---|---|
| **数据被拒** | | | |
| 写了删掉的键 | `assign` 退出 2，`fan.toml: <路径>: key(s) or value(s) of an old way, gone (issue 259; take them out): [solve] levels: …` | 删掉那一行（[删掉的键](GUIDE-keys.md#gone)） | `data.GONE` |
| 写错键名 | `fan.toml: <路径>: [solve] unknown key(s) [...]` | 对照 [GUIDE-keys.md](GUIDE-keys.md) | `data.load` |
| `ratio` 除不尽 | `… ratio = … asks each net for balls / ratio balls …; for N of its nets that is not a whole number, and the tool does not round it` | 改写 `own_via`，报错里给了每个网络的两个整数 | #267 |
| **结果不对或不可重复** | | | |
| 器件为 0 或明显偏少，摆位的求解很快结束 | `capacitors.not` 里 `why` 为 `"time"`、`text` 为 `a free position was left (the placing model stopped at its limit)`；`fan_assign.log` 里求解步 `"status": 1`、`"seconds": 0.0`、没有 `objective`，或 `"message": "node limit 0"` | [`limit`](GUIDE-keys.md#key-limit) 改 `"seconds"`；[速率表](GUIDE-keys.md#rate-table)（0 = 不解） | `CLEANUP-259.md` Batch 1b |
| 两次运行结果不同 | `limit = "seconds"` 且 `fan_assign.txt` 三级求解行 `（K 次撞时限）` 的 K > 0（产物 `levels.<n>.at_limit`）；`limit = "nodes"` 时产物 `limit.safety` 非空 | [`limit`](GUIDE-keys.md#key-limit)；第 5.1 节第 7 步；机器是否被别的作业占着 | K339 |
| **球或过孔不够** | | | |
| 有自己过孔的球不够 | `assign` 退出 1；标准输出 `  <网络>: … (at least K, J short)`；产物 `own_via.<网络>` 的 `short`、`lacking`（每个球为什么没有：`shares` / `tied` / `none` / `left`） | 数据：[`own_via`](GUIDE-data.md#vias) 的数有没有出处；不是加时间 | #267 |
| 低优先级球少一两个、没证明 | `low-priority balls a / b (bound c, not proven; …)`；`  CHECK <ref>: the low-priority level stopped at its time limit: …` | [`time`](GUIDE-keys.md#key-time)（看重试后是否证到）；[`unknown`](GUIDE-keys.md#key-unknown) | K340 |
| 前一步说能出，路径一步丢 | 产物 `path_rounds` 非空；`fan_assign.log` 的 `split_why` | 不是键（#259 起各级模型总带差分对单元规则）；先看丢的是哪个球、谁占了它的路，不要先加时间 | K288、K340 |
| 低优先级球被尽量档线带挡住 | 进度行 `lanes put back: <线带> full (R3 round), R 3: no (status …)`；`fan_assign.txt` 的线带段 | [`lanes_back = "count"`](GUIDE-keys.md#key-lanes-back)；[`lanes = "choose"`](GUIDE-keys.md#key-lanes) | K343、K345、K349 |
| 退让撤了器件，第 3 级球却全出 | `capacitors.not` 里 `why` 为 `"ball"`、`text` 为 `given way to ball X` | [`plane_move = "all"`](GUIDE-keys.md#key-plane-move) | K349 |
| 第 3 级挪了平面过孔后差分对拆开 | 差分对记录 `fail` 有 `room` / `join` / `far`，并有 `moved`、`moved_count`（报告点名挪过的过孔） | [`plane_move`](GUIDE-keys.md#key-plane-move)；看点名的过孔 | #263 |
| 第 3 级用退让的平面过孔集不够 | 进度行 `low-priority level: N out with the back-off count's moved plane vias (M), the count had K: every plane via free` | 正常回退，不改键；这一批会变慢 | K349 |
| 退让前的计数没有结果 | `  CHECK <ref>: the low-priority count before the parts found nothing in its time ([solve] unknown = "go"): …` | [`cap_time`](GUIDE-keys.md#key-cap-time)、[`time`](GUIDE-keys.md#key-time) | issue 228 |
| 差分对不同出 | `  pair <名> (…): …` | `[pairs] join`、`uncoupled`（板子数据） | issue 222 |
| **器件放不满** | | | |
| 某类器件缺 | `capacitors.not` 里 `why` 为 `"site"` / `"room"` | [`more_vias = true`](GUIDE-keys.md#key-more-vias)；[`one_more = true`](GUIDE-keys.md#key-one-more) | K346、K349 |
| `one_more` 没多摆上 | 产物 `capacitors.one_more.asked[]` 的 `why`：`"no solution"`（每个半径都没解）、`"left"`（找到但丢球）、`"not proven"`（计数没证明，换下一个半径）、`"kept"` | `"no solution"`：不放宽规则（K346 的强制试验里缺的器件都“放得下但要换掉别的”）；`"left"`：工具自己加行再问，三个半径都不保留时保持原状态；`"not proven"`：[`time`](GUIDE-keys.md#key-time) | K346、K349（J6）、#259 |
| 器件为球让路 | `capacitors.not` 里 `why` 为 `"ball"` | [`plane_move`](GUIDE-keys.md#key-plane-move)；[`corner_rows`](GUIDE-keys.md#key-corner-rows) 保持 `false` | J5 |
| 器件超时 | `capacitors.not` 里 `why` 为 `"time"` | [`cap_time`](GUIDE-keys.md#key-cap-time)；[`engine`](GUIDE-keys.md#key-engine) | K339 |
| **太慢** | | | |
| 某一级特别久 | `第 N 级 … s，K 次求解（J 次撞时限），最大模型 V 变量` | [拆分判断](GUIDE-keys.md#split)；根节点不受节点上限约束 | K339 |
| 第 3 级慢 | 进度行出现 `… every plane via free` | 正常回退的代价；J2（全部平面过孔放开）第 3 级两个多小时，所以先只放开退让挪动的那些（[`plane_move`](GUIDE-keys.md#key-plane-move)） | K349 |
| `one_more` 很久 | `capacitors.one_more.asked` 的条数和 `seconds` | 上限估算：3 个半径 × 最多 3 轮 × 300 名义秒 = 2700 名义秒，另加每个找到的解一次严格计数（`model.ONE_MORE_*`） | 68d79e3 代码 |
| 路径一步久 | 跟踪行 `clock route_time: spent` | [`route_time`](GUIDE-keys.md#key-route-time) | issue 196 |
| **几何或检查发现** | | | |
| 小电源线上的短段 | `fan_geom.txt` 的 `short` | 不是键：`small_window = "C"` 时窗口规则随它（工具把那段直线画细再画，产物 `thin_back`） | K348、K349 |
| 小电源细段 A 类不为空 | `fan_geom.json` 的 `small_line.thin` 里 `class` 为 `"A"` 的段，看 `left` | 不是键（[小电源的通道内微调](GUIDE-keys.md#small-line)）；短于一个折：[`min_seg_k`](GUIDE-keys.md#key-min-seg-k) | #265、#266 |
| 垫块被切成几片 | `pad_block`；`fanout.check` 的垫块项 | 不是键：#268 起摆位模型看三颗器件的组合，三个切口合起来才切断的仍看不见 | #248、K360 |
| 补孔落在规划的路上 | `fanout.check` 的 `plan` 项（只作提示） | 不是键：补孔总在展宽之后、只按画出来的铜判断 | README（issue 252） |
| 相邻垫块互相挖铜 | 板上检查 | 不是键 | #253 |

排查时设 `PCB_FANOUT_DUMP=<目录>`（[调试用](GUIDE-keys.md#debug)），只重放出问题的那一步。两轮没到目标就停下来找原因，不得继续加时间或调权重。规则按厂商资料和官方板的做法定，不得为了某几个没摆上的器件单独放宽。

## 7. 怎么看结果

按这个顺序看，前面的不过就不看后面：

1. 高优先级球、差分对：必须全出。
2. 每个平面网络和小电源网络有自己过孔的球够数（产物 `own_via`，`short` 为 0）。
3. 低优先级球：必须全出；看上界是不是 proven，没证明的丢球可能只是没解完。
4. 器件：全部摆上；没摆上的，`capacitors.not` 列出原因和挡它的东西。
5. `geometry` 自检 0 条。
6. 小电源 0.2 占比（`fan_geom.json` 的 `bga.<ref>.practice.small_first.all.at_02`，报告里 `0.2 及以上 …%`；窗口前后见 `fan_assign.json` 的 `small_window.at02_field`，单位 mm）：目标 83 % 左右（K348）；和前几条冲突时它让步。`small_line.thin` 里 `class` 为 `"A"` 的段应为空。
7. 在**副本**上画出来，跑 KiCad DRC：硬错误为 0。每次阶段合并前都跑。

注意：
- KiCad 每类最多列 199 条，看到 199 要当成“至少 199”。
- 这一步正常会有的：悬空线头、没接平面的地孔、器件之间未连接。
- DRC 前先重新填充（`kicad-cli pcb drc --refill-zones`）：画的一步写了垫块的铺铜区，不填充时多报悬空过孔（J8：768 条 / 未连接 310，填充后 759 / 309）。
- 产物 `capacitors.totals` 有两个间隙数：`pad_gap_min`（`part_gap` 管的焊盘对）和 `shared_pad_gap_min`（同网共孔、豁免的焊盘对）。拿 `pad_gap_min` 和 `[caps] part_gap` 比（按 J8 的记录算：0.300 / 0.175 mm，`CLEANUP-259.md` Batch 3）。
- `fan_geom.json` 有 `bent`（L1 网格到格外过孔的连线）和 `small_line`（小电源的微调和细段），读法在 [GUIDE-keys.md 第 4 节](GUIDE-keys.md#geometry-fixed)。

参考量级：RK3568 的 J8、F 两行（[实测记录](GUIDE-records.md#runs)，8a7fce1 上的）。

<a id="copper"></a>
## 8. 求解之后推荐做的事

推荐（不是必须的步骤）：扇出画进板子之后，让 LLM 按产物把球区的大电源铜皮画一遍，看每路大电源的球和过孔连不连得上、最窄处多宽，再往后做。在副本上试过一次（RK3568，2026-12-18）；那次的原样命令、结果表和偏差在 [GUIDE-records.md](GUIDE-records.md#copper-trial)。只在副本上做，板子目录的文件不动。

**范围**：只画 SoC 大电源的领地，在领地所在的层上（RK3568：L3）、球区内。不画：小电源线头以外的部分、地平面、球区外的铜皮（什么时候做不在本指南范围内，用户 2026-12-18）。产物里没有领地的芯片什么都不画；判据：`fan_assign.json` 的 `bga.<ref>` 没有 `outlines`，且 `fan_plan.toml` 没有 `[[bga.<ref>.block]]`（RK3568：U2、U3 两颗 DDR3）。

**形状从哪来**：产物只有领地的数（`bga.<ref>.outlines` 每个（网络、层）只有 `area`、`pieces`、`holes`、`closed`），没有多边形。多边形必须从 `fan_plan.toml` 重建：取该层每个 `[[bga.<ref>.block]]` 的 `rects`，每个网络用 `planning.fanout.outline.pieces(本网络的 rects, 别的网络的 rects)` 求并（与 `planning.fanout.neck` 的调用相同）；重建的面积必须等于产物的 `area`（试做时到小数点后 4 位相同）。坐标：产物和规划文件是以 BGA 中心为原点的 mm；草图是板子局部 mm，草图写 `origin`（= `board.toml [board] origin`，板坐标 = 草图坐标 + origin）；规划坐标 = 局部坐标 − BGA 中心的局部坐标，BGA 中心从板子读。旋转不为 0 的 BGA：未试过。

**相邻领地之间的间隙**：规划工具的 `gap`（`[[bga.<ref>.block]]` 的 `gap`，RK3568 0.2 mm）只在它的模型里起作用：共用一条边的两块领地各让一半（`neck.py` 的 `Region`），领地本身是贴着的；画成铜皮必须把间隙画出来。试做的做法：每块领地从别的网络的领地退半个间隙（方形膨胀，边保持 0 / 90°）；T 字和角上只剩 0.1 / 0.141 mm，再由后一个网络切掉角上的小方块（顺序 VCC_DDR、VDD_CPU、VDD_LOGIC、VDD_GPU、VDD_NPU；4 处，各 0.1 × 0.1 mm）。切角是产物以外的改动，必须逐个列出。**球区内取 0.2 mm**：规格档 C“电源层块间的缝”一行（球区外 0.5 mm，BGA 球区内 0.2 mm，用户 2026-12-18，main 069f414）。RK3568 的 `DESIGN.md` 本板取值仍写 0.5 mm、没有分球区内外（未改）。

**草图参数**（和工具缺省不同的，都写理由）：`gap` = 上面的间隙；`minedge 0.1`（缺省 0.2：退半个间隙后，规划工具 0.325 mm 的矩形台阶上留下 0.100 / 0.125 mm 的边，`check` 报 6 个 `[short-edge]`；不磨平，磨平就改了形状）；`area <规则区> minwidth=<本板取值> layers=<层>`（RK3568：`area BGA_SOC minwidth=0.1 layers=L3`，`DESIGN.md` 本板取值 0.10 mm）；`planes` 必须与 `board.toml [layers]` 的角色一致，所以草图必须放在板子目录里；`plane_clearance` 留缺省 0.127。

**步骤**（构建入口没有这一步，逐个调模块；KiCad 的任务经 `core.heavy`，一次一个）：

1. 文字规划（PWR-7）：每个多边形的顶点，要连的本网络过孔和球，里面的别的网络过孔。
2. `copper.cu_sketch check <草图>`，再加 `--board <板>`：0 错误。
3. 在副本上重新填充 + DRC（`kicad-cli pcb drc --refill-zones --save-board --severity-all`，经 `core.heavy.kicad_cli`），记下“之前”。
4. `copper.cu_sketch apply <草图> <板>`：写成铺铜区。它清掉板上**所有**铺铜区的填充（垫块的也清），必须接着重新填充。
5. 重新填充 + DRC，按类和“之前”比。
6. `copper.cu_sketch measure <板> --drc <DRC json> --json <out>`：每个铺铜区的填充面积、块数、碎片、最窄连接。
7. 图：`views.copper_view`（画填充）。`views.layer_view` 不画填充，前后两组图逐字节相同。

哪个数从哪来：填充面积、块数、最窄连接 = `cu_sketch measure`；DRC = `kicad-cli`；本网络过孔连上几个、球连上几个，工具里没有，试做用自己的脚本（板子分支 `copper_trial/scripts/conn_l3.py`，KiCad 的 python）。这一步不用 `copper.supply_check`（它量每个球到**板边**的最窄截面，要 `board.toml [supply_check]`；停在球区的铜皮到不了板边，每个球都读 0）和 `copper.copper_table`（要 `board.toml [copper.table] nets`，还读 `<out>/measure.json`、`<out>/drc.json`；没有时拒绝：`<板子目录>\board.toml: copper.table.nets is missing`）。

**报告**，每路大电源一行：领地 / 铺铜区 / 填充面积（mm²），填充后块数，本网络过孔连上 / 总数，球连上 / 总数，最窄连接（mm，位置）；DRC 按类前后、未连接前后、有没有新类型和硬错误类型；切角、参数改动、两个别的网络过孔之间没填上铜的通道逐条列出。面积不作验收（第 2 节）；最窄连接和厂商指南的球附近铜宽不是同一个量，只并列。

## 9. 运行注意

- 求解单独跑，期间不要让电脑睡眠；整跑用时见 [实测记录](GUIDE-records.md#runs)（仅供参考）。R3 的求解进程峰值工作集 1253 MB、私有 2167 MB，最少空闲内存 17.0 GB（K345）。
- 重任务怎么跑是这台电脑现在的设置，写死在 `core/heavy`：同时最多 3 个（`SLOTS`），每个 4 个逻辑核（`CORES`），低于正常优先级；开始整跑前至少留 6 GB 空闲内存（用户定的运行约束）。这些不是求解器的规则；[#260](https://github.com/immorcoding/PCB/issues/260)（已开、搁置）会让它们可设置。
- 重任务经 `core.heavy`（`assign` 自己就走它），不得绕开。
- 在副本上试参数，正式板只放最后一次。
- 改了工具先跑 `python -m Tools.KiCadDesignTools.regress`。
- 键名写错、写了删掉的键、值不合法：`assign` 退出 2，原文见第 6 节“数据被拒”；#244 分支的 `least_free`、`least_squares` 在 68d79e3 里没有，不得写。
