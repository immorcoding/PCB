# BGA 扇出求解器：实测记录、拆分估算的参照点、球区铜皮的试做、待补项

本文件是实测记录（整跑 J4–J8、正式整跑 F、回归）、拆分估算的参照点、球区电源铜皮的试做、F 的分配在副本上的重画（#264–#266）和待补项，估时间、换芯片、查某个数字的来历、做 GUIDE.md 第 8 节时读。每次都读的主文件是 [GUIDE.md](GUIDE.md)；键的说明在 [GUIDE-keys.md](GUIDE-keys.md)。下面的整跑都在 8a7fce1 上（#259、#263–#268 之前）；指南按 68d79e3 写，68d79e3 上没有整跑记录。

<a id="runs"></a>
## 1. 实测记录

**仅供参考**：下面的用时都在一台电脑上测得（机器和它的限制见 [GUIDE.md](GUIDE.md) 开头），换机器会变；只作量级参考，不作承诺或阈值。球数、器件数、过孔数、占比是结果，不随机器变。

都在 RK3568 + 2 × DDR3 上：SoC 119 个高优先级球（48 对差分对）、253 个低优先级球，U2、U3 各 52 个球，64 颗背面器件，6 层。J4–J8 在副本上，F 在板子分支上。“GND 过孔”是补孔前 → 后。

**规划文件是手改过的**：J4–J8 和 F 用的 `fan_plan.toml` 不是 `planning.fanout.plan` 直接写出的，手删了 14 个预留孔位（93 → 79；K349，issue 252；删掉的坐标在板子分支 `rk3568_ddr3_core/OPEN.md` 第 84 项）。这 14 个是在一份做完的分配（R2 的产物）上量的：被占后本路电源按球的宽度不低于 neck。规划工具在分配之前没有这份数据，所以重复不了；规划只能用自己的最坏情况（K351，分支 `tools/261-plan-release` 的 `docs/tools.md`）。

