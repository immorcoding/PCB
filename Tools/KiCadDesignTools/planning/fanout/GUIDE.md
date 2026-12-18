# BGA 扇出求解器使用说明

状态：定稿草案（[#242](https://github.com/immorcoding/PCB/issues/242)）。键名、缺省值、日志原文按分支 `tools/252-more-vias` 的 8a7fce1 核对过；这个分支还没合并（第 13 节）。每个键的完整含义在 `data.py` 开头，逐项历史在 `Tools/KiCadDesignTools/README.md`，踩过的坑在 `docs/tools.md`（K 编号）。

读者是从零开始的 agent。照第 5 节的参考设置起步，按第 6 节判断要改的键，出了问题查第 7 节。

## 0. 词表

本说明里一个概念只用一个词。

| 词 | 指什么 |
|---|---|
| 球 | BGA 的一个焊球 |
| 高优先级球 | `[bga.<ref>.low]` 没列出的信号球（含差分对） |
| 低优先级球 | `[bga.<ref>.low]` 列出的信号球 |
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
| 多出过孔 | `[caps] more_vias` 加的、球自己的过孔以外的过孔 |
| 补孔 | 所有线画完后给平面网络的空孔位加过孔 |
| 级 | `levels = "three"` 的第 1 / 2 / 3 级（第 8 节） |
| 摆位模型 | 摆器件的整数模型（第 2 级里） |
| 退让 | 器件挡了球时撤掉或挪动器件的轮次 |
| 计数 | 只求“最多出几个球”的求解 |
| 严格计数 | 带差分对单元规则（`unit_nodes`）的计数 |
| 代价求解 | 球数钉住后求最少过孔、最少用贵层的求解（least） |
| 窗口 | `small_window` 一步：按区域重解尽量档小电源 |
| 0.2 占比 | 小电源在球区内宽度 ≥ 0.2 mm 的长度 ÷ 小电源在球区内的总长 |
| 名义秒 | `limit = "nodes"` 时预算读的虚拟钟秒数 |
| 墙钟秒 | 实际经过的秒数 |
| 证明 | 求解器的上界等于解（产物和日志里的 proven） |
| 整跑 | 从 `assign` 到 `geometry` 不中断地跑完一次 |
| 重放 | 用 `PCB_FANOUT_DUMP` 存下的输入只重跑一步 |
| 副本 | 板子目录的拷贝，试参数只在副本上做 |
| 产物 | `fan_assign.json` / `.txt` / `.log`、`fan_geom.json` / `.txt` |
| 进度行 | worker 写到 stderr 的 `[lanes HH:MM:SS] …` 行 |
| 跟踪行 | 环境变量 `FANOUT_TRACE` 非空时 worker 写到 stderr 的行 |
| 几何发现 | `geometry` 自检列出的问题条目 |

用词约定：**必须** = 不这样做工具报错或结果不能用；**可以** = 允许，不做也对；**不得** = 禁止。

## 1. 它管什么

给一颗正交球阵的 BGA 定下来：每个球的过孔位、走哪层、从哪边出；小电源的线带；大电源必须连通的通道；器件的位置。结果画成规则区内的短线和过孔，线头停在规则区外 0.5 mm 左右，后面的布线从线头接着走。

不管：规则区外走线、等长、大面积铺铜。不支持：错列球阵、盲埋孔。

## 2. 在整块板的流程里的位置

1. 摆好主要器件，定下规则区、叠层和规则值。
2. **规划必须连通的电源**：每路大电源从哪边出、最窄多宽。只作为求解的约束，用来定过孔、留通道，这时不画铜皮。
3. **求解扇出**：信号、小电源、器件一起定。
4. 画线和过孔，跑 DRC。
5. 规则区外布线、等长。
6. **大部分布线完成后再铺大面积铜皮**：这时才看得出剩多少空间。

大电源的宽度分两次定：第 2 步只保底线（每路连得通，留得出手册要求的总宽），第 6 步再按剩余空间尽量铺宽，并按手册的总宽验收。底线满足后，求解不再为大电源多占孔位。

第 2 步不得省：通道和孔位现在不占住，会被信号用掉，最后想铺也连不通。第 4 步铺出来的铜皮面积不作验收，只看线、孔、焊盘、间距。（用户 2026-12-16）

已知问题：第 4 步画垫块时，相邻电源的垫块会互相挖掉铜（[#253](https://github.com/immorcoding/PCB/issues/253)），铺铜阶段修。

## 3. 准备数据

| 数据 | 写在哪 | 谁决定 |
|---|---|---|
| 球和网络、焊盘、规则值、器件封装和容值 | `planning.bga_dump` 从板子导出 `geo.json` | 板子 |
| 哪些是地、哪些是电源 | `board.toml [power]` | 原理图 |
| 差分对 | `board.toml [pairs]`、`[[pairs.class]]` | 接口要求 |
| 可用层、出线边、线组 | `fan.toml [bga.<ref>]`、`[[group]]` | 布局（对方器件在哪边） |
| 低优先级球 | `[bga.<ref>.low]` | 用户确认 |
| 大电源从哪边出 | `[[bga.<ref>.supply]]` 的 `net`、`exit` | 布局（稳压器在哪边） |
| 小电源的线宽档、是否必保 | `[[bga.<ref>.track]]` 的 `width`、`must`、`thin` | 厂商指南、官方板 |
| 器件 | `[[bga.<ref>.cap]]` 的 `refs` | 原理图 |
| 地和大电源的过孔 | `[[bga.<ref>.plane]]` 的 `per_via`、`reach`、`fill` | 不写 `ratio`：开了 `[caps] more_vias` 时不写 `ratio` 的条目不设过孔下限，过孔数由求解和补孔定，报告把它和手册的“每 1.5 球 1 个”、`[reference]` 的官方板数并列 |
| 人工指定 | `[[pin]]` | 尽量少用，写明理由 |

`fan_plan.toml`、`fan_assign.json`、`fan_geom.json` 都是产物，不得手改；要干预就改 `fan.toml` 再重跑。官方板的坐标不得抄进来，只用它的规则和统计数对照。

## 4. 命令

都带前缀 `python -m Tools.KiCadDesignTools.`，参数是板子目录。

| 步骤 | 命令 | 产物 |
|---|---|---|
| 导出 | `planning.bga_dump <板>`（KiCad 的 python） | `geo.json` |
| 大电源规划 | `planning.fanout.plan <板>` | `fan_plan.toml`、`.txt`、`.png` |
| 求解 | `planning.fanout.assign <板>` | `fan_assign.json`、`.txt`、`.log` |
| 画几何并自检 | `planning.fanout.geometry <板>` | `fan_geom.json`、`.txt` |
| 写进板子、板上检查 | `build <板> route`（里面调 `draw` 和 `check`） | 板文件、检查报告 |

`assign` 的选项：`--fan FILE`（别的数据文件）、`--out DIR`、`--time S`（覆盖 `[solve] time`）。

退出码：
- `assign`：0 全部出来；1 有球没出来；2 数据有问题；3 产物自查不过（`  CHECK …` 行）。
- `geometry`：0 干净；1 有漏画或有问题；2 数据有问题。
- 器件没摆上**不影响** `assign` 的退出码，要看产物 `capacitors.not`。

输出在哪里：
- `assign` 的标准输出：每颗 BGA 一行 `U1: N / M out (…), vias …, shared …, no via …; solve …, … s`，再有 `  high-priority balls … (bound …); low-priority balls … (bound …, proven|not proven; …)`、`  left: …`、`  pair …: …`、`  fill <net>: N vias added (a -> b), …`、`  CHECK …`。
- 进度行和跟踪行写在 worker 的 stderr。`assign` 经 `core.heavy.run` 起 worker 并截下它的输出，**worker 成功时这些行被丢掉**，只在 worker 失败时随错误打出（`assign.py`）。8a7fce1 没有既出产物又保存进度行的命令（第 13 节）；J4–J7 用的是一个不在仓库里的草稿脚本：替换 `assign.heavy.run`，把 worker 的输出写进文件，worker 仍经 `core.heavy` 起。本说明里引用的进度行原文是给读 worker 输出时对照用的，判断时先看产物字段。

## 5. 参考设置

8a7fce1 的代码缺省和下面的参考设置还不一样（例如代码缺省 `levels = "two"`、`limit = "seconds"`、`small_window_hold = true`）；#259 会把缺省改成参考设置，在那之前**必须**把下面整块抄进 `fan.toml`，不得省掉任何一行。

```toml
[solve]
plan = "file"
neck_by = "ball"
small_first = "lanes"
levels = "three"
level1 = "site"
lanes = "choose"
unit_nodes = "hard"
limit = "nodes"
least_at_limit = "use"
unknown = "go"
plane_move = "all"
lanes_back = "count"
small_window = "C"
small_window_hold = false
small_window_frozen = true
small_window_lines = true
# 下面三行按板子判断（6.2），值是 J4–J7 副本写的
time = 360
cap_time = 90
route_time = 300

[caps]
more_vias = true
one_more = true
corner_rows = false

[geometry]
fill = "last"

# 每个 [[bga.<ref>.plane]] 条目里加一行：
# fill = true
```

来源：RK3568 副本的整跑 J4–J7（第 12 节）。最后一次 J7 在窗口一步 worker 崩溃，修复在 8a7fce1，崩溃那一步在修复后重放过；**用这组设置在 8a7fce1 上不中断的整跑还没有做过**。

`[caps]`（`part_gap`、`per_via` 等）、`[cost]`、`[[plane]]` 的其余键是板子数据和权重，不在参考设置里；RK3568 J4–J7 写的值列在 6.4。参考设置没写的 `[solve]` 键（`seed`、`threads`、`prove`、`engine`、`small_window_thin` 等），J4–J7 副本要么没写、要么写的就是代码缺省。

## 6. 键

### 6.1 参考设置即是

照第 5 节写，不需要按板子判断。

`[solve]`：
- `plan = "file"`：工具从 `fan.toml` 旁边的 `fan_plan.toml` 读大电源的块和预留孔位（`planning.fanout.plan` 写）。为什么：大电源的通道要在求解前占住（第 2 节第 2 步）；同时在 `fan.toml` 里写 `[[block]]` / `[[reserve]]` 会被拒。
- `neck_by = "ball"`：大电源球只要在焊盘层够得着的任一过孔有出路就算有出路。为什么：官方板 H15 / R13 就是这样；`"via"` 要每个过孔各有出路，多占孔位（issue 204）。
- `small_first = "lanes"`：工具在求解前按组铺小电源的线带（必保线带先、宽档先），各级求解把线带当固定。为什么：`lanes = "choose"` 必须有它；`"must"` 与 `levels = "three"` 同用时工具报错。
- `level1 = "site"`：第 2 级保留第 1 级信号球的层，孔位可以换成这个球自己的别的孔位（每换一个计 `LEVEL1_MOVE` = 100 代价单位）。为什么：`"pin"` 钉死孔位时第 2 级丢得多（K337）。
- `lanes = "choose"`：尽量档线带的走法进摆位模型，和器件一起选。为什么：尽量档线带和器件抢同样的孔位（issue 247，K341）。必须与 `levels = "three"`、`small_first = "lanes"` 同用，否则工具报错。
- `unit_nodes = "hard"`：各级模型加差分对单独一段的节点规则。为什么：不加时路径一步才发现走不通、要跑路径轮（K288）；`unit_nodes = "hard"` 时 RK3568 副本的整跑 0 次路径轮（K340）。
- `limit = "nodes"`：每次求解按节点上限停（速率 × 秒数），所有预算读名义秒。为什么：同一份数据、同一份代码的结果逐条相同；N2 / N3 机器负载差 4.6 倍，前 250 次求解逐条相同（K339）。
- `least_at_limit = "use"`：低优先级代价求解撞时限时，核对通过就用；时限内没有解时按 2 × 2 方块从计数的解出发分块再解。为什么：这个求解在 RK3568 副本上从不证明，`"discard"` 等于从不生效；`least_at_limit = "use"` 时低优先级过孔 125 → 112（K336）。
- `unknown = "go"`：退让前或退让中的低优先级计数时限内没有结果（或没证明）时继续，产物自查列出 `  CHECK <ref>: the low-priority count before the parts …` / `  CHECK <ref>: a low-priority count in the parts' back-off …`（退出 3）。为什么：`"stop"` 让 `assign` 直接退出 2，整跑白费。
- `plane_move = "all"`：退让里的低优先级计数和第 3 级各批让所有平面过孔可以挪（器件的过孔不动）；计数证明全出后再求一次“挪动最少”的平面过孔，第 3 级各批先只用这些。为什么：只挪角上的平面过孔时，退让为第 3 级本来出得去的球撤器件；R3 转储上 63 颗、253 s，对照不开 61 颗、1626 s（K349）。
- `lanes_back = "count"`：第 3 级从严格计数的解出发（尽量档线带全放开），球数钉住，再一条一条问“放回这条尽量档线带行不行”。为什么：球数先保住；J2 上 253 一直保住，尽量档线带 72.15 mm（旧做法 83.85 mm 但丢 1 个球，K349）。
- `small_window = "C"`：路径之后按窗口重解尽量档小电源，窗口内不固定差分对、必保线带、只要过孔的球、穿过的线、器件的过孔。为什么：J4–J7 的 0.2 占比窗口前 73.2–79.4 %，窗口后 84.9–95.3 %（第 12 节）。
- `small_window_hold = false`：窗口里没铺上的线不保留任何东西。为什么：`data.py` 给 `"C"` 配的值；代码缺省是 `true`。
- `small_window_frozen = true`：窗口内用窗口自己的解，窗口外冻结。为什么：`small_window_lines` 必须有它；`false` 是每个窗口后全片重铺，只作对照。
- `small_window_lines = true`：窗口里不同的线不在同一格点交叉，框跟着出框又回来的线长大，没铺上的线逐条重试（先 0.2 到底，不行才细起始），窗口按全场 0.2 长度留。为什么：R3 窗口重放 0.2 占比 76.2 → 82.9 %，跟进后 85.5 %，几何发现 2 → 0（K348）。必须与 `small_window = "C"`、`small_window_frozen = true` 同用，否则工具报错。

`[caps]`：
- `one_more = true`：第一次摆位之后、退让之前，只要某类器件还缺，工具局部多问一颗（做法见第 8 节）。为什么：J7 第 1 轮由 63 颗到 64 颗、没丢球；J4 不开 `one_more` 是 63 颗。
- `corner_rows = false`：主摆位不加“每个要过孔的低优先级球留一个角孔位”的行；`one_more` 的提问里这些行总是加上。为什么：J5 把这些行放进主摆位，0.2 占比窗口后 89.2 %（J4 95.3 %）、`geometry` 退出 1。J5 同时还有 `one_more` 提问时线带被钉死的问题（c71ebff 修），两个原因没有分开测。

`[geometry]`：
- `fill = "last"`：补孔放在所有线画完、展宽之后，只按画出来的铜判断一个孔位放不放得下。为什么：J1 重画时 GND 过孔 166 → 206（K349）；不写时按 issue 187 的旧顺序。

`[[bga.<ref>.plane]]`：
- `fill = true`：平面网络的空孔位凡是放得下就补孔。为什么：过孔数不写死，规划时每个球接得到过孔就够，其余最后补（用户 2026-12-16）；J4 的 GND 过孔 139 → 187。

### 6.2 按板子判断

每个键六栏。“RK3568 副本”指第 12 节那块板：SoC 119 个高优先级球（48 对差分对）、253 个低优先级球，U2、U3 各 52 个球，64 颗器件，6 层；都在副本上跑，不在板子分支上跑。

#### `[solve] levels`（拆分）

- **作用**：工具把一颗 BGA 的分配分成三级依次求解（第 1 级高优先级球；第 2 级平面网络、小电源、器件；第 3 级低优先级球），`"two"` 时高优先级球和电源、器件在同一级里解。
- **取值**：字符串，`"two"` | `"three"`；代码缺省 `"two"`；参考值 `"three"`。
- **适用条件**：板上有器件（`[[bga.<ref>.cap]]`）、有尽量档小电源、有低优先级球时用 `"three"`（`lanes = "choose"` 必须有 `"three"`）。`"three"` 不得与 `small_first = "must"` 同用。没有器件或没有低优先级球的板子：未验证。
- **代价**：RK3568 副本按秒：TB2（`"three"`）分配 4418 s，对照 hard2（`"two"`）2751 s，球数相同（119 / 48 / 253，器件 61）（K337）。按节点：N8（`"three"`）分配 2191 s，各级 18.8 / 551 / 944 s（K339）。
- **判据**：`fan_assign.txt` 的 `三级求解（[solve] levels = "three"）：` 段，每级一行 `… s，N 次求解（K 次撞时限），最大模型 V 变量 / C 约束`；产物 `bga.<ref>.levels`（每级 `balls`、`out`、`seconds`、`solves`、`at_limit`、`largest`）。每级的最大模型变量数是第 9 节拆分判断的输入。
- **已验证范围**：RK3568 副本，TB2（74bb3a8）、N8（b9a39ae）、J4–J7（c159178、a9ab265、c71ebff、fced1c2）。别的芯片：未验证。

#### `[solve] time`（时间上限）

- **作用**：工具给每次求解（一颗 BGA、一遍）的秒数；`limit = "nodes"` 时这个秒数乘求解类速率成为节点上限，墙钟上限变成它的 6 倍（`NODE_SAFETY`，至少 300 s）的保险；后面的步骤要用的求解在时限内没有解（或停在上限、没到上界）时，按 `RETRY` = 4 倍的时限再解一次。
- **取值**：数，单位秒，> 0；代码缺省 300 s；参考值 360 s（J4–J7 副本；N1、N7、P6 整跑也是这个值，K339、K340）。`assign --time S` 覆盖它。
- **适用条件**：每块板都要写。
- **代价**：RK3568 副本：低优先级一级 360 s 时 251 / 253、间隙 1，重试 1440 s 证到 253，这一级 1321 s（不加 `unit_nodes` 时 228 s）（K340）。别的值：无数据，先做计时试跑。
- **判据**：`assign` 输出 `low-priority balls a / b (bound c, not proven; …)`；`  CHECK <ref>: the low-priority level stopped at its time limit: …`；产物 `limit.safety` 非空（有求解被保险截止，这次整跑不保证可重复）；`levels.<n>.at_limit`。
- **已验证范围**：RK3568 副本，360 s（J4–J7，c159178–fced1c2）。别的值、别的芯片：未验证。

#### `[solve] cap_time`（摆位时间）

- **作用**：工具给摆位模型每次求解的秒数（节点模式下同样换算成节点上限）；退让（`backoff` 为 `"local"` 时）总预算是它的 8 倍（`LOCAL_BUDGET`）。
- **取值**：数，单位秒，> 0；不写时取 `min(time, 120)`；参考值 90 s（J4–J7 副本）。
- **适用条件**：有 `[[bga.<ref>.cap]]` 条目时才读。
- **代价**：摆位的完整计数（9431 变量）根节点 268 s，比 90 s 长，所以节点模式下这一类（`parts.count`）速率是 0、不解，加大 `cap_time` 不改变这一点（K339）。J5 上 90 s 的摆位模型问不出“多一颗”，所以 `one_more` 每问用自己的 300 名义秒（`ONE_MORE_TIME`）。别的值：无数据，先做计时试跑。
- **判据**：产物 `capacitors.not` 里 `why` 为 `"time"` 的器件；跟踪行 `clock back-off: S s spent at round R`。
- **已验证范围**：RK3568 副本，90 s（J4–J7）。别的值：未验证。

#### `[solve] route_time`（路径时间）

- **作用**：工具给路径一步（一颗 BGA、全部层）的总秒数；用完以后重排一层的轮次停在上一次结果，“why not wide / why split”的求解跳过。
- **取值**：数，单位秒，> 0；不写 = 不限；参考值 300 s（J4–J7 副本，K218）。
- **适用条件**：每块板可以写；不写时路径一步没有总时限。
- **代价**：RK3568 副本上路径一步的模型约 4 万变量、2 万约束，不到 20 s（整跑 S1、J1）。上限截住时的质量损失：无数据，先做计时试跑。
- **判据**：产物 `route_cut`（被砍掉的轮次）；跟踪行 `clock route_time: spent`；路径记录里 `"why": "budget"`。
- **已验证范围**：RK3568 副本，300 s（J4–J7）。别的值：未验证。

#### `[solve] node_rate`（节点速率）

- **作用**：工具在 `limit = "nodes"` 时按求解类覆盖 `data.NODE_RATE` 的速率（节点 / 秒）；一次求解的节点上限 = 速率 × 它的秒数；速率 0 = 这一类不解（当作没找到解）。
- **取值**：表 `{ 类名 = 数 ≥ 0 }`，类名必须是 `data.NODE_RATE` 的键；必须与 `limit = "nodes"` 同用；不写 = `NODE_RATE`（RK3568 副本标定）；参考值：不写。
- **适用条件**：换芯片后某一类在 `limit.safety` 里出现，或某级 `at_limit` 多到影响结果时才考虑写。
- **代价**：速率为 0 的类根节点都比时限长：`parts.count` 9431 变量根节点 268 s 对 90 s；`least` 29.8 万变量根节点 300 s 到超过 2160 s；`l1.cost` 56636 变量根节点约 415 s 对 360 s。`window` 改成 0 时窗口一步全部无解（N5 里被采用的 7 个窗口都没了）（K339）。
- **判据**：产物 `limit.safety`（`class`、`limit`、`seconds`、`nodes`）；跟踪行 `solve {'vars': …, 'cons': …, 'seconds': …, 'status': …} limit N: {…, 'nodes': …, 'cls': …, 'by': …, 'node_limit': …, 'vt': …}`。
- **已验证范围**：`NODE_RATE` 在 RK3568 副本的 S0、N1 上标定；N2 与 N4、N5 与 N6 逐条相同（K339）。别的芯片：未验证。

#### `[solve] engine`、`engine_nodes`（求解器）

- **作用**：`engine = "highspy"` 时，工具用 highspy 包（HiGHS 1.16 以上，子进程）解摆位模型的计数（类 `parts.count`），在 `engine_nodes` 个节点停；`"scipy"` 时这一类用 scipy 的 HiGHS 1.2，节点模式下速率 0、不解。
- **取值**：`engine` 字符串 `"scipy"` | `"highspy"`，代码缺省 `"scipy"`；`engine_nodes` 整数 ≥ 1，只能与 `"highspy"` 同用，不写 = `highs.HIGHSPY_NODES`（2000）；参考值：都不写（J4–J7 没写，即 `"scipy"`）。
- **适用条件**：本 Python 有 highspy，或环境变量 `PCB_HIGHSPY_PY` 指向有 highspy 的 Python。
- **代价**：2000 个节点在 RK3568 副本上约 15 分钟（README）。对器件数的影响：无数据，先做计时试跑。
- **判据**：器件没摆满（产物 `capacitors.not` 非空）且节点模式下 `parts.count` 不解。
- **已验证范围**：夹具 `tests/fanout_more`（两次产物除秒数外相同，K349）。RK3568 整跑：未验证。

#### `[caps] more_vias`（一球多孔）

- **作用**：工具在摆位模型里允许器件焊盘用该网络球的角孔位上新加的过孔（焊盘层半对角线连到那个球），只在有器件焊盘用到时才打；差分对和 `[[group]]` 的网络不加。
- **取值**：布尔；代码缺省 `false`；参考值 `true`。
- **适用条件**：有 `[[bga.<ref>.cap]]` 条目，且器件的电源焊盘所在网络有球的角孔位空着。
- **代价**：RK3568 R3 转储的第一次摆位：器件 61 → 63，多出过孔 22 个（GND 11），名义 778 s、墙钟 1036 s（K346、K349）。不加 `plane_move` 时退让把器件撤回 61、1626 s；加了 `plane_move` 后 63 颗、253 s（K349）。
- **判据**：产物 `more_vias`（每个多出过孔和它连的球）；stderr `notice: [caps] more_vias: no more via on … (a pair or a [[group]] net)`；产物 `capacitors.not` 里 `why` 为 `"site"` / `"room"` 的器件。
- **已验证范围**：RK3568 R2、R3 转储重放（K349），整跑 J4–J7。别的芯片：未验证。

#### `[caps] large`

- **作用**：工具把容值 ≥ `from` 的器件单独成类，在有多出过孔的网络上给它最远 `reach` mm 的候选（只站在多出过孔上）。
- **取值**：表 `{ from = "4.7u", reach = mm > 0 }`；必须与 `more_vias = true` 同用；代码缺省不写；参考值：不写。
- **适用条件**：`geo.json` 的器件有容值（`planning.bga_dump` 写 `value`），且有 ≥ `from` 的电容没摆上。
- **代价**：RK3568 R2 转储：63 颗（缺 C92），摆位模型 12110 变量，没有帮助（K349）。
- **判据**：产物 `capacitors.not` 里大容值器件。
- **已验证范围**：RK3568 R2 转储一次重放。整跑：未验证。

#### `[solve] join_tie`

- **作用**：工具给同一 `[[track]]` 条目 `join` 的两个正交相邻小电源球多一种线带走法：各留一孔，焊盘层上球到球一根线，线带从其中一孔出。
- **取值**：布尔；代码缺省 `false`；参考值 `false`（不写）。必须与 `small_first = "lanes"` 同用。
- **适用条件**：有写了 `join` 的 `[[track]]` 条目，两球正交相邻，且官方板在这两个球上各打一孔（RK3568 官方板：V17 + V18、U20 + U21）。
- **代价**：RK3568 R2 转储第一次摆位：器件 61、19 组线带 96.2 mm、796 名义秒；不开：61、17 组 89.05 mm、811 名义秒（K346）。
- **判据**：产物球记录 `join_kind` 为 `"tie"`。
- **已验证范围**：夹具 `tests/fanout_tie`；RK3568 R2 转储一次重放。整跑：未验证。

### 6.3 调试用

对照时一次只改一个键，在副本上跑，和参考设置的产物比。

把参考设置的行为关掉：

| 键 | 对照写法 | 对照时的行为 |
|---|---|---|
| `plane_move` | 删掉这一行 | 退让的计数只挪低优先级球和差分对角上的平面过孔 |
| `lanes_back` | 删掉这一行 | 第 3 级第 1 批把尽量档线带当计数里的选择解（钉住计数的球数） |
| `small_window_lines` | `false` | 窗口按 issue 235 第 8 步的旧规则 |
| `small_window_frozen` | `false`（必须同时删 `small_window_lines`） | 每个窗口后全片重铺 |
| `small_window` | `false` | 没有窗口一步 |
| `least_at_limit` | `"discard"` | 代价求解撞时限就丢，后面的调用跳过 |
| `limit` | `"seconds"` | 按墙钟截止，两次结果可能不同 |
| `unit_nodes` | 删掉这一行 | 路径一步才发现差分对单独段被穿过 |
| `lanes` | `"must"` | 只铺必保线带，尽量档小电源当普通线 |
| `level1` | `"pin"` | 第 2 级钉死第 1 级的孔位 |
| `levels` | `"two"`（必须同时改 `lanes = "must"`） | 两级求解 |
| `[caps] one_more` | 删掉这一行 | 第一次摆位后直接退让 |
| `[caps] corner_rows` | `true` | 主摆位也加角孔位行（J5 的做法） |
| `[caps] more_vias` | 删掉这一行 | 器件只能用球自己的过孔 |
| `[geometry] fill` | 删掉这一行 | 补孔按 issue 187 的旧顺序 |
| `[[plane]] fill` | 删掉这一行 | 不补孔 |

只为调试、测时间或对照存在的键（参考设置都不写）：

| 键 | 取值（代码缺省） | 用途 |
|---|---|---|
| `seed`、`threads` | 1、4（`threads` 限在 1–4） | 对 scipy 的 HiGHS 1.2 不起作用（种子 0 / 1 / 2 / 3 / 99、线程 1 / 4 结果相同，K338、K339） |
| `prove` | `"count"` \| `"all"` | `"all"` 证到代价也最小；时间影响：无数据 |
| `least_gap` | 0–1 之间的数（不写 = 0） | 代价求解按相对间隙停；必须与 `least_at_limit = "use"` 同用 |
| `least_nodes` | 整数 ≥ 1（不写 = 不限） | 代价求解的节点上限，基准测试用（README） |
| `path_rounds`、`path_fix`、`path_window` | 2、`"ban"` \| `"window"`、3 | 路径轮的次数和做法（K323、K324）；开 `unit_nodes = "hard"` 后 RK3568 整跑 0 次路径轮（K340） |
| `neck_rounds` | 3（整数 ≥ 0） | 大电源出路守卫第一次之后最多再解几次（issue 204、213） |
| `pinch` | `"hard"` \| `"cost"` | 大电源出路被两个过孔夹窄时：硬禁止，或在摆位模型里计代价（issue 213） |
| `lane_choices` | 12（整数 ≥ 1） | 每个尽量档组最多几种走法（issue 247） |
| `small_window_thin` | `false` | `true` 时窗口铺的线可以细起始；J4–J7 没写 |

环境变量：

| 变量 | 作用 |
|---|---|
| `FANOUT_TRACE=1` | worker 打印跟踪行：每次求解一行 `solve {…} limit N: {…}`，预算用完时 `clock …` 行 |
| `PCB_FANOUT_DUMP=<目录>` | 把一步的输入存成 `<ref>_place.pkl`（第一次摆位前）、`<ref>_rounds.pkl`（退让前）、`<ref>_low.pkl`（第 3 级前）、`<ref>_route.pkl`（路径前）、`<ref>_window.pkl`（窗口前）。重放要自己写脚本加载，工具里没有重放命令 |
| `PCB_FANOUT_DUMP_STOP=<名字>` | 存下那一步（`place` / `rounds` / `low` / `route` / `window`）后 worker 退出；`assign` 随后报 worker 失败，这是预期的。用来给前几级计时 |
| `FANOUT_SOLVE_DUMP=<目录>`、`FANOUT_SOLVE_DUMP_CLASS=<类>` | 把撞上限的求解（和这一类的每次求解）的模型存成 `solve_NNN.pkl`，离线重放用 |
| `PCB_SOLVER_PY`、`PCB_HIGHSPY_PY` | 指定带 scipy / highspy 的 Python |

### 6.4 不在本说明分类内的键

`[caps]` 除 `more_vias`、`large`、`one_more`、`corner_rows` 以外的键（器件间距、焊盘到孔的距离、候选裁剪、退让方式、封装尺寸等），`[cost]` 的全部权重，`[[plane]]` 除 `fill` 以外的键，`[geometry] space`、`lane_shift`，`[share]`：是板子数据和权重，含义在 `data.py` 开头，按板子已有的 `fan.toml` 写，每行注释写出处。RK3568 J4–J7 副本写的值（J4 少 `one_more`，J5 多 `corner_rows = true`，其余相同；副本的 `fan.toml` 没有入库）：

```toml
[caps]
best_effort = "ban"
angles = [0, 90]
solve = "count"
part_gap = 0.30
clear = 5.2
per_via = { rail = 2, ground = 3 }
per_via_free = { rail = 1, ground = 3 }
pair = true
weight = { "0603" = 2 }
far = { "0201" = 3, "0402" = 2, "0603" = 1 }
cands_max = 120
rounds = 8

[cost]
cap_share = 100.0
ring_out = 0.5
plane_via = 30
tie_gain = 0.2
layer = { L4 = 1 }
ring = [10, 10]

[geometry]
space = 0.1016

[share]
mode = "never"
```

两个 `[[bga.U1.plane]]` 条目（GND；VCC_DDR、VDD_CPU、VDD_LOGIC、VDD_GPU、VDD_NPU）都是 `fill = true`、`per_via = 4`、`reach = 1`、`mesh = "lattice"`、`link = true`，不写 `ratio`；GND `thin = [0.127, 0.1016]`，大电源 `thin = false`。

## 7. 现象 → 键

先确认是不是在副本上、参考设置是否整块抄了（第 5 节），再查下表。

| 现象 | 判据（原文或字段） | 先查 | 依据 |
|---|---|---|---|
| **球出不来** | | | |
| 低优先级球少一两个、没证明 | `low-priority balls a / b (bound c, not proven; …)`；`  CHECK <ref>: the low-priority level stopped at its time limit: …` | `time`（看重试 `RETRY` 后是否证到）；`unknown` | K340 |
| 前一步说能出，路径一步丢 | 产物 `path_rounds` 非空 | `unit_nodes = "hard"`；不要先加时间 | K288、K340 |
| 低优先级球被尽量档线带挡住 | 进度行 `lanes put back: <线带> full (R3 round), R 3: no (status …)`；`fan_assign.txt` 的线带段 | `lanes_back = "count"`；`lanes = "choose"` | K343、K345、K349 |
| 退让撤了器件，第 3 级球却全出 | `capacitors.not` 里 `why` 为 `"ball"`、`text` 为 `given way to ball X` | `plane_move = "all"` | K349 |
| 第 3 级用旧的平面过孔集不够 | 进度行 `low-priority level: N out with the back-off count's moved plane vias (M), the count had K: every plane via free` | 正常回退，不改键；这一批会变慢 | K349 |
| 退让前的计数没有结果 | `  CHECK <ref>: the low-priority count before the parts found nothing in its time ([solve] unknown = "go"): …` | `cap_time`、`time` | issue 228 |
| 差分对不同出 | `  pair <名> (…): …` | `[pairs] join`、`uncoupled`（板子数据） | issue 222 |
| **器件放不满** | | | |
| 某类器件缺 | `capacitors.not` 里 `why` 为 `"site"` / `"room"` | `more_vias = true`；`one_more = true` | K346、K349 |
| `one_more` 每个半径都没解 | 进度行 `one more: R 10 round 0: no solution (…)` | 不放宽规则：K346 的强制试验里缺的器件都“放得下但要换掉别的” | K346 |
| `one_more` 找到但丢球 | 进度行 `one more: R r round k: left X; rows …`，之后是下一轮或下一半径 | 工具自己加行再问；三个半径都不保留时保持原状态 | K349（J6） |
| `one_more` 找到但计数没证明 | 进度行 `one more: R r round k: the count not proven: the next radius` | `time`（严格计数用退让的上限，不重试） | 8a7fce1 代码 |
| 器件为球让路 | `capacitors.not` 里 `why` 为 `"ball"` | `plane_move`；`corner_rows` 保持 `false` | J5 |
| 器件超时 | `capacitors.not` 里 `why` 为 `"time"` | `cap_time`；`engine` | K339 |
| **太慢** | | | |
| 某一级特别久 | `第 N 级 … s，K 次求解（J 次撞时限），最大模型 V 变量` | 第 9 节的规模估算；根节点不受节点上限约束 | K339 |
| 第 3 级慢 | 进度行出现 `… every plane via free` | 正常回退的代价；J2（全部平面过孔放开）第 3 级两个多小时，所以现在先只放开挪动最少的那些 | K349 |
| 两次结果不一样 | 产物 `limit.safety` 非空，或没写 `limit = "nodes"` | `limit = "nodes"`；机器是否被别的作业占着 | K339 |
| `one_more` 很久 | 进度行 `one more: R r round k, …` 的条数 | 上限估算：3 个半径 × 最多 3 轮 × 300 名义秒 = 2700 名义秒，另加每个找到的解一次严格计数 | 8a7fce1 代码 |
| 路径一步久 | 跟踪行 `clock route_time: spent` | `route_time` | issue 196 |
| **几何或检查发现** | | | |
| 小电源线上的短段 | `fan_geom.txt` 的 `short` | `small_window_lines = true`（工具会把那段直线画细再画，产物 `thin_back`） | K348、K349 |
| 垫块被切成几片 | `pad_block`；`fanout.check` 的垫块项 | 不是键：几个器件一起切，摆位模型只看两两之间 | #248 |
| 补孔落在规划的路上 | `fanout.check` 的 `plan` 项（只作提示） | `[geometry] fill = "last"` | README（issue 252） |
| 相邻垫块互相挖铜 | 板上检查 | 不是键 | #253 |

排查时设 `PCB_FANOUT_DUMP=<目录>`，只重放出问题的那一步。两轮没到目标就停下来找原因，不得继续加时间或调权重。规则按厂商资料和官方板的做法定，不得为了某几个没摆上的器件单独放宽。

## 8. 三级各做什么

| 级 | 解什么 | 前一级留下什么 |
|---|---|---|
| 1 | 高优先级球 | — |
| 2 | 平面网络和小电源的过孔、线带、器件，**一起选** | 高优先级球的层；孔位可以换成这个球自己的别的孔位（`level1 = "site"`） |
| 3 | 低优先级球 | 器件和线带已定；平面过孔按 `plane_move` 可挪 |

第 2 级里器件的顺序（参考设置，“先松后紧”）：
1. 摆位前的低优先级计数：给要过孔的低优先级球记下过孔需要。
2. 第一次摆位：不带角孔位行；尽量档线带是选择（`lanes = "choose"`）。
3. `one_more`：某类器件还缺时，钉住已摆的器件，只放开缺的那类候选周围 4、7、10 个球距内的器件（依次），要求多摆 1 颗，加角孔位行；每个半径最多 3 轮（丢球后加行再问），每问 300 名义秒；问之前线带换回第一次摆位前的“可选”状态。找到的解做一次严格计数（退让的上限，不重试），证明且一个球不丢才保留；不保留时器件和线带都回到问之前。
4. 退让：低优先级计数让所有平面过孔可挪（`plane_move = "all"`），计数证明全出后再求挪动最少的平面过孔。

第 3 级：从严格计数的解出发（`lanes_back = "count"`），尽量档线带全放开、球数钉住；再逐条问放回：先放开线带 3 个球距内的低优先级球和可挪的平面过孔，不行放开 5 个球距、再试细线；离得远的线带一起问；每问停在节点上限，全部问题共 3600 名义秒（`BACK_PASS`）。哪一批少于计数的球数，才对这一批放开全部平面过孔。

之后是第 3 级的代价求解和补铺线带、路径、窗口，最后 `geometry` 画线并补孔（`fill = "last"`）。

## 9. 什么时候拆开解

判断标准：手上有没有一个已经成立的解。

| 步骤 | 拆不拆 |
|---|---|
| 在已有的解上改进（减少过孔、少用贵的层） | 已经自动分块：代价求解没解时按 2 × 2 方块（`least_at_limit = "use"`） |
| 多摆一颗器件 | 已经是局部：4、7、10 个球距（`one_more`） |
| 放回尽量档线带 | 已经是局部：3、5 个球距（`lanes_back`） |
| 小电源加宽 | 已经是一个窗口一组线 |
| 第一遍数能出几个球 | 现在整体解（按级分，`levels = "three"`）；直接切块会对不上、会少出球。按区切块还没做 |

不写死阈值，用模型规模判断。

参照点（RK3568 副本，636 球，3 个信号层，64 颗器件）：

| 模型 | 变量 | 用时 | 出处 |
|---|---|---|---|
| 第 1 级代价求解 | 56636 | 根节点约 415 s；节点模式下不解（`l1.cost` 速率 0），第 1 级 18.8 s | K339 |
| 摆位的完整计数 | 9431 | 根节点 268 s | K339 |
| 摆位模型（含线带，第 2 级，反复局部重解约 100 次） | 1.0–1.1 万 | 8–23 分钟（整跑 S1、J1） | 草案沿用 |
| 第 3 级 | 29.6–30.1 万 | J2 第 3 级约 40 分钟；R3 转储重放 253 / 253 证明 1403 s | K349 |
| 第 3 级放回线带的局部问题 | — | 每个 11–185 s | K349（J2） |
| 低优先级整体代价求解 | 29.8 万 | 根节点 300 s 到超过 2160 s（节点模式下不解，走分块） | K339 |
| 窗口 | 2.6–3.4 万 | 2.7–5.7 节点 / s | K339 |
| 路径 | 约 4 万 | 不到 20 s | 整跑 S1、J1 |

新芯片的估算：第 3 级变量数 V₃ ≈ 30 万 × (球数 ÷ 636) × (信号层数 ÷ 3)。只有 RK3568 这一个参照点，线性没有验证过；1000 球、3 个信号层按这个算式约 47 万变量。用时不随变量数线性增长：约束越挤越难证明，同样大小的模型可以差几倍。所以：
1. 先按算式估规模。
2. 再做计时试跑：在副本上设 `PCB_FANOUT_DUMP=<目录>`、`PCB_FANOUT_DUMP_STOP=low`，跑到第 3 级前停下，看报告里第 1、2 级的用时和最大模型；再整体跑一次看第 3 级。
3. 某一级的单次求解在根节点就超过它的时限（产物 `levels.<n>.at_limit` 多、`limit.safety` 非空）时，才考虑拆分；拆分方式没有做，记成新票。

摆位的难度看器件数和候选数，不看球数：`[caps] cands_max` 加倍，模型也接近加倍，器件数反而可能变少（草案沿用）。K346：`per_part` 120 时 7680 个候选，30 分钟摆不完。

换机器：
- 看 CPU 单核速度和内存带宽，不看显卡：HiGHS 的整数规划基本单线程，用不到 GPU。
- 上面的时间在 8 核笔记本（Ryzen 7 8745H，睿频关闭）上测。`threads` 在现在的 scipy 版本里不起作用（#245）。
- 核多的好处是同时跑几份（几个方案、重放、回归），一份整跑不会因此变快。
- `limit = "nodes"` 时机器快慢不影响停在哪里。换机器后先用同一份数据跑一次，确认结果一致再比较；库版本必须相同。

**求解器的时限是名义秒，不是墙钟秒**：R3 窗口一步重放墙钟 630 s、名义 912 s（K348）；#251 第 2 轮离线重放的第 3 级墙钟 1557 s、名义 917 s（K345）。估整跑时间看墙钟，判断预算用完没有看名义秒。

## 10. 怎么看结果

按这个顺序看，前面的不过就不看后面：

1. 高优先级球、差分对：必须全出。
2. 低优先级球：必须全出；看上界是不是 proven，没证明的丢球可能只是没解完。
3. 器件：全部摆上；没摆上的，`capacitors.not` 列出原因和挡它的东西。
4. `geometry` 自检 0 条。
5. 小电源 0.2 占比（`fan_geom.json` 的 `bga.<ref>.practice.small_first.all.at_02`，报告里 `0.2 及以上 …%`；窗口前后见 `fan_assign.json` 的 `small_window.at02_field`，单位 mm）：目标 83 % 左右（K348）；和前几条冲突时它让步。
6. 在**副本**上画出来，跑 KiCad DRC：硬错误为 0。每次阶段合并前都跑。

注意：
- KiCad 每类最多列 199 条，看到 199 要当成“至少 199”。
- 这一步正常会有的：悬空线头、没接平面的地孔、器件之间未连接。

参考量级（RK3568 副本）：J4 高优先级 119 / 119、差分对 48 / 48、低优先级 253 / 253、器件 63 / 64、0.2 占比 76.4 → 95.3 %、5010 s；J7 器件 64 / 64、0.2 占比 73.2 → 94.9 %（第 12 节）。

## 11. 运行注意

- 求解单独跑，参考设置下整跑 5010–6650 s（J4–J7）；期间不要让电脑睡眠。R3 的求解进程峰值工作集 1253 MB、私有 2167 MB，最少空闲内存 17.0 GB（K345）；开始前至少留 6 GB 空闲内存（草案定的余量）。
- 重任务经 `core.heavy`（`assign` 自己就走它），不得绕开。
- 在副本上试参数，正式板只放最后一次。
- 改了工具先跑 `python -m Tools.KiCadDesignTools.regress`。
- 写错键名时 `assign` 退出 2，输出 `fan.toml: <路径>: [solve] unknown key(s) [...]`；#244 分支的 `least_free`、`least_squares` 在 8a7fce1 里没有，不得写。

## 12. 实测记录

都在 RK3568 + 2 × DDR3 的副本上：SoC 119 个高优先级球（48 对差分对）、253 个低优先级球，U2、U3 各 52 个球，64 颗背面器件，6 层。“GND 过孔”是补孔前 → 后。

| 整跑 | 提交 | 高 / 对 / 低 / 器件 | 0.2 占比（窗口前 → 后） | GND 过孔 | 秒 | 备注 |
|---|---|---|---|---|---|---|
| J4 | c159178 | 119 / 48 / 253 / 63 | 76.4 → 95.3 % | 139 → 187 | 5010 | 没开 `one_more`；几何发现 0；KiCad DRC 硬错误 0 类；`fanout.check` 1 项不过（VDD_LOGIC 的 L6 垫块，#248） |
| J5 | a9ab265 | 119 / 48 / 253 / 63 | 79.4 → 89.2 % | 159 → 202 | 6650 | `corner_rows` 在主摆位里，`one_more` 提问时线带被钉死；`geometry` 退出 1 |
| J6 | c71ebff | 119 / 48 / 253 / 63 | 77.5 → 84.9 % | 130 → 171 | 6332 | `one_more` 找到 64 但丢 1 个球，保留原状态 |
| J7 | fced1c2，修复 8a7fce1 | 119 / 48 / 253 / 64 | 73.2 → 94.9 % | 136 → 180 | 6635（到崩溃）+ 最后一步重放 | `one_more` 第 1 轮保留 64；worker 在窗口一步崩溃（8a7fce1 修），最后一步重放；**不是一次不中断的整跑** |

其它实测点：第 3 级模型约 29.6–30.1 万变量；第 3 级放回线带的局部问题每个 11–185 s；带 `plane_move` 的退让计数 253 s，不带 1626 s 且少 1 颗器件；第 3 级重放 253 / 253 用 1403 s（K349）。

## 13. 待补

- [ ] 8a7fce1 上用第 5 节参考设置的一次不中断整跑（确认 J7 的 64 颗和窗口一步的修复）
- [ ] 合并 `tools/252-more-vias`
- [ ] 第 4 段的正式整跑（#242）
- [ ] #259（搁置中）：删旧路径、缺省改成参考设置、预留焊盘内过孔的键；改完后第 5 节的块可以缩短，第 6.3 节的“对照写法”跟着改
- [ ] J4–J7 副本的完整 `fan.toml` 入库（6.4 只抄了 `[caps]`、`[cost]`、`[[plane]]` 的值）
- [ ] 一个既出产物又保存进度行的命令（现在 `assign` 成功时丢掉 worker 的 stderr）
- [ ] 大电源预留：按孔位留还是按宽度留，等测量结果
- [ ] 一份从空板子到扇出完成的最小例子
