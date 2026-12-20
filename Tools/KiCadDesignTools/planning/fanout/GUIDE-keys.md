# BGA 扇出求解器：键的说明

本文件是 `fan.toml` 键的说明（参考设置即是、按板子判断、速率表、几何一步的固定做法、三级和拆分、调试用），改键或按排查表查到这里时读。每次都读的主文件是 [GUIDE.md](GUIDE.md)；板子数据（层、电源、过孔、器件、线组、差分对、优先级等）怎么定在 [GUIDE-data.md](GUIDE-data.md)；各键在 RK3568 上量的代价、删掉的键的对照表、整跑记录在 [GUIDE-records.md](GUIDE-records.md)。键名、缺省值、报错原文按 297a76d 的 `data.py` 核对过。下面的用时只作量级参考（GUIDE.md 开头）。

<a id="reference"></a>
## 1. 参考设置即是

照 [GUIDE.md 第 5 节](GUIDE.md#reference-settings)写，不需要按板子判断。缺省没有改成这些值，所以每块板都要写。参考设置块里的 `plan`、`limit`、`plane_move` 和三行时间要按板子判断（`plan` 在下面，其余在[第 2 节](#judge)）。写了已删掉的键 `assign` 退出 2、报错给出现在的做法（[对照表](GUIDE-records.md#gone)）。

`[solve]`：
- <a id="key-plan"></a>`plan = "file"`：工具从 `fan.toml` 旁边的 `fan_plan.toml` 读大电源的块和预留孔位（`planning.fanout.plan` 写；它自己放开不影响任何一路电源宽度的预留孔位，#261）。为什么：大电源的通道要在求解前占住（GUIDE.md 第 2 节第 6 步）；同时在 `fan.toml` 里写 `[[block]]` / `[[reserve]]` 会被拒。没有 `[[bga.<ref>.supply]]` 的板子没有 `fan_plan.toml`，不写。
- <a id="key-small-first"></a>`small_first = "lanes"`：工具在求解前按组铺小电源的线带（必保线带先、宽档先），各级求解把线带当固定。为什么：`lanes = "choose"` 必须有它；`"must"` 写了退出 2。
- <a id="key-lanes"></a>`lanes = "choose"`：尽量档线带的走法进摆位模型，和器件一起选。为什么：尽量档线带和器件抢同样的孔位（issue 247，K341）。必须与 `small_first = "lanes"` 同用，否则退出 2（`[solve] lanes = "choose" belongs to small_first = "lanes"`）。只在有器件时选（没有器件的板子见 GUIDE.md 第 5.1 节第 3 步）。
- <a id="key-unknown"></a>`unknown = "go"`：退让前或退让中的低优先级计数时限内没有结果（或没证明）时继续，产物自查列出 `  CHECK <ref>: the low-priority count before the parts …` / `  CHECK <ref>: a low-priority count in the parts' back-off …`（退出 3）。为什么：`"stop"`（代码缺省）让 `assign` 直接退出 2，整跑白费。
- <a id="key-lanes-back"></a>`lanes_back = "count"`：第 3 级从严格计数的解出发（尽量档线带全放开），球数钉住，再一条一条问“放回这条尽量档线带行不行”。为什么：球数先保住（K349）。
- <a id="key-small-window"></a>`small_window = "C"`：路径之后按窗口重解尽量档小电源，窗口内不固定差分对、必保线带、只要过孔的球、穿过的线、器件的过孔；issue 258 的规则（窗口里的线不在同一格点交叉、框跟着出框又回来的线长大、没铺上的线逐条重试、几何一步细段延到直段尽头）随它。为什么：RK3568 上 0.2 占比窗口前后约 75 % → 90 % 以上（[记录](GUIDE-records.md#runs)）。只有 `"C"` 和不写（没有窗口）两种。 窗口按画出来的样子判（带器件的多出过孔一起量，#272）；留不留按 issue 258 的规则，一个函数 `window.keep_why`：全场 0.2 长度要升，且升得比所有线的细段（< 0.12 mm，`THIN_W`）的增长多；窗口铺的线细段变长而自己的 0.2 没涨就不留；重试里放回的线细段涨过 1 mm（`THIN_GROW`）不留、按卡住它的长度再解一次；丢球、丢对、几何发现变多、必保线带的档宽占比下降都不留（不留时产物里的原文见 GUIDE.md 第 6 节）。
- <a id="key-small-window-budget"></a>`small_window_budget`（可以不写）：全部窗口（第一遍和没铺上的线的重试）共用的名义秒数（`limit = "nodes"` 时是虚拟钟，否则墙钟，每次量加 `MEASURE_S` 25 s）；用完时正在做的窗口做完。不写 = 900（`window.WINDOW_BUDGET`）；不是正数退出 2（`[solve] small_window_budget = … (nominal seconds > 0 for all the windows; absent: 900)`）。板子数据：预算用完时还有没铺上的线（产物 `small_window.nominal_s` 到了 `budget_s`、`unlaid` 非空）才考虑加大；RK3568 的 J12 重放 1800 时 0.2 占比 90.3 → 91.3 %（[记录](GUIDE-records.md#runs)）。

`[caps]`：
- <a id="key-one-more"></a>`one_more = true`：第一次摆位之后、退让之前，只要某类器件还缺，工具局部多问一颗（做法见[第 5 节](#levels-steps)）。每一问记在产物 `capacitors.one_more`（`radii`、`rounds`、`kept`、`gained`、`added`、`asked[]`：`R`、`round`、`status`、`kept`、`why`、`seconds` 等）。为什么：RK3568 上不开 63 颗，开了 64 颗、没丢球（J4、J7、J8）。
- <a id="key-corner-rows"></a>`corner_rows = false`：主摆位不加“每个要过孔的低优先级球留一个角孔位”的行；`one_more` 的提问里这些行总是加上。为什么：放进主摆位时 0.2 占比变差、`geometry` 退出 1（J5）。

`[[bga.<ref>.plane]]`：
- <a id="key-plane-fill"></a>`fill = true`：平面网络的空孔位凡是放得下就补孔；补孔在所有线画完、展宽之后，只按画出来的铜判断。为什么：过孔数不写死，规划时每个球接得到过孔就够，其余最后补（用户 2026-12-16）。补的孔不算“自己的过孔”（[GUIDE-data 4](GUIDE-data.md#vias)）；配 `own_via = "all"` 时内层电源平面上的碎铜见 GUIDE.md 第 6 节。

<a id="judge"></a>
## 2. 按板子判断

每个键：作用、取值、适用条件、代价、判据、已验证范围。代价和验证里的 RK3568 数在 [记录](GUIDE-records.md#key-costs)。

<a id="key-time"></a>
#### `[solve] time`（时间上限）

- **作用**：每次求解（一颗 BGA、一遍）的秒数；`limit = "nodes"` 时这个秒数乘求解类速率成为节点上限，墙钟上限变成它的 6 倍（`NODE_SAFETY`，至少 300 s）的保险；后面的步骤要用的求解在时限内没有解（或停在上限、没到上界）时，按 `model.RETRY` = 4 倍的时限再解一次。
- **取值**：数，单位秒，> 0；代码缺省 300 s；参考值 360 s。`assign --time S` 覆盖它。
- **适用条件**：每块板都要写。
- **代价**：时间短，低优先级一级可能证不到、靠重试；别的值：无数据，先做计时试跑。
- **判据**：`assign` 输出 `low-priority balls a / b (bound c, not proven; …)`；`  CHECK <ref>: the low-priority level stopped at its time limit: …`；产物 `limit.safety` 非空（有求解被保险截止，这次整跑不保证可重复）；`levels.<n>.at_limit`。
- **已验证范围**：RK3568 副本 360 s。别的值、别的芯片：未验证。

<a id="key-cap-time"></a>
#### `[solve] cap_time`（摆位时间）

- **作用**：摆位模型每次求解的秒数（节点模式下同样换算成节点上限）；退让的总预算是它的 8 倍（`model.LOCAL_BUDGET`），其中低优先级计数 2 倍（`LOW_TIME`）。
- **取值**：数，单位秒，> 0；不写时取 `min(time, 120)`；参考值 90 s。
- **适用条件**：有 `[[bga.<ref>.cap]]` 条目时才读。
- **代价**：`one_more` 每问用自己的 300 名义秒（`model.ONE_MORE_TIME`），不受它影响；别的值：无数据。
- **判据**：产物 `capacitors.not` 里 `why` 为 `"time"` 的器件；跟踪行 `clock back-off: S s spent at round R`。
- **已验证范围**：RK3568 副本 90 s。别的值：未验证。

<a id="key-route-time"></a>
#### `[solve] route_time`（路径时间）

- **作用**：路径一步（一颗 BGA、全部层）的总秒数；用完以后重排一层的轮次停在上一次结果，“why not wide / why split”的求解跳过。
- **取值**：数，单位秒，> 0；不写 = 不限；参考值 300 s。
- **适用条件**：每块板可以写；不写时路径一步没有总时限。
- **代价**：上限截住时的质量损失：无数据。
- **判据**：产物 `route_cut`（被砍掉的轮次）；跟踪行 `clock route_time: spent`；路径记录里 `"why": "budget"`。
- **已验证范围**：RK3568 副本 300 s。

<a id="key-limit"></a>
#### `[solve] limit`（按秒停还是按节点停）

- **作用**：每次求解在哪里停。`"seconds"`：到墙钟秒数（`time`、`cap_time` 或模型自己的秒数）停，各步的预算读墙钟。`"nodes"`：到节点上限停，节点上限 = round([速率表](#rate-table)里这一类的速率 × 秒数)，至少 1；速率 0 的类不解；墙钟上限变成秒数的 6 倍（`NODE_SAFETY`，至少 300 s，`NODE_SAFETY_MIN`），只作保险；各步的预算读名义秒；worker 用 `PYTHONHASHSEED` 0。
- **取值**：字符串 `"seconds"` | `"nodes"`；代码缺省 `"seconds"`；别的值 `assign` 退出 2（`[solve] limit = … ("seconds" or "nodes")`）。参考值：`"seconds"`。
- **适用条件**：`"nodes"` 只用在速率表为它量过的板子上：现在只有 RK3568 副本这一块。别的板子都必须用 `"seconds"`（量速率的工具还没有，[#262](https://github.com/immorcoding/PCB/issues/262)）。不写 `node_rate` 就是在用 RK3568 的表，所以别的板子写 `"nodes"` 就是抄了 RK3568 的表，不得这样做。
- **代价**：`"seconds"`：撞时限的求解停在哪里随机器负载变，同一份数据两次结果可能不同。`"nodes"` 在速率表以外的板子上：速率 0 的类整类不解（器件 0 颗、差分对拆开等，`CLEANUP-259.md` Batch 1b）。`"nodes"` 在 RK3568 上：结果可重复，墙钟和名义秒不成比例。
- **判据**：
  - 该换回 `"seconds"`：器件摆 0 颗或明显少于有候选的器件数，摆位的求解却很快结束：`capacitors.not` 里 `why` 为 `"time"`、`text` 为 `a free position was left (the placing model stopped at its limit)`；`fan_assign.log` 里有求解步 `"status": 1`、`"seconds": 0.0`、没有 `objective`，或 `"message": "node limit 0"`（代码里是 `node limit 0 (not solved)`，写进记录时括号起的部分被截掉）。
  - `"seconds"` 下可能不可重复：`fan_assign.txt` 的三级求解行 `（K 次撞时限）` 里 K > 0；产物 `levels.<n>.at_limit` > 0。
  - `"nodes"` 下仍不可重复：产物 `limit.safety` 非空，文字报告 `被时间保险截止的求解：…`。
- **已验证范围**：`"nodes"` 配 RK3568 的速率表：RK3568 副本。`"seconds"` 配参考设置：未验证。别的芯片：两种都未验证。

<a id="key-node-rate"></a>
#### `[solve] node_rate`（按类改速率）

- **作用**：`limit = "nodes"` 时，对这里列出的求解类用这里的速率（节点 / 秒），代替[速率表](#rate-table)的速率；速率 0 = 这一类不解，当作没找到解。
- **取值**：表 `{ 类名 = 数 ≥ 0 }`；类名必须是 `data.NODE_RATE` 的 29 个键之一；必须与 `limit = "nodes"` 同用；违反时 `assign` 退出 2（`[solve] node_rate = … ({class = nodes per second of its limit >= 0}, with limit = "nodes"; classes …)`）。不写 = 用 `data.NODE_RATE`。参考值：不写。
- **适用条件**：只在 `limit = "nodes"` 时读；为某一类改速率要有本板、本机量到的根节点时间和节点速率，这要等标定工具（#262）。
- **代价**：速率高：这一类更久，可能被墙钟保险截止；速率低：更早停、解更差；速率 0：整类不解，由别的步骤接替。
- **判据**：产物 `limit.safety`（`class`、`limit`、`seconds`、`nodes`）；跟踪行 `solve {'vars': …, 'cons': …, 'seconds': …, 'status': …} limit N: {…, 'nodes': …, 'cls': …, 'by': …, 'node_limit': …, 'vt': …}`。
- **已验证范围**：只在夹具 `tests/fanout_nodes` 里写过。

<a id="key-plane-move"></a>
#### `[solve] plane_move`（第 3 级挪平面过孔）

- **作用**：退让里的低优先级计数和第 3 级各批让所有平面过孔可以挪（器件的过孔不动）；退让的计数证明低优先级球全出后，工具再求一次“挪动最少”的平面过孔（名单，`model.MOVE_TIME` 60 s），第 3 级各批先只用名单上的，某一批少于计数的球数时才对这一批放开全部平面过孔。挪出的平面过孔不得站在高优先级差分对单元留空的孔位上（#263，`model._unit_ban`），**低优先级球角上的平面过孔除外**：第 3 级的严格计数、各批和两种回退里它们不受这条禁令，这时那次求解把高优先级的单元钉死（#270，`_unit_hold`；退让里的计数照旧）。没有名单（没有退让，或那次计数没证明全出）时第 3 级和它自己的严格计数不挪平面过孔（`model.PLANE_NEED_LIST` = True）。第 3 级自己的严格计数不再求“挪动最少”的那一次（#275：在 RK3568 上那一次每次 6 分钟一无所获），它的窄范围就是它自己挪的过孔；退让里的照旧求。不写时只挪低优先级球和差分对角上的平面过孔。
- **取值**：字符串 `"all"`，或不写；代码缺省不写；别的值 `assign` 退出 2。参考值：有背面器件时 `"all"`。
- **适用条件**：板上有背面器件时写 `"all"`。没有背面器件时不起作用（夹具 fanout_pairs `move263` (a)：写不写产物相同）。
- **代价**：开它，退让撤的器件少、快（K349）；#263 的禁令曾让低优先级球出不来（J11 的 C5），#270 修了。
- **判据**：开它：`capacitors.not` 里 `why` 为 `"ball"`（器件为球让路）。退到全部放开（这一批会变慢）：进度行 `low-priority level: N out with the back-off count's moved plane vias (M), the count had K: every plane via free`。第 3 级挪过平面过孔后差分对拆开：差分对记录的 `moved`、`moved_count`。
- **已验证范围**：RK3568 副本（J12 在含 #270 的集成 dc23cab 上）；夹具 fanout_pairs `move263`、fanout_more。

<a id="key-engine"></a>
#### `[solve] engine`、`engine_nodes`（求解器）

- **作用**：`engine = "highspy"` 时，用 highspy 包（HiGHS 1.16 以上，子进程）解摆位模型的计数（类 `parts.count`），在 `engine_nodes` 个节点停；`"scipy"` 时这一类用 scipy 的 HiGHS 1.2，节点模式下速率 0、不解。
- **取值**：`engine` 字符串 `"scipy"` | `"highspy"`，代码缺省 `"scipy"`；`engine_nodes` 整数 ≥ 1，只能与 `"highspy"` 同用，不写 = `highs.HIGHSPY_NODES`（2000）；参考值：都不写。
- **适用条件**：本 Python 有 highspy，或环境变量 `PCB_HIGHSPY_PY` 指向有 highspy 的 Python。
- **代价**：2000 个节点在 RK3568 副本上约 15 分钟（README）。对器件数的影响：无数据。
- **判据**：器件没摆满（产物 `capacitors.not` 非空）且节点模式下 `parts.count` 不解。
- **已验证范围**：夹具 `tests/fanout_more`。RK3568 整跑：未验证。

<a id="key-more-vias"></a>
#### `[caps] more_vias`（一球多孔）

- **作用**：摆位模型允许器件焊盘用该网络球的角孔位上新加的过孔（焊盘层半对角线连到那个球），只在有器件焊盘用到时才打；差分对和 `[[group]]` 的网络不加。只要过孔的球也可以带多出过孔（`data.Ball.may_more`，#268）；主模型在代价相同的解里取多出过孔最少的（`model.MORE_TIE`）。多出过孔从不算“自己的过孔”，也不改任何条目的 `own_via`。
- **取值**：布尔；代码缺省 `false`；参考值 `true`。
- **适用条件**：有 `[[bga.<ref>.cap]]` 条目，且器件的电源焊盘所在网络有球的角孔位空着。
- **代价**：多摆上几颗器件，多出一些过孔（K346、K349）。
- **判据**：产物 `more_vias`（每个多出过孔和它连的球）；stderr `notice: [caps] more_vias: no more via on … (a pair or a [[group]] net)`；产物 `capacitors.not` 里 `why` 为 `"site"` / `"room"` 的器件。
- **已验证范围**：RK3568 副本（64 / 64）；夹具 fanout_more。别的芯片：未验证。

<a id="key-large"></a>
#### `[caps] large`

- **作用**：容值 ≥ `from` 的器件单独成类，在有多出过孔的网络上给它最远 `reach` mm 的候选（只站在多出过孔上）。
- **取值**：表 `{ from = "4.7u", reach = mm > 0 }`；必须与 `more_vias = true` 同用；代码缺省不写；参考值：不写。
- **适用条件**：`geo.json` 的器件有容值（`planning.bga_dump` 写 `value`），且有 ≥ `from` 的电容没摆上。
- **代价**：RK3568 上一次重放没有帮助（K349）。
- **判据**：产物 `capacitors.not` 里大容值器件。
- **已验证范围**：RK3568 一次重放。整跑：未验证。

<a id="key-join-tie"></a>
#### `[solve] join_tie`

- **作用**：同一 `[[track]]` 条目 `join` 的两个正交相邻小电源球多一种线带走法：各留一孔，焊盘层上球到球一根线，线带从其中一孔出。
- **取值**：布尔；代码缺省 `false`；参考值 `false`（不写）。必须与 `small_first = "lanes"` 同用。
- **适用条件**：有写了 `join` 的 `[[track]]` 条目，两球正交相邻，且官方板在这两个球上各打一孔。这样的条目仍要写 `own_via`（[GUIDE-data 4](GUIDE-data.md#vias)）。
- **代价**：线带长了一点，器件数不变（K346）。
- **判据**：产物球记录 `join_kind` 为 `"tie"`。
- **已验证范围**：夹具 `tests/fanout_tie`；RK3568 一次重放。整跑：未验证。

<a id="key-min-seg-k"></a>
#### `place.toml [rule_areas] min_seg_k`（最短线段系数）

- **作用**：规则区内一段线不得短于 `min_seg_k` × 线宽。扇出几何、器件引线、修复、`make_project` 写的 DRC 规则 `bga_min_segment` / `bga_min_segment_wide` 都用这一个数（`bga_dump` 写进 `geo.json` 的 `rules.min_seg_k`；`routing.busroute.profile.min_seg_k_of`）。
- **取值**：数，> 0，写在板子的 `place.toml [rule_areas]`（不在 `fan.toml`）；不写 = 规格档缺省 0.7（`Profile.min_seg_k`，用户 2026-12-19 定）；参考值：不写。板子的 `place.toml` 和核心块的 `core/place.toml` 都写且不同时报错 `[rule_areas] min_seg_k given twice and different (…): one of them`；不是正数时 `… [rule_areas] min_seg_k = …: a number above 0 …`。
- **适用条件**：板子的规则要求别的系数时才写。改了以后必须跑 `make_project`（项目一步）重写规则文件，否则工具报错：`<规则文件>: the rule file's in-area values are not place.toml [rule_areas]'s (…): the rule file was not written again; run make_project (the project step)`。
- **代价**：0.7 让 0.2 mm 的线能在通道里挪一个最小单位（0.1 mm 偏移的 45° 折长 0.1415 mm）；不取 0.35：那样的折近似一个小鼓包（用户，#266）。“直穿格子的线保持一条线”（issue 164）的门槛仍按 1.0 × 线宽（K359）。
- **判据**：产物 `small_line.thin` 里 A 类段的 `left` 为 `a 45 degree piece of … mm: a … piece must be … mm long`（[小电源的通道内微调](#small-line)）；DRC 的 `track_segment_length`。
- **已验证范围**：RK3568 副本。别的芯片：未验证。

<a id="rate-table"></a>
## 3. 速率表（`data.NODE_RATE`）

只在 `limit = "nodes"` 时用；`"seconds"` 时不读。

- **是什么**：每个求解类一个数，单位“节点 / 秒”。一次求解的秒数乘它，就是这次求解的节点上限（HiGHS 的 `node_limit`）；节点上限不随机器快慢变，所以结果可重复。求解类是 `model.Lp` 的 `cls`，一个模型的某一步是“类.步”（如 `parts.count`）；第 1 级的类前面加 `l1.`。表里 29 个键；表里没有的类借上一级（名字最后一个点之前；`l1.` 的类借去掉前缀的类）。
- **在哪量的**：只在 RK3568 副本、一台电脑上（量法在 [记录](GUIDE-records.md#rate-calibration)）。别的板子、别的机器：没有量过。
- **0 = 这一类不解**，不是“很慢”：速率 0 的求解不交给 HiGHS，直接当作没找到解（`model.py`：`node limit 0 (not solved)`）。原因：HiGHS 在根节点里不数节点、也不在节点上限处停，这几类的根节点在 RK3568 上比它们的时限长。在根节点很快的小模型上，0 的意思也一样是“不解”，这就是别的板子不得用这张表的原因。

速率为 0 的 5 类和谁接替：

| 类 | 做什么 | 谁接替 |
|---|---|---|
| `parts.count` | 摆位模型的计数（最多摆几颗） | 先只解电源过孔（`parts.supply`）再把器件塞上去（`parts.packed`），再按邻域改进（`parts.lns`）；器件的上界不证明。接替的步骤也没有解时一颗器件都不摆 |
| `parts.cost` | 摆位模型的代价 | 按方块逐块解代价（`parts.window`） |
| `parts.lanes.whole` | 摆位模型里尽量档线带的整体求解 | 器件按原位固定解一次，再按邻域（`parts.lanes`） |
| `least` | 第 3 级的整体代价求解 | 按 2 × 2 方块从计数的解出发分块再解（`least.square`，[第 5 节](#least-squares)） |
| `l1.cost` | 第 1 级的代价求解 | 第 1 级用计数的解（`l1.count`） |

<a id="geometry-fixed"></a>
## 4. 几何一步的固定做法（无键）

不改过孔、不改分配，只影响 `geometry`。

<a id="widths"></a>
#### 规则区内的线宽

规则区内的单根信号线（高优先级、低优先级都一样）放得下的地方画成 `wide`，两个过孔之间等窄处画成窄宽（`track_min`，不写是区内最窄）；网络类的线宽（阻抗线等）从规则区外接着走线时才开始。自己有宽度的有三种：小电源（`[[track]]` 的 `width`、`thin`、`exit_width`）、差分对（`pair_width`，整段一个宽度，从不用 `wide`）、和写了 `[[bga.<ref>.width]]` 的信号线（#279，[GUIDE-data 2a](GUIDE-data.md#signal-width)）：尽量档在放得下处画成那个宽度、别处像 `wide` 一样变窄一次；`must` 在每条缝里按 k 根窄线算，不变窄，出不去就留下并写原因。地和电源的狗骨、连线是 `bone`、`tie`。规则文件给某个网络类在规则区内也定了自己的线宽时（模板 C 的 `xtal_width`：晶振线 0.254 处处生效、没有区内例外），这个网络就要写 `[[bga.<ref>.width]]`，不得放宽规则。已知的限制：小电源窗口自己的模型里 `must` 信号仍按一根线算，窗口把它挤窄时几何发现会多出 `width`，按留不留的规则这样的窗口不会被留下。

<a id="mesh-bent"></a>
#### L1 网格到格外过孔的连线（[#264](https://github.com/immorcoding/PCB/issues/264)）

- **作用**：平面网络写了 `mesh = "lattice"` 时，画到不在角位上的过孔的狗骨（空球位中心 `(c, r, 0)`、走廊中点 `(c, r, 2)`）在球的一个角位拐弯：到空球位是两段半对角线，到中点是一段半对角线加半个球距的直段；两个角位都被别的网络占着时保留直狗骨并记下。细直线（`link = true`）的正交直段能改成两段经过格点的 45° 时改。
- **判据 / 产物**：`fan_geom.json` 的 `bga.<ref>.bent`：`bones`（拐了的狗骨，含 `ball`、`net`、`site`、`kind`、`corner`、`w`、`at`）、`kept`（保留的直狗骨和原因）、`links`（改了的细直线）、`links_kept`（没改的，`why` 写两个拐角被谁占着）；格线占比 `bga.<ref>.mesh.<net>.on_lattice`。

<a id="small-line"></a>
#### 小电源在自己通道里的微调和细段分类（[#265](https://github.com/immorcoding/PCB/issues/265)）

- **作用**：小电源一级按档宽铺的那一步，几何一步把线在它自己的缝里整条平移到放得下档宽的位置（先最少放不下的步，再最少短于线宽的折，再最少的折，再最少的挪动）；挪了让格子变坏就退回并记原因。不换格子、不换层、不动过孔。
- **判据 / 怎么读 `small_line`**：`fan_geom.json` 的 `bga.<ref>.small_line`：`moved`（挪了的线：`ball`、`layer`、`strips`、`max_mm`）、`back`（挪了又退回的，`why`）、`thin`（每段细于 0.2 mm 的小电源线：`ball`、`net`、`layer`、`a`、`b`、`mm`、`w`、`step`、`class`、`why`）。`class` 为 `"A"`：小电源一级在这一步按档宽铺了，几何没画出来；**应当为空**，不为空时看 `left`（为什么仍细）。`class` 为 `"B"`：一级本来就细；不是几何的问题，要改得改分配。文字报告一行 `小电源细于 0.2 的段：N 段 … mm；A（小电源一级按档宽铺的步）… 段 … mm，B（一级本来就细或没铺）… 段 … mm；线在自己通道里挪开 … 处`。

<a id="levels-steps"></a>
## 5. 三级各做什么

| 级 | 解什么 | 前一级留下什么 |
|---|---|---|
| 1 | 高优先级信号球（存储、晶振等不在 `low` 里的信号球） | — |
| 2 | 电源：平面网络和小电源的过孔、线带、器件（和器件接到的球），**一起选** | 第 1 级信号球的层；孔位可以换成这个球自己的别的孔位（每换一个 `LEVEL1_MOVE` = 100） |
| 3 | 低优先级球 | 器件和线带已定；平面过孔按 `plane_move` 可挪 |

第 2 级的球由 `data.power_level` 从数据定：地和大电源的球、写了 `width` 的 `[[track]]` 球、器件电源焊盘接到的球（只要过孔的球、参考电压一类信号球也在内）。

第 2 级里器件的顺序（“先松后紧”）：
1. 摆位前的低优先级计数：给要过孔的低优先级球记下过孔需要。
2. 第一次摆位：不带角孔位行；尽量档线带是选择（`lanes = "choose"`）；有 `own_via` 的平面网络，每个自己的过孔按 0.5 计价、到要求的数为止（低于一个球的 1，`model._own_terms`）。
3. `one_more`：某类器件还缺时，钉住已摆的器件，只放开缺的那类候选周围 4、7、10 个球距内的器件（依次，`ONE_MORE_R`），要求多摆 1 颗，加角孔位行；每个半径最多 3 轮，每问 300 名义秒。找到的解做一次严格计数，证明且一个球不丢才保留；不保留时器件和线带都回到问之前。
4. 退让：低优先级计数让所有平面过孔可挪（`plane_move = "all"`），计数证明全出后再求挪动最少的平面过孔。

第 3 级：从严格计数的解出发（`lanes_back = "count"`），尽量档线带全放开、球数钉住；再逐条问放回：先放开线带 3 个球距内的低优先级球和可挪的平面过孔，不行放开 5 个球距、再试细线；离得远的线带一起问；每问停在节点上限，全部问题共 3600 名义秒（`BACK_PASS`）。哪一批少于计数的球数，才对这一批放开全部平面过孔。

<a id="least-squares"></a>
第 3 级的代价求解：球数钉住，求最少低优先级过孔，再按 `[cost] ring` / `layer`（`least`）。时限处有解：在“每个低优先级球和挪过的平面过孔钉住、球数不少”的核对通过后用（`time limit, used`）；在 `least_gap` 内停的同样核对。**时限内一个解也没有时**，工具自动从同一次调用的计数解出发，把球区按低优先级球所在的列、行各切两份，成固定的 2 × 2 四块（`model.LEAST_WINDOWS` = 2，常数，不是键，`fan.toml` 里设不了），一块一块再解（块外的低优先级球和挪过的平面过孔钉在当前解上），目标值下降的块保留；四块共用这次代价求解的时限（每块至少 60 s 或剩下的按块数分，`LEAST_WIN_MIN`）。`limit = "nodes"` 时整体求解速率 0、不解，每次都直接走方块（类 `least.square`）。产物里看：`fan_assign.json` 的 `bga.<ref>.solve.low.least_log` 每条是一次代价求解，用了方块的那条 `status` 为 `"time limit, windows from the count solution used"`，`windows` 列出每块（`window`、`balls`、`status`、`seconds`、`before`、`after`、`kept`）；四块都没改善时 `discarded` 为 `"no solution in its time; no window improved on the count solution"`，用计数的解。`fan_assign.txt` 对应一行 `代价求解 k：撞时限没解，从数量解分块再解、采用`。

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
| `plane_move` | 删掉这一行 | 退让的计数只挪低优先级球和差分对角上的平面过孔 |
| `lanes_back` | 删掉这一行 | 第 3 级第 1 批把尽量档线带当计数里的选择解（钉住计数的球数） |
| `small_window` | 删掉这一行 | 没有窗口一步 |
| `lanes` | `"must"` | 只铺必保线带，尽量档小电源当普通线 |
| `[caps] one_more` | 删掉这一行 | 第一次摆位后直接退让 |
| `[caps] corner_rows` | `true` | 主摆位也加角孔位行 |
| `[caps] more_vias` | 删掉这一行 | 器件只能用球自己的过孔 |
| `[[plane]] fill` | 删掉这一行 | 不补孔 |
| `[[plane]] own_via` | `0` | 不设下限（报告写明） |

只为调试、测时间或对照存在的键（参考设置都不写）：

| 键 | 取值（代码缺省） | 用途 |
|---|---|---|
| `seed`、`threads` | 1、4（`threads` 限在 1–4） | 对 scipy 的 HiGHS 1.2 不起作用（K338、K339） |
| `prove` | `"count"` \| `"all"` | `"all"` 证到代价也最小；时间影响：无数据 |
| `least_gap` | 0–1 之间的数（不写 = 0） | 代价求解按相对间隙停，停下的解同样核对后用 |
| `least_nodes` | 整数 ≥ 1（不写 = 不限） | 代价求解的节点上限，基准测试用 |
| `path_rounds` | 整数 ≥ 0（2） | 路径轮的次数（K323） |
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
| `PCB_HEAVY_WAIT`、`PCB_HEAVY_GAP` | `core.heavy` 排队等多久、两个重任务之间隔多久（GUIDE.md 第 4 节） |