[#261](https://github.com/immorcoding/PCB/issues/261) 在分支 `tools/261-plan-release` 上（未合并）做了两件事：修规划工具的守卫缺陷（K350：8a7fce1 重新生成 RK3568 的规划是 92 个预留，读回后 R22、R24 没有孔位；修后重新给出 93 个）；按最坏情况放开预留孔位（K351：93 个放开 10 个，剩 83 个；和手删的 14 个共同的只有 3 个）。工具写出的这份规划（83 个预留）配参考设置的整跑：**试跑中，未验证**；F 的结果不能直接沿用（K351：预留、24 个球的孔位表、L3 块的原始多边形都和 F 的输入不同）。

| 整跑 | 提交 | 高 / 对 / 低 / 器件 | 0.2 占比（窗口前 → 后） | GND 过孔 | 秒 | 备注 |
|---|---|---|---|---|---|---|
| J4 | c159178 | 119 / 48 / 253 / 63 | 76.4 → 95.3 % | 139 → 187 | 5010 | 没开 `one_more`；几何发现 0；KiCad DRC 硬错误 0 类；`fanout.check` 1 项不过（VDD_LOGIC 的 L6 垫块，#248） |
| J5 | a9ab265 | 119 / 48 / 253 / 63 | 79.4 → 89.2 % | 159 → 202 | 6650 | `corner_rows` 在主摆位里，`one_more` 提问时线带被钉死；`geometry` 退出 1 |
| J6 | c71ebff | 119 / 48 / 253 / 63 | 77.5 → 84.9 % | 130 → 171 | 6332 | `one_more` 找到 64 但丢 1 个球，保留原状态 |
| J7 | fced1c2，修复 8a7fce1 | 119 / 48 / 253 / 64 | 73.2 → 94.9 % | 136 → 180 | 6635（到崩溃）+ 最后一步重放 | 历史：`one_more` 第 1 轮保留 64；worker 在窗口一步崩溃（8a7fce1 修），最后一步重放；不是一次不中断的整跑，由 J8 确认 |
| J8 | 8a7fce1 | 119 / 48 / 253 / 64 | 73.2 → 94.0 % | 136 → 181 | 7895（`assign`）+ 14（`geometry`） | 参考设置配 `limit = "nodes"`（与 J7 相同），一次不中断的整跑；详见下面 |
| F | 8a7fce1（标签 `stage4-verF`） | 119 / 48 / 253 / 64 | 73.2 → 94.0 % | 136 → 181 | 8384（`assign`）+ 13（`geometry`） | 板子分支上的正式整跑，设置和输入与 J8 相同；结果与 J8 相同；详见下面 |
| J9 | 9ae1270（`tools/261-plan-release` 的头：8a7fce1 加 #261） | — | — | — | — | `assign` 退出 3（只要过孔的球上的多出过孔，模型给、检查不认）、`geometry` 退出 1（VDD_NPU 让位块 0.28 < 0.35）；两处由 #268 修（K360）；球数等没有记在本指南的出处里 |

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

### 回归

8a7fce1 的全量回归：59 个基准，0 个失败；之后 `integration/fanout-tools` 由 c159178 快进到 8a7fce1。#259 各批的回归记在 `CLEANUP-259.md` 的 Log。68d79e3 的全量回归：本指南没有核对。

### F 的数据在 68d79e3 上

用 68d79e3 的 `data.gone` 读 F 的 `core/fan.toml`（标签 `stage4-verF`）：11 处被拒，`[solve]` 的 `levels`、`level1`、`unit_nodes`、`least_at_limit`、`neck_by`、`small_window_hold`、`small_window_frozen`、`small_window_lines`，`[caps]` 的 `solve`、`best_effort`，`[geometry] fill`。去掉这些以后（按 `data._floors` 读代码得出，没有跑：`geo.json` 没有入库）：`[[track]]` 条目 1（V17、V18）、6（V10、V11）是 `join = "ball"` 而没写 `own_via`，退出 2；两个 `[[plane]]` 条目不写 `own_via` 即 `"all"`，F 的过孔数（补孔前 GND 136 对 209 球、VCC_DDR 7 对 14 球等）达不到；新规则下整跑的结果：没有跑过。

### 其它实测点

第 3 级模型约 29.6–30.1 万变量；第 3 级放回线带的局部问题每个 11–185 s；带 `plane_move` 的退让计数 253 s，不带 1626 s 且少 1 颗器件；第 3 级重放 253 / 253 用 1403 s（K349）。

<a id="estimate"></a>
## 2. 拆分估算的参照点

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
## 3. 球区电源铜皮的试做（RK3568，2026-12-18）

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
## 4. F 的分配在副本上的重画（#264、#265、#266）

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
## 5. 待补

- [x] 第 4 段的正式整跑（#242，版本 F，板子分支）：2026-12-18 完成，结果与 J8 相同（[F](#run-f)）
- [ ] 68d79e3 上整跑一次参考设置（J9 的两处缺陷 #268 修了之后没有整跑）；先改 F 的数据（[上面](#runs)：去掉 11 个删掉的键，`[[track]]` 条目 1、6 写 `own_via`，两个 `[[plane]]` 条目的 `own_via` 由用户定）
- [ ] RK3568 每个电源、地网络有自己过孔的球数（#267 起按网络写 `own_via`，不写即每球一个）：厂商写大电源每球一个，官方板 VDD_CPU 只配得出 9 / 10、VCC_DDR 12 或 17 孔对 14 球（wiki BGA 扇出，main dace47d 的 2026-12-19 重数），F 补孔前 VCC_DDR 7 / 14 等；没有仿真。fan.toml 注释和 `DESIGN.md` 第 4 节仍写每球一个：待用户定（[GUIDE-data.md 第 4 节](GUIDE-data.md#vias)）
- [ ] RK3568 的低优先级名单和 2026-12-19 的规则不一致：晶振 `XIN24M`、`XOUT24M` 在 `low` 里（`VDD_CPU_COM` 是电源的反馈线，算高优先级，用户 2026-12-19）（[GUIDE-data.md 第 8 节](GUIDE-data.md#priority)）；下次整跑前带给用户
- [ ] [#261](https://github.com/immorcoding/PCB/issues/261)：守卫缺陷（K350）和放开规则（K351）在分支 `tools/261-plan-release` 上，未合并（68d79e3 没有）；工具写出的规划（83 个预留）配参考设置的整跑：未验证（[第 1 节](#runs)）
- [x] [#263](https://github.com/immorcoding/PCB/issues/263)：合进 68d79e3（挪出的平面过孔不得站在差分对单元留空的孔位上；没有退让名单时第 3 级不挪）；[GUIDE-keys.md 的 `plane_move`](GUIDE-keys.md#key-plane-move) 已改。RK3568 整跑：未做
- [ ] [#262](https://github.com/immorcoding/PCB/issues/262)：为本板、本机量速率的标定工具；在那之前 RK3568 以外的板子只能 `limit = "seconds"`。另一条可以先做：有求解类因速率 0 被跳过时，产物和文字报告列出哪几类、各几次（现在只在 `fan_assign.log` 的求解步里看得到）
- [x] #264、#265、#266 合并（2563e53）；之后整跑一次：并入上面 68d79e3 的整跑
- [ ] 三路 PMU 电源那一处：走廊正中的过孔上挪约 0.1 mm，下半边就能放两根 0.2 mm 的线；过孔位置的格点太粗，要动分配；不急（用户，#265 的评论）
- [ ] [#260](https://github.com/immorcoding/PCB/issues/260)（已开、搁置）：重任务的并发数、核数、优先级做成可设置
- [x] 球区铜皮：相邻领地之间的间隙在球区内取多少：0.2 mm（规格档 C“电源层块间的缝”一行，用户 2026-12-18，main 069f414）；RK3568 的 `DESIGN.md` 本板取值仍写 0.5 mm（未改）
- [ ] 球区铜皮：L6 上画的一步写的垫块铺铜区（`fanout-pad:`）这一步重画还是保留（`cu_sketch apply` 不动它们，`cu_sketch read` 没试过）
- [ ] 球区铜皮：铜皮停在规则区，还是照规划工具的“到球场边平面继续”往外走（RK3568 上领地停在 ±10.4 mm，没碰到）
- [ ] 球区铜皮：构建入口没有这一步；没有工具给“本网络过孔 / 球连上几个”（试做用自己的脚本）
- [ ] 球区铜皮：规划工具的间距模型（0.09 / 孔 0.2 mm，留 0.10 mm）和 KiCad 填充（0.127 mm，留 0.094–0.096 mm）对不上
- [ ] 球区铜皮：只在副本上做过一次；板子本身的 `copper.sketch` 和板文件没改
- [x] #259 第 1a–5 批合进 `integration/fanout-tools`：删了 20 个键和 5 个值（`data.GONE` 共 32 条，另 7 条是更早就拒绝的键和值），`pad_gap_min` 拆成两个数，`capacitors.one_more` 记录，`fan_assign.progress.log`，预留 `via_at`；缺省不改（参考设置块仍要整块写）；本指南的键表已按 68d79e3 改
- [ ] #259 第 3b 批（删一步摆位模型、`prune`、`[caps] diagonal`，没有 `part_gap` 时报错）：估 10–14 小时，等用户答复（`CLEANUP-259.md`）
- [ ] J4–J8 副本的完整 `fan.toml` 入库（[板子取值](GUIDE-keys.md#board-values)只抄了 `[caps]`、`[cost]`、`[[plane]]` 的值）
- [x] 一个既出产物又保存进度行的命令：`assign` 写 `fan_assign.progress.log`（#259 第 4 批）
- [x] `one_more` 的记录进产物：`capacitors.one_more`（#259 第 3 批）
- [ ] 大电源预留：按孔位留还是按宽度留，等测量结果
- [ ] 一份从空板子到扇出完成的最小例子（逐项怎么定已写在 [GUIDE-data.md](GUIDE-data.md)，例子仍是 RK3568）
- [x] 哪些接口算高优先级：存储、晶振、电源（用户 2026-12-19，[GUIDE-data.md 第 8 节](GUIDE-data.md#priority)）
