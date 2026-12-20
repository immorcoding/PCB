# BGA 扇出求解器：实测记录、RK3568 的数据、拆分估算的参照点、球区铜皮的试做、待补项

本文件是历史和数字：整跑记录（J4–J12、正式整跑 F、回归）、各键在 RK3568 上量的代价、速率表的量法、#259 删掉的键、RK3568 逐项的数据和出处、拆分估算的参照点、球区电源铜皮的试做、F 的分配在副本上的重画（#264–#266）和待补项；估时间、换芯片、查某个数字的来历时读。怎么用工具在 [GUIDE.md](GUIDE.md)、[GUIDE-keys.md](GUIDE-keys.md)、[GUIDE-data.md](GUIDE-data.md)。指南按 297a76d 写；基线是 J12（集成 dc23cab），之后的正式整跑是版本 G（工具 0234f6a）。

<a id="runs"></a>
## 1. 实测记录

**仅供参考**：下面的用时都在一台电脑上测得（机器和它的限制见 [GUIDE.md](GUIDE.md) 开头），换机器会变；只作量级参考，不作承诺或阈值。球数、器件数、过孔数、占比是结果，不随机器变。

都在 RK3568 + 2 × DDR3 上：U2、U3 各 52 个球，64 颗背面器件，6 层。J4–J8 的 SoC 119 个高优先级球（48 对差分对）、253 个低优先级球；J12 起晶振改成高优先级（121 / 251）。J4–J8 在副本上，F 在板子分支上。“GND 过孔”是补孔前 → 后。

