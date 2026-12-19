# BGA 扇出求解器：键的说明

本文件是 `fan.toml` 键的说明（参考设置即是、#259 删掉的键、按板子判断、速率表、几何一步的固定做法、三级和拆分、调试用、板子取值），改键或按排查表查到这里时读。每次都读的主文件是 [GUIDE.md](GUIDE.md)（词表、参考设置、现象 → 键）；板子数据（层、电源、过孔、器件、线组、差分对、优先级等）怎么定在 [GUIDE-data.md](GUIDE-data.md)；实测记录、拆分估算的参照点、待补项在 [GUIDE-records.md](GUIDE-records.md)。键名、缺省值、报错原文按 68d79e3 的 `data.py` 核对过。下面的用时数字都按 [GUIDE.md](GUIDE.md) 开头的说明只作量级参考，且都是 8a7fce1 上量的。

<a id="reference"></a>
## 1. 参考设置即是

照 [GUIDE.md 第 5 节](GUIDE.md#reference-settings)写，不需要按板子判断。#259 没有把缺省改成这些值，所以每块板都要写。参考设置块里的 `plan`、`limit`、`plane_move` 和三行时间要按板子判断（`plan` 在下面，其余在[第 2 节](#judge)）。

`[solve]`：
- <a id="key-plan"></a>`plan = "file"`：工具从 `fan.toml` 旁边的 `fan_plan.toml` 读大电源的块和预留孔位（`planning.fanout.plan` 写）。为什么：大电源的通道要在求解前占住（GUIDE.md 第 2 节第 6 步）；同时在 `fan.toml` 里写 `[[block]]` / `[[reserve]]` 会被拒。没有 `[[bga.<ref>.supply]]` 的板子没有 `fan_plan.toml`，不写（缺省不读规划，`CLEANUP-259.md` Q5）。J4–J8、F 读的 `fan_plan.toml` 手删了 14 个预留孔位（[实测记录](GUIDE-records.md#runs)，#261）。
- <a id="key-small-first"></a>`small_first = "lanes"`：工具在求解前按组铺小电源的线带（必保线带先、宽档先），各级求解把线带当固定。为什么：`lanes = "choose"` 必须有它；`"must"` 写了退出 2（#259）。
- <a id="key-lanes"></a>`lanes = "choose"`：尽量档线带的走法进摆位模型，和器件一起选。为什么：尽量档线带和器件抢同样的孔位（issue 247，K341）。必须与 `small_first = "lanes"` 同用，否则退出 2（`[solve] lanes = "choose" belongs to small_first = "lanes"`）。只在有器件时选（没有器件的板子见 GUIDE.md 第 5.1 节第 3 步）。
- <a id="key-unknown"></a>`unknown = "go"`：退让前或退让中的低优先级计数时限内没有结果（或没证明）时继续，产物自查列出 `  CHECK <ref>: the low-priority count before the parts …` / `  CHECK <ref>: a low-priority count in the parts' back-off …`（退出 3）。为什么：`"stop"`（代码缺省）让 `assign` 直接退出 2，整跑白费。
- <a id="key-lanes-back"></a>`lanes_back = "count"`：第 3 级从严格计数的解出发（尽量档线带全放开），球数钉住，再一条一条问“放回这条尽量档线带行不行”。为什么：球数先保住；J2 上 253 一直保住，尽量档线带 72.15 mm（旧做法 83.85 mm 但丢 1 个球，K349）。
- <a id="key-small-window"></a>`small_window = "C"`：路径之后按窗口重解尽量档小电源，窗口内不固定差分对、必保线带、只要过孔的球、穿过的线、器件的过孔；issue 258 的规则（窗口里的线不在同一格点交叉、框跟着出框又回来的线长大、没铺上的线逐条重试、几何一步细段延到直段尽头）随它（#259 起没有开关）。为什么：J4–J8 的 0.2 占比窗口前 73.2–79.4 %，窗口后 84.9–95.3 %（[实测记录](GUIDE-records.md#runs)）。只有 `"C"` 和不写（没有窗口）两种。

`[caps]`：
- <a id="key-one-more"></a>`one_more = true`：第一次摆位之后、退让之前，只要某类器件还缺，工具局部多问一颗（做法见[第 5 节](#levels-steps)）。每一问记在产物 `capacitors.one_more`（`radii`、`rounds`、`kept`、`gained`、`added`、`asked[]`：`R`、`round`、`status`、`kept`、`why`、`seconds` 等，#259）。为什么：J7 第 1 轮由 63 颗到 64 颗、没丢球；J8 64 / 64、低优先级 253 / 253；J4 不开 `one_more` 是 63 颗。
- <a id="key-corner-rows"></a>`corner_rows = false`：主摆位不加“每个要过孔的低优先级球留一个角孔位”的行；`one_more` 的提问里这些行总是加上。为什么：J5 把这些行放进主摆位，0.2 占比窗口后 89.2 %（J4 95.3 %）、`geometry` 退出 1。J5 同时还有 `one_more` 提问时线带被钉死的问题（c71ebff 修），两个原因没有分开测。

`[[bga.<ref>.plane]]`：
- <a id="key-plane-fill"></a>`fill = true`：平面网络的空孔位凡是放得下就补孔；补孔在所有线画完、展宽之后，只按画出来的铜判断（#259 起总是这个顺序）。为什么：过孔数不写死，规划时每个球接得到过孔就够，其余最后补（用户 2026-12-16）；GND 过孔 J4 139 → 187，J8 136 → 181。补的孔不算“自己的过孔”（[GUIDE-data 4](GUIDE-data.md#vias)）。

<a id="gone"></a>
### #259 删掉的键（写了 `assign` 退出 2）

`data.GONE` 是唯一的表，`assign` 的报错逐条给出现在的做法。现在的做法就是 J4–J8 写的值：

| 删掉的键或值 | 现在固定的做法 |
|---|---|
| `[solve] levels`、`level1` | 三级求解；第 2 级保留第 1 级信号球的层，孔位可以换成这个球自己的别的孔位（每换一个计 `model.LEVEL1_MOVE` = 100 代价单位；K337） |
| `[solve] unit_nodes` | 各级模型总带差分对单元单独一段的节点规则（K288、K340；退让前的低优先级计数除外） |
| `[solve] least_at_limit` | 低优先级代价求解在时限处的解核对通过就用；时限内没有解时按 2 × 2 方块再解（[第 5 节](#least-squares)） |
| `[solve] neck_by`、`pinch` | 大电源出路按球判（有出路 = 它在焊盘层够得着的任一过孔有出路，官方板 H15 / R13 就是这样，issue 204）；夹窄出路的两个过孔在每个模型里硬禁止（issue 213） |
| `[solve] path_fix`、`path_window` | 路径轮把丢了的球的那个选择禁掉（K324） |
| `[solve] small_first = "must"` | 用 `"lanes"`（"must" 的必保一级让第 1 级立不住，issue 243） |
| `[solve] small_window = "A"` / `"B"`、`small_window_hold`、`_thin`、`_frozen`、`_lines`、`small_window_layers` | `small_window = "C"`：没铺上的线不保留东西、窗口里从过孔起 0.2（只在 issue 258 的重试里细起始）、窗口外冻结、issue 258 的规则随 `"C"`；窗口用的层写在 `[[track]]` 的 `layers` / `prefer` |
| `[caps] solve`、`backoff`、`backoff_free`、`best_effort`、`first`、`ground_sectors`；`order = "far"`、`diagonal_sites = "diagonal"` | 先数器件再求代价；“local”退让，挡球的近处器件可挪，尽量档小电源的挡路器件立刻禁掉（K321、K322、K326）；线带和器件在一个模型里选（`lanes = "choose"`）；每个电源孔位每 45° 扇区先留一个地孔位；`order` 用 `"size"` 或按封装的表；`diagonal_sites` 用 `true` / `false` |
| `[geometry] fill` | 补孔在展宽之后、按画出来的铜判断（K349） |
| `[cost] small_tight` | 随 "must" 一级删掉（K210） |
| `[bga.<ref>] width`、`clearance`、`via_size`、`pair`；`unconnected = "plan"`；`[[group]] spare` | 区内值写在 `place.toml [rule_areas]`（issue 130）；差分对在 `board.toml`；`unconnected = "low"`；低优先级球写 `[bga.<ref>.low]`（issue 234） |

<a id="judge"></a>
## 2. 按板子判断

每个键六栏。“RK3568 副本”指 [实测记录](GUIDE-records.md#runs)那块板：SoC 119 个按产物计的高优先级球（48 对差分对）、253 个低优先级球，U2、U3 各 52 个球，64 颗器件，6 层；都在副本上跑，不在板子分支上跑。

<a id="key-time"></a>
#### `[solve] time`（时间上限）

- **作用**：工具给每次求解（一颗 BGA、一遍）的秒数；`limit = "nodes"` 时这个秒数乘求解类速率成为节点上限，墙钟上限变成它的 6 倍（`NODE_SAFETY`，至少 300 s）的保险；后面的步骤要用的求解在时限内没有解（或停在上限、没到上界）时，按 `model.RETRY` = 4 倍的时限再解一次。
- **取值**：数，单位秒，> 0；代码缺省 300 s；参考值 360 s（J4–J8 副本；N1、N7、P6 整跑也是这个值，K339、K340）。`assign --time S` 覆盖它。
- **适用条件**：每块板都要写。
- **代价**：RK3568 副本：低优先级一级 360 s 时 251 / 253、间隙 1，重试 1440 s 证到 253，这一级 1321 s（没有差分对单元规则时 228 s）（K340）。别的值：无数据，先做计时试跑。
- **判据**：`assign` 输出 `low-priority balls a / b (bound c, not proven; …)`；`  CHECK <ref>: the low-priority level stopped at its time limit: …`；产物 `limit.safety` 非空（有求解被保险截止，这次整跑不保证可重复）；`levels.<n>.at_limit`。
- **已验证范围**：RK3568 副本，360 s（J4–J7，c159178–fced1c2；J8，8a7fce1，不中断整跑，低优先级 253 / 253 证明）。别的值、别的芯片：未验证。

<a id="key-cap-time"></a>
#### `[solve] cap_time`（摆位时间）

- **作用**：工具给摆位模型每次求解的秒数（节点模式下同样换算成节点上限）；退让（#259 起总是“local”）的总预算是它的 8 倍（`model.LOCAL_BUDGET`），其中低优先级计数 2 倍（`LOW_TIME`）。
- **取值**：数，单位秒，> 0；不写时取 `min(time, 120)`；参考值 90 s（J4–J8 副本）。
- **适用条件**：有 `[[bga.<ref>.cap]]` 条目时才读。
- **代价**：摆位的完整计数（9431 变量）根节点 268 s，比 90 s 长，所以节点模式下这一类（`parts.count`）速率是 0、不解，加大 `cap_time` 不改变这一点（K339）。J5 上 90 s 的摆位模型问不出“多一颗”，所以 `one_more` 每问用自己的 300 名义秒（`model.ONE_MORE_TIME`）。别的值：无数据，先做计时试跑。
- **判据**：产物 `capacitors.not` 里 `why` 为 `"time"` 的器件；跟踪行 `clock back-off: S s spent at round R`。
- **已验证范围**：RK3568 副本，90 s（J4–J7；J8，8a7fce1）。别的值：未验证。

<a id="key-route-time"></a>
#### `[solve] route_time`（路径时间）

- **作用**：工具给路径一步（一颗 BGA、全部层）的总秒数；用完以后重排一层的轮次停在上一次结果，“why not wide / why split”的求解跳过。
- **取值**：数，单位秒，> 0；不写 = 不限；参考值 300 s（J4–J8 副本，K218）。
- **适用条件**：每块板可以写；不写时路径一步没有总时限。
- **代价**：RK3568 副本上路径一步的模型约 4 万变量、2 万约束，不到 20 s（整跑 S1、J1）。上限截住时的质量损失：无数据，先做计时试跑。
- **判据**：产物 `route_cut`（被砍掉的轮次）；跟踪行 `clock route_time: spent`；路径记录里 `"why": "budget"`。
- **已验证范围**：RK3568 副本，300 s（J4–J7；J8，8a7fce1）。别的值：未验证。

<a id="key-limit"></a>
#### `[solve] limit`（按秒停还是按节点停）

- **作用**：工具决定每次求解在哪里停。`"seconds"`：到墙钟秒数（`time`、`cap_time` 或模型自己的秒数）停，各步的预算读墙钟。`"nodes"`：到节点上限停，节点上限 = round([速率表](#rate-table)里这一类的速率 × 秒数)，至少 1；速率 0 的类不解；墙钟上限变成秒数的 6 倍（`NODE_SAFETY`，至少 300 s，`NODE_SAFETY_MIN`），只作保险；各步的预算读名义秒；worker 用 `PYTHONHASHSEED` 0。
- **取值**：字符串 `"seconds"` | `"nodes"`；代码缺省 `"seconds"`；别的值 `assign` 退出 2（`[solve] limit = … ("seconds" or "nodes")`）。参考值：`"seconds"`。RK3568 副本 J4–J8、F 写的是 `"nodes"`。
- **适用条件**：`"nodes"` 只用在速率表为它量过的板子上：现在只有 RK3568 副本这一块。别的板子都必须用 `"seconds"`。为新板子量速率的工具还没有（[#262](https://github.com/immorcoding/PCB/issues/262)），手工量法没有验证过；不写 `node_rate` 就是在用 RK3568 的表，所以别的板子写 `"nodes"` 就是抄了 RK3568 的表，不得这样做。新板子的步骤见 [GUIDE.md 第 5.1 节](GUIDE.md#new-board)。
- **代价**：
  - `"seconds"`：撞时限的求解停在哪里随机器负载变，同一份数据两次结果可能不同。参考设置配 `"seconds"` 的 RK3568 整跑：无数据（J4–J8、F 都是 `"nodes"`）。
  - `"nodes"`，在速率表以外的板子上：速率 0 的类整类不解。#259 第 1b 批在夹具上强制 `"nodes"`：59 个基准 7 个失败，例如器件 1–2 颗 → 0 颗（`parts.count` 不解）、第 1 级代价求解不解后差分对 RC、W 不再成对、低优先级代价求解只剩方块（`CLEANUP-259.md` Batch 1b；那一批已撤回，`limit` 留作按板子判断的键）。
  - `"nodes"`，在 RK3568 上：结果可重复（N2 / N3 机器负载差 4.6 倍，前 250 次求解逐条相同，K339）；墙钟和名义秒不成比例（R3 窗口重放墙钟 630 s、名义 912 s，K348；#251 第 3 级墙钟 1557 s、名义 917 s，K345）。
- **判据**：
  - 该换回 `"seconds"`：器件摆 0 颗或明显少于有候选的器件数，摆位的求解却很快结束：`capacitors.not` 里 `why` 为 `"time"`、`text` 为 `a free position was left (the placing model stopped at its limit)`；`fan_assign.log` 里有求解步 `"status": 1`、`"seconds": 0.0`、没有 `objective`（速率 0 的类，J8 里摆位的 `"step": "count"`、`"step": "cost"` 就是这样），或 `"message": "node limit 0"`（代码里是 `node limit 0 (not solved)`，写进记录时括号起的部分被截掉）。
  - `"seconds"` 下可能不可重复：`fan_assign.txt` 的三级求解行 `（K 次撞时限）` 里 K > 0；产物 `levels.<n>.at_limit` > 0。
  - `"nodes"` 下仍不可重复：产物 `limit.safety` 非空，文字报告 `被时间保险截止的求解：…`。
- **已验证范围**：`"nodes"` 配 RK3568 的速率表：RK3568 副本的节点整跑（N 系列，K339）、J4–J8、F（8a7fce1）。`"seconds"`：RK3568 副本更早的设置（TB2 等，K337），参考设置的其余各行配 `"seconds"`：未验证。别的芯片：两种都未验证。

<a id="key-node-rate"></a>
#### `[solve] node_rate`（按类改速率）

- **作用**：`limit = "nodes"` 时，工具对这里列出的求解类用这里的速率（节点 / 秒），代替[速率表](#rate-table)的速率；节点上限 = round(速率 × 这次求解的秒数)，至少 1；速率 0 = 这一类不解，当作没找到解。
- **取值**：表 `{ 类名 = 数 ≥ 0 }`；类名必须是 `data.NODE_RATE` 的 29 个键之一；必须与 `limit = "nodes"` 同用；违反时 `assign` 退出 2（`[solve] node_rate = … ({class = nodes per second of its limit >= 0}, with limit = "nodes"; classes …)`）。不写 = 用 `data.NODE_RATE`。参考值：不写。
- **适用条件**：只在 `limit = "nodes"` 时读，所以只在速率表为它量过的板子上用（[`limit`](#key-limit)）；RK3568 不写（用表）。别的板子：不写（这些板子用 `"seconds"`）。为某一类改速率要有本板、本机量到的根节点时间和节点速率，这要等标定工具（#262）。
- **代价**：速率高，节点上限高：这一类更久，可能被墙钟保险截止（进 `limit.safety`，这次结果不保证可重复）；速率低：更早停、解更差；速率 0：整类不解，由别的步骤接替（[速率表](#rate-table)）。实测：`window` 改成 0 时窗口一步全部无解（N5 里被采用的 7 个窗口都没了，K339）。
- **判据**：产物 `limit.safety`（`class`、`limit`、`seconds`、`nodes`）列出某一类；跟踪行 `solve {'vars': …, 'cons': …, 'seconds': …, 'status': …} limit N: {…, 'nodes': …, 'cls': …, 'by': …, 'node_limit': …, 'vt': …}` 里这一类的 `node_limit` 和 `nodes`。
- **已验证范围**：写 `node_rate` 只在夹具 `tests/fanout_nodes` 里用过。RK3568 整跑没写过。别的芯片：未验证。

<a id="key-plane-move"></a>
#### `[solve] plane_move`（第 3 级挪平面过孔）

- **作用**：退让里的低优先级计数和第 3 级各批让所有平面过孔可以挪（器件的过孔不动）；退让的计数证明低优先级球全出后，工具再求一次“挪动最少”的平面过孔（名单，`model.MOVE_TIME` 60 s），第 3 级各批先只用名单上的，某一批少于计数的球数时才对这一批放开全部平面过孔。#263 起：挪出的平面过孔不得站在高优先级差分对单元留空的孔位上（`model._unit_ban`）；没有名单（没有退让，或那次计数没证明全出）时第 3 级和它自己的严格计数不挪平面过孔（`model.PLANE_NEED_LIST` = True）。不写时只挪低优先级球和差分对角上的平面过孔。
- **取值**：字符串 `"all"`，或不写；代码缺省不写；别的值 `assign` 退出 2。参考值：有背面器件时 `"all"`。
- **适用条件**：板上有背面器件（有 `[[bga.<ref>.cap]]` 条目）时写 `"all"`。没有背面器件时不起作用：夹具 fanout_pairs `move263` (a) 写不写产物相同（以前在这种板子上第 3 级放开全部平面过孔、拆开差分对 RC，#263 修了）。
- **代价**：RK3568 R3 转储：退让的计数 63 颗、253 s；不开 61 颗、1626 s（K349）。#263 的约束在 RK3568 上的代价：无数据（68d79e3 上没有整跑）。
- **判据**：开它：`capacitors.not` 里 `why` 为 `"ball"`（器件为球让路）。退到全部放开（这一批会变慢）：进度行 `low-priority level: N out with the back-off count's moved plane vias (M), the count had K: every plane via free`。第 3 级挪过平面过孔后差分对拆开：差分对记录的 `moved`、`moved_count`（报告点名最近的挪动，不再说“几何上不可能”）。
- **已验证范围**：RK3568 副本 R3 转储（K349）、J4–J8、F（8a7fce1，48 对差分对都成对，#263 之前）。#263 的约束：夹具 fanout_pairs `move263`、fanout_more；RK3568 整跑：未验证。

<a id="key-engine"></a>
#### `[solve] engine`、`engine_nodes`（求解器）

- **作用**：`engine = "highspy"` 时，工具用 highspy 包（HiGHS 1.16 以上，子进程）解摆位模型的计数（类 `parts.count`），在 `engine_nodes` 个节点停；`"scipy"` 时这一类用 scipy 的 HiGHS 1.2，节点模式下速率 0、不解。
- **取值**：`engine` 字符串 `"scipy"` | `"highspy"`，代码缺省 `"scipy"`；`engine_nodes` 整数 ≥ 1，只能与 `"highspy"` 同用，不写 = `highs.HIGHSPY_NODES`（2000）；参考值：都不写（J4–J8 没写，即 `"scipy"`）。
- **适用条件**：本 Python 有 highspy，或环境变量 `PCB_HIGHSPY_PY` 指向有 highspy 的 Python。
- **代价**：2000 个节点在 RK3568 副本上约 15 分钟（README）。对器件数的影响：无数据，先做计时试跑。
- **判据**：器件没摆满（产物 `capacitors.not` 非空）且节点模式下 `parts.count` 不解。
- **已验证范围**：夹具 `tests/fanout_more`（两次产物除秒数外相同，K349）。RK3568 整跑：未验证。

<a id="key-more-vias"></a>
#### `[caps] more_vias`（一球多孔）

- **作用**：工具在摆位模型里允许器件焊盘用该网络球的角孔位上新加的过孔（焊盘层半对角线连到那个球），只在有器件焊盘用到时才打；差分对和 `[[group]]` 的网络不加。#268 起只要过孔的球也可以带多出过孔（一条规则 `data.Ball.may_more`）；主模型在代价相同的解里取多出过孔最少的（`model.MORE_TIE`）。多出过孔从不算“自己的过孔”，也不改任何条目的 `own_via`（#267：以前开了它，不写 `ratio` 的条目就没有过孔下限）。
- **取值**：布尔；代码缺省 `false`；参考值 `true`。
- **适用条件**：有 `[[bga.<ref>.cap]]` 条目，且器件的电源焊盘所在网络有球的角孔位空着。
- **代价**：RK3568 R3 转储的第一次摆位：器件 61 → 63，多出过孔 22 个（GND 11），名义 778 s、墙钟 1036 s（K346、K349）。不加 `plane_move` 时退让把器件撤回 61、1626 s；加了 `plane_move` 后 63 颗、253 s（K349）。
- **判据**：产物 `more_vias`（每个多出过孔和它连的球）；stderr `notice: [caps] more_vias: no more via on … (a pair or a [[group]] net)`；产物 `capacitors.not` 里 `why` 为 `"site"` / `"room"` 的器件。
- **已验证范围**：RK3568 R2、R3 转储重放（K349），整跑 J4–J7、J8（8a7fce1，64 / 64）。#268 的改动：夹具 fanout_more `via`；整跑：未验证。别的芯片：未验证。

<a id="key-large"></a>
#### `[caps] large`

- **作用**：工具把容值 ≥ `from` 的器件单独成类，在有多出过孔的网络上给它最远 `reach` mm 的候选（只站在多出过孔上）。
- **取值**：表 `{ from = "4.7u", reach = mm > 0 }`；必须与 `more_vias = true` 同用；代码缺省不写；参考值：不写。
- **适用条件**：`geo.json` 的器件有容值（`planning.bga_dump` 写 `value`），且有 ≥ `from` 的电容没摆上。
- **代价**：RK3568 R2 转储：63 颗（缺 C92），摆位模型 12110 变量，没有帮助（K349）。
- **判据**：产物 `capacitors.not` 里大容值器件。
- **已验证范围**：RK3568 R2 转储一次重放。整跑：未验证。

<a id="key-join-tie"></a>
#### `[solve] join_tie`

- **作用**：工具给同一 `[[track]]` 条目 `join` 的两个正交相邻小电源球多一种线带走法：各留一孔，焊盘层上球到球一根线，线带从其中一孔出。
- **取值**：布尔；代码缺省 `false`；参考值 `false`（不写）。必须与 `small_first = "lanes"` 同用。
- **适用条件**：有写了 `join` 的 `[[track]]` 条目，两球正交相邻，且官方板在这两个球上各打一孔（RK3568 官方板：V17 + V18、U20 + U21）。这样的条目仍要按 `join = "ball"` 最多能并的对数写 `own_via`（[GUIDE-data 4](GUIDE-data.md#vias)）。
- **代价**：RK3568 R2 转储第一次摆位：器件 61、19 组线带 96.2 mm、796 名义秒；不开：61、17 组 89.05 mm、811 名义秒（K346）。
- **判据**：产物球记录 `join_kind` 为 `"tie"`。
- **已验证范围**：夹具 `tests/fanout_tie`；RK3568 R2 转储一次重放。整跑：未验证。

<a id="key-min-seg-k"></a>
#### `place.toml [rule_areas] min_seg_k`（最短线段系数）

- **作用**：规则区内一段线不得短于 `min_seg_k` × 线宽。扇出几何、器件引线、修复、`make_project` 写的 DRC 规则 `bga_min_segment` / `bga_min_segment_wide` 都用这一个数（`bga_dump` 写进 `geo.json` 的 `rules.min_seg_k`；`routing.busroute.profile.min_seg_k_of`）。
- **取值**：数，> 0，写在板子的 `place.toml [rule_areas]`（不在 `fan.toml`）；不写 = 规格档缺省 0.7（`routing/busroute/profile.py` 的 `Profile.min_seg_k`，用户 2026-12-19 定）；参考值：不写。板子的 `place.toml` 和核心块的 `core/place.toml` 都写且不同时报错 `[rule_areas] min_seg_k given twice and different (…): one of them`；不是正数时 `… [rule_areas] min_seg_k = …: a number above 0 …`。
- **适用条件**：板子的规则要求别的系数时才写。改了以后必须跑 `make_project`（项目一步）重写规则文件，否则工具报错：`<规则文件>: the rule file's in-area values are not place.toml [rule_areas]'s (…): the rule file was not written again; run make_project (the project step)`。
- **代价**：0.7 让 0.2 mm 的线能在通道里挪一个最小单位（0.1 mm 偏移的 45° 折长 0.1415 mm，0.1415 / 0.2 = 0.71，#266）；短于自身线宽的段变得合规：F 的分配按 0.7 重画后有 78 段（[记录](GUIDE-records.md#redraws)）。不取 0.35：那样的折近似一个小鼓包（用户，#266）。“直穿格子的线保持一条线”（issue 164）的门槛不跟着降，仍按 1.0 × 线宽（K359）。
- **判据**：产物 `small_line.thin` 里 A 类段的 `left` 为 `a 45 degree piece of … mm: a … piece must be … mm long`（[小电源的通道内微调](#small-line)）；DRC 的 `track_segment_length`。
- **已验证范围**：RK3568 F 的分配在副本上按 0.7 重画（合并前的分支，叠在 #264、#265 之上）；68d79e3 上整跑：未验证。别的芯片：未验证。

<a id="rate-table"></a>
## 3. 速率表（`data.NODE_RATE`）

只在 `limit = "nodes"` 时用；`"seconds"` 时不读。

- **是什么**：每个求解类一个数，单位“节点 / 秒”。一次求解的秒数（`time`、`cap_time` 或模型自己的秒数）乘它，就是这次求解的节点上限（HiGHS 的 `node_limit`）；节点上限不随机器快慢变，所以结果可重复。求解类是 `model.Lp` 的 `cls`，一个模型的某一步是“类.步”（如 `parts.count`）；第 1 级的类前面加 `l1.`。表里 29 个键。
- **在哪量的**：RK3568 副本（SoC 636 球，3 个信号层，64 颗器件），GUIDE.md 开头那台电脑；按秒的整跑 S0、`full_T`，再按第一次节点整跑 N1 修一次（issue 245），三级时加了 `l1.cost`。取法（`data.py` 表上面的注释）：撞时限的类取时限处的节点数 ÷ 时限（如 `parts.lns` 30 s 时 407 / 1109 / 5726 个节点取中位数；`window` 185 s 810 个节点）；时限前结束的类取它分支的速率（`cost` 42 s 504 个节点）；两样都没有的取相近模型的。别的板子、别的机器：没有量过。
- **0 = 这一类不解**，不是“很慢”：速率 0 的求解不交给 HiGHS，直接当作没找到解（`model.py`：`node limit 0 (not solved)`）。原因：HiGHS 在根节点里不数节点、也不在节点上限处停，这几类的根节点在 RK3568 上比它们的时限长，任何节点上限都管不住；按模型规模缩放速率试过（N7）并放弃。在根节点很快的小模型上，0 的意思也一样是“不解”，这就是别的板子不得用这张表的原因（[`limit`](#key-limit) 的代价）。

速率为 0 的 5 类：

| 类 | 做什么 | RK3568 上为什么不解 | 谁接替 |
|---|---|---|---|
| `parts.count` | 摆位模型的计数：整体求“最多摆几颗器件”，它的上界是器件数的上界 | 9431 变量，根节点 268 s，时限 `cap_time` 90 s | 先只解电源过孔（`parts.supply`）再把器件塞上去（`parts.packed`，要有 `[caps] gap`；写了 `part_gap` 时它取 `part_gap`），再按邻域改进（`parts.lns`）；器件的上界不证明（J8 产物 `"proven": false`）。接替的步骤也没有解时一颗器件都不摆 |
| `parts.cost` | 摆位模型的代价：器件数钉住，求代价最小 | 根节点超过 322 s | 按方块逐块解代价（`parts.window`） |
| `parts.lanes.whole` | 摆位模型里尽量档线带一步的整体求解：器件数钉住，求线带价值最大 | 与摆位计数同一个模型的根节点（K342、README issue 249；没有单独量） | 器件按原位固定解一次，再按邻域（都是 `parts.lanes`） |
| `least` | 第 3 级的整体代价求解：低优先级球数钉住，求最少过孔、少用贵层 | 29.8 万变量，根节点 300 s 到超过 2160 s（N1），时限 `time` 360 s | 按 2 × 2 方块从计数的解出发分块再解（`least.square`，[第 5 节](#least-squares)）；节点模式下每次都走这条路 |
| `l1.cost` | 第 1 级的代价求解：高优先级球数钉住，求代价最小 | 56636 变量，根节点约 415 s（第一个解 348 s），时限 `time` 360 s | 第 1 级用计数的解（`l1.count`）；按秒时这个求解在时限处的解也没被采用（TB2） |

代码会产生、表里没有的 4 类，借上一级（名字最后一个点之前；`l1.` 的类借去掉前缀的类）的速率，没有为它们量过（#262）：

| 类 | 借 | 速率（节点 / 秒） | 做什么 |
|---|---|---|---|
| `low.restore` | `low` | 0.5 | 第 3 级把计数变细或放开的尽量档线带一条条放回时的可行性问题（J8 里 37 次，第三多） |
| `parts.one_more` | `parts` | 37 | `one_more` 的局部提问 |
| `l1.place` | `place` | 37 | 第 1 级里不带器件的摆位模型 |
| `l1.count` | `count` | 12 | 第 1 级的计数 |

J8（RK3568 参考设置）用到了表里 29 类中的 20 类，共 266 次求解；没用到的 9 类（`parts.quick`、`low.check`、`route.why`、`window.diagnose`、`small`、`guided`、`parts.warm`、`parts`、`other`）是别的局面、诊断、调试或兜底才走到的（清点在 #262 的评论）。

<a id="geometry-fixed"></a>
## 4. 几何一步的固定做法（#264、#265，无键）

下面两条已合进 `integration/fanout-tools`（68d79e3），都是固定做法、没有键，不改过孔、不改分配，只影响 `geometry`。数字是合并前在副本上重画 F 的分配得到的（[记录](GUIDE-records.md#redraws)）；68d79e3 上整跑：未验证。

<a id="mesh-bent"></a>
#### L1 网格到格外过孔的连线（[#264](https://github.com/immorcoding/PCB/issues/264)）

- **作用**：平面网络写了 `mesh = "lattice"` 时，几何一步画到不在角位上的过孔的狗骨（空球位中心 `(c, r, 0)`、走廊中点 `(c, r, 2)`）在球的一个角位拐弯：到空球位是两段半对角线，到中点是一段半对角线加半个球距的直段；两个角位都被别的网络占着时保留直狗骨并记下。细直线（`link = true`）的正交直段能改成两段经过格点的 45° 时改。
- **适用条件**：`[[bga.<ref>.plane]]` 写了 `mesh = "lattice"`，且分配用了空球位或走廊中点放平面过孔。
- **代价**：中点过孔的 0.325 mm 短直段（0° / 90°）留着；细直线几乎改不了：两段 45° 本来就是格网边，格网能画时早就画了（K357）。
- **判据 / 产物**：`fan_geom.json` 的 `bga.<ref>.bent`：`bones`（拐了的狗骨，含 `ball`、`net`、`site`、`kind`、`corner`、`w`、`at`）、`kept`（保留的直狗骨和原因）、`links`（改了的细直线）、`links_kept`（没改的，`why` 写两个拐角被谁占着）；格线占比 `bga.<ref>.mesh.<net>.on_lattice`。
- **已验证范围**：F 的分配在副本上重画（[记录](GUIDE-records.md#redraws)）；夹具 `tests/fanout_geom` 的 `mesh264`。

<a id="small-line"></a>
#### 小电源在自己通道里的微调和细段分类（[#265](https://github.com/immorcoding/PCB/issues/265)）

- **作用**：小电源一级按档宽铺的那一步，几何一步把线在它自己的缝里整条平移到放得下档宽的位置（先最少放不下的步，再最少短于线宽的折，再最少的折，再最少的挪动）；挪了让格子变坏就退回并记原因。不换格子、不换层、不动过孔。`widen_small` 用宽度一步同样的余量；一整段同宽的线在按档宽铺的步上按 0.01 mm 加宽。
- **适用条件**：有小电源（`[[bga.<ref>.track]]` 写了 `width`）。
- **代价**：W15 的 0.45 mm 出口加宽晚 0.13 mm 开始（K358）。
- **判据 / 怎么读 `small_line`**：`fan_geom.json` 的 `bga.<ref>.small_line`：`moved`（挪了的线：`ball`、`layer`、`strips`、`max_mm`）、`back`（挪了又退回的，`why`）、`thin`（每段细于 0.2 mm 的小电源线：`ball`、`net`、`layer`、`a`、`b`、`mm`、`w`、`step`、`class`、`why`）。`class` 为 `"A"`：小电源一级在这一步按档宽铺了，几何没画出来；**应当为空**，不为空时看 `left`（为什么仍细）。`class` 为 `"B"`：一级本来就细（细起步、细到边，或没铺定的线）；不是几何的问题，要改得改分配。文字报告一行 `小电源细于 0.2 的段：N 段 … mm；A（小电源一级按档宽铺的步）… 段 … mm，B（一级本来就细或没铺）… 段 … mm；线在自己通道里挪开 … 处`。
- **已验证范围**：F 的分配在副本上重画（叠在 #264 之上，[记录](GUIDE-records.md#redraws)）；夹具 `tests/fanout_geom` 的 `thin265`。

<a id="levels-steps"></a>
## 5. 三级各做什么

| 级 | 解什么 | 前一级留下什么 |
|---|---|---|
| 1 | 高优先级信号球（存储、晶振等不在 `low` 里的信号球） | — |
| 2 | 电源：平面网络和小电源的过孔、线带、器件（和器件接到的球），**一起选** | 第 1 级信号球的层；孔位可以换成这个球自己的别的孔位（每换一个 `LEVEL1_MOVE` = 100） |
| 3 | 低优先级球 | 器件和线带已定；平面过孔按 `plane_move` 可挪 |

第 2 级的球由 `data.power_level` 从数据定：地和大电源的球、写了 `width` 的 `[[track]]` 球、器件电源焊盘接到的球（只要过孔的球、`DDR_VREFOUT` 一类信号球也在内）。

第 2 级里器件的顺序（参考设置，“先松后紧”）：
1. 摆位前的低优先级计数：给要过孔的低优先级球记下过孔需要。
2. 第一次摆位：不带角孔位行；尽量档线带是选择（`lanes = "choose"`）；有 `own_via` 的平面网络，每个自己的过孔按 0.5 计价、到要求的数为止（低于一个球的 1，`model._own_terms`）。
3. `one_more`：某类器件还缺时，钉住已摆的器件，只放开缺的那类候选周围 4、7、10 个球距内的器件（依次，`ONE_MORE_R`），要求多摆 1 颗，加角孔位行；每个半径最多 3 轮（丢球后加行再问），每问 300 名义秒；问之前线带换回第一次摆位前的“可选”状态。找到的解做一次严格计数（退让的上限，不重试），证明且一个球不丢才保留；不保留时器件和线带都回到问之前。
4. 退让：低优先级计数让所有平面过孔可挪（`plane_move = "all"`），计数证明全出后再求挪动最少的平面过孔。

第 3 级：从严格计数的解出发（`lanes_back = "count"`），尽量档线带全放开、球数钉住；再逐条问放回：先放开线带 3 个球距内的低优先级球和可挪的平面过孔，不行放开 5 个球距、再试细线；离得远的线带一起问；每问停在节点上限，全部问题共 3600 名义秒（`BACK_PASS`）。哪一批少于计数的球数，才对这一批放开全部平面过孔。

<a id="least-squares"></a>
第 3 级的代价求解：球数钉住，求最少低优先级过孔，再按 `[cost] ring` / `layer`（`least`）。时限处有解：在“每个低优先级球和挪过的平面过孔钉住、球数不少”的核对通过后用（`time limit, used`）；在 `least_gap` 内停的同样核对。**时限内一个解也没有时**，工具自动从同一次调用的计数解出发，把球区按低优先级球所在的列、行各切两份，成固定的 2 × 2 四块（`model.LEAST_WINDOWS` = 2，常数，不是键，`fan.toml` 里设不了），一块一块再解（块外的低优先级球和挪过的平面过孔钉在当前解上），目标值下降的块保留；四块共用这次代价求解的时限（每块至少 60 s 或剩下的按块数分，`LEAST_WIN_MIN`）。`limit = "nodes"` 时整体求解（`least`）速率 0、不解，每次都直接走方块（类 `least.square`）。产物里看：`fan_assign.json` 的 `bga.<ref>.solve.low.least_log` 每条是一次代价求解，用了方块的那条 `status` 为 `"time limit, windows from the count solution used"`，`windows` 列出每块（`window`、`balls`、`status`、`seconds`、`before`、`after`、`kept`）；四块都没改善时 `discarded` 为 `"no solution in its time; no window improved on the count solution"`，用计数的解。`fan_assign.txt` 对应一行 `代价求解 k：撞时限没解，从数量解分块再解、采用`。

之后是补铺线带、路径、窗口，最后 `geometry` 画线并补孔。

<a id="split"></a>
## 6. 什么时候拆开解

判断标准：手上有没有一个已经成立的解。

| 步骤 | 拆不拆 |
|---|---|
| 在已有的解上改进（减少过孔、少用贵的层） | 已经自动分块：代价求解时限内没解时按 2 × 2 方块（[第 5 节](#least-squares)） |
| 多摆一颗器件 | 已经是局部：4、7、10 个球距（`one_more`） |
| 放回尽量档线带 | 已经是局部：3、5 个球距（`lanes_back`） |
| 小电源加宽 | 已经是一个窗口一组线 |
| 第一遍数能出几个球 | 现在整体解（按三级分）；直接切块会对不上、会少出球。按区切块还没做 |

不写死阈值，用模型规模判断：
1. 先按[算式](GUIDE-records.md#estimate)估规模。
2. 再做计时试跑：在副本上设 `PCB_FANOUT_DUMP=<目录>`、`PCB_FANOUT_DUMP_STOP=low`，跑到第 3 级前停下，看报告里第 1、2 级的用时和最大模型；再整体跑一次看第 3 级。
3. 某一级的单次求解在根节点就超过它的时限（产物 `levels.<n>.at_limit` 多、`limit.safety` 非空）时，才考虑拆分；拆分方式没有做，记成新票。

<a id="debug"></a>
## 7. 调试用

对照时一次只改一个键，在副本上跑，和参考设置的产物比。

把参考设置的行为关掉：

| 键 | 对照写法 | 对照时的行为 |
|---|---|---|
| `plane_move` | 删掉这一行 | 退让的计数只挪低优先级球和差分对角上的平面过孔（没有背面器件的板子写不写一样，[`plane_move`](#key-plane-move)） |
| `lanes_back` | 删掉这一行 | 第 3 级第 1 批把尽量档线带当计数里的选择解（钉住计数的球数） |
| `small_window` | 删掉这一行 | 没有窗口一步 |
| `lanes` | `"must"` | 只铺必保线带，尽量档小电源当普通线 |
| `[caps] one_more` | 删掉这一行 | 第一次摆位后直接退让 |
| `[caps] corner_rows` | `true` | 主摆位也加角孔位行（J5 的做法） |
| `[caps] more_vias` | 删掉这一行 | 器件只能用球自己的过孔 |
| `[[plane]] fill` | 删掉这一行 | 不补孔 |
| `[[plane]] own_via` | `0` | 不设下限（报告写明） |

只为调试、测时间或对照存在的键（参考设置都不写）：

| 键 | 取值（代码缺省） | 用途 |
|---|---|---|
| `seed`、`threads` | 1、4（`threads` 限在 1–4） | 对 scipy 的 HiGHS 1.2 不起作用（种子 0 / 1 / 2 / 3 / 99、线程 1 / 4 结果相同，K338、K339；#245） |
| `prove` | `"count"` \| `"all"` | `"all"` 证到代价也最小；时间影响：无数据 |
| `least_gap` | 0–1 之间的数（不写 = 0） | 代价求解按相对间隙停，停下的解同样核对后用 |
| `least_nodes` | 整数 ≥ 1（不写 = 不限） | 代价求解的节点上限，基准测试用（README） |
| `path_rounds` | 整数 ≥ 0（2） | 路径轮的次数（K323）；RK3568 有差分对单元规则时整跑 0 次路径轮（K340） |
| `neck_rounds` | 3（整数 ≥ 0） | 大电源出路守卫第一次之后最多再解几次（issue 204、213） |
| `lane_choices` | 12（整数 ≥ 1） | 每个尽量档组最多几种走法（issue 247） |

环境变量：

| 变量 | 作用 |
|---|---|
| `FANOUT_TRACE=1` | worker 打印跟踪行：每次求解一行 `solve {…} limit N: {…}`，预算用完时 `clock …` 行 |
| `PCB_FANOUT_DUMP=<目录>` | 把一步的输入存成 `<ref>_place.pkl`（第一次摆位前）、`<ref>_rounds.pkl`（退让前）、`<ref>_low.pkl`（第 3 级前）、`<ref>_route.pkl`（路径前）、`<ref>_window.pkl`（窗口前）。重放要自己写脚本加载，工具里没有重放命令 |
| `PCB_FANOUT_DUMP_STOP=<名字>` | 存下那一步（`place` / `rounds` / `low` / `route` / `window`）后 worker 退出；`assign` 随后报 worker 失败，这是预期的。用来给前几级计时 |
| `FANOUT_SOLVE_DUMP=<目录>`、`FANOUT_SOLVE_DUMP_CLASS=<类>` | 把撞上限的求解（和这一类的每次求解）的模型存成 `solve_NNN.pkl`，离线重放用 |
| `PCB_FANOUT_PAIR_FLOW` | 差分对按对（`"pair"`，缺省）还是按类建流，量测用（K116） |
| `PCB_SOLVER_PY`、`PCB_HIGHSPY_PY` | 指定带 scipy / highspy 的 Python |

<a id="board-values"></a>
## 8. 板子取值（不在本说明分类内的键）

`[caps]` 除 `more_vias`、`large`、`one_more`、`corner_rows` 以外的键（器件间距、焊盘到孔的距离、候选裁剪、封装尺寸等），`[cost]` 的全部权重，`[[plane]]` 除 `fill` 以外的键，`[geometry] space`、`lane_shift`，`[share]`：是板子数据和权重，含义在 `data.py` 开头，按板子已有的 `fan.toml` 写，每行注释写出处；怎么定见 [GUIDE-data.md 第 5 节](GUIDE-data.md#parts)（器件）、[第 4 节](GUIDE-data.md#vias)（平面网络）、[第 12 节](GUIDE-data.md#settings)（权重）。RK3568 J4–J8 副本写的值（J4 少 `one_more`，J5 多 `corner_rows = true`，J6、J7、J8 相同；副本的 `fan.toml` 没有入库；#259 删掉的 `[caps] best_effort = "ban"`、`solve = "count"` 已从下面去掉）：

```toml
[caps]
angles = [0, 90]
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

两个 `[[bga.U1.plane]]` 条目（GND；VCC_DDR、VDD_CPU、VDD_LOGIC、VDD_GPU、VDD_NPU）都是 `fill = true`、`per_via = 4`、`reach = 1`、`mesh = "lattice"`、`link = true`，没写 `own_via` / `ratio`；GND `thin = [0.127, 0.1016]`，大电源 `thin = false`。在 68d79e3 上，不写等于 `own_via = "all"`（每个球都要有自己的过孔）；拿 J8 补孔前的过孔数（GND 136 个对 209 球，VCC_DDR 7 个对 14 球等）比，这个要求差得很远（68d79e3 上没有跑过），这份数据要先按 [GUIDE-data 4](GUIDE-data.md#vias) 定每个网络的数（待用户定，[待补](GUIDE-records.md#todo)）。
