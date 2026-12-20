# BGA 扇出求解器：从一块板到 fan.toml，逐项怎么定

本文件在一块新板子第一次准备扇出数据时从头读一遍，以后改哪一项数据就查哪一节。流程（哪一步跑什么命令、读什么、出什么）在 [GUIDE.md 第 2 节](GUIDE.md#flow)，数据写在哪的索引在 [GUIDE.md 第 3 节](GUIDE.md#data)；本文件讲每一项**怎么定**。词表、[前提](GUIDE.md#premise)和“必须 / 可以 / 不得”的意思同 GUIDE.md。设置块（`[solve]`、`[caps]` 的三个参考键、`[[plane]] fill`）不在这里，见 [GUIDE.md 第 5 节](GUIDE.md#reference-settings)。

键名、缺省值、报错原文按 297a76d 的 `data.py`、`plan.py` 核对过。例子是 RK3568 核心块板（板子分支 `probe/rk3568-tools`，`rk3568_ddr3_core/`；扇出数据在 `core/fan.toml`），基线 J12；每节只举一两条，全部取值和出处在 [GUIDE-records.md 的 RK3568 数据](GUIDE-records.md#rk3568-data)。

每一节固定七部分：**问题**、**判据**（可以判定的规则：个数、有没有、某份文件的原话）、**依据去哪找**、**谁定**、**写成什么**、**RK3568 上是怎么定的**、**常见错法**。

三条贯穿全文的规矩：

- 依据的先后（PROC-16）：厂商指南和官方板 → 板厂能力 → 本板实测。厂商的事实引 wiki 页（[wiki 索引](../../../../docs/wiki/index.md)）或 `DESIGN.md` 的行；两处都没有的写“无出处”。
- 官方板的**坐标不得抄**进数据（不得钉官方的过孔位、器件位置），只用它的规则和统计数作依据和对照（用户 2026-12-04）。
- “谁定”只有两种：**LLM**（本工具的使用者，自己定、报告里写出处）；**用户**：板子事实、验收值、阶段的批准归用户（PROC-9、PROC-10、PROC-21；规则例外 RUL-5；偏离厂商要求 PROC-16）。归用户的项，本文写出要带给用户什么（选项和数字），不替用户定。

## 目录

| 节 | 定什么 | 写在哪 |
|---|---|---|
| [1](#bga) | 哪几颗 BGA、可用层、出边、焊盘层、过孔类型、规则区 | `fan.toml [bga.<ref>]` |
| [2](#rules) | 规则值和几何值（缺省和上下限） | `place.toml [rule_areas]`；`fan.toml [bga.<ref>]` 的 `wide` 等、`[geometry] space` |
| [2a](#signal-width) | 信号线在规则区内自己的线宽（晶振线等） | `[[bga.<ref>.width]]` |
| [3](#power) | 地和电源；大电源 / 小电源；每路的值；看规划 | `board.toml [power]`；`[[bga.<ref>.supply]]`、`[[bga.<ref>.track]]` |
| [4](#vias) | 每个电源、地网络几个球有自己的过孔；地和大电源的过孔怎么连；只要一个过孔的电源 | `[[bga.<ref>.plane]]`、`[[bga.<ref>.track]]` 的 `own_via`；`[share]` |
| [5](#parts) | 背面器件和 `[caps]` 的板子数据 | `[[bga.<ref>.cap]]`、`[caps]` |
| [6](#groups) | 线组、对端方向、层 | `[[group]]` |
| [7](#pairs) | 差分对 | `board.toml [pairs]`、`[[pairs.class]]`、`[[pairs.group]]`；`fan.toml [pairs]` |
| [8](#priority) | 高 / 低优先级（存储、晶振、电源以外都低） | `[bga.<ref>.low]`、`unconnected` |
| [9](#via-only) | 只要过孔的球、不用的球 | `[[bga.<ref>.via_only]]`、`unused` |
| [10](#pins) | 人工指定：钉住项（含层计划）、通道、预留、块 | `[[pin]]`、`[[bga.<ref>.channel]]`、`[[bga.<ref>.reserve]]`、`[[bga.<ref>.block]]` |
| [11](#reference) | 官方板对照 | `[reference.<ref>]` |
| [12](#settings) | 设置块和权重 | `[solve]`、`[caps]`、`[cost]` |
| [13](#after) | 第一次运行之后：按缺什么改数据 | — |
| [清单](#checklist) | 每项一行：定了吗 / 写在哪 / 依据 | — |

<a id="bga"></a>
## 1. 哪几颗 BGA，可用层和出边

- **问题**：哪几颗 BGA 写 `[bga.<ref>]`；每颗的线可以走哪些层、从哪几边出；焊盘层、过孔类型、规则区是什么。
- **判据**：
  - 写 `[bga.<ref>]`：板上每颗球要引出规则区的正交球阵 BGA。错列球阵、盲埋孔不支持。对端也是 BGA（例如存储颗粒）而它的球也要扇出时，它也写一个 `[bga.<ref>]`，两颗在同一个 `fan.toml` 里一起解，线组用 `peer` 对上（第 6 节）。
  - `layers`：`DESIGN.md` 第 3 节（层用途）允许这颗 BGA 的线走的信号层。不写 = `board.toml [layers] roles` 里全部 `"signal"` 层。只能写信号层；小电源的线要走电源层时写在 `[[bga.<ref>.track]]` 的 `layers` 里（第 3 节）。这是**允许**，不是安排：工具在允许的层里自己选（层计划见第 6、10 节）。
  - `sides`：整颗 BGA 的线都不得从某一边出时才写（例：那一边是板边）。不写 = 四边。按对端器件的方向限边写在线组里（第 6 节）。`N` 是板子的 −y。
  - 焊盘层：**不是键**。工具从 `geo.json` 读，全部球必须在同一铜层。
  - `via`：只有 `"through"`，不写即是。`via_at`：只有 `"corner"`（`"pad"` 预留，退出 2）。
  - 规则区：**不是键**。工具取盖住全部球心的最小规则区（`data.rule_area`），用它的区内值（第 2 节）。
- **依据去哪找**：`DESIGN.md` 第 1 节（范围）、第 3 节（层用途）；`board.toml [layers] roles`；`place.toml [rule_areas] areas`。
- **谁定**：LLM 照 `DESIGN.md` 写。层用途是前面阶段用户批过的板子事实；`DESIGN.md` 没写某层能不能给这颗 BGA 用时，带着层用途表问用户。
- **写成什么**：

  ```toml
  geo = "out/plan/geo.json"        # planning.bga_dump 的产物，相对板子目录（缺省即是）
  [bga.U1]
  layers = ["L1", "L4", "L6"]      # DESIGN 3：三个信号层都可用
  # sides 不写：四边都可以出；按对端器件限边写在 [[group]]
  ```

- **RK3568 上是怎么定的**：U1 和两颗 DDR3 颗粒 U2、U3 都写，`layers` 都是全部信号层 `["L1", "L4", "L6"]`，都不写 `sides`（出边全由线组限）。
- **常见错法**：
  - `layers` 写了非信号层：`assign` 退出 2，`layers [...] are not signal layers of board.toml (...)`。
  - 球不在同一层：退出 2，`the balls are not on one copper layer (...)`。
  - BGA 没有被规则区盖住、各区取值又不同：退出 2，`no rule area of the geometry holds the balls of <ref> ... place the part in its rule area first`。
  - 写了 `width`、`clearance`、`via_size`（issue 130 之前的键）：退出 2，指到 `place.toml [rule_areas]`。
  - 出边给少了：产物 `left` 有球（RK3568 的颗粒只给朝 SoC 一边时少出球，给了两边）。

<a id="rules"></a>
## 2. 规则值和几何值

- **问题**：规则区内的线宽范围、间距、过孔、孔到铜、最短线段取多少；`fan.toml` 里的几何值（`wide`、`bone`、`tie`、`stub`、`track_min`、`pair_width`、`pair_gap`、`[geometry] space`）取多少。
- **判据**：
  - 区内值（线宽范围、过孔、间距）：规格档的区内值；这块板批了例外（RUL-5）就写在 `place.toml [rule_areas] areas` 那个区的条目上（`width = [最小, 最大]`、`via = [外径, 孔径]`、`clearance`），不写的项用规格档的值。区内最大线宽要容得下球区里出线最宽的一档（例如差分对的阻抗线宽）。改了必须重跑 `make_project`（构建的 `project` 一步）。`fan.toml` 不得写这些值。
  - 孔到铜：规格档（C：0.2 mm）；`bga_dump` 写进 `geo.json` 的 `rules.hole_clr`。
  - 最短线段：`place.toml [rule_areas] min_seg_k` × 线宽，不写 = 规格档缺省 0.7（[GUIDE-keys.md](GUIDE-keys.md#key-min-seg-k)）。
  - 几何值的缺省和上下限（`data.py`；都必须 > 0）：

    | 键 | 是什么 | 不写时 | 限制 |
    |---|---|---|---|
    | `wide` | 信号线放得下处的宽度 | 每根线都是区内最窄 | 必须在区内 [最小, 最大] 之间 |
    | `track_min` | 单根信号线在窄处的宽度，也是容量计数用的线宽 | 区内最窄 | 在区内范围里，且不大于 `wide` |
    | `bone` | 地和电源球的狗骨（焊盘到过孔）宽 | 区内最窄 | 不得小于区内最窄；**没有上限**（工具不查） |
    | `tie` | 同一平面网络相邻球在焊盘层上的连线宽 | 没有连线（不能有 `reach` ≥ 1 的 `[[plane]]`，`mesh` 也要它） | 同 `bone` |
    | `stub` | 线头伸出规则区边多远 | 规则值的 `extend`（走线从那里改成网络类线宽） | > 0 |
    | `pair_width`、`pair_gap` | 差分对两根线的宽和间隙 | `track_min`（否则区内最窄）；线宽 + 间距 | `pair_width` 可以低于区内最窄（规则文件必须放得下，报告会提） |
  - `bone`、`tie` 超过区内最大线宽：工具允许；DRC 上要看规则文件。模板 C 的规则文件里区内“线宽恰好等于区内值”那条（`bga_width_inside`）不管网络类 `PWR` 的线，所以 `PWR` 类的地、电源网络（模板的名字规则：`GND*`、`VCC*`、`VDD*`、`+*` 等）可以宽；不在 `PWR` 类里的电源网络画宽了会报 `track_width`（这一条是读规则文件得出的，没在板上试过）。RK3568 的 `bone` 0.254 大于 `BGA_SOC` 的最大 0.1234，DRC 没有硬错误。
  - 每个值必须有出处：官方板实测、厂商指南、决定票。规则区内每根线画多宽见 [GUIDE-keys 第 4 节](GUIDE-keys.md#widths)。
- **依据去哪找**：规格档 `docs/rule-profiles/C-bga-065.md`（球距计算表、规则区的写法）；`DESIGN.md` 第 7 节（例外）、第 8 节（本板取值）；wiki [BGA 扇出](../../../../docs/wiki/bga-fanout.md) 的官方板：SoC 球区里的线、过孔和铜一节；wiki [板厂工艺能力](../../../../docs/wiki/fab-capability.md)。
- **谁定**：区内值和例外归用户（RUL-5：例外要批，扩大规则区要重新批）。`fan.toml` 的几何值：LLM 照官方板和厂商指南取，每行注释写出处；官方板没有对应数、要自己取数的，列给用户。
- **写成什么**：

  ```toml
  # place.toml（或核心块的 core/place.toml）
  [rule_areas]
  areas = [
      { name = "BGA_SOC", ref = "U1", width = [0.09, 0.1234] },
  ]
  # fan.toml
  [bga.U1]
  wide = 0.1016                    # 出处
  bone = 0.254                     # 出处
  tie = 0.254
  stub = 0.5
  pair_width = 0.0965
  pair_gap = 0.15
  [geometry]
  space = 0.1016
  ```

- **RK3568 上是怎么定的**：`BGA_SOC` 线宽 [0.09, 0.1234]（0.1234 是 85 Ω 差分对的线宽，单根信号线 0.1016）；`wide` 0.1016；`bone`、`tie` 0.254（HDG 的“井”字线宽 10 mil）；`stub` 0.5（规则值的 `extend` 是 0.3，所以写出）。全表在 [记录](GUIDE-records.md#rk3568-data)。
- **常见错法**：
  - `wide` 不在区内范围：退出 2，`wide = …: a signal track's width inside rule area … is … to … (place.toml …`。
  - 改了 `place.toml` 的区内值没重跑 `make_project`：读规则时报错；`build <板> fanout` 的预检直接拒绝（`a rule file in step with place.toml [rule_areas]: …`）。
  - 区内最窄线宽为差分对降低而没写 `track_min`：单根线也跟着收窄（RK3568 颗粒区试过，`OPEN.md` #72）。

<a id="signal-width"></a>
## 2a. 信号线在规则区内自己的线宽

- **问题**：哪些信号网络在规则区内要用自己的线宽（不是 `wide`），例如晶振线；要不要必须做到。
- **判据**：
  - 要写：板子的规则文件给这个网络的网络类在规则区内也定了线宽，`wide` / `track_min` 不在它的范围里（例：模板 C 的 `xtal_width`，晶振线 0.254 处处生效、没有区内例外）。不写，DRC 在规则区内报 `track_width`。规则不得为此放宽。
  - `must = true`：规则要的是确切的宽度（例：0.254 到 0.254），线头哪里窄了都过不了 DRC。工具把这根线在每条缝里按 k 根窄线算（k = ⌈(宽度 + space) / (窄线 + 间距)⌉），从不变窄；按这个宽度出不去的球留下，产物写原因。不写 `must`（尽量）：模型照旧算一根窄线，几何一步在放得下处画成这个宽度，别处变窄一次，报告给出各段长度；只在规则允许窄一些时用。
  - 只收信号球和低优先级球。差分对的球用 `pair_width`（或类的线宽）；平面网络、`[[track]]`、只要过孔的球都被拒。
  - 宽度在规则区的信号线宽范围外时，只有规则文件允许这个网络的类在区内用它才收（工具取对“这个网络、整段在这个规则区内的线”成立的最后一条 `track_width` 规则；判不出来的规则也拒，不猜）。过孔尺寸不能按网络给（区内只有一种过孔）。
  - 怎么核：`fan_geom.json` 的 `bga.<ref>.widths`（每个球：`lead_mm`、`at_width_mm`、`below_mm`、`field_below_mm`、`narrowest`，有过孔时 `bone`；没出去的 `left`），`fan_geom.txt` 的“自定线宽（[[width]]）”一行；几何发现 `width`（`must` 的线画窄了）；DRC 的 `track_width`。
- **依据去哪找**：板子的规则文件（`<板>.kicad_dru`）、网络类（`board.toml [netclasses]`、`.kicad_pro` 的 `netclass_patterns`）、规格档（`docs/rule-profiles/C-bga-065.md`）、`DESIGN.md` 第 7、8 节。
- **谁定**：LLM 照规则文件写（规则文件是用户批过的）；要改规则（放宽、加例外）归用户（RUL-5），扇出这一步不改。
- **写成什么**：

  ```toml
  [[bga.U1.width]]
  nets = ["HSE_IN", "HSE_OUT"]     # 规则文件 xtal_width：晶振线 0.254，区内也一样
  width = 0.254
  must = true
  ```

  键：`nets`（通配）和 / 或 `balls`（球名，点名的球先于按网络的条目）、`width`（mm）、`must`。

- **RK3568 上是怎么定的**：版本 G 之前的数据没有写这个键（晶振线是否落在 `XTAL` 类：没有核对）。演示板（K367）：`HSE_IN`、`HSE_OUT` 0.254 `must`，k = 2，规则 `xtal_width` 放行；DRC 的 `track_width` 2 → 0。
- **常见错法**：
  - 宽度规则不容：退出 2，`[[bga.U1.width]] …: width = 0.254 for HSE_IN (ball …): rule '<规则名>' of <板>.kicad_dru holds a track of net class … inside rule area … to … .. …`；没有规则定这个类：`… no rule of <板>.kicad_dru sets a track width for net class … inside rule area …, and … is outside the area's signal width … to …`。
  - 点了差分对的球：退出 2，`ball … (…) is a ball of pair …: a pair keeps pair_width (or its class's width)`；点了别的球：`balls: … is a … ball, not a signal or low-priority ball`；网络找不到球：`nets … finds no signal or low-priority ball of …`。
  - 用 `[[track]]` 给晶振线线宽：它会把球变成带过孔的小电源。
  - 为了这根线放宽规则：不得。
  - 已知的限制：小电源窗口的模型里 `must` 信号仍按一根线算，窗口把它挤窄时这个窗口不会被留下（几何发现会多），见 [GUIDE-keys 第 4 节](GUIDE-keys.md#widths)。

<a id="power"></a>
## 3. 地和电源：大电源、小电源和每路的值

- **问题**：哪个网络是地、哪些是电源；每路电源是**大电源**（电源层上有领地，规划工具给走廊；`[[bga.<ref>.supply]]` 加 `[[bga.<ref>.plane]]`）、**小电源**（线带出球区；`[[bga.<ref>.track]]` 写 `width`），还是**只要一个过孔**的电源（第 4 节末）；每路的值。
- **判据**：
  - **地、电源网络**：`board.toml [power] ground` 是地网络；`[power] nets` 列出接到 BGA 电源球的全部供电网络（原理图）。反馈、采样一类的走线类网络不得列入（PWR-1）。列入的网络的球是平面网络球，除非 `[[track]]` 点了它的网络或球。
  - **大 / 小**：**没有成文的通用判据。** RK3568 用的两条依据：官方板在电源层上给了块的几路，也就是厂商指南给了铜宽的几路，作大电源；其余各路“球一个一个散开、互相围住，在球区内连不到板边”，走线。新芯片照这两条列表给用户定；球数、电流只作参考列出。
  - **大电源每路**：`exit` = 这路电源从哪几边进到 BGA（稳压器或供电在哪边）。规划留的走廊是为了给球阵供电：同一个网络还要供板上别的器件时，那部分铜在进球区之前分出去，或在电源层上自己走，不算球区的出边，不写进 `exit`。规划工具怎么用它（`plan.py`）：每一堆球只修**一条**走廊，到 `exit` 里任一边的球区边，取最便宜的一边；领地朝 `exit` 的各边长，并占住这些边外面的一圈格子。多写一边，就让走廊和领地也可以往那边去、占那边的孔位。`neck` = 每个球经本路过孔到球区边的出路最窄宽度，验收值，缺省 0.6 mm。`gap` = 电源层上相邻领地之间的缝，缺省 0.2 mm。
  - **小电源每个球**：`width`（档宽）= 官方板上这个球的线从过孔往外的宽度；`must = true` = 两块官方板都做到档宽的球（其余是尽量档）；`layers` = 官方板上这路走的层（可以含电源层）；`prefer` = 尽量档在分配里用的层（`must` 条目不得写）；`join` = 官方板上两个球并成一条线（`"ball"`：两个正交相邻的球共一个过孔；`"via"`：一个球的线接到另一个球的过孔）；`thin`、`exit_width`、`beside`、`settle`、`exit_from` 照官方板的细起始段、出口宽、并排间距（缺省值就是 #188 量的结果）；`own_via` = 这个条目的每个网络几个球要有自己的过孔（第 4 节；有 `join = "ball"` 的条目必须写）。
- **依据去哪找**：原理图；球 → 网络（没有哪一步写 `nets_<ref>.csv`，RK3568 的是板子分支上手做的表；从 `geo.json` 列：`pads` 里每项有 `ref`、`num`（球名）、`net`，例 `python -c "import json; d=json.load(open('out/plan/geo.json')); [print(p['num'], p['net']) for p in d['pads'] if p['ref'] == 'U1']"`）；`DESIGN.md` 第 4 节（网络分类、出边）、第 8 节（铜宽）；wiki [BGA 扇出](../../../../docs/wiki/bga-fanout.md)（电源层分块、小电源线宽、走的层）；wiki [RK3568 的 SoC 去耦](../../../../docs/wiki/rk3568-soc-decoupling.md)；规格档 C（缝宽）。
- **谁定**：
  - `[power]` 的网络：LLM 读原理图。
  - 大 / 小的划分：**用户**（PWR-1）。带去：每路网络、球数、官方板电源层上有没有块、厂商指南有没有铜宽要求、建议。
  - `exit`：**用户**（供电从哪边来是布局的事实）；`DESIGN.md` 第 4 节写了就照抄。
  - `neck`、`gap`：**用户**（验收值）。带去：缺省 0.6 / 0.2 mm 和它们的出处。
  - 小电源的 `width`、`layers`、`join`、`thin`、`exit_width`：LLM 照官方板实测；没有官方板时问用户。`must`：**用户**确认哪些球必保。
- **写成什么**：

  ```toml
  # board.toml
  [power]
  ground = "GND"
  nets = ["VDD_CPU", "VCCIO6"]       # 全部供电网络；反馈线不列
  # fan.toml：大电源（另外必须被一个 [[bga.U1.plane]] 条目覆盖，第 4 节）
  [[bga.U1.supply]]
  net = "VDD_CPU"
  exit = ["N", "E"]                  # 供电从北、东来
  # neck = 0.6、gap = 0.2 是缺省
  # fan.toml：小电源
  [[bga.U1.track]]
  balls = ["V19"]                    # 按球点名优先于按网络
  must = true
  layers = ["L4"]
  width = 0.4
  exit_width = 0.45
  [[bga.U1.track]]
  balls = ["V17", "V18"]
  join = "ball"                      # 两球共一个过孔
  own_via = 1                        # 必须写：2 个球、1 对并上 = 1（第 4 节）
  must = true
  layers = ["L4", "L3"]
  width = 0.3
  [[bga.U1.track]]
  nets = ["VCCIO6"]
  layers = ["L4", "L3", "L6"]
  prefer = "L4"
  width = 0.2
  ```

  大电源写好后跑 `build <板> fanout --upto plan`（`plan` 子步，`planning.fanout.plan`），它写 `fan_plan.toml`（领地 `[[bga.<ref>.block]]`、走廊的预留孔位 `[[bga.<ref>.reserve]]`、背面的垫块；不影响任何一路宽度的预留孔位它自己放开，#261）；`fan_plan.toml` 不得手改。

<a id="plan-review"></a>
  **看规划**（第 2 节第 7 步，用户看之前 LLM 先核）：`fan_plan.txt` 每颗 BGA 一段 `== U1：N 路大电源，M 条走廊，留空的孔位 K 个（放开 R 个，issue 261）`，每路一行 `<网络>：B 球，P 堆；出口 …；分区面积（球区内）… mm²，每球 …；通路按球 a / 按孔 b（要 neck）…`。要核的：
  1. `plan` 退出 0，没有 `没有走廊：…` 行；
  2. 每路的“通路按球”不小于“要”的 `neck`；
  3. 没有 `没有角孔位在分区里的球：…`（有就是那几个球在自己的领地里没有孔位）；
  4. 出口和 `exit` 一致，走廊朝的边对（`走廊（… 起，n 球）：朝 W …`）；`支线（… 起，1 球）：接到走廊` 是一个球的角孔位没挨着本堆走廊留的孔位时，给它单修的一段，接到走廊上（和走廊一样留空孔位），不是另一个出口；
  5. 放开的预留孔位（`放开的预留孔位 r 个；按球 a → b`）前后按球的宽度不变；
  6. `fan_plan.png`：领地、走廊（留空的孔位 x，放开的 o）看上去连成片、朝着供电的一边，没有一路被别的电源包住。
  把这几条的数和图交给用户看（#204：人看过以后才开始扇出）。

- **RK3568 上是怎么定的**：`[power] nets` 23 个：大电源 5 路（VCC_DDR、VDD_CPU、VDD_LOGIC、VDD_GPU、VDD_NPU，官方板 L3 上分块的五路），小电源 18 路、41 个球、8 个 `[[track]]` 条目（档宽 0.2–0.4，必保 8 个球）；`exit` 按就近出边（用户 2026-11-28），`neck` / `gap` 用缺省。全表在 [记录](GUIDE-records.md#rk3568-data)。
- **常见错法**：
  - 大电源没写 `[[supply]]`、先扇出后补分区：RK3568 第一次就是这样，扇出后电源层上大电源最宽通路只有 0.10 mm，回头补分区（#204，#196）。
  - `[[supply]]` 的网络不是平面网络：`plan` 退出 2，`supply <net>: no ball of a plane net <net> (...)`。
  - `exit` 给了被别的电源挡住的边：`plan` 退出 1，列出这一路；`fan_plan.txt` 有每路按球、按过孔的出路。
  - 把反馈线列进 `[power] nets`：它变成平面网络球，只要过孔、没有线头。
  - `prefer` 写在 `must` 条目上：退出 2，`prefer belongs to a best-effort small supply's entry (...)`。`small_first` 下又写 `wide = "unit"`：退出 2。
  - `join = "ball"` 的条目没写 `own_via`：退出 2，`join = "ball" may put two of its balls on one via (…) … Write the count this entry asks for, per net: own_via = { … } with every join taken`。

<a id="vias"></a>
## 4. 每个电源、地网络的过孔

- **问题**：每个地、电源网络（大电源和小电源都算）有几个球必须有自己的过孔；一个过孔最多接几个球的狗骨；没有自己狗骨的球怎么接；焊盘层上怎么连；最后补不补孔；不在任何 `[[plane]]` 条目里的电源球能不能共一个过孔。
- **判据**：
  - “有自己的过孔”的定义，`data.OWN_TEXT` 原文：“a ball has a via of its own when it can be matched to a via that carries its assigned dog-bone and is credited to no other ball (two balls on one via count once; a part's more via and a fill via never count)”。即按网络数：带着被分配狗骨的不同过孔有几个，就有几个球有自己的过孔；两球同孔只算一个；器件的多出过孔、补的孔都不算。
  - **每个地和电源网络都写这个数，按网络写，不写总数。** `[[plane]]` 条目（地、大电源）和 `[[track]]` 条目（小电源）都用 `own_via`：整数（条目里**每个**网络各要这么多，不得超过该网络的球数）、表 `{ 网络 = 数 }`（条目里的网络一个不漏、不多）、`"all"`（每个球）、`0`（不设下限，报告写明）。`[[plane]]` 条目两个都不写（`own_via`、`ratio`）就退出 2，不再默认每球一个；`[[track]]` 条目不写仍是 `"all"`；不在任何 `[[plane]]` 条目里的平面网络球照旧每球一个过孔（`[share]` 管共孔），它们没有 `own_via` 下限、不进 `own_via` 记录。条目里各网络球数不同时写表。一个小电源网络分在几个 `[[track]]` 条目里时，各条目的数按各自的球相加。
  - `ratio`（每个有自己过孔的球对应几个球）只在条目的每个网络都除得尽时接受；除不尽退出 2，工具不取整，报错列出每个网络的球数、该写的两个整数（能写成短小数时还有整除的 ratio）。照报错写整数的 `own_via`，不要去凑 `ratio`。`own_via` 和 `ratio` 不得同写。
  - 数从哪来：最好的依据是厂商指南加仿真（每路的电流、压降、回流）。厂商指南写“每 N 球至少 1 孔”时换成每个网络的整数（如 ⌈209 / 1.5⌉ = 140）；只有官方板的数时照写并注明“官方板，未仿真”。**最保守的写法：只有地共用**——地按厂商的下限写数，大电源、小电源都写 `"all"`。
  - **厂商没有给下限时**：不得默默按每球一个，也不得默默编一个数。每个网络都明写一个数：看球阵和网络自己判断（这个网络几个球、它们周围有几个空孔位、地或这路电源的球排得多密），在注释里写出理由，并列进报告给用户审。`"all"` 也是一个要写出来、带理由的选择。
  - `[[track]]` 条目有 `join = "ball"`（两个球共一个过孔）时必须写 `own_via`，否则退出 2；报错给出每一对都并上时的数（每并一对少一个）。`join = "via"`：每个球各有自己的过孔。
  - `per_via` = 一个过孔最多接几个球的狗骨（缺省 1），同时管三件事：模型里每孔的狗骨数、几何一步 L1 网格从一个球到邻球过孔的半对角线、检查的 `per_via` 项。它**不**决定几个球有自己的过孔：一个孔不管接几个球都只算一次，所以 `own_via = "all"` 配 `per_via = 4` 是对的（每个球有自己的孔，网格仍可把邻球接到这些孔上）。
  - 没有自己狗骨的球在焊盘层上一步连到有狗骨的同网络球 → `reach = 1`（要 `[bga.<ref>] tie`；`mesh = "lattice"` 时还要 `[cost] plane_via`）。
  - 焊盘层上同网络连成网（“井”字）→ `mesh = "lattice"`（官方板的 45° 网），`link = true`（穿空位的连线）；`thin` 列出放不下 `tie` 时试的窄线宽，大电源写 `false`（不比 `tie` 细）。
  - 最后补孔：每个平面条目写 `fill = true`（参考设置的一部分）。`own_via = "all"` 配 `fill` 时很多别的网络的过孔穿过内层电源平面，DRC 会报 `isolated_copper`（GUIDE.md 第 6 节）。
  - `[share]` 只管不在任何 `[[plane]]` 条目里的平面网络球（它们每球一个过孔，`mode` 决定能不能两球共孔）；厂商要求每球一个时 `mode = "never"`。
  - 在哪判：平面网络的数进摆位模型（每个自己的过孔按 0.5 计价、到要求的数为止，低于一个球的 1），主模型守住摆位模型达到的；小电源的数不进模型。分配后产物 `own_via` 每个网络给 `need`、`have`、`short`，`lacking` 列每个没有的球：`shares`（与谁同孔）、`tied`（连线接到谁）、`none`、`left`，和它在焊盘层上到最近过孔的路；`short` > 0 时 `assign` 退出 1。扇出检查的 `own_via` 项按板上的铜再判一次。
- **依据去哪找**：wiki [BGA 扇出](../../../../docs/wiki/bga-fanout.md) 的电源球和地球的过孔一节，官方板：SoC 球区里的线、过孔和铜一节（main dace47d 起有 2026-12-19 的重数：每个过孔接几个球）；wiki [RK3568 的 SoC 去耦](../../../../docs/wiki/rk3568-soc-decoupling.md)；`DESIGN.md` 第 4 节的平面球过孔表；仿真报告（有就附上）。
- **谁定**：厂商指南（和仿真）给出的数，LLM 照写并在注释写出处。比厂商要求少的、拿官方板的数代替厂商要求的、地以外要共用的，**用户**定（PROC-16）；带去：每个网络的球数、厂商原话、官方板的数、有没有仿真。其余键 LLM 照厂商指南、官方板写。
- **写成什么**：

  ```toml
  [[bga.U1.plane]]
  nets = ["GND"]
  own_via = 140                  # HDG p.175“每 1.5 个球至少 1 个过孔”：⌈209 / 1.5⌉ = 140
  per_via = 4
  reach = 1
  thin = [0.127, 0.1016]
  mesh = "lattice"
  link = true
  fill = true
  [[bga.U1.plane]]
  nets = ["VCC_DDR", "VDD_CPU"]
  own_via = "all"                # HDG p.164–172 每球一个过孔（只有地共用）
  per_via = 4
  reach = 1
  thin = false
  mesh = "lattice"
  link = true
  fill = true
  [share]
  mode = "never"
  ```

<a id="via-supply"></a>
  **只要一个过孔、接一颗背面器件的电源**（例：演示板 STM32H7 的 `VCAP1`、`VCAP2`，各接一颗 2.2 µF 到地，两球不互连、没有平面）：网络列进 `board.toml [power] nets`（这样它们是平面网络球），不写 `[[supply]]`（没有领地）、不写 `[[track]]`（没有线）、不必写 `[[plane]]` 条目（不在条目里的平面网络球每球一个过孔，`[share] mode = "never"` 不共孔）；器件写进 `[[bga.<ref>.cap]]`，扇出把它的电源焊盘摆在那个过孔上（演示板试跑：C10、C11 都摆上，焊盘到球 0.48 / 0.81 mm）。不得写 `[[via_only]]`：它只收信号球。

  ```toml
  # board.toml
  [power]
  nets = ["+3V3", "VCAP1", "VCAP2"]
  # fan.toml
  [[bga.U1.cap]]
  refs = ["C10", "C11"]          # VCAP1、VCAP2 的电容（DESIGN 2.2）
  [share]
  mode = "never"                 # 不在 [[plane]] 条目里的平面网络球：每球一个过孔
  ```

- **RK3568 上是怎么定的**（基线 J12）：GND `own_via = 140`（HDG p.175 的下限），大电源 VCC_DDR 12、VDD_CPU 9、VDD_LOGIC 10、VDD_GPU 5、VDD_NPU 4（球数 14、10、10、5、5）；`per_via = 4`、`reach = 1`、`mesh = "lattice"`、`link = true`、`fill = true`；`[share] mode = "never"`（颗粒 U2、U3 没有 `[[plane]]` 条目，每球一个过孔）。厂商写大电源每球一个过孔；官方板重数（2026-12-19）：VDD_CPU 两块板都只配得出 9 个、VCC_DDR 12 或 17 孔对 14 球，过孔是网格过孔、每个接 2–4 个球；J12 的数比厂商少的几路是偏离（数的来历在 [记录](GUIDE-records.md#rk3568-data)）。
- **常见错法**：
  - 写一个总数（例如“电源一共 40 个”）：工具只有按网络的数；整数会被当成条目里每个网络各要这么多，超过球数时退出 2，`own_via = … for <网络>: it has N balls here (at most N, or "all")`。
  - `ratio` 除不尽：退出 2，`… ratio = … asks each net for balls / ratio balls with a via of their own; for N of its nets that is not a whole number, and the tool does not round it (issue 267): … Write the counts instead, one per net: own_via = { … }`。
  - `own_via` 和 `ratio` 同写：退出 2，`own_via and ratio: write one of the two (own_via, a count, is the clearer)`。表漏了网络：`own_via names …; the entry also holds …: give each net of the entry a count, "all" or 0`。
  - `[[plane]]` 条目没写 `own_via` 也没写 `ratio`：退出 2，`<fan.toml> [[bga.U1.plane]] entry 1 (nets = […]) writes neither own_via nor ratio: how many balls of each net must have a via of their own is not implied (issue 280; "all" is no longer the default). Its nets on U1: GND (209 balls). Write one of: own_via = n …; own_via = { GND = n } …; own_via = "all" …; own_via = 0 …; or ratio = r … Which number: the vendor's where it gives one …; else one judged from the ball array and the net …`（消息本身就是填写说明）。
  - 以为 `per_via`、`more_vias` 或补孔能凑够自己的过孔：都不算（定义见上）。
  - `mesh = true`（正交“井”字）而不是 `"lattice"`：RK3568 上地在 L1 上碎成 26–28 块（官方 14 / 15）。
  - `mesh` 写了而 `[bga.<ref>] tie` 没写：退出 2，`mesh = … joins balls on the pad layer: \`tie\` (their width) is missing`；`link` 没有 `mesh`：退出 2。
  - `reach` 大于 2：退出 2，`reach = … is not supported (at most 2)`。

<a id="parts"></a>
## 5. 背面器件

- **问题**：哪些器件由扇出摆在 BGA 背面；接哪些网络；器件之间、焊盘到过孔的距离；一个过孔接几颗；封装和容值；`[caps]` 的板子数据。
- **判据**：
  - 哪些器件：参考原理图标“放在封装下面”的去耦，加只要过孔的球（第 9 节）、只要一个过孔的电源（第 4 节）上的背面件。参考原理图标“靠近封装”的不列。列入的器件不得在 `place.toml [parts]` 里有位置：扇出摆（`route` 一步的 `draw`）；写了位置，摆件一步拒绝：`place.toml: [parts] gives C3 a position, but fan.toml [[bga.<ref>.cap]] has the fan-out place it (issue 76): take it out of [parts]`。
  - 每颗必须两个焊盘：一个接地，一个接这颗 BGA 的电源、小电源或只要过孔的球。另一端是信号网络（参考电压一类）的写 `signal = true`；没有地焊盘、另一端是平面网络的，工具按“回到那个平面网络”处理（issue 229）。
  - 个数、容值、封装：照参考设计，不得自己加减（LAY-5、RUL-13）；封装和焊盘图形：参考设计的，证明放得下就照用，否则最大 0402（LAY-5）。
  - `[caps]` 的板子数据（`data.py` 的说明；缺省见括号）：
    - `part_gap`：两颗器件的焊盘之间至少多远（mm），外框不得重叠或相接；写了它才用两步摆位（现在的做法），`gap` 缺省跟它。“外框”是器件封装自己的 courtyard：自制封装在 `board.toml [[footprints.made]]` 里写 `courtyard = { from = "body", margin = 0.15 }`（只按本体外扩，焊盘可以伸出外框；一个数 = 按焊盘和本体的外包框外扩），`make_project` 照它生成，不要再打补丁（#285）。
    - `body_gap`（0.30）：两颗器件本体之间至少多远（mm），本体按 `body` 的封装尺寸。
    - `reach_supply` / `reach_ground`（0.8 / 1.3）：电源 / 地焊盘边到它的过孔铜最远多远（mm）。
    - `per_via`（`{ rail = 1, ground = 2 }`）：一个过孔上最多接几颗器件的焊盘（电源 / 地）。
    - `per_via_free`（不写 = `per_via`，不收费）：一个过孔接这么多颗以内不加代价，再多一颗付一次 `[cost] cap_share`（`per_via` 仍是硬上限）。
    - `pair`（false）：两颗器件可以共用一个地过孔（官方板的做法），两颗的地焊盘和地线在那里相接，其余铜和本体隔开；要 `gap` 和 `per_via` ground ≥ 2。
    - `weight`（每颗 1）：摆位模型按封装给器件的权重，求“加权的颗数最多”，退让时先让最轻的；产物里的颗数不加权。键按封装（如 `"0603"`），`default` 给其余。
    - `far`（每颗 1）：`[cost] cap_far` 按封装乘的系数：系数大的小封装更靠近它的球。
    - `cands_max`（60，`parts.CANDS_MAX`）：每颗器件留几个候选位置（按电源孔位轮流取）。
    - `rounds`（3）：信号球因器件丢了时挪器件的轮数。
    - `clear`（不写 = 不限）：离 BGA 中心这个切比雪夫距离（mm）以内的信号球和低优先级球不走器件那一层（钉到那一层的 `[[pin]]` 优先，并列出）。
    - `angles`（`[0, 45, 90, 135]`）：器件试的转角；两步摆位只用 90 的倍数，45° 由 `diagonal_sites` 给。
- **依据去哪找**：参考原理图和 wiki RK3568 的 SoC 去耦（个数、容值、封装、背面 / 靠近分组）；`DESIGN.md` 第 2.2 节（器件表）；wiki BGA 扇出的背面的电容焊盘和过孔一节；wiki 板厂工艺能力（阻焊桥）；规则 LAY-5。
- **谁定**：器件清单、个数、容值、封装：原理图阶段已经由用户批过，LLM 照 `DESIGN.md` 第 2.2 节抄。`part_gap`、`body_gap`、外框的定义：**用户**（板子事实，影响贴片和返修）；带去：板厂的阻焊桥下限、官方板的间距、建议值。`per_via`、`reach_*`、`pair`、`clear`：LLM 照官方板，写出处。`weight`、`far`、`cands_max`、`rounds`：LLM，照 RK3568 的值时写明“照 RK3568，未在本板验证”。
- **写成什么**：

  ```toml
  [caps]                           # 板子数据（参考设置的三个键另见 GUIDE.md 第 5 节）
  angles = [0, 90]
  part_gap = 0.30
  per_via = { rail = 2, ground = 3 }
  per_via_free = { rail = 1, ground = 3 }
  pair = true
  [[bga.U1.cap]]
  refs = ["C28", "C29", "R3"]
  [[bga.U1.cap]]
  refs = ["C26", "C25"]
  signal = true                    # 另一端是信号网络 DDR_VREFOUT
  ```

- **RK3568 上是怎么定的**：器件 64 颗（57 颗“放在封装下面”的去耦，加参考电压、只要过孔的球上的 7 颗），`part_gap = 0.30`（0.28 时有阻焊桥），外框 = 本体 + 0.15 mm（用户 2026-12-11；现在由 `[[footprints.made]]` 的 `courtyard = { from = "body", margin = 0.15 }` 生成，#285）；结果 64 / 64。全部 `[caps]` 值和出处（有几项无出处）在 [记录](GUIDE-records.md#rk3568-data)。
- **常见错法**：
  - 器件在 `place.toml [parts]` 里有位置：摆件一步拒绝（原文见上）。
  - 器件没有地焊盘又不回平面网络、不在板上、没有封装：退出 2，点名那颗。
  - 另一端是信号网络又没写 `signal = true`：不摆，`capacitors.not` 里 `why` 为 `"site"`。
  - 器件接在差分对或线组的网络上：不给它多出过孔，stderr `notice: [caps] more_vias: no more via on … (a pair or a [[group]] net)`。
  - 指望器件的多出过孔算进电源球的 `own_via`：不算（第 4 节）。
  - 为了某几颗没摆上的器件单独放宽规则：不得；换到“靠近封装”或换封装是板子事实，归用户。

<a id="groups"></a>
## 6. 线组

- **问题**：哪些线编成一个线组；每组允许哪些层、从哪几边出、对端顺序怎么比、哪些线可以对调。
- **判据**：
  - 线组为的是：同组的线从同几边出、只走允许的层，并对着对端数颠倒。一个球属于第一个点了它的网络的线组；写了 `sides` 或 `target` 的线组单独成一个出线类。
  - 怎么分组：按接口在 `DESIGN.md` 里定下的分组：存储总线按字节组（每个字节组一个线组：DQ、DM、DQS 对），地址、命令、控制和时钟一个组；晶振一组；对端器件不同的分开。
  - `sides`：只有线组有 `sides`，线组里的网络都是高优先级。低优先级球没有 `sides`，往有空的地方出（走 `[bga.<ref>]` 的边，缺省四边）：这是有意的。线组的 `sides` 写朝对端的那一边（对端器件将来在 BGA 的哪一边，只要方向，不要位置，[前提](GUIDE.md#premise)）；这一组的球也在阵列的别的边上时，加上左右相邻的两边；不得只写对端对面的那一边。求解在写出的边里自己选：每根线可以到任一写出的边（差分对的两根同一边），按代价（路长等）选，不按先后。
  - `layers`：这一组**允许**的层（`DESIGN.md` 第 3 节）。只是允许，不是安排：工具在里面自己选，可能全走一层。`DESIGN.md` 要某些线走某一层（例：“D0–D7 换到 L3”）时，用 `[[pin]]` 按网络钉层（第 10 节），代码里没有别的“层计划”键。
  - `order`：对端的网络顺序，按顺时针绕这颗 BGA 列出（`order = ["DDR_DQ0", …]`）；报告数线头顺序和它比的颠倒数。不是硬约束。
  - `peer`：对端也是本文件里的 BGA 时写它的位号（如 `"U2"`）：按对端同网络线头的位置（逆时针读）比颠倒，代替 `order`。对端 BGA 自己也要扇出时就把它加进来（第 1 节），两颗一起解。
  - `swap`：接口允许对调的网络（DDR3：字节组内的 DQ），报告给对调表。
  - 不需要线组：线没有方向要求的（低优先级球、电源）。不写线组的球走 `[bga.<ref>]` 的层和边。
  - `target`：只在需要把线头往某一点拉时写（BGA 中心坐标 mm）；没有硬顺序。
- **依据去哪找**：`DESIGN.md` 第 2.3 节（字节组对应、换位）、第 3 节（层用途：哪组哪层）、第 5 节（对端器件在哪边）、第 6 节（等长分组）；接口档 `docs/rule-profiles/if-ddr3.md`（位交换）。
- **谁定**：LLM 照 `DESIGN.md` 写；分组、层、对端方向是用户批过的。`DESIGN.md` 没定某组走哪层、对端在哪边时，问用户。
- **写成什么**：

  ```toml
  [[group]]
  name = "u1_byte0"
  bga = "U1"
  nets = ["DDR_DQ[0-7]", "DDR_DM0", "DDR_DQS0_[PN]"]
  layers = ["L1", "L6"]            # 允许；要定层用 [[pin]]
  sides = ["W"]                    # 颗粒 A 在西边
  peer = "U2"
  swap = ["DDR_DQ[0-7]"]
  ```

- **RK3568 上是怎么定的**：U1 每个字节组一个线组，字节组 0、1 朝颗粒 A（西）、2、3 朝颗粒 B（北），层 L1、L6，组内 DQ 可对调，`peer` 是对应的颗粒；颗粒上每个字节组一组，边朝 SoC（L1 的字节组给两边）；不写 `target`（写了时线头挤进角落）。
- **常见错法**：
  - 线组写了 `spare`：退出 2（改成 `[bga.<ref>.low]`）。
  - `sides` / `layers` 写错：退出 2，`sides … / layers …`。
  - 以为 `layers = ["L1", "L3"]` 会让一半线走 L3：它只是允许；要定层就钉。
  - 线组的网络上有背面器件：那颗器件得不到多出过孔（第 5 节）。

<a id="pairs"></a>
## 7. 差分对

- **问题**：哪些网络成对；每对归哪一类、线宽和间隙、可以走哪些层；一对作为一个单元出线时允许单独走多长。
- **判据**：
  - 哪些成对：`board.toml [pairs] detect = true` 按名字认（`_P` / `_N`、最后一个字母 P / N、`DP` / `DM`、`P_IN` / `N_IN`），名字认不出的写 `[[pairs.pair]]`，认错的写 `[[pairs.not]]`。存储总线另在 `[[pairs.group]]` 写（长度规则也读它）。一对的两个球必须同为高优先级或同为低优先级。
  - 归类：开了 `detect` 每一对都必须落进一个 `[[pairs.class]]`（第一个 `match` 命中的）。类的线宽、间隙：`netclass` 指向 `board.toml [netclasses]` 的差分类，或直接写 `width`、`gap`，或都不写（用 `fan.toml` 的 `pair_width` / `pair_gap`）。
  - `layers`：不写 = 旁边有地层、没有电源层的信号层。厂商要求某接口走某层时写。
  - `late = true`：只要求同层同边、不要求耦合（参考时钟、AUX 一类，用户定）。`uncoupled_l1` / `uncoupled_via`：单独走的长度上限，缺省 0.95 / 3.8 mm。
  - `fan.toml [pairs]`：`join`（两根单独走到汇合点的最长距离，缺省 1.0 mm）、`uncoupled`（扇出检查判单独走的上限，缺省 1.0 mm）；按官方板用检查自己的量法量。
  - “一对作为一个单元出线”：模型里一对占一条带里 `k` 根窄线的位置，两个过孔在正交相邻的两个孔位，单元不从两个相邻过孔之间穿；低优先级的对要么整对出、要么不出。
- **依据去哪找**：`board.toml [netclasses]`、`[project.diff_pairs]`；`DESIGN.md` 第 6、8 节；wiki [差分对](../../../../docs/wiki/diff-pair.md)、[BGA 扇出](../../../../docs/wiki/bga-fanout.md)；wiki [板厂工艺能力](../../../../docs/wiki/fab-capability.md)。
- **谁定**：哪些网络成对：LLM（名字）。线宽、间隙：**用户**（阻抗线宽是板子事实）。`late`：**用户**。`uncoupled`：LLM 照官方板实测，写出处。
- **写成什么**：

  ```toml
  # board.toml
  [pairs]
  detect = true
  [[pairs.class]]
  name = "dp100"
  match = ["HDMI_TX_*", "EDP_TX_D*", "MIPI_*"]
  netclass = "DP100"
  [[pairs.class]]
  name = "dp100_late"
  match = ["*REFCLK*", "EDP_TX_AUX*"]
  netclass = "DP100"
  late = true
  # fan.toml
  [pairs]
  join = 1.0
  uncoupled = 1.67
  ```

- **RK3568 上是怎么定的**：`detect = true`，五类（DDR3、100 Ω 的 HDMI / eDP / MIPI 和它们的 `late` 一类、90 Ω 的 USB、85 Ω 的 PCIe），线宽间隙由网络类给（用户 2026-12-10）；`uncoupled = 1.67`（官方板按检查的量法量）。U1 的 48 对全部成对出。
- **常见错法**：
  - 有一对不在任何类里：退出 2，`[[pairs.class]]: N pair(s) of <ref> in no class (a pair is never a single line): …`。
  - 一对里一个高优先级、一个低优先级：退出 2，`pair …: … is a … ball, … a … one (fan.toml [bga.<ref>.low]): a pair is both or neither`。
  - 类的层和球能走的层没有交集：退出 2，`pair … : its balls may leave on …, its class … on …: no layer in common`。
  - 在 `fan.toml` 里声明差分对（`[[bga.<ref>.pair]]`）：退出 2，指到 `board.toml`。
  - 第 3 级挪了平面过孔后差分对拆开：差分对记录有 `moved`、`moved_count`，报告点名挪过的过孔（[GUIDE-keys.md](GUIDE-keys.md#key-plane-move)）。

<a id="priority"></a>
## 8. 高优先级和低优先级

- **问题**：哪些球先解（高优先级：第 1 级的信号球、第 2 级的电源），哪些在器件和线带定了以后才解（低优先级，第 3 级）；没有网络的球怎么办。
- **判据**：
  - **规则**（推荐配置）：高优先级 = 存储接口 + 晶振 + 电源（地、大电源、小电源，连同它们的去耦器件）；其余全部低优先级。存储接口和晶振通了板子就能启动，电源一并算高优先级。电源的反馈线、取样线（例如 RK3568 的 `VDD_CPU_COM`）跟着它的电源，也算高优先级：不列进 `low`。
  - 在工具里：第 1、2 级合起来是“高优先级”，第 3 级是“低优先级”。电源不用写：地、大电源、小电源的球和去耦器件接到的球都在第 2 级（`data.power_level`），`low` 也不收它们。要写的只有信号球：存储接口（数据、地址、命令、控制、时钟、DQS，接器件的 ZQ、VREF 等）和晶振（时钟输入、输出）的球不列，其余每个信号球都列进 `[bga.<ref>.low]`。
  - 例外：别的接口要先解（对端器件很近、时序或等长要求严），由用户定，报告里写明理由。
  - 为什么分级：人工扇出也是先走要求最严的（#234）；三级的顺序是高优先级信号 → 电源和器件 → 低优先级信号（#243）。
  - 写法：没写的信号球都是高优先级。`[bga.<ref>.low]` 用 `nets`（网络名或通配）、`netclasses`（板子的网络类）、`balls`（球名）点名；只收信号球。一对差分对的两个球必须同级。
  - `unconnected`：没有网络的球。`"skip"`（缺省）= 不管；`"low"` = 每个当作一个低优先级球规划出路，不画。KiCad 给不接东西的引脚起的网络名 `unconnected-(<ref>-<pin>-Pad<num>)` 算“没有网络”：这些球归 `unconnected` 管，不归 `low`（`data._bga`）。
- **依据去哪找**：`DESIGN.md` 第 1 节（范围：哪些接口在这块板上接了）、第 2.3 节（没用到的球）；原理图（哪些是存储接口、晶振）；`nets_<ref>.csv`。
- **谁定**：LLM 按上面的规则列名单；规则以外的例外归**用户**。带去：按接口的表（接口、网络数、球数、高 / 低、板上有没有对端器件、有没有时序或等长要求），和全按规则时第 1 级的模型规模（[拆分判断](GUIDE-keys.md#split)）。
- **写成什么**：

  ```toml
  [bga.U1]
  unconnected = "low"
  [bga.U1.low]                     # 存储接口、晶振以外的全部信号球
  nets = ["CIF_*", "HDMI_TX_*"]
  netclasses = ["SLOW_IO"]
  balls = ["A3"]
  ```

- **RK3568 上是怎么定的**（J12）：高优先级 = DDR 信号、晶振 `XIN24M` / `XOUT24M`、`VDD_CPU_COM`、加电源（产物数的 121 个，不含地和大电源的球）；低优先级 = 251 个网络，没用到的接口的球，每个一个以引脚名命名的单引脚网络（用户定每个球都要引出球区，#99、#205）。
- **常见错法**：
  - `low` 里的条目一个信号球也找不到、球名不存在、网络类不存在：退出 2，`finds no signal ball: …` / `… is no ball of …` / `… is no net class of …`。
  - 点了电源、地、小电源或只要过孔的球：退出 2，`… is a … ball, not a signal ball`。
  - 把晶振放进 `low`，或把存储接口以外的接口留在高优先级而没有用户的例外：违反规则。
  - 想用 `low` 点 `unconnected-…` 的球：它们没有网络，`low` 找不到；用 `unconnected = "low"`。
  - 用旧写法 `unconnected = "plan"` 或线组的 `spare`：退出 2，指到新键。
  - 一对差分对拆在两级：退出 2，见第 7 节。

<a id="via-only"></a>
## 9. 只要过孔的球、不用的球

- **问题**：哪些信号球只要一个过孔、不要线头；哪些球完全不管。
- **判据**：
  - `[[bga.<ref>.via_only]]`：信号球的网络只接到一颗背面器件（第 5 节）的焊盘上，除此没有别的连接。必须是信号球（电源这样接的见[第 4 节](#via-supply)）。
  - `unused`：没有网络、板上不要任何铜的球（官方板上也没有铜）。写了网络的球不得列入。
- **依据去哪找**：原理图（网络上有几个引脚）；`DESIGN.md` 第 2.2、2.3 节；官方板（这个球有没有铜）。
- **谁定**：`via_only`：LLM 读原理图。`unused`：**用户**（不引出一个球是板子事实）；带去：球名、官方板上有没有铜、厂商的“不用的引脚”表怎么写。
- **写成什么**：

  ```toml
  [[bga.U1.via_only]]
  nets = ["DDR_RZQ"]
  [bga.U1]
  unused = ["M4", "M5"]
  ```

- **RK3568 上是怎么定的**：U1 `via_only` 是参考电阻、检测脚一类的 5 个网络（各接一颗背面器件），颗粒各一个 ZQ；`unused` = 11 个 ECC 球（用户 2026-12-08，两块官方板上都没有铜）。
- **常见错法**：
  - `via_only` 点到不是信号球的球：退出 2，`via_only … names balls that are not signal balls: …`。
  - `unused` 列了有网络的球：退出 2，`unused names balls that carry a net: …`。
  - 只要过孔的球没写 `via_only`：照普通信号出一段线头。

<a id="pins"></a>
## 10. 人工指定：钉住项、通道、预留、块

- **问题**：什么时候可以手工钉住一个球的层或孔位，什么时候写通道、预留、块。
- **判据**：`[[pin]]` 是唯一的人工干预，尽量少用；只在下面四种情况写，每条旁边必须写理由（出处、或量到的现象）：
  1. `DESIGN.md` 的层计划要某些线走某一层（例：“D0–D7 换到 L3”）：线组的 `layers` 只是允许，定层只能钉（第 6 节）；
  2. `DESIGN.md` 或厂商指南有一条模型里没有键的层规则（例：外两圈从焊盘层直出、第 3 圈起换内层，HDG p.152–153）；
  3. 某个球不钉时走法明显不对，且量得出来（例：穿过多少圈）；
  4. 一颗背面器件站在某个球的过孔上，逼得那个球换层。
  不得用来：抄官方板的过孔位（用户 2026-12-04）；绕开工具的缺陷（缺陷开票，修好后删掉钉住项）。
  - `[[bga.<ref>.channel]]`（整行整列不放过孔）：开了 `plan = "file"` 时走廊由规划工具给，不再写。
  - `[[bga.<ref>.reserve]]`、`[[bga.<ref>.block]]`：规划工具写进 `fan_plan.toml`；`plan = "file"` 时 `fan.toml` 里再写会被拒。
- **依据去哪找**：`DESIGN.md` 第 3 节；wiki BGA 扇出的瑞芯微 RK3568 的扇出要求一节；`OPEN.md`（工具缺陷的记录）。
- **谁定**：LLM（每条写理由）；要钉的原因是一条新的板子规则时，先由用户定那条规则。
- **写成什么**：

  ```toml
  # HDG p.152-153：外两圈从焊盘层直出
  [[pin]]
  bga = "U1"
  nets = ["DDR_DQ*", "DDR_DM*"]
  rings = [1, 2]
  layer = "L1"
  # DESIGN 3：D0-D7 换到 L3
  [[pin]]
  bga = "U1"
  nets = ["FMC_D[0-7]"]
  layer = "L3"
  ```

  键：`bga`、`balls` 或 `nets`（可加 `rings`，1 = 最外圈）、`layer`、`site`（`NE` / `NW` / `SE` / `SW`）。

- **RK3568 上是怎么定的**：DDR 网络第 1、2 圈钉 L1、第 3 圈起钉 L6（HDG p.152–153）；`VDD_CPU_COM` 钉 L4（不钉时在 L1 上穿 11 圈）；参考电压球钉 L4 / L6（背面器件站在它的过孔上）。
- **常见错法**：
  - 一个球被两条钉住项命中：退出 2，`ball … is pinned twice`。
  - 给平面网络球或只要过孔的球钉层：退出 2，`… only its site can be pinned`。
  - 钉的层不在这个球允许的层里：退出 2，`ball … may not leave on … (its layers: …)`。
  - 钉住的球按钉住的走法出不去：列为 `left`，工具不会换层换位。
  - `site` 落在通道上：退出 2，`site … lies in a power channel`。

<a id="reference"></a>
## 11. 官方板对照

- **问题**：报告里拿哪些官方板的数和本板并列。
- **判据**：同一颗芯片有官方板、并且量过下面这些口径的数时写 `[reference.<ref>]`（`boards`、`edge_vias`、`ring1_blocked`、`track_gap`、`tol`、`rings`、`planes`、`caps`、`small`）。只并列、从不判失败；工具不带任何官方板的数。
- **依据去哪找**：wiki BGA 扇出的官方板：SoC 球区里的线、过孔和铜一节。
- **谁定**：LLM（只填 wiki 里有的数）。
- **写成什么**：

  ```toml
  [reference.U1]
  boards = ["LP4X", "EVB1"]
  edge_vias = [0, 1]
  [reference.U1.planes.GND]
  vias = [179, 188]
  pieces = [14, 15]
  largest = [194, 193]
  ```

- **RK3568 上是怎么定的**：U1 写 `edge_vias`、`track_gap`、`planes.GND`（wiki 的官方板实测），`ring1_blocked = [0, 0]`（wiki 没有这一口径：无出处）；颗粒不写。
- **常见错法**：键名错：退出 2，`takes boards, edge_vias, …`。把对照数当验收值：它们不是阈值。

<a id="settings"></a>
## 12. 设置块和权重

- **问题**：`[solve]`、`[caps]` 的参考键、`[[plane]] fill` 写什么；`[cost]` 的权重写什么。
- **判据**：设置块整块照 [GUIDE.md 第 5 节](GUIDE.md#reference-settings)抄，标 `[按板子]` 的行按 [GUIDE-keys.md 第 2 节](GUIDE-keys.md#judge)判；新板子照 [GUIDE.md 第 5.1 节](GUIDE.md#new-board)。`[caps]` 的板子数据见第 5 节。`[cost]` 的权重：**没有成文的取值判据**；含义在 `data.py` 开头。其中 `[cost] layer`（低优先级第二遍：数量钉住后少用的层，`{ 层名 = 代价 }`）用的是**本板的层名**，只能是本板的信号层（否则退出 2：`[cost] layer = … ({signal layer = cost >= 0}, signal layers …)`）；哪层“贵”按本板的层计划定，每块板自己写，不得照抄 RK3568 的 `{ L4 = 1 }`（RK3568 的理由是官方板对照 `cmp_soc 1b`：低优先级球少用 L4，那是它的板子的事）。
- **依据去哪找**：GUIDE.md 第 5 节、GUIDE-keys.md；`DESIGN.md` 第 3 节（层计划）。
- **谁定**：LLM。新板子的 `[cost]` 其余权重照抄 RK3568 的值时在报告里写明“照 RK3568，未在本板验证”；`layer` 按本板定、写出理由。
- **写成什么**：见 GUIDE.md 第 5 节；`[cost]` 例：

  ```toml
  [cost]
  plane_via = 30                   # mesh = "lattice" 配 reach 时必须写
  layer = { L4 = 1 }               # 本板的层名：低优先级球少用这一层（理由）
  ```

- **RK3568 上是怎么定的**：`[cost]` 的值在 fan.toml 注释逐行写了出处（试解 K124、K126、K130；`ring_out` issue 211 第 4 轮；`cap_share` issue 229），全表在 [记录](GUIDE-records.md#board-values)。
- **常见错法**：见 GUIDE.md 第 6 节；键名写错：退出 2，`[solve] unknown key(s) [...]`；写了删掉的键：退出 2，`key(s) or value(s) of an old way, gone (issue 259; take them out): …`；`[cost] layer` 照抄别的板子的层名。

<a id="after"></a>
## 13. 第一次运行之后：按缺什么改数据

先按 [GUIDE.md 第 7 节](GUIDE.md)的顺序看结果，先排除设置的原因（GUIDE.md 第 6 节：没证明、撞时限、速率 0）。确认不是设置的问题后，按下表改**数据**，再跑 `build <板> fanout`：只有读了改动的文件的子步会重跑（改 `fan.toml` 从 `plan` 或 `assign` 起，改 `place.toml` 从 `dump` 起）。两轮没有进展就停下，带着数字找用户（PROC-3）；不得为了某几个球或器件放宽规则。

| 缺什么 | 在产物哪里看 | 先查的数据（节） | 什么时候找用户 |
|---|---|---|---|
| 高优先级球没出 | `assign` 的 `  left: …`；`fan_assign.txt` | 钉住项把它钉死在出不去的层或孔位（10）；线组的 `layers` / `sides` 太少（6、1）；规划后它没有孔位（`fan_plan.txt`，3） | 要多给一层或一边（层用途、对端方向是板子事实） |
| 低优先级球没出 | `low-priority balls a / b (bound c, …)` | 上界没证明的先当设置问题；证明了还少：它是否该是低优先级（8）、是否该 `unused`（9） | 改名单、少引出球：都归用户 |
| 差分对拆开 | `  pair <名> (…): …`；差分对记录的 `fail`（有 `moved` 时是第 3 级挪了平面过孔） | 类的 `layers`（7）；线组的边（6）；钉住项只钉了一根（10） | 要改类的层或线宽 |
| 层用得和层计划不一样 | `fan_geom.txt` 按层的数 | 线组的 `layers` 只是允许：按 `DESIGN.md` 钉层（10） | 层计划本身要改：归用户 |
| 器件没摆上 | `capacitors.not` 的 `why`：`"site"` / `"room"` / `"ball"` / `"time"` | `"site"`：另一端是信号网络没写 `signal`、或在差分对 / 线组的网络上（5）；`"room"`：器件太大、间距（5）；`"ball"`：给球让路，见 `plane_move`；`"time"`：设置 | 器件挪到“靠近封装”、换封装、改间距：都归用户 |
| 小电源细段 | `fan_geom.txt` 的小电源一行；`small_line.thin` 的 `class` | A 类：几何一步的问题（应为空，不改数据）；B 类：分配就细，查 `layers` / `prefer`（3）、`join`（3） | 改 `must` 名单、档宽 |
| 大电源出路不够 | `plan` 退出 1、`fan_plan.txt`；产物 `power[].least` 低于 `neck`；`fanout.check` 的 `neck` | `exit`（3）；别的电源的走廊、钉住项（10） | 改出边或 `neck`：都归用户 |
| 有自己过孔的球不够（`assign` 退出 1） | 产物 `own_via.<网络>` 的 `short`、`lacking`；扇出检查的 `own_via` 项 | `own_via` 的数有没有出处（4）；`lacking` 的 `why`：`shares` / `tied` 多时看 `per_via`、`reach`、规划的预留（4、3） | 减少要求的数是偏离厂商：归用户（PROC-16） |
| 几何发现、DRC 硬错误 | `fan_geom.txt`；`out/fanout/drc.json`（填充后）、`fanout` 总结的 `DRC:` 一行 | 几何值是否在区内范围（2）；线头外的冲突是布局的事（[前提](GUIDE.md#premise)） | 规则例外归用户（RUL-5）；挪器件归用户 |

RK3568 上的例子：颗粒的字节组只给一边时少出球，给两边（6）；`VDD_CPU_COM` 在 L1 上穿 11 圈，钉 L4（10）；7 颗器件没摆上时没有放宽规则，等工具（`more_vias`、`one_more`）后 64 / 64。

<a id="checklist"></a>
## 清单

每项一行；“定了吗”在开始扇出前逐项填。

| 项 | 定了吗 | 写在哪 | 依据 |
|---|---|---|---|
| 高优先级对端的方向（存储、晶振在哪边） | | `[[group]] sides`、`peer` | `DESIGN.md` 第 5 节（用户定） |
| 扇出阶段的数据：`place.toml [parts]` 只有 BGA，`board.toml` 没有 `[[route.group]]` | | `place.toml`、`board.toml` | [GUIDE.md 第 2 节](GUIDE.md#flow) |
| 哪几颗 BGA（对端 BGA 也扇出吗） | | `[bga.<ref>]` | `DESIGN.md` 第 1 节 |
| 每颗的层 | | `[bga.<ref>] layers` | `DESIGN.md` 第 3 节 |
| 用到的层和板子的层计划一致（要定层的已经钉） | | `[[group]] layers`、`[[pin]] layer` | `DESIGN.md` 第 3 节 |
| 整颗限边（一般不写） | | `[bga.<ref>] sides` | 板边 |
| 规则区和区内值 | | `place.toml [rule_areas]`，重跑 `build <板> project` | 规格档；`DESIGN.md` 第 7 节（用户批） |
| 几何值（`wide`、`bone`、`tie`、`stub`、差分对、`space`） | | `[bga.<ref>]`、`[geometry]` | 官方板、厂商指南（wiki） |
| 地、电源网络 | | `board.toml [power]` | 原理图 |
| 大 / 小 / 只要一个过孔的电源的划分 | | `[[bga.<ref>.supply]]` / `[[bga.<ref>.track]]` / 只在 `[power]` | 官方板、厂商指南（用户定） |
| 大电源出边 | | `[[bga.<ref>.supply]] exit` | 供电从哪边来（用户定） |
| `neck`、`gap` | | `[[bga.<ref>.supply]]`（缺省 0.6 / 0.2） | 验收值（用户定） |
| 小电源档宽、层、并线 | | `[[bga.<ref>.track]]` | 官方板实测 |
| 必保的小电源 | | `[[bga.<ref>.track]] must` | 官方板（用户确认） |
| 规划过关、用户看过 | | `fan_plan.toml`（产物） | `plan` 退出 0；[看规划](#plan-review)；#204 |
| 每个电源、地网络有自己过孔的球数（按网络；`[[plane]]` 条目必须写） | | `[[bga.<ref>.plane]]`、`[[bga.<ref>.track]]` 的 `own_via` | 厂商指南加仿真；没有时按球阵判断、写理由；比厂商少的用户定 |
| 规则区内要自己线宽的信号线（晶振线等） | | `[[bga.<ref>.width]]` | 规则文件、网络类 |
| 平面网络的过孔怎么连 | | `[[bga.<ref>.plane]]` 的 `per_via`、`reach`、`mesh`、`link`、`thin`、`fill`；`[share]` | 厂商指南、官方板（wiki） |
| 背面器件清单（不在 `place.toml [parts]` 里） | | `[[bga.<ref>.cap]]` | 参考原理图；`DESIGN.md` 第 2.2 节 |
| 器件间距、外框 | | `[caps]` 的 `part_gap`、`body_gap` | 板厂能力（用户定） |
| 线组 | | `[[group]]` | `DESIGN.md` 第 2.3、3、5、6 节 |
| 差分对和类 | | `board.toml [pairs]`、`[[pairs.class]]` | 名字；线宽（用户定） |
| 差分对单独走的上限 | | `fan.toml [pairs]` | 官方板实测 |
| 低优先级名单 | | `[bga.<ref>.low]`、`unconnected` | 存储、晶振以外的信号球；例外用户定 |
| 只要过孔的球 | | `[[bga.<ref>.via_only]]` | 原理图 |
| 不用的球 | | `[bga.<ref>] unused` | 官方板（用户定） |
| 钉住项（每条带理由） | | `[[pin]]` | `DESIGN.md`、厂商指南 |
| 官方板对照 | | `[reference.<ref>]` | wiki |
| 设置块 | | `[solve]`、`[caps]`、`[[plane]] fill` | GUIDE.md 第 5 节 |
| 权重（`[cost] layer` 按本板） | | `[cost]` | 本板的层计划；其余照 RK3568（无成文判据） |