**J4–J8 和 F 的规划文件是手改过的**：不是 `planning.fanout.plan` 直接写出的，手删了 14 个预留孔位（93 → 79；K349，issue 252；删掉的坐标在板子分支 `rk3568_ddr3_core/OPEN.md` 第 84 项），是在一份做完的分配上量的，规划工具在分配之前没有这份数据（K351）。[#261](https://github.com/immorcoding/PCB/issues/261) 合进 5f11b87 以后规划工具自己按最坏情况放开预留孔位（K351：RK3568 上 93 个放开 10 个，和手删的 14 个共同的只有 3 个），并修了守卫缺陷（K350：8a7fce1 读回后 R22、R24 没有孔位），不再手改。J10–J12 用的规划文件的来历：本记录的出处里没有写。

| 整跑 | 提交 | 高 / 对 / 低 / 器件 | 0.2 占比（窗口前 → 后） | GND 过孔 | 秒 | 备注 |
|---|---|---|---|---|---|---|
| J4 | c159178 | 119 / 48 / 253 / 63 | 76.4 → 95.3 % | 139 → 187 | 5010 | 没开 `one_more`；几何发现 0；KiCad DRC 硬错误 0 类；`fanout.check` 1 项不过（VDD_LOGIC 的 L6 垫块，#248） |
| J5 | a9ab265 | 119 / 48 / 253 / 63 | 79.4 → 89.2 % | 159 → 202 | 6650 | `corner_rows` 在主摆位里，`one_more` 提问时线带被钉死；`geometry` 退出 1 |
| J6 | c71ebff | 119 / 48 / 253 / 63 | 77.5 → 84.9 % | 130 → 171 | 6332 | `one_more` 找到 64 但丢 1 个球，保留原状态 |
| J7 | fced1c2，修复 8a7fce1 | 119 / 48 / 253 / 64 | 73.2 → 94.9 % | 136 → 180 | 6635（到崩溃）+ 最后一步重放 | 历史：`one_more` 第 1 轮保留 64；worker 在窗口一步崩溃（8a7fce1 修），最后一步重放；不是一次不中断的整跑，由 J8 确认 |
| J8 | 8a7fce1 | 119 / 48 / 253 / 64 | 73.2 → 94.0 % | 136 → 181 | 7895（`assign`）+ 14（`geometry`） | 参考设置配 `limit = "nodes"`（与 J7 相同），一次不中断的整跑；详见下面 |
| F | 8a7fce1（标签 `stage4-verF`） | 119 / 48 / 253 / 64 | 73.2 → 94.0 % | 136 → 181 | 8384（`assign`）+ 13（`geometry`） | 板子分支上的正式整跑，设置和输入与 J8 相同；结果与 J8 相同；详见下面 |
| J9 | 9ae1270（`tools/261-plan-release` 的头：8a7fce1 加 #261） | — | — | — | — | `assign` 退出 3（只要过孔的球上的多出过孔，模型给、检查不认）、`geometry` 退出 1（VDD_NPU 让位块 0.28 < 0.35）；两处由 #268 修（K360）；球数等没有记在本指南的出处里 |
| J10 | — | — / — / — / 62 | — | GND 139 个有自己过孔，要 140 | — | 每个大电源球都要自己的过孔（`own_via = "all"`）；器件 62 / 64，GND 差 1 |
| J11 | — | — / — / — / 64 | — → 92.6 % | 153 → 193 | — | C5（`DDR3_A15`）没出：#263 的禁令挡住了低优先级球角上的平面过孔，#270 修；扇出检查 2 项不过（`no_exit` C5、`pad_block`） |
| J12 | 集成 dc23cab | 121 / 48 / 251 / 64 | — → 90.3 % | 153 → 190 | 11048 | **基线**。`own_via` GND 140、VCC_DDR 12、VDD_CPU 9、VDD_LOGIC 10、VDD_GPU 5、VDD_NPU 4；晶振高优先级；`assign` 0、`geometry` 0；详见下面 |
| G | 0234f6a（板子分支，经 `build fanout`；本地，未打标签） | 121 / 48 / 251 / 64 | — → 87.9 % | GND 142 个有自己过孔（要 140） | 8264（`assign` 8078） | 正式整跑；`assign` 0、`geometry` 0；DRC 没有硬错误类；检查只有 `pad_block`；没有保险截止；详见下面 |

### J12（基线）

集成 dc23cab（含 #259、#263–#268、#270，不含 #261 的合并），RK3568 副本。出处：任务文件夹 `join/runs/J10..J12` 的记录（本指南没有核对）和 `temp/pcb-scratch/J12-work/out/counts.md`（J8、J11、J12 并列，画到板上以后量的）、图在 `temp/pcb-scratch/J10-work`、`J11-work`、`J12-work`。

- 球和器件：高优先级 121 / 121，低优先级 251 / 251，器件 64 / 64；`assign` 退出 0、`geometry` 退出 0；用时 11048 s。
- `own_via`：GND 140、VCC_DDR 12、VDD_CPU 9、VDD_LOGIC 10、VDD_GPU 5、VDD_NPU 4（这几个数是谁定的、依据什么：本记录的出处里没有写）。
- 补孔前 → 后的过孔：GND 153 → 190；VCC_DDR 12 → 20、VDD_CPU 9 → 9、VDD_GPU 5 → 5、VDD_LOGIC 10 → 11、VDD_NPU 4 → 5。
- 小电源：球区内 208.156 mm，≥ 0.2 mm 的 90.3 %（< 0.12 的 9.7 %）。
- 画到副本上：器件 64、线段 3061、过孔 596、垫块铺铜区 6；U1 出线 367（L1 182、L4 60、L6 115）。
- KiCad DRC（重新填充后）767 条：`silk_over_copper` 167、`silk_overlap` 199、`skew_out_of_range` 3、`track_dangling` 199、`via_dangling` 199；未连接 308；没有硬错误类（GUIDE.md 第 7 节的定义）。
- 扇出检查：U1 1 项不过（`pad_block` VDD_LOGIC 在 L6 上 2 块，#248，每次整跑都有）；U2、U3 成立。
- 窗口（[#272](https://github.com/immorcoding/PCB/issues/272)，已合并，K363）：J12 的窗口一步受总预算（900 名义秒）限制，现在是键 `[solve] small_window_budget`（缺省 900）。窗口原来量的是不带器件多出过孔的记录（窗口量细线 15.63 mm，画出来 20.11 mm），已改成按画出来的量。J12 的窗口一步按 1800 重放：小电源 ≥ 0.2 mm 的 91.3 %（J12 是 90.3 %）。留不留的规则仍是 issue 258 的（`window.keep_why`）。

<a id="run-g"></a>
### G（正式整跑）

板子分支上的正式整跑，工具 0234f6a，经 `build <板> fanout`。**只在板子分支本地，还没打标签。**

- 球：高优先级 121 / 121，低优先级 251 / 251，差分对 48，器件 64 / 64；有自己过孔的球都够（GND 142，要 140）。
- `assign` 退出 0、`geometry` 退出 0；DRC 没有硬错误类；扇出检查只有 `pad_block` VDD_LOGIC 一项（#248）。
- 没有求解被时间保险截止（可重复）。
- 用时 8264 s（`assign` 8078 s）。
- 小电源 ≥ 0.2 mm 的 87.9 %（J12 90.3 %）：差的一半在窗口之前的状态里，一半在窗口里（Y20 的 6.9 mm 被按线的守卫拒了六次）。

### J8（确认整跑）

提交 8a7fce1，RK3568 副本，设置与 J7 相同（即 [GUIDE.md 第 5 节](GUIDE.md#reference-settings)的参考设置，只是 `limit = "nodes"`），一次不中断的整跑。

- 球和器件：高优先级 119、差分对 48、低优先级 253 / 253（上界 253，证明）、器件 64 / 64；U2 52 / 52、U3 52 / 52。
- 退出码：`assign` 0、`geometry` 0；几何发现 U1、U2、U3 都是 0。
- 小电源 0.2 占比：窗口前 73.2 % → 窗口后 94.0 %；窗口试了 23 个、保留 13 个，窗口一步 458 s。
- 小电源按线宽的长度（mm）：< 0.12：12.109；0.12–0.2：1.519；0.2–0.3：162.17；0.3–0.5：50.215；> 0.5：0。
- 补孔前 → 后的过孔：GND 136 → 181；VCC_DDR 7 → 12，VDD_CPU 4 → 9，VDD_GPU 4 → 4，VDD_LOGIC 7 → 7，VDD_NPU 2 → 4。
- 用时：`assign` 7895 s，`geometry` 14 s。
- 各步的时刻（`PCB_FANOUT_DUMP` 转储文件的时钟；每个转储在那一步开始前写）：

  | 时刻 | 点 | 到下一个点 |
  |---|---|---|
  | 08:22 | 开始 | 10 min |
  | 08:32 | `place`（第一次摆位前） | 38 min |
  | 09:10 | `rounds`（退让前） | 10 min |
  | 09:20 | `low`（第 3 级前） | 37 min |
  | 09:57 | `route`（路径前） | 28 min |
  | 10:25 | `window`（窗口前） | 8 min |
  | 10:33 | 结束 | — |

- 画到副本上：器件 64 颗、线段 3138 段、过孔 572 个。`fanout.check` 1 项不过：`[pad_block]` VDD_LOGIC 在 L6 上是 2 个铺铜区（#248）。
- KiCad DRC，没有硬错误类：画完**没有重新填充**时 768 条（`silk_over_copper` 168、`silk_overlap` 199、`skew_out_of_range` 3、`track_dangling` 199、`via_dangling` 199），未连接 310；这块画好的板子的副本**重新填充后** 759 条（`via_dangling` 190，其余各类相同），未连接 309。差别是画的一步写的 6 个垫块铺铜区：填上后少 9 个悬空过孔、1 个未连接。和别的整跑比 DRC 时用填充后的数。

<a id="run-f"></a>
### F（正式整跑）

板子分支 `probe/rk3568-tools`（工具 8a7fce1，合进板子分支为 c838eaf；标签 `stage4-verF`；记录在该分支 `rk3568_ddr3_core/review/stage4o/`）。输入：J8 的设置（`core/fan.toml`）、J8 的手改规划文件（见本节开头）、画之前的板子（与 J8 的板文件逐字节相同）、重新导出的 `geo.json`；跑之前载入的整个问题与 J8 相同。

- 与 J8 相同：`fan_geom.json` 相同；`fan_assign.json` 只有 20 处不同，都是窗口的秒数；`fan_geom.txt` 相同，`fan_assign.txt` 只差时间。表里的球、器件、0.2 占比、过孔都与 J8 相同。
- 用时：`assign` 8384 s（J8 7895 s），`geometry` 13 s。两次 `low` 求解被墙钟保险截止（372.3 s、375.6 s，名义 60 s；产物 `limit.safety`），结果仍与 J8 相同；机器更忙时这里可能不同。
- 画到板上并重新填充后 KiCad DRC 759 条、未连接 309，各类同上面 J8 填充后的数；没有硬错误类。`fanout.check` 同 J8，1 项不过（#248）。
- 画好的板子和 J8 填充后的副本只差 KiCad 的填充多边形和垫块挖空区的顺序。

### 构建入口的 `fanout` 一步（issue 276，0b283b1）

扇出阶段的七条命令合成 `build <板> fanout`（[GUIDE.md 第 4 节](GUIDE.md#fanout-step)，K362）。演示板 U1（指南试跑的 `fan.toml`，`tests/build_fanout`）：dump 0.4 s、plan 15.9 s、assign 53.7 s、geometry 3.3 s、draw 3.7 s、drc 8.2 s、check 0.9 s，一遍 86 s；U1 20 / 20 球、背面器件 6 / 6、`own_via` 满足；第二遍全部 up to date，2 s；去掉填充后 draw、drc 重跑 11 s。退出 1（`drc`：硬错误类 clearance 4、length_out_of_range 5、solder_mask_bridge 4、track_width 2；扇出检查 pad_block 1、reserve 1），是演示板（走过线的板子）数据的结果。RK3568 上用这一步的整跑：没有。

### 回归

8a7fce1 的全量回归：59 个基准，0 个失败；之后 `integration/fanout-tools` 由 c159178 快进到 8a7fce1。#259 各批的回归记在 `CLEANUP-259.md` 的 Log。297a76d 的全量回归：本指南没有核对（K366 记 61 个基准通过，那是 #280 分支上的）。

### F 的数据在 68d79e3 上（历史）

用 68d79e3 的 `data.gone` 读 F 的 `core/fan.toml`（标签 `stage4-verF`）：11 处被拒，`[solve]` 的 `levels`、`level1`、`unit_nodes`、`least_at_limit`、`neck_by`、`small_window_hold`、`small_window_frozen`、`small_window_lines`，`[caps]` 的 `solve`、`best_effort`，`[geometry] fill`。去掉这些以后（按 `data._floors` 读代码得出，没有跑：`geo.json` 没有入库）：`[[track]]` 条目 1（V17、V18）、6（V10、V11）是 `join = "ball"` 而没写 `own_via`，退出 2；两个 `[[plane]]` 条目不写 `own_via` 即 `"all"`，F 的过孔数（补孔前 GND 136 对 209 球、VCC_DDR 7 对 14 球等）达不到。之后 J10–J12 用改过的数据整跑（第 1 节）。

### 其它实测点

第 3 级模型约 29.6–30.1 万变量；第 3 级放回线带的局部问题每个 11–185 s；带 `plane_move` 的退让计数 253 s，不带 1626 s 且少 1 颗器件；第 3 级重放 253 / 253 用 1403 s（K349）。

<a id="key-costs"></a>
## 2. 各键在 RK3568 上量的代价和验证（8a7fce1 及以前）

GUIDE-keys 第 2 节各键的数字出处。用时仅供参考。

- `[solve] time`（时间上限）
  - **代价**：RK3568 副本：低优先级一级 360 s 时 251 / 253、间隙 1，重试 1440 s 证到 253，这一级 1321 s（没有差分对单元规则时 228 s）（K340）。别的值：无数据，先做计时试跑。
  - **已验证范围**：RK3568 副本，360 s（J4–J7，c159178–fced1c2；J8，8a7fce1，不中断整跑，低优先级 253 / 253 证明）。别的值、别的芯片：未验证。
- `[solve] cap_time`（摆位时间）
  - **代价**：摆位的完整计数（9431 变量）根节点 268 s，比 90 s 长，所以节点模式下这一类（`parts.count`）速率是 0、不解，加大 `cap_time` 不改变这一点（K339）。J5 上 90 s 的摆位模型问不出“多一颗”，所以 `one_more` 每问用自己的 300 名义秒（`model.ONE_MORE_TIME`）。别的值：无数据，先做计时试跑。
  - **已验证范围**：RK3568 副本，90 s（J4–J7；J8，8a7fce1）。别的值：未验证。
- `[solve] route_time`（路径时间）
  - **代价**：RK3568 副本上路径一步的模型约 4 万变量、2 万约束，不到 20 s（整跑 S1、J1）。上限截住时的质量损失：无数据，先做计时试跑。
  - **已验证范围**：RK3568 副本，300 s（J4–J7；J8，8a7fce1）。别的值：未验证。
- `[solve] limit`（按秒停还是按节点停）
  - **代价**：
    - `"seconds"`：撞时限的求解停在哪里随机器负载变，同一份数据两次结果可能不同。参考设置配 `"seconds"` 的 RK3568 整跑：无数据（J4–J8、F 都是 `"nodes"`）。
    - `"nodes"`，在速率表以外的板子上：速率 0 的类整类不解。#259 第 1b 批在夹具上强制 `"nodes"`：59 个基准 7 个失败，例如器件 1–2 颗 → 0 颗（`parts.count` 不解）、第 1 级代价求解不解后差分对 RC、W 不再成对、低优先级代价求解只剩方块（`CLEANUP-259.md` Batch 1b；那一批已撤回，`limit` 留作按板子判断的键）。
    - `"nodes"`，在 RK3568 上：结果可重复（N2 / N3 机器负载差 4.6 倍，前 250 次求解逐条相同，K339）；墙钟和名义秒不成比例（R3 窗口重放墙钟 630 s、名义 912 s，K348；#251 第 3 级墙钟 1557 s、名义 917 s，K345）。
  - **已验证范围**：`"nodes"` 配 RK3568 的速率表：RK3568 副本的节点整跑（N 系列，K339）、J4–J8、F（8a7fce1）。`"seconds"`：RK3568 副本更早的设置（TB2 等，K337），参考设置的其余各行配 `"seconds"`：未验证。别的芯片：两种都未验证。
- `[solve] node_rate`（按类改速率）
  - **代价**：速率高，节点上限高：这一类更久，可能被墙钟保险截止（进 `limit.safety`，这次结果不保证可重复）；速率低：更早停、解更差；速率 0：整类不解，由别的步骤接替（[速率表](GUIDE-keys.md#rate-table)）。实测：`window` 改成 0 时窗口一步全部无解（N5 里被采用的 7 个窗口都没了，K339）。
  - **已验证范围**：写 `node_rate` 只在夹具 `tests/fanout_nodes` 里用过。RK3568 整跑没写过。别的芯片：未验证。
- `[solve] plane_move`（第 3 级挪平面过孔）
  - **代价**：RK3568 R3 转储：退让的计数 63 颗、253 s；不开 61 颗、1626 s（K349）。#263 的约束在 RK3568 上的代价：无数据（68d79e3 上没有整跑）。
  - **已验证范围**：RK3568 副本 R3 转储（K349）、J4–J8、F（8a7fce1，48 对差分对都成对，#263 之前）。#263 的约束：夹具 fanout_pairs `move263`、fanout_more；RK3568 整跑：未验证。
- `[solve] engine`、`engine_nodes`（求解器）
  - **代价**：2000 个节点在 RK3568 副本上约 15 分钟（README）。对器件数的影响：无数据，先做计时试跑。
  - **已验证范围**：夹具 `tests/fanout_more`（两次产物除秒数外相同，K349）。RK3568 整跑：未验证。
- `[caps] more_vias`（一球多孔）
  - **代价**：RK3568 R3 转储的第一次摆位：器件 61 → 63，多出过孔 22 个（GND 11），名义 778 s、墙钟 1036 s（K346、K349）。不加 `plane_move` 时退让把器件撤回 61、1626 s；加了 `plane_move` 后 63 颗、253 s（K349）。
  - **已验证范围**：RK3568 R2、R3 转储重放（K349），整跑 J4–J7、J8（8a7fce1，64 / 64）。#268 的改动：夹具 fanout_more `via`；整跑：未验证。别的芯片：未验证。
- `[caps] large`
  - **代价**：RK3568 R2 转储：63 颗（缺 C92），摆位模型 12110 变量，没有帮助（K349）。
  - **已验证范围**：RK3568 R2 转储一次重放。整跑：未验证。
- `[solve] join_tie`
  - **代价**：RK3568 R2 转储第一次摆位：器件 61、19 组线带 96.2 mm、796 名义秒；不开：61、17 组 89.05 mm、811 名义秒（K346）。
  - **已验证范围**：夹具 `tests/fanout_tie`；RK3568 R2 转储一次重放。整跑：未验证。
- `place.toml [rule_areas] min_seg_k`（最短线段系数）
  - **代价**：0.7 让 0.2 mm 的线能在通道里挪一个最小单位（0.1 mm 偏移的 45° 折长 0.1415 mm，0.1415 / 0.2 = 0.71，#266）；短于自身线宽的段变得合规：F 的分配按 0.7 重画后有 78 段（[记录](GUIDE-records.md#redraws)）。不取 0.35：那样的折近似一个小鼓包（用户，#266）。“直穿格子的线保持一条线”（issue 164）的门槛不跟着降，仍按 1.0 × 线宽（K359）。
  - **已验证范围**：RK3568 F 的分配在副本上按 0.7 重画（合并前的分支，叠在 #264、#265 之上）；68d79e3 上整跑：未验证。别的芯片：未验证。

另：`[solve] levels`（已删）的代价：按秒 TB2（三级）分配 4418 s、对照两级 2751 s，球数相同；按节点 N8 2191 s，各级 18.8 / 551 / 944 s（K337、K339）。`small_window` J4–J8 的 0.2 占比窗口前 73.2–79.4 %、窗口后 84.9–95.3 %。`one_more`：J4 不开 63 颗，J7 第 1 轮 64 颗、没丢球，J8 64 / 64。`corner_rows`：J5 放进主摆位时窗口后 89.2 %（J4 95.3 %）、`geometry` 退出 1，同时还有提问时线带被钉死的问题（c71ebff 修），两个原因没有分开测。`lanes_back`：J2 上 253 一直保住，尽量档线带 72.15 mm（旧做法 83.85 mm 但丢 1 个球，K349）。

<a id="rate-calibration"></a>
## 3. 速率表的量法和用法（RK3568）

- **在哪量的**：RK3568 副本（SoC 636 球，3 个信号层，64 颗器件），GUIDE.md 开头那台电脑；按秒的整跑 S0、`full_T`，再按第一次节点整跑 N1 修一次（issue 245），三级时加了 `l1.cost`。取法（`data.py` 表上面的注释）：撞时限的类取时限处的节点数 ÷ 时限（如 `parts.lns` 30 s 时 407 / 1109 / 5726 个节点取中位数；`window` 185 s 810 个节点）；时限前结束的类取它分支的速率（`cost` 42 s 504 个节点）；两样都没有的取相近模型的。别的板子、别的机器：没有量过。
- **0 = 这一类不解**，不是“很慢”：速率 0 的求解不交给 HiGHS，直接当作没找到解（`model.py`：`node limit 0 (not solved)`）。原因：HiGHS 在根节点里不数节点、也不在节点上限处停，这几类的根节点在 RK3568 上比它们的时限长，任何节点上限都管不住；按模型规模缩放速率试过（N7）并放弃。在根节点很快的小模型上，0 的意思也一样是“不解”，这就是别的板子不得用这张表的原因。

速率为 0 的 5 类：

| 类 | 做什么 | RK3568 上为什么不解 | 谁接替 |
|---|---|---|---|
| `parts.count` | 摆位模型的计数：整体求“最多摆几颗器件”，它的上界是器件数的上界 | 9431 变量，根节点 268 s，时限 `cap_time` 90 s | 先只解电源过孔（`parts.supply`）再把器件塞上去（`parts.packed`，要有 `[caps] gap`；写了 `part_gap` 时它取 `part_gap`），再按邻域改进（`parts.lns`）；器件的上界不证明（J8 产物 `"proven": false`）。接替的步骤也没有解时一颗器件都不摆 |
| `parts.cost` | 摆位模型的代价：器件数钉住，求代价最小 | 根节点超过 322 s | 按方块逐块解代价（`parts.window`） |
| `parts.lanes.whole` | 摆位模型里尽量档线带一步的整体求解：器件数钉住，求线带价值最大 | 与摆位计数同一个模型的根节点（K342、README issue 249；没有单独量） | 器件按原位固定解一次，再按邻域（都是 `parts.lanes`） |
| `least` | 第 3 级的整体代价求解：低优先级球数钉住，求最少过孔、少用贵层 | 29.8 万变量，根节点 300 s 到超过 2160 s（N1），时限 `time` 360 s | 按 2 × 2 方块从计数的解出发分块再解（`least.square`，[GUIDE-keys 第 5 节](GUIDE-keys.md#least-squares)）；节点模式下每次都走这条路 |
| `l1.cost` | 第 1 级的代价求解：高优先级球数钉住，求代价最小 | 56636 变量，根节点约 415 s（第一个解 348 s），时限 `time` 360 s | 第 1 级用计数的解（`l1.count`）；按秒时这个求解在时限处的解也没被采用（TB2） |

代码会产生、表里没有的 4 类，借上一级（名字最后一个点之前；`l1.` 的类借去掉前缀的类）的速率，没有为它们量过（#262）：

| 类 | 借 | 速率（节点 / 秒） | 做什么 |
|---|---|---|---|
| `low.restore` | `low` | 0.5 | 第 3 级把计数变细或放开的尽量档线带一条条放回时的可行性问题（J8 里 37 次，第三多） |
| `parts.one_more` | `parts` | 37 | `one_more` 的局部提问 |
| `l1.place` | `place` | 37 | 第 1 级里不带器件的摆位模型 |
| `l1.count` | `count` | 12 | 第 1 级的计数 |

J8（RK3568 参考设置）用到了表里 29 类中的 20 类，共 266 次求解；没用到的 9 类（`parts.quick`、`low.check`、`route.why`、`window.diagnose`、`small`、`guided`、`parts.warm`、`parts`、`other`）是别的局面、诊断、调试或兜底才走到的（清点在 #262 的评论）。

<a id="gone"></a>
## 4. #259 删掉的键（写了 `assign` 退出 2）

`data.GONE` 是唯一的表，`assign` 的报错逐条给出现在的做法。现在的做法就是 J4–J8 写的值：

| 删掉的键或值 | 现在固定的做法 |
|---|---|
| `[solve] levels`、`level1` | 三级求解；第 2 级保留第 1 级信号球的层，孔位可以换成这个球自己的别的孔位（每换一个计 `model.LEVEL1_MOVE` = 100 代价单位；K337） |
| `[solve] unit_nodes` | 各级模型总带差分对单元单独一段的节点规则（K288、K340；退让前的低优先级计数除外） |
| `[solve] least_at_limit` | 低优先级代价求解在时限处的解核对通过就用；时限内没有解时按 2 × 2 方块再解（[GUIDE-keys 第 5 节](GUIDE-keys.md#least-squares)） |
| `[solve] neck_by`、`pinch` | 大电源出路按球判（有出路 = 它在焊盘层够得着的任一过孔有出路，官方板 H15 / R13 就是这样，issue 204）；夹窄出路的两个过孔在每个模型里硬禁止（issue 213） |
| `[solve] path_fix`、`path_window` | 路径轮把丢了的球的那个选择禁掉（K324） |
| `[solve] small_first = "must"` | 用 `"lanes"`（"must" 的必保一级让第 1 级立不住，issue 243） |
| `[solve] small_window = "A"` / `"B"`、`small_window_hold`、`_thin`、`_frozen`、`_lines`、`small_window_layers` | `small_window = "C"`：没铺上的线不保留东西、窗口里从过孔起 0.2（只在 issue 258 的重试里细起始）、窗口外冻结、issue 258 的规则随 `"C"`；窗口用的层写在 `[[track]]` 的 `layers` / `prefer` |
| `[caps] solve`、`backoff`、`backoff_free`、`best_effort`、`first`、`ground_sectors`；`order = "far"`、`diagonal_sites = "diagonal"` | 先数器件再求代价；“local”退让，挡球的近处器件可挪，尽量档小电源的挡路器件立刻禁掉（K321、K322、K326）；线带和器件在一个模型里选（`lanes = "choose"`）；每个电源孔位每 45° 扇区先留一个地孔位；`order` 用 `"size"` 或按封装的表；`diagonal_sites` 用 `true` / `false` |
| `[geometry] fill` | 补孔在展宽之后、按画出来的铜判断（K349） |
| `[cost] small_tight` | 随 "must" 一级删掉（K210） |
| `[bga.<ref>] width`、`clearance`、`via_size`、`pair`；`unconnected = "plan"`；`[[group]] spare` | 区内值写在 `place.toml [rule_areas]`（issue 130）；差分对在 `board.toml`；`unconnected = "low"`；低优先级球写 `[bga.<ref>.low]`（issue 234） |

<a id="rk3568-data"></a>
## 5. RK3568 逐项的数据和出处

GUIDE-data 各节的 RK3568 例子的全文（版本 F 时写的；J12 改了 `own_via`、晶振的优先级，其余照旧）。

#### 节 bga
U1、U2、U3 三颗都写（`DESIGN.md` 第 1 节的判据：“636 球和两颗颗粒的球一次解全”）。三颗的 `layers` 都是 `["L1", "L4", "L6"]`，即全部信号层（`DESIGN.md` 第 3 节，#33）；三颗都不写 `sides`，出边全由线组限（第 6 节）。焊盘层 L1，通孔；规则区 `BGA_SOC`、`BGA_DDR_A`、`BGA_DDR_B`（`core/place.toml [rule_areas]`）。

#### 节 rules


  | 值 | 取值 | 出处 |
  |---|---|---|
  | `BGA_SOC` 区内 | 线 `width = [0.09, 0.1234]`，过孔 0.30 / 0.15、间距 0.09 用规格档 | `core/place.toml`；规格档 C 的 RK3568 一节（#48、#52）。区内最大线宽要容得下球区里出线的最宽一档：0.1234 是 85 Ω 差分对在 L1 / L6 的线宽（`board.toml` 的 `dp85`，用户 2026-12-10），单根信号线仍是 0.1016。`DESIGN.md` 第 7 节还写着最大 0.1016，是文档没跟上 |
  | `BGA_DDR_A` / `_B` 区内 | 线 [0.0965, 0.1016]，过孔 0.40 / 0.20，间距 0.127 | `DESIGN.md` 第 7 节（#48）；0.0965 给差分对（`OPEN.md` #60） |
  | `wide` | 0.1016 | #48，`DESIGN.md` 第 7 节 |
  | `bone`、`tie` | 0.254 | wiki BGA 扇出：HDG p.172、p.175 的“井”字线宽 10 mil；官方板电源、地 0.254 |
  | `stub` | 0.5 | #60 决议 3（规则值的 `extend` 是 0.3，所以写出） |
  | U1 `pair_width` / `pair_gap` | 0.0965 / 0.15 | 官方 0.0965 + 0.152（`DESIGN.md` 第 8 节，`cmp_soc`） |
  | U2、U3 `pair_width` / `pair_gap` / `track_min` | 0.0965 / 0.152 / 0.1016 | `DESIGN.md` 第 8 节（#167、#171，`OPEN.md` #72） |
  | `[geometry] space` | 0.1016 | wiki BGA 扇出：官方区内线到线最小 0.102 mm（SoC实测 4d）；`DESIGN.md` 第 8 节 |


#### 节 power

  - `[power] ground = "GND"`；`nets` 23 个：大电源 5 路、小电源 18 路（`DESIGN.md` 第 4 节，`OPEN.md` #36：按球侧网络名数）。`VDD_CPU_COM`（M15）是 VDD_CPU 的反馈线，不列，作信号球（第 10 节钉 L4）。
  - 大电源（#52 结论表，用户 2026-11-28 选方案 1“就近出边”）：

    | 网络 | 球 | `exit` | `neck` / `gap` |
    |---|---|---|---|
    | VCC_DDR | 14 | `["W", "N"]` | 不写（0.6 / 0.2） |
    | VDD_CPU | 10 | `["N", "E"]` | 同上 |
    | VDD_LOGIC | 10 | `["E"]` | 同上 |
    | VDD_GPU | 5 | `["S"]` | 同上 |
    | VDD_NPU | 5 | `["E"]` | 同上 |

    `neck` 0.6：issue 196（`DESIGN.md` 第 8 节“扇出：L3 五路大电源的出路”）；#204 的票文写“规格档的值（本板 0.6 mm）”，规格档 C 没有这一行（无出处）。`gap` 0.2：规格档 C“电源层块间的缝”一行，球区内 0.2 mm（用户 2026-12-18）。版本 F 的产物 `power[].least` 五路都 ≥ 0.6（0.65–0.75 mm，[GUIDE-records.md 第 3 节](GUIDE-records.md#copper-trial)）；版本 F 用的 `fan_plan.toml` 手删了 14 个预留孔位（`OPEN.md` #84，#261）。
  - 小电源 18 路、41 个球，8 个条目（档宽照 #188 第 7 条：官方板“大电流的 0.9 V PHY 球 0.3；V19 0.4；两个球并成一条的 0.25–0.3；其余 0.2”；必保照用户 2026-12-08（#188）：“只有电流大的 0.9 V PHY 球两块板都保证 0.3”，加 V19 的 0.4，共 8 个球）：

    | 条目 | 球（网络） | `width` | `must` | `layers` | `prefer` | `join` |
    |---|---|---|---|---|---|---|
    | 1 | V17、V18（VDDA0V9_IMAGE） | 0.3 | `true` | L4、L3 | — | `"ball"` |
    | 2 | M20（VDDA0V9_IMAGE） | 0.3 | `true` | L4、L3 | — | — |
    | 3 | R20、R21、U20、U21（VDDA_0V9） | 0.3 | `true` | L4 | — | `"via"` |
    | 4 | V19（VDDA0V9_PMU；注释写 PMU_VDD_LOGIC） | 0.4 | `true` | L4 | — | — |
    | 5 | R9、U9（VCCIO6） | 0.25 | — | L4、L3、L6 | L4 | `"via"` |
    | 6 | V10、V11（VCC_3V3） | 0.25 | — | L4、L3、L6 | L4 | `"ball"` |
    | 7 | MIPI_AVDD_0V9、MIPI_AVDD_1V8、VCCA1V8_IMAGE | 0.2 | — | L4、L3、L6 | L4、L3 | — |
    | 8 | 其余 15 个网络（按网络；前面按球点名的球除外） | 0.2 | — | L4、L3、L6 | L4 | — |

    全部条目 `thin = [0.18, 0.15, 0.13]`、`exit_width = 0.45`。`layers` 加 L3、L6 是给窗口一步用的（issue 235 第 8 步），`prefer` 是分配用的层；MIPI、IMAGE 可以走 L3，照官方板（wiki BGA 扇出：LP4X 也走 L1、L6、L3，EVB1 L3 上 0.2–0.3）。逐球的档宽（0.3、0.4、0.25）wiki 里没有，只有 0.2–0.4 的范围：无出处（出处是 #188 引的板子分支 `out/stage4j/smallpwr/result.md`）。条目 1、6 是 `join = "ball"`，F 没写 `own_via`；在 68d79e3 上必须写，各 1（两个球并一对；官方板 V10 + V11 共一个过孔，V17 + V18 共用两个过孔：wiki BGA 扇出，main dace47d 的 2026-12-19 重数）。

#### 节 vias

  - 版本 F（8a7fce1，#267 之前）的两个 `[[plane]]` 条目都没写 `ratio`（GND 之前写 `ratio = 1.18`）。那时开了 `more_vias` 的条目没有过孔下限；#267 认定这是缺陷（五路大电源的每球一孔被悄悄拿掉，README issue 267）。在 68d79e3 上同一份数据等于 `"all"`。
  - GND（209 球）：HDG p.175“每 1.5 个球至少 1 个过孔，尽量每球一个”，“井”字 10 mil（wiki）；写 `per_via = 4`、`reach = 1`、`thin = [0.127, 0.1016]`、`mesh = "lattice"`、`link = true`、`fill = true`。F 的结果：分配 136 个过孔、补孔后 181 个，厂商下限 140，官方 179 / 188（`review/stage4o/supply_table.md`）。“一孔至多 4 球”：`DESIGN.md` 第 4 节（引 HDG p.175 和官方板）；官方板的地过孔接 1 / 2 / 3 / 4 个球的 LP4X 71 / 52 / 21 / 14 个、EVB1 77 / 58 / 27 / 14 个，没有接 5 个的（wiki BGA 扇出，main dace47d 的 2026-12-19 重数）。`thin` 的注释写“官方 0.0889–0.127”，wiki 只有信号线的 0.0889：无出处。
  - 五路大电源一个条目：`reach = 1`、`per_via = 4`、`thin = false`、`mesh = "lattice"`、`link = true`、`fill = true`。厂商：每球一个过孔（HDG p.164–172，wiki RK3568 的 SoC 去耦）。官方板（2026-12-19 重数，更正了“每球一个过孔”）：过孔数 VDD_CPU 10 球 10 孔、VDD_LOGIC 10 / 10、VDD_GPU 5 / 5、VDD_NPU 5 / 5，VCC_DDR 14 球 LP4X 17 孔、EVB1 12 孔；这些是网格过孔，每个接 2–4 个球，按“每球配一个不同过孔”VDD_CPU 两块板都只配得出 9 个。F 的结果：补孔前 → 后 VCC_DDR 7 → 12、VDD_CPU 4 → 9、VDD_LOGIC 7 → 7、VDD_GPU 4 → 4、VDD_NPU 2 → 4（`supply_table.md`）。每个网络写多少：**待用户定**（厂商写每球一个，官方板没做到，F 差得更多；没有仿真）。
  - 小电源：官方板 41 个球 40 个过孔，4 组两球共一个过孔（wiki，同上重数）；F 的 `join = "ball"` 两个条目要写 `own_via`（第 3 节），其余 `"all"`。
  - `[share] mode = "never"`（HDG p.172、p.164–172；颗粒 HS p.24–26）：U2、U3 没有 `[[plane]]` 条目，它们的电源、地球每球一个过孔、不共用。

#### 节 parts

  - 器件 64 颗：57 颗 `under` 去耦（`DESIGN.md` 第 2.2 节，AIoT 参考原理图第 11–20 页），R3（DDR_RZQ）、C26 / C25（DDR_VREFOUT），R8、R9、C104、C105（四个只要过孔的球，用户 2026-12-08，#99）。第一个条目 62 颗，第二个 `signal = true` 两颗。`靠近`的 19 颗（如 C31、C32）不列。
  - 封装：100 nF 0201，1 µF、4.7 µF 0402，10 µF、22 µF 0603，照参考原理图；阶段 2 核过官方板背面放得下（`DESIGN.md` 第 8 节“BGA 背面去耦的封装”）。
  - `part_gap = 0.30`：issue 232 收尾（r4 在 0.280 时有两处阻焊桥）。`body_gap` 不写（0.30）；外框 = 本体 + 0.15 mm（用户 2026-12-11，`OPEN.md` #83）。`body_gap` 注释里的“官方板 0.30；嘉立创表 0.15 / 0.18、指南 0.3”wiki 没有：无出处。结果 64 / 64，DRC `courtyards_overlap`、`solder_mask_bridge` 0（`OPEN.md` #81）。
  - `per_via = { rail = 2, ground = 3 }`：注释“官方板一个地过孔最多 3 颗”，wiki 没有：无出处。`reach_supply` / `reach_ground` 不写（代码缺省 0.8 / 1.3，代码注释“官方板的短线”，wiki 没有：无出处）。
  - `clear = 5.2`（中心区的球不走 L6）、`angles = [0, 90]`、`weight = { "0603" = 2 }`、`cands_max = 120`、`rounds = 8`：值和 issue 在 fan.toml 注释里；`clear` 为什么是 5.2 没有记录。F 还写了 `solve = "count"`、`best_effort = "ban"`：#259 删掉，现在是固定做法，在 68d79e3 上要删掉这两行。

#### 节 groups

  - U1：字节组 0、1 → 颗粒 A（西），2、3 → 颗粒 B（北）（#34）；每个字节组一个线组，层 L1、L6（数据只走 L1 / L6，#33 结论 3，#53），`swap` 组内 DQ（#51）。`u1_tee`：T 型的 27 根，层 L1、L6，边 N、W（#59）。
  - U2、U3：每个字节组一个线组，各一层（字节组 0、3 L1，1、2 L6，#53），边朝 SoC；L1 的字节组给两边（`u2_byte0` E、S，`u3_byte3` S、E），因为只给朝 SoC 一边时出不全（`DESIGN.md` 第 3 节，试解 `out/stage4c`、`out/stage4d`）。T 型分支一组，L4（#59）。
  - 不写 `target`：写了目标点时线头挤进角落，几何一步发现 130 / 135 / 195 处（fan.toml 注释，`out/stage4` 第 1 轮）。
  - 低优先级球、电源球没有线组。

#### 节 pairs
`detect = true`；五类（`board.toml`）：`ddr3`（`DDR_*`，层 L1、L4、L6：L4 给颗粒上 CK 的 T 型分支；`uncoupled_l1` / `uncoupled_via` 1.67），`dp100_late`（参考时钟、eDP AUX，`late = true`），`dp100`（HDMI、eDP 数据、MIPI），`dp90`（USB2、USB3），`dp85`（PCIe）；后四类的线宽间隙由网络类给（用户 2026-12-10，嘉立创计算器）。`[[pairs.group]] ddr3_pair`（`DDR_DQS*`、`DDR_CK`）。U1 的差分对共 48 对（含低优先级的），全部成对出（J8、F）。`fan.toml [pairs] uncoupled = 1.67`：官方板按检查的量法，LP4X 每对 0.75–1.665、EVB1 0.73–2.62（`DESIGN.md` 第 8 节）。

#### 节 priority
版本 F 早于这条规则。高优先级 = 没列进 `low` 的信号球加电源：产物数的 119 个是 DDR 信号 71、小电源 41、只要过孔的球 5、`VDD_CPU_COM`、`DDR_VREFOUT`（按 `nets_u1.csv` 数；地和大电源的球不在这个数里）。低优先级 = 253 个网络（`[bga.U1.low] nets` 逐个列出）：没用到的接口的球，每个一个以引脚名命名的单引脚网络（用户定每个球都要引出球区，#99、#205，`DESIGN.md` 第 2.3 节）。`unconnected = "low"`，但已没有不带网络的球（全部起了名或列进 `unused`）。和规则不一致的两处：名单里有晶振的 `XIN24M`、`XOUT24M`（按规则应移出 `low`；晶振还没加到板上，`OPEN.md` #46）；`VDD_CPU_COM`（VDD_CPU 的反馈线，信号球）规则没有点到，F 把它放在高优先级。两处都是板子数据，下次整跑前带给用户。

#### 节 via-only
U1 `via_only`：`PCIE30_RESREF`、`HDMI_TX_REXT`、`HDMI_TX_HPDIN`、`NPOR_U`（各接 R8、R9、C104、C105），`DDR_RZQ`（R3）；U2 `DDR_ZQ_A`、U3 `DDR_ZQ_B`（R1、R2）。`unused` = 11 个 ECC 球（M4、M5、M7、P1、P2、P4、P5、P7、R4、R5、R7）：用户 2026-12-08，两块官方板上都没有铜。

#### 节 pins

  - U1 的 DDR 网络第 1、2 圈钉 L1，第 3–14 圈钉 L6（HDG p.152–153，#53、#59）。
  - U1 的 M15（`VDD_CPU_COM`）钉 L4：不钉时在 L1 上焊盘之间穿 11 圈（阶段 4 自查第 1 轮）；HDG p.153 第 3 圈起换内层。
  - U1 的 `DDR_VREFOUT`（P8）钉 L4：C26 站在 P8 的过孔上，P8 因此走 L4（`DESIGN.md` 第 8 节“扇出：背面件的摆法”）。
  - U2、U3 的 `DDR_VREFCA`、`DDR_VREFOUT` 钉 L6（背面 1 nF 加走线）。
  - 删掉过的：R20 的 `site = "SE"`（绕开 `OPEN.md` #69 的几何缺陷，#167 修好后删）。
  - 没有 `[[channel]]`：#52 的 16 条软通道由规划工具的走廊代替（`DESIGN.md` 第 8 节“扇出：L3 五路大电源的出路”）。

#### 节 reference
U1 写 `edge_vias`（wiki SoC实测 3b：0 / 1）、`track_gap`（4d：0.102）、`planes.GND`（3a：14 / 15 块、194 / 193 球；过孔 179 / 188，官方§8.5）、`ring1_blocked = [0, 0]`（wiki 没有这一口径：无出处；fan.toml 注释引的对照报告在仓库外的临时目录）。U2、U3 不写（颗粒的对照报告没有这些口径的数）。

#### 节 settings
版本 F 用 J8 的设置（只差 `limit = "nodes"`；里面 11 个键 #259 删了，在 68d79e3 上要去掉）；`[cost]` 的值 fan.toml 注释逐行写了出处（issue 167、169 的试解 K124、K126、K130；`ring_out` issue 211 第 4 轮；`cap_share` issue 229）。

<a id="board-values"></a>
### 板子取值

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

<a id="estimate"></a>
## 6. 拆分估算的参照点

怎么用这些参照点判断拆不拆，在 [GUIDE-keys.md 的拆分判断](GUIDE-keys.md#split)。下面的用时同样仅供参考（第 1 节开头）。

参照点（RK3568 副本，636 球，3 个信号层，64 颗器件）：

| 模型 | 变量 | 用时 | 出处 |
|---|---|---|---|
| 第 1 级代价求解 | 56636 | 根节点约 415 s；节点模式下不解（`l1.cost` 速率 0），第 1 级 18.8 s | K339 |
| 摆位的完整计数 | 9431 | 根节点 268 s | K339 |
| 第 3 级 | 29.6–30.1 万 | J2 第 3 级约 40 分钟；R3 转储重放 253 / 253 证明 1403 s | K349 |
| 第 3 级放回线带的局部问题 | — | 每个 11–185 s | K349（J2） |
| 低优先级整体代价求解 | 29.8 万 | 根节点 300 s 到超过 2160 s（节点模式下不解，走分块） | K339 |
| 窗口 | 2.6–3.4 万 | 2.7–5.7 节点 / s | K339 |
| 路径 | 约 4 万 | 不到 20 s | 整跑 S1、J1 |

新芯片的估算：第 3 级变量数 V₃ ≈ 30 万 × (球数 ÷ 636) × (信号层数 ÷ 3)。只有 RK3568 这一个参照点，线性没有验证过；1000 球、3 个信号层按这个算式约 47 万变量。用时不随变量数线性增长：约束越挤越难证明，同样大小的模型可以差几倍。

摆位的难度看器件数和候选数，不看球数。K346：`per_part` 120 时 7680 个候选，30 分钟摆不完。

换机器：
- 看 CPU 单核速度和内存带宽，不看显卡：HiGHS 的整数规划基本单线程，用不到 GPU。`threads` 现在不起作用（[调试用的键](GUIDE-keys.md#debug)）。
- 核多的好处是同时跑几份（几个方案、重放、回归），一份整跑不会因此变快。
- `limit = "nodes"` 时机器快慢不影响停在哪里。换机器后先用同一份数据跑一次，确认结果一致再比较；库版本必须相同。

**求解器的时限是名义秒，不是墙钟秒**：R3 窗口一步重放墙钟 630 s、名义 912 s（K348）；#251 第 2 轮离线重放的第 3 级墙钟 1557 s、名义 917 s（K345）。估整跑时间看墙钟，判断预算用完没有看名义秒。

<a id="copper-trial"></a>
## 7. 球区电源铜皮的试做（RK3568，2026-12-18）

[GUIDE.md 第 8 节](GUIDE.md#copper)第一次照做，在 F 的板子的**副本**上（issue 99）；板子目录的文件没动（板文件试做前后 sha256 相同）。出处：板子分支 `probe/rk3568-tools` 的 `rk3568_ddr3_core/review/stage4o/copper_trial/`：`README.md`（命令、指南缺什么）、`plan.md`（形状和每处改动）、`result.md` / `result.csv`（数），填充后的副本板 `rk3568_ddr3_core_trial.kicad_pcb`。

范围：U1 的 5 路大电源（VCC_DDR、VDD_CPU、VDD_LOGIC、VDD_GPU、VDD_NPU）在 L3、规则区 `BGA_SOC` 内。领地的矩形都在 U1 中心 ±10.4 mm 以内，`BGA_SOC` 是 ±10.5 mm，没有要裁的。U2、U3 产物里没有领地，没画。

命令（原样抄自 `README.md`，在板子分支的工作树根目录跑；`hpy.py`、`drc.py` 是 `review/stage4o/scripts/` 里经 `core.heavy` 跑 KiCad 的包装，`$T/scripts/` 是试做自己的脚本，都只在板子分支上，不是工具）：

```sh
# 0. the copy (scratch)
cp -a rk3568_ddr3_core E:/Projects/claude_workspace/PCB-copper-trial/
CP=E:/Projects/claude_workspace/PCB-copper-trial/rk3568_ddr3_core
T=rk3568_ddr3_core/review/stage4o/copper_trial
S=rk3568_ddr3_core/review/stage4o/scripts
# 1. plan: territories -> sketch text and plan tables (plain Python + numpy; imports planning.fanout.outline)
python $T/scripts/plan_l3.py $CP $T
python $T/scripts/plan_md.py $CP $T
cp $T/trial.sketch $CP/trial.sketch            # the sketch must sit in a board folder for its planes check
python -m Tools.KiCadDesignTools.copper.cu_sketch check $CP/trial.sketch
python $S/hpy.py Tools.KiCadDesignTools.copper.cu_sketch check $CP/trial.sketch --board $CP/rk3568_ddr3_core.kicad_pcb
# 2. before: refill + DRC on the copy (= version F; the saved board stayed byte-equal)
python $S/drc.py $CP/rk3568_ddr3_core.kicad_pcb $T/logs/drc_before.json --refill
# 3. write the zones (clears every saved fill), then refill + DRC
python $S/hpy.py Tools.KiCadDesignTools.copper.cu_sketch apply $CP/trial.sketch $CP/rk3568_ddr3_core.kicad_pcb
python $S/drc.py $CP/rk3568_ddr3_core.kicad_pcb $T/logs/drc_after.json --refill
# 4. numbers
python $S/hpy.py Tools.KiCadDesignTools.copper.cu_sketch measure $CP/rk3568_ddr3_core.kicad_pcb --drc $T/logs/drc_after.json --json $T/logs/measure.json
python $S/hpy.py Tools.KiCadDesignTools.copper.copper_table $CP $CP/rk3568_ddr3_core.kicad_pcb <out>   # refused, see below
python $S/hpy.py $(pwd -W)/$T/scripts/conn_l3.py $CP/rk3568_ddr3_core.kicad_pcb $(pwd -W)/$T/logs/conn_l3.json
python $S/hpy.py $(pwd -W)/$T/scripts/probe_passage.py $CP/rk3568_ddr3_core.kicad_pcb $(pwd -W)/$T/logs/conn_l3.json
python $T/scripts/result.py $T
# 5. pictures
python $T/scripts/views_trial.py               # views.layer_view x 12, as scripts/views_F.py
python $S/hpy.py Tools.KiCadDesignTools.views.copper_view $CP $CP/rk3568_ddr3_core.kicad_pcb $(pwd -W)/$T/views/copper_view/after L3 L6 --window 14.5 14.5 38.5 38.5 --name u1 --scale 60
```

`drc.py --refill` 即 `kicad-cli pcb drc --refill-zones --save-board --severity-all --units mm --format json`。`copper_table` 拒绝的原文：`E:\Projects\claude_workspace\PCB-copper-trial\rk3568_ddr3_core\board.toml: copper.table.nets is missing`（`ConfigError`，退出 1）。`views_trial.py` 的 12 张 `layer_view` 图与试做前逐字节相同（不画填充）。用时（仅供参考）：每个重任务 1–50 s，`cu_sketch measure` 48 s，重新填充 + DRC 6–8 s。

坐标：板坐标 = 草图坐标 + origin (100, 100)；U1 在板坐标 (126.475, 126.475)，即局部 (26.475, 26.475)，旋转 0；规划坐标 = 局部 − (26.475, 26.475)。

形状的改动（`plan.md`）：重建的并与产物面积到小数点后 4 位相同，每路 1 块、没有洞；退半个间隙（0.1 mm）后 `cu_sketch check` 在 (23.825, 25.875)、(29.450, 24.475)、(26.525, 28.475) 报 3 个 `[gap]`；切掉的角（局部 mm，各 0.01 mm²）：VDD_LOGIC (23.875, 25.925)–(23.975, 26.025)（因 VCC_DDR），VDD_GPU (23.675, 27.125)–(23.775, 27.225) 和 (26.375, 28.525)–(26.475, 28.625)（因 VDD_LOGIC），VDD_NPU (29.5, 24.525)–(29.6, 24.625)（因 VDD_CPU）。草图参数：`gap 0.2`、`minedge 0.1`、`area BGA_SOC minwidth=0.1 layers=L3`、`plane_clearance` 缺省 0.127；`check` 带板子和不带板子都是 0 错误、0 警告。

结果（填充后，KiCad 10.0.8）：

| 网络 | 领地 / 铺铜区 / 填充 mm² | 填充后块数 | 本网络过孔连上 / 总数 | U1 的球连上 / 总数 | 最窄连接 mm（位置，板坐标） | 规划工具的最窄出路 mm | 0.65 mm 通道有铜 / 空 |
|---|---|---|---|---|---|---|---|
| VCC_DDR | 95.3794 / 93.9494 / 75.7347 | 1 | 12 / 12 | 14 / 14 | 1.030（122.58, 124.85） | 0.75 | 82 / 1 |
| VDD_CPU | 86.0844 / 84.0144 / 67.7822 | 1 | 9 / 9 | 10 / 10 | 2.098（131.40, 120.58） | 0.7192 | 53 / 3 |
| VDD_LOGIC | 28.8356 / 26.2156 / 20.4254 | 1 | 7 / 7 | 10 / 10 | 0.746（125.83, 125.83） | 0.7192 | 7 / 0 |
| VDD_GPU | 25.7725 / 25.0925 / 19.8038 | 1 | 4 / 4 | 5 / 5 | 0.906（125.39, 128.31） | 0.7192 | 14 / 0 |
| VDD_NPU | 11.9356 / 10.2456 / 8.9533 | 1 | 4 / 4 | 5 / 5 | 1.483（132.70, 125.45） | 0.65 | 0 / 0 |

- 数从哪来：面积、块数、最窄连接是 `cu_sketch measure`（最窄连接 = 填充缩进 w/2 后本网络过孔仍连成一片的最大 w）；过孔、球、通道是试做脚本 `conn_l3.py`（球算连上 = 焊盘 → L1 扇出线 → 填充碰到的过孔）；规划工具的最窄出路是产物 `power[].least`。
- 填充是铺铜区的 78–87 %：填充躲开里面的别的网络过孔（铺铜区间距）和边。面积不作验收。
- DRC（重新填充，`--severity-all`）：之前 759 条 / 未连接 309（= F），之后 758 / 308；没有新类型，没有硬错误类型（clearance、shorting、isolated_copper、starved_thermal 前后都是 0）。少的是 `via_dangling` 一条（VCC_DDR 的过孔 (125.825, 123.225)）和 VDD_LOGIC 的一个未连接（铺铜区把两段 L1 线连上了）。之后五路的未连接：VCC_DDR 53，其余各 2；它们都不是球区内这五路的过孔和球，没有逐条查。

已知偏差：

- **铺铜间距模型不同**：规划工具的出路按间距 0.09 mm / 孔间距 0.2 mm 算，两个相距 0.65 mm 的别的网络过孔之间留 0.10 mm 铜。KiCad 填充用 PWR 网络类的 0.127 mm（规则文件 `BGA_SOC` 里 0.09 mm 的 `bga_clearance` 不管铺铜区），实测只有 **0.094–0.096 mm**（`probe_passage.py`，1 µm 步长），比铺铜区的最小宽度 0.1 mm 和 `DESIGN.md` 的 0.10 mm 都窄；KiCad 保留了它们，DRC 不报。4 个这样的通道填空了（VCC_DDR 1 个、VDD_CPU 3 个，坐标在 `result.csv` 的 `empty_at`），本板上没有因此切断什么。
- **最窄连接和厂商指南的球附近铜宽**（`DESIGN.md` 的大电源铜宽，出自瑞芯微的硬件设计指南）：VCC_DDR 1.030 对 3.05，VDD_CPU 2.098 对 2.29，VDD_LOGIC 0.746 对 1.52，VDD_GPU 0.906 对 1.27，VDD_NPU 1.483 对 1.27（mm）。**不是同一个量**：`measure` 量的是把本网络过孔连在一起的最窄一条，手册的是这路电源在球附近的宽度。只并列，不判；宽度在铺铜阶段验收。
- 球到过孔在 L1 上走扇出线，不走铺铜区；那段最窄的是产物画的线宽（VCC_DDR 0.1234 mm，其余 0.254 mm）。没有工具跨层给出“球到铺铜区”的一个数。

<a id="redraws"></a>
## 8. F 的分配在副本上的重画（#264、#265、#266）

**副本上重画（合并前的分支），未整跑。** 三张票已合进 `integration/fanout-tools`（2563e53，68d79e3 含它们）。三张票只改 `geometry`（和 #266 的规则数据），F 的分配产物不变，在副本上重画后比；三个分支依次叠加（`tools/264-mesh-joins` → `tools/265-thin-spots` → `tools/266-min-seg-k`），每行的“之后”包括前面的票。出处：K357、K358、K359（各分支的 `docs/tools.md`）、#266 正文，和仓库外工作目录 `temp/pcb-scratch/264-work/` 里的产物（`base_geom/`、`F/fan_geom_264.json`、`F/fan_geom_265.json`、`g266_keep164/`、`d266/rows_final.json`）。键和产物字段的读法在 [GUIDE-keys.md 第 4 节](GUIDE-keys.md#geometry-fixed)、[`min_seg_k`](GUIDE-keys.md#key-min-seg-k)。

| 票 | 量 | F | 之后 |
|---|---|---|---|
| #264 网格连线 | U1 球区内 L1 不规整的平面网络线段 | 26 | 11（中点过孔的 0.325 mm 短直段 4、细直线 7） |
| | `bent`：拐了的狗骨 / 保留直的 / 改了的细直线 / 没改的 | — | 19（空球位 15、走廊中点 4）/ 0 / 0 / 7 |
| | `mesh.<net>.on_lattice`：GND、VCC_DDR、VDD_CPU | 0.9501、0.959、0.961 | 0.9764、0.9901、0.9826 |
| | 同上：VDD_GPU、VDD_LOGIC、VDD_NPU | 1.0 | 1.0 |
| #265 通道内微调 | 小电源细于 0.2 mm 的段：A 类 | 15 段 5.118 mm | 5 段 0.733 mm（剩 W19、Y15，K358） |
| | 同上：B 类 | 16 段 8.511 mm | 16 段 8.511 mm |
| | 小电源 0.2 占比（`practice.small_first.all.at_02`） | 94.0 % | 95.9 % |
| #266 `min_seg_k` 0.7 | A 类 | 5 段 0.733 mm | 0 |
| | B 类 | 16 段 8.511 mm | 14 段 8.209 mm |
| | 0.2 占比 | 95.9 % | 96.4 % |
| | 变了的线（相对 #265） | — | 137 条 |
| | 短于自身线宽、现在合规的段 | 0 | 78（U1 71、U2 4、U3 3） |

- #264：过孔、器件、信号线、小电源线、U2 / U3 与 F 逐项相同；扇出检查和重新填充后的 DRC（759 / 309）同 F（K357）。
- #266：`min_seg_k` 降到 0.7 后“直穿格子的线保持一条线”（issue 164）的门槛仍按 1.0 × 线宽，否则 P10、H17 多一个折、P9 和 H17 的 0.4 mm 出口加宽没了（K359）。#266 的 DRC 和扇出检查：本节的出处里没有数字。

<a id="todo"></a>
## 9. 待补

- [x] 第 4 段的正式整跑（#242，版本 F，板子分支）：2026-12-18 完成，结果与 J8 相同（[F](#run-f)）
- [x] 新代码上的整跑：J10–J12（集成 dc23cab），J12 是基线（[第 1 节](#runs)）。5f11b87（加 #261 的合并）上的整跑：没有
- [x] RK3568 每个电源、地网络有自己过孔的球数：J12 写 GND 140、VCC_DDR 12、VDD_CPU 9、VDD_LOGIC 10、VDD_GPU 5、VDD_NPU 4（谁定的、依据：本记录的出处里没有写）。fan.toml 注释和 `DESIGN.md` 第 4 节是否已跟上：没有核对
- [x] RK3568 的低优先级名单按 2026-12-19 的规则改了：J12 晶振高优先级（121 / 251）
- [x] [#261](https://github.com/immorcoding/PCB/issues/261)：守卫缺陷（K350）和放开规则（K351）合进 5f11b87；规划文件不再手改。配规划工具写出的规划的整跑：J10–J12 用的规划文件的来历没有记
- [x] [#263](https://github.com/immorcoding/PCB/issues/263)、[#270](https://github.com/immorcoding/PCB/issues/270)：挪出的平面过孔不得站在差分对单元留空的孔位上，低优先级球角上的除外（J11 的 C5 由 #270 修）；J12 上整跑过
- [ ] [#262](https://github.com/immorcoding/PCB/issues/262)：为本板、本机量速率的标定工具；在那之前 RK3568 以外的板子只能 `limit = "seconds"`。另一条可以先做：有求解类因速率 0 被跳过时，产物和文字报告列出哪几类、各几次（现在只在 `fan_assign.log` 的求解步里看得到）
- [x] #264、#265、#266 合并（2563e53）；整跑：J12
- [ ] 三路 PMU 电源那一处：走廊正中的过孔上挪约 0.1 mm，下半边就能放两根 0.2 mm 的线；过孔位置的格点太粗，要动分配；不急（用户，#265 的评论）
- [ ] [#260](https://github.com/immorcoding/PCB/issues/260)（已开、搁置）：重任务的并发数、核数、优先级做成可设置
- [x] 球区铜皮：相邻领地之间的间隙在球区内取多少：0.2 mm（规格档 C“电源层块间的缝”一行，用户 2026-12-18，main 069f414）；RK3568 的 `DESIGN.md` 本板取值仍写 0.5 mm（未改）
- [ ] 球区铜皮：L6 上画的一步写的垫块铺铜区（`fanout-pad:`）这一步重画还是保留（`cu_sketch apply` 不动它们，`cu_sketch read` 没试过）
- [ ] 球区铜皮：铜皮停在规则区，还是照规划工具的“到球场边平面继续”往外走（RK3568 上领地停在 ±10.4 mm，没碰到）
- [ ] 球区铜皮：构建入口没有这一步；没有工具给“本网络过孔 / 球连上几个”（试做用自己的脚本）
- [ ] 球区铜皮：规划工具的间距模型（0.09 / 孔 0.2 mm，留 0.10 mm）和 KiCad 填充（0.127 mm，留 0.094–0.096 mm）对不上
- [ ] 球区铜皮：只在副本上做过一次；板子本身的 `copper.sketch` 和板文件没改
- [x] #259 第 1a–5 批合进 `integration/fanout-tools`：删了 20 个键和 5 个值（`data.GONE` 共 32 条，另 7 条是更早就拒绝的键和值），`pad_gap_min` 拆成两个数，`capacitors.one_more` 记录，`fan_assign.progress.log`，预留 `via_at`；缺省不改（参考设置块仍要整块写）；本指南的键表已按 5f11b87 改
- [ ] #259 第 3b 批（删一步摆位模型、`prune`、`[caps] diagonal`，没有 `part_gap` 时报错）：估 10–14 小时，等用户答复（`CLEANUP-259.md`）
- [ ] J4–J8 副本的完整 `fan.toml` 入库（[板子取值](#board-values)只抄了 `[caps]`、`[cost]`、`[[plane]]` 的值）
- [x] 一个既出产物又保存进度行的命令：`assign` 写 `fan_assign.progress.log`（#259 第 4 批）
- [x] `one_more` 的记录进产物：`capacitors.one_more`（#259 第 3 批）
- [ ] 大电源预留：按孔位留还是按宽度留，等测量结果
- [ ] 一份从空板子到扇出完成的最小例子（逐项怎么定已写在 [GUIDE-data.md](GUIDE-data.md)，例子仍是 RK3568）
- [x] 哪些接口算高优先级：存储、晶振、电源（用户 2026-12-19，[GUIDE-data.md 第 8 节](GUIDE-data.md#priority)）
- [x] 扇出阶段（还没有走线组）的板子：`build <板> fanout`（issue 276，0b283b1）
- [x] `length_out_of_range` 在扇出阶段算预期内，`build.py` 的 `DRC_SOFT` 也跟上了（#280，K366）
- [x] [#278](https://github.com/immorcoding/PCB/issues/278)：补孔不再放在留给别的网络的位上（K364）
- [x] [#279](https://github.com/immorcoding/PCB/issues/279)：`[[bga.<ref>.width]]`（K367）。还没做的：按网络的过孔尺寸；小电源窗口的模型里 `must` 信号仍按一根线算
- [x] [#280](https://github.com/immorcoding/PCB/issues/280)：`[[plane]]` 条目不写 `own_via` / `ratio` 时拒绝（K366）
- [ ] `fanout` 的预检不查 `[[route.group]]`：扇出阶段没有走线组是数据的规矩（GUIDE.md 第 2 节），工具不拦
- [x] [#272](https://github.com/immorcoding/PCB/issues/272) 窗口预算 `[solve] small_window_budget` 和窗口按画出来的量（K363）；留不留的规则在第二个板子状态上的比较还在跑，结论未出
- [x] 硬错误类的口径：GUIDE.md 第 7 节（用户 2026-12-20 确认）
- [ ] `reserve` 项在演示板试跑里不过（+3V3 的两个矩形里各一个 GND 过孔）：原因没有查
- [x] [#285](https://github.com/immorcoding/PCB/issues/285)：自制封装的外框按本体（`courtyard = { from = "body", margin = … }`），板分支的补丁脚本不再需要（K368）
- [x] [#275](https://github.com/immorcoding/PCB/issues/275)：第 3 级自己的严格计数不再求“挪动最少”（K365）
- [ ] 版本 G 打标签、记录入库（现在只在板子分支本地）
- [ ] 版本 G 的小电源 87.9 %（J12 90.3 %）：Y20 被按线的守卫拒了六次；守卫和留不留的规则在第二个板子状态上的比较还在跑
