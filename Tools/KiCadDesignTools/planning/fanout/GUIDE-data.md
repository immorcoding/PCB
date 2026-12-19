# BGA 扇出求解器：从一块板到 fan.toml，逐项怎么定

本文件在一块新板子第一次准备扇出数据时从头读一遍，以后改哪一项数据就查哪一节。流程（哪一步跑什么命令、读什么、出什么）在 [GUIDE.md 第 2 节](GUIDE.md#flow)，数据写在哪的索引在 [GUIDE.md 第 3 节](GUIDE.md#data)；本文件讲每一项**怎么定**。词表和“必须 / 可以 / 不得”的意思同 [GUIDE.md 第 0 节](GUIDE.md)。设置块（`[solve]`、`[caps]` 的三个参考键、`[[plane]] fill`）不在这里，见 [GUIDE.md 第 5 节](GUIDE.md#reference-settings)。

键名、缺省值、报错原文按 68d79e3 的 `data.py`、`plan.py` 核对过。例子是 RK3568 核心块板（板子分支 `probe/rk3568-tools`，`rk3568_ddr3_core/`；扇出数据在 `core/fan.toml`，下面简称 fan.toml），版本 F（标签 `stage4-verF`，工具 8a7fce1）。F 的 fan.toml 在 68d79e3 上被拒（写了 #259 删掉的键，`[[track]]` 的 `join = "ball"` 条目没写 `own_via`），下面每节写出要改的地方。

每一节固定七部分：**问题**、**判据**（可以判定的规则：个数、有没有、某份文件的原话）、**依据去哪找**、**谁定**、**写成什么**、**RK3568 上是怎么定的**、**常见错法**。

三条贯穿全文的规矩：

- 依据的先后（PROC-16）：厂商指南和官方板 → 板厂能力 → 本板实测。厂商的事实引 wiki 页（[wiki 索引](../../../../docs/wiki/index.md)）或 `DESIGN.md` 的行；两处都没有的写“无出处”。
- 官方板的**坐标不得抄**进数据（不得钉官方的过孔位、器件位置），只用它的规则和统计数作依据和对照（用户 2026-12-04，`DESIGN.md` 第 4 节）。
- “谁定”只有两种：**LLM**（本工具的使用者，自己定、报告里写出处）；**用户**：板子事实、验收值、阶段的批准归用户（PROC-9、PROC-10、PROC-21；规则例外 RUL-5；偏离厂商要求 PROC-16）。归用户的项，本文写出要带给用户什么（选项和数字），不替用户定。

## 目录

| 节 | 定什么 | 写在哪 |
|---|---|---|
| [1](#bga) | 哪几颗 BGA、可用层、出边、焊盘层、过孔类型、规则区 | `fan.toml [bga.<ref>]` |
| [2](#rules) | 规则值和几何值 | `place.toml [rule_areas]`；`fan.toml [bga.<ref>]` 的 `wide` 等、`[geometry] space` |
| [3](#power) | 地和电源；大电源 / 小电源；每路的值 | `board.toml [power]`；`[[bga.<ref>.supply]]`、`[[bga.<ref>.track]]` |
| [4](#vias) | 每个电源、地网络几个球有自己的过孔；地和大电源的过孔怎么连 | `[[bga.<ref>.plane]]`、`[[bga.<ref>.track]]` 的 `own_via`；`[share]` |
| [5](#parts) | 背面器件 | `[[bga.<ref>.cap]]`、`[caps]` 的板子数据 |
| [6](#groups) | 线组 | `[[group]]` |
| [7](#pairs) | 差分对 | `board.toml [pairs]`、`[[pairs.class]]`、`[[pairs.group]]`；`fan.toml [pairs]` |
| [8](#priority) | 高 / 低优先级（存储、晶振、电源以外都低） | `[bga.<ref>.low]`、`unconnected` |
| [9](#via-only) | 只要过孔的球、不用的球 | `[[bga.<ref>.via_only]]`、`unused` |
| [10](#pins) | 人工指定：钉住项、通道、预留、块 | `[[pin]]`、`[[bga.<ref>.channel]]`、`[[bga.<ref>.reserve]]`、`[[bga.<ref>.block]]` |
| [11](#reference) | 官方板对照 | `[reference.<ref>]` |
| [12](#settings) | 设置块和权重 | `[solve]`、`[caps]`、`[cost]` |
| [13](#after) | 第一次运行之后：按缺什么改数据 | — |
| [清单](#checklist) | 每项一行：定了吗 / 写在哪 / 依据 | — |

<a id="bga"></a>
## 1. 哪几颗 BGA，可用层和出边

- **问题**：哪几颗 BGA 写 `[bga.<ref>]`；每颗的线可以走哪些层、从哪几边出；焊盘层、过孔类型、规则区是什么。
- **判据**：
  - 写 `[bga.<ref>]`：板上每颗球要引出规则区的正交球阵 BGA。错列球阵、盲埋孔不支持（GUIDE.md 第 1 节）。
  - `layers`：`DESIGN.md` 第 3 节（层用途）允许这颗 BGA 的线走的信号层。不写 = `board.toml [layers] roles` 里全部 `"signal"` 层。只能写信号层；小电源的线要走电源层时写在 `[[bga.<ref>.track]]` 的 `layers` 里（第 3 节）。
  - `sides`：整颗 BGA 的线都不得从某一边出时才写（例：那一边贴着板边或别的器件，`DESIGN.md` 第 5 节）。不写 = 四边。按对方器件的方向限边写在线组里（第 6 节），不写在这里。`N` 是板子的 −y。
  - 焊盘层：**不是键**。工具从 `geo.json` 读，全部球必须在同一铜层。
  - `via`：只有 `"through"`，不写即是。
  - 规则区：**不是键**。工具取盖住全部球心的最小规则区（`data.rule_area`），用它的区内值（第 2 节）。
- **依据去哪找**：`DESIGN.md` 第 1 节（范围和判据）、第 3 节（层用途）、第 5 节（摆位）；`board.toml [layers] roles`；`place.toml [rule_areas] areas`。
- **谁定**：LLM 照 `DESIGN.md` 写。层用途和摆位是前面阶段用户批过的板子事实；`DESIGN.md` 没写某层能不能给这颗 BGA 用时，带着层用途表问用户。
- **写成什么**：

  ```toml
  geo = "out/plan/geo.json"        # planning.bga_dump 的产物，相对板子目录（缺省即是）
  [bga.U1]
  layers = ["L1", "L4", "L6"]      # DESIGN 3：三个信号层都可用
  # sides 不写：四边都可以出；按对方器件限边写在 [[group]]
  ```

- **RK3568 上是怎么定的**：U1、U2、U3 三颗都写（`DESIGN.md` 第 1 节的判据：“636 球和两颗颗粒的球一次解全”）。三颗的 `layers` 都是 `["L1", "L4", "L6"]`，即全部信号层（`DESIGN.md` 第 3 节，#33）；三颗都不写 `sides`，出边全由线组限（第 6 节）。焊盘层 L1，通孔；规则区 `BGA_SOC`、`BGA_DDR_A`、`BGA_DDR_B`（`core/place.toml [rule_areas]`）。
- **常见错法**：
  - `layers` 写了非信号层：`assign` 退出 2，`layers [...] are not signal layers of board.toml (...)`。
  - 球不在同一层：退出 2，`the balls are not on one copper layer (...)`。
  - BGA 没有被规则区盖住、各区取值又不同：退出 2，`no rule area of the geometry holds the balls of <ref> ... place the part in its rule area first`。
  - 写了 `width`、`clearance`、`via_size`（issue 130 之前的键）：退出 2（`data.GONE`），指到 `place.toml [rule_areas]`。
  - 写了 `via_at = "pad"`（盘中孔）：退出 2，还不支持（#259 预留）。
  - 出边给少了：产物 `left` 有球。RK3568 的颗粒只给朝 SoC 的一边时，U2 字节组 0 只从东出少 5 根、只从南出少 1 根（`OPEN.md` #56，`out/stage4c/u2try/`），所以那两个线组给两边。

<a id="rules"></a>
## 2. 规则值和几何值

- **问题**：规则区内的线宽范围、间距、过孔、孔到铜、最短线段取多少；`fan.toml` 里的几何值（`wide`、`bone`、`tie`、`stub`、`track_min`、`pair_width`、`pair_gap`、`[geometry] space`）取多少。
- **判据**：
  - 区内值（线宽范围、过孔、间距）：规格档的区内值；这块板批了例外（RUL-5，`DESIGN.md` 第 7 节）就写在 `place.toml [rule_areas] areas` 那个区的条目上（`width = [最小, 最大]`、`via = [外径, 孔径]`、`clearance`），不写的项用规格档的值（规格档 C 的“每个规则区各自的取值”）。改了必须重跑 `make_project`（构建的 `project` 一步）重写规则文件。`fan.toml` 不得写这些值。
  - 孔到铜：规格档（C：0.2 mm）；`bga_dump` 写进 `geo.json` 的 `rules.hole_clr`。
  - 最短线段：`place.toml [rule_areas] min_seg_k` × 线宽，不写 = 规格档缺省 0.7（#266，用户 2026-12-19；[GUIDE-keys.md](GUIDE-keys.md#key-min-seg-k)）。只在板子规则要求别的系数时写，改了重跑 `make_project`。
  - `fan.toml` 的几何值：`wide` 必须在区内 [最小, 最大] 之间；`bone`、`tie` 不得小于最小；`track_min` 在范围内且不大于 `wide`；`pair_width` 可以低于最小（规则文件必须放得下它，报告会提）。每个值必须有出处：官方板实测、厂商指南、决定票。
- **依据去哪找**：规格档 `docs/rule-profiles/C-bga-065.md`（球距计算表、RK3568 一节、规则区的写法）；`DESIGN.md` 第 7 节（例外）、第 8 节（本板取值）；wiki [BGA 扇出](../../../../docs/wiki/bga-fanout.md) 的官方板：SoC 球区里的线、过孔和铜一节（线宽、间距、差分对中心距）；wiki [板厂工艺能力](../../../../docs/wiki/fab-capability.md)。
- **谁定**：区内值和例外归用户（RUL-5：例外要批，扩大规则区要重新批）。`fan.toml` 的几何值：LLM 照官方板和厂商指南取，每行注释写出处；官方板没有对应数、要自己取数的，列给用户。
- **写成什么**：

  ```toml
  # core/place.toml（或板子的 place.toml）
  [rule_areas]
  areas = [
      { name = "BGA_SOC", ref = "U1", width = [0.09, 0.1234] },
      { name = "BGA_DDR_A", ref = "U2", width = [0.0965, 0.1016], via = [0.40, 0.20], clearance = 0.127 },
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

- **RK3568 上是怎么定的**：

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

- **常见错法**：
  - `wide` 不在区内范围：退出 2，`wide = …: a signal track's width inside rule area … is … to … (place.toml …`。
  - 改了 `place.toml` 的区内值没重跑 `make_project`：读规则时报错（规格档 C：“`place.toml` 改了取值而规则文件没重新生成，读规则时报错”）。
  - 颗粒区最窄线宽为差分对降到 0.0965 而没写 `track_min`：单根线也跟着收窄，U2 单根线 69 % 是 0.0965（`OPEN.md` #72）。

<a id="power"></a>
## 3. 地和电源：大电源、小电源和每路的值

- **问题**：哪个网络是地、哪些是电源；每路电源是**大电源**（电源层上有领地，规划工具给走廊；`[[bga.<ref>.supply]]` 加 `[[bga.<ref>.plane]]`）还是**小电源**（线带出球区；`[[bga.<ref>.track]]` 写 `width`）；每路的值。
- **判据**：
  - **地、电源网络**：`board.toml [power] ground` 是地网络；`[power] nets` 列出接到 BGA 电源球的全部供电网络（原理图）。反馈、采样一类的走线类网络不得列入（PWR-1）。列入的网络的球是平面网络球，除非 `[[track]]` 点了它的网络或球。
  - **大 / 小**：**没有成文的通用判据。** RK3568 用的两条依据（#52 结论表）：电源层只给官方板在电源层上有块的五路（wiki BGA 扇出的 L3 电源层一节：L3 在球区下分六块扇形，VCC_DDR、VDD_CPU、VDD_LOGIC、VDD_NPU、VDD_GPU 和地）；这五路也是厂商指南给了铜宽的五路（`DESIGN.md` 第 8 节“大电源铜宽”，HDG 3.2.2.5–3.2.2.9）。其余各路“球一个一个散开、互相围住，在球区内连不到板边”（#52），走线。新芯片照这两条列表给用户定；球数、电流只作参考列出，#52 没有拿它们作判据。
  - **大电源每路**：`exit` = 这路铜皮从哪几边离开球区，布局的事实（稳压器或供电从哪边来，`DESIGN.md` 第 4 节）。`neck` = 每个球经本路过孔到球区边的出路最窄宽度，验收值，缺省 0.6 mm。`gap` = 电源层上相邻领地之间的缝，缺省 0.2 mm。
  - **小电源每个球**：`width`（档宽）= 官方板上这个球的线从过孔往外的宽度；`must = true` = 两块官方板都做到档宽的球（其余是尽量档）；`layers` = 官方板上这路走的层（可以含电源层）；`prefer` = 尽量档在分配里用的层（`must` 条目不得写）；`join` = 官方板上两个球并成一条线（`"ball"`：两个正交相邻的球共一个过孔；`"via"`：一个球的线接到另一个球的过孔）；`thin`、`exit_width`、`beside`、`settle`、`exit_from` 照官方板的细起始段、出口宽、并排间距（#188 量的，缺省值就是那次的结果）；`own_via` = 这个条目的每个网络几个球要有自己的过孔（第 4 节；有 `join = "ball"` 的条目必须写）。
- **依据去哪找**：原理图、`nets_<ref>.csv`（球 → 网络）；`DESIGN.md` 第 4 节（网络分类和电源铜皮、出边）、第 8 节（铜宽）；wiki [BGA 扇出](../../../../docs/wiki/bga-fanout.md)（L3 分块、18 路小电源线宽 0.2–0.4 mm、走的层）；wiki [RK3568 的 SoC 去耦](../../../../docs/wiki/rk3568-soc-decoupling.md)；规格档 C（缝宽）；#52、#188、#204。
- **谁定**：
  - `[power]` 的网络：LLM 读原理图。
  - 大 / 小的划分：**用户**（PWR-1：网络分类列表给用户确认）。带去：每路网络、球数、官方板电源层上有没有块、厂商指南有没有铜宽要求、建议。
  - `exit`：**用户**（布局的事实）；`DESIGN.md` 第 4 节写了就照抄。
  - `neck`、`gap`：**用户**（验收值）。带去：缺省 0.6 / 0.2 mm 和它们的出处（下面）。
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
  exit = ["N", "E"]                  # 布局：供电从北、东来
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

  大电源写好后跑 `planning.fanout.plan`，它写 `fan_plan.toml`（领地 `[[bga.<ref>.block]]`、走廊的预留孔位 `[[bga.<ref>.reserve]]`、背面的垫块）；`fan_plan.toml` 不得手改（例外见 [GUIDE.md 第 5 节](GUIDE.md#reference-settings)的已验证范围）。

- **RK3568 上是怎么定的**：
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
- **常见错法**：
  - 大电源没写 `[[supply]]`、先扇出后补分区：RK3568 第一次就是这样，扇出后 L3 上大电源最宽通路只有 0.10 mm，回头补分区、改阶段顺序（#204 背景，#196）。
  - `[[supply]]` 的网络不是平面网络：`plan` 退出 2，`supply <net>: no ball of a plane net <net> (...)`。
  - `exit` 给了被别的电源挡住的边：`plan` 退出 1，列出这一路；`fan_plan.txt` 有每路按球、按过孔的出路。
  - 把反馈线列进 `[power] nets`：它变成平面网络球，只要过孔、没有线头。
  - `prefer` 写在 `must` 条目上：退出 2，`prefer belongs to a best-effort small supply's entry (...)`。`small_first` 下又写 `wide = "unit"`：退出 2。
  - `join = "ball"` 的条目没写 `own_via`：退出 2，`join = "ball" may put two of its balls on one via (…) … Write the count this entry asks for, per net: own_via = { … } with every join taken`。
  - 68d79e3 的规划工具：一条走廊的预留关掉旁边的线上孔位，有球没有孔位（K350，修复在 `tools/261-plan-release`，未合并）；看 `fan_plan.txt` 和 `assign` 的 `left`。

<a id="vias"></a>
## 4. 每个电源、地网络的过孔

- **问题**：每个地、电源网络（大电源和小电源都算）有几个球必须有自己的过孔；一个过孔最多接几个球的狗骨；没有自己狗骨的球怎么接；焊盘层上怎么连；最后补不补孔；不在任何 `[[plane]]` 条目里的电源球能不能共一个过孔。
- **判据**：
  - “有自己的过孔”的定义，`data.OWN_TEXT` 原文：“a ball has a via of its own when it can be matched to a via that carries its assigned dog-bone and is credited to no other ball (two balls on one via count once; a part's more via and a fill via never count)”。即按网络数：带着被分配狗骨的不同过孔有几个，就有几个球有自己的过孔；两球同孔只算一个；器件的多出过孔、补的孔都不算。
  - **每个地和电源网络都写这个数，按网络写，不写总数。** `[[plane]]` 条目（地、大电源）和 `[[track]]` 条目（小电源）都用 `own_via`：整数（条目里**每个**网络各要这么多，不得超过该网络的球数）、表 `{ 网络 = 数 }`（条目里的网络一个不漏、不多）、`"all"`（每个球，缺省）、`0`（不设下限，报告写明）。条目里各网络球数不同时写表。一个小电源网络分在几个 `[[track]]` 条目里时，各条目的数按各自的球相加。
  - `ratio`（每个有自己过孔的球对应几个球）只在条目的每个网络都除得尽时接受；除不尽退出 2，工具不取整，报错列出每个网络的球数、该写的两个整数（能写成短小数时还有整除的 ratio）。照报错写整数的 `own_via`，不要去凑 `ratio`。`own_via` 和 `ratio` 不得同写。
  - 数从哪来：最好的依据是厂商指南加仿真（每路的电流、压降、回流）。厂商指南写“每 N 球至少 1 孔”时换成每个网络的整数（如 ⌈209 / 1.5⌉ = 140）；只有官方板的数时照写并注明“官方板，未仿真”。**最保守的写法：只有地共用**——地按厂商的下限写数，大电源、小电源都写 `"all"`。
  - `[[track]]` 条目有 `join = "ball"`（两个球共一个过孔）时必须写 `own_via`，否则退出 2；报错给出每一对都并上时的数（每并一对少一个）。`join = "via"`：每个球各有自己的过孔。
  - `per_via` = 一个过孔最多接几个球的狗骨（缺省 1），同时管三件事：模型里每孔的狗骨数、几何一步 L1 网格从一个球到邻球过孔的半对角线、检查的 `per_via` 项。它**不**决定几个球有自己的过孔：一个孔不管接几个球都只算一次，所以 `own_via = "all"` 配 `per_via = 4` 是对的（每个球有自己的孔，网格仍可把邻球接到这些孔上）。
  - 没有自己狗骨的球在焊盘层上一步连到有狗骨的同网络球 → `reach = 1`（要 `[bga.<ref>] tie`；`mesh = "lattice"` 时还要 `[cost] plane_via`）。
  - 焊盘层上同网络连成网（“井”字）→ `mesh = "lattice"`（官方板的 45° 网），`link = true`（穿空位的连线）；`thin` 列出放不下 `tie` 时试的窄线宽，大电源写 `false`（不比 `tie` 细）。
  - 最后补孔：每个平面条目写 `fill = true`（参考设置的一部分）。
  - `[share]` 只管不在任何 `[[plane]]` 条目里的平面网络球（它们每球一个过孔，`mode` 决定能不能两球共孔）；厂商要求每球一个时 `mode = "never"`。
  - 在哪判：平面网络的数进摆位模型（每个自己的过孔按 0.5 计价、到要求的数为止，低于一个球的 1），主模型守住摆位模型达到的；小电源的数不进模型。分配后产物 `own_via` 每个网络给 `need`、`have`、`short`，`lacking` 列每个没有的球：`shares`（与谁同孔）、`tied`（连线接到谁）、`none`、`left`，和它在焊盘层上到最近过孔的路；`short` > 0 时 `assign` 退出 1。扇出检查的 `own_via` 项按板上的铜再判一次。
- **依据去哪找**：wiki [BGA 扇出](../../../../docs/wiki/bga-fanout.md) 的电源球和地球的过孔一节（HDG p.172、p.175，HS p.23–29），官方板：SoC 球区里的线、过孔和铜一节（main dace47d 起有 2026-12-19 的重数：每个过孔接几个球）；wiki [RK3568 的 SoC 去耦](../../../../docs/wiki/rk3568-soc-decoupling.md)（HDG p.164–172）；`DESIGN.md` 第 4 节的平面球过孔表；仿真报告（有就附上）。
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

- **RK3568 上是怎么定的**：
  - 版本 F（8a7fce1，#267 之前）的两个 `[[plane]]` 条目都没写 `ratio`（GND 之前写 `ratio = 1.18`）。那时开了 `more_vias` 的条目没有过孔下限；#267 认定这是缺陷（五路大电源的每球一孔被悄悄拿掉，README issue 267）。在 68d79e3 上同一份数据等于 `"all"`。
  - GND（209 球）：HDG p.175“每 1.5 个球至少 1 个过孔，尽量每球一个”，“井”字 10 mil（wiki）；写 `per_via = 4`、`reach = 1`、`thin = [0.127, 0.1016]`、`mesh = "lattice"`、`link = true`、`fill = true`。F 的结果：分配 136 个过孔、补孔后 181 个，厂商下限 140，官方 179 / 188（`review/stage4o/supply_table.md`）。“一孔至多 4 球”：`DESIGN.md` 第 4 节（引 HDG p.175 和官方板）；官方板的地过孔接 1 / 2 / 3 / 4 个球的 LP4X 71 / 52 / 21 / 14 个、EVB1 77 / 58 / 27 / 14 个，没有接 5 个的（wiki BGA 扇出，main dace47d 的 2026-12-19 重数）。`thin` 的注释写“官方 0.0889–0.127”，wiki 只有信号线的 0.0889：无出处。
  - 五路大电源一个条目：`reach = 1`、`per_via = 4`、`thin = false`、`mesh = "lattice"`、`link = true`、`fill = true`。厂商：每球一个过孔（HDG p.164–172，wiki RK3568 的 SoC 去耦）。官方板（2026-12-19 重数，更正了“每球一个过孔”）：过孔数 VDD_CPU 10 球 10 孔、VDD_LOGIC 10 / 10、VDD_GPU 5 / 5、VDD_NPU 5 / 5，VCC_DDR 14 球 LP4X 17 孔、EVB1 12 孔；这些是网格过孔，每个接 2–4 个球，按“每球配一个不同过孔”VDD_CPU 两块板都只配得出 9 个。F 的结果：补孔前 → 后 VCC_DDR 7 → 12、VDD_CPU 4 → 9、VDD_LOGIC 7 → 7、VDD_GPU 4 → 4、VDD_NPU 2 → 4（`supply_table.md`）。每个网络写多少：**待用户定**（厂商写每球一个，官方板没做到，F 差得更多；没有仿真）。
  - 小电源：官方板 41 个球 40 个过孔，4 组两球共一个过孔（wiki，同上重数）；F 的 `join = "ball"` 两个条目要写 `own_via`（第 3 节），其余 `"all"`。
  - `[share] mode = "never"`（HDG p.172、p.164–172；颗粒 HS p.24–26）：U2、U3 没有 `[[plane]]` 条目，它们的电源、地球每球一个过孔、不共用。
- **常见错法**：
  - 写一个总数（例如“电源一共 40 个”）：工具只有按网络的数；整数会被当成条目里每个网络各要这么多，超过球数时退出 2，`own_via = … for <网络>: it has N balls here (at most N, or "all")`。
  - `ratio` 除不尽：退出 2，`… ratio = … asks each net for balls / ratio balls with a via of their own; for N of its nets that is not a whole number, and the tool does not round it (issue 267): … Write the counts instead, one per net: own_via = { … }`。
  - `own_via` 和 `ratio` 同写：退出 2，`own_via and ratio: write one of the two (own_via, a count, is the clearer)`。表漏了网络：`own_via names …; the entry also holds …: give each net of the entry a count, "all" or 0`。
  - 以为 `per_via`、`more_vias` 或补孔能凑够自己的过孔：都不算（定义见上）。
  - `mesh = true`（正交“井”字）而不是 `"lattice"`：RK3568 上地在 L1 上碎成 26–28 块（官方 14 / 15，`OPEN.md` #65、#73）。
  - `mesh` 写了而 `[bga.<ref>] tie` 没写：退出 2，`mesh = … joins balls on the pad layer: \`tie\` (their width) is missing`；`link` 没有 `mesh`：退出 2。
  - `reach` 大于 2：退出 2，`reach = … is not supported (at most 2)`。

<a id="parts"></a>
## 5. 背面器件

- **问题**：哪些器件由扇出摆在 BGA 背面；接哪些网络；器件之间、焊盘到过孔的距离；一个过孔接几颗；封装和容值。
- **判据**：
  - 哪些器件：参考原理图标“放在封装下面”的去耦（wiki [RK3568 的 SoC 去耦](../../../../docs/wiki/rk3568-soc-decoupling.md)：“Caps of between dashed green lines and U1000 should be placed under the U1000 package”），加只要过孔的球（第 9 节）上的背面件。参考原理图标“靠近封装”的不列。列入的器件不得在 `place.toml` 里有位置（扇出摆，`route` 一步的 `draw` 放上板）。
  - 每颗必须两个焊盘：一个接地，一个接这颗 BGA 的电源、小电源或只要过孔的球。另一端是信号网络（参考电压一类）的写 `signal = true`；没有地焊盘、另一端是平面网络的（如 VREF 对 VCC_DDR），工具按“回到那个平面网络”处理（issue 229）。
  - 个数、容值、封装：照参考设计，不得自己加减（LAY-5、RUL-13）；封装和焊盘图形：参考设计的，证明放得下就照用，否则最大 0402（LAY-5）。
  - 距离：`part_gap`（焊盘到焊盘）、`body_gap`（本体到本体，缺省 0.30）、`reach_supply` / `reach_ground`（焊盘边到过孔铜，缺省 0.8 / 1.3）、`per_via`（一个过孔接几颗）是板子数据，按板厂能力和官方板定。
- **依据去哪找**：参考原理图和 wiki RK3568 的 SoC 去耦（个数、容值、封装、背面 / 靠近分组）；`DESIGN.md` 第 2.2 节（器件表）；wiki BGA 扇出的背面的电容焊盘和过孔一节（官方板的焊盘、短线）；wiki 板厂工艺能力（阻焊桥）；规则 LAY-5（main 的 `docs/shape/layout.md`）。
- **谁定**：器件清单、个数、容值、封装：原理图阶段已经由用户批过，LLM 照 `DESIGN.md` 第 2.2 节抄。`part_gap`、`body_gap`、外框的定义：**用户**（板子事实，影响贴片和返修）；带去：板厂的阻焊桥下限、官方板的间距、建议值。`per_via`、`reach_*`：LLM 照官方板，写出处。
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

- **RK3568 上是怎么定的**：
  - 器件 64 颗：57 颗 `under` 去耦（`DESIGN.md` 第 2.2 节，AIoT 参考原理图第 11–20 页），R3（DDR_RZQ）、C26 / C25（DDR_VREFOUT），R8、R9、C104、C105（四个只要过孔的球，用户 2026-12-08，#99）。第一个条目 62 颗，第二个 `signal = true` 两颗。`靠近`的 19 颗（如 C31、C32）不列。
  - 封装：100 nF 0201，1 µF、4.7 µF 0402，10 µF、22 µF 0603，照参考原理图；阶段 2 核过官方板背面放得下（`DESIGN.md` 第 8 节“BGA 背面去耦的封装”）。
  - `part_gap = 0.30`：issue 232 收尾（r4 在 0.280 时有两处阻焊桥）。`body_gap` 不写（0.30）；外框 = 本体 + 0.15 mm（用户 2026-12-11，`OPEN.md` #83）。`body_gap` 注释里的“官方板 0.30；嘉立创表 0.15 / 0.18、指南 0.3”wiki 没有：无出处。结果 64 / 64，DRC `courtyards_overlap`、`solder_mask_bridge` 0（`OPEN.md` #81）。
  - `per_via = { rail = 2, ground = 3 }`：注释“官方板一个地过孔最多 3 颗”，wiki 没有：无出处。`reach_supply` / `reach_ground` 不写（代码缺省 0.8 / 1.3，代码注释“官方板的短线”，wiki 没有：无出处）。
  - `clear = 5.2`（中心区的球不走 L6）、`angles = [0, 90]`、`weight = { "0603" = 2 }`、`cands_max = 120`、`rounds = 8`：值和 issue 在 fan.toml 注释里；`clear` 为什么是 5.2 没有记录。F 还写了 `solve = "count"`、`best_effort = "ban"`：#259 删掉，现在是固定做法，在 68d79e3 上要删掉这两行。
- **常见错法**：
  - 器件在 `place.toml` 里有位置：拒绝。
  - 器件没有地焊盘又不回平面网络、不在板上、没有封装：退出 2，点名那颗。
  - 另一端是信号网络又没写 `signal = true`：不摆，`capacitors.not` 里 `why` 为 `"site"`。
  - 器件接在差分对或线组的网络上：不给它多出过孔，stderr `notice: [caps] more_vias: no more via on … (a pair or a [[group]] net)`。
  - 指望器件的多出过孔算进电源球的 `own_via`：不算（第 4 节）。
  - 间距按焊盘铜 0.15、外框可叠：DRC `courtyards_overlap` 22、`solder_mask_bridge` 14（`OPEN.md` #81，版本 F 之前）。
  - 为了某几颗没摆上的器件单独放宽规则：不得（GUIDE.md 第 6 节末段）；换到“靠近封装”或换封装是板子事实，归用户。

<a id="groups"></a>
## 6. 线组

- **问题**：哪些线编成一个线组；每组走哪些层、从哪几边出、对端顺序怎么比、哪些线可以对调。
- **判据**：
  - 线组为的是：同组的线从同几边出、只走同几层，并对着对端器件数颠倒（`order` 或 `peer`）。一个球属于第一个点了它的网络的线组；写了 `sides` 或 `target` 的线组单独成一个出线类。
  - 怎么分组：按接口在 `DESIGN.md` 里定下的分组：存储总线按字节组（每个字节组一个线组：DQ、DM、DQS 对），地址、命令、控制和时钟一个组；对端器件不同的分开。
  - `sides`：对端器件在 BGA 的哪一边（`DESIGN.md` 第 5 节摆位）；一边出不全时给相邻两边。`layers`：`DESIGN.md` 第 3 节这一组允许的层。`peer`：对端也是本文件里的 BGA 时写它的位号（按对端的线头比颠倒）。`swap`：接口允许对调的网络（DDR3：字节组内的 DQ，if-ddr3 的位交换一行）。
  - 不需要线组：线没有方向要求的（如本板的低优先级球、电源）。不写线组的球走 `[bga.<ref>]` 的层和边。
  - `target` 只在需要把线头往某一点拉时写；没有硬顺序。
- **依据去哪找**：`DESIGN.md` 第 2.3 节（字节组对应、换位）、第 3 节（层用途：哪组哪层）、第 5 节（对端器件的位置）、第 6 节（等长分组）；接口档 `docs/rule-profiles/if-ddr3.md`（位交换、T 型的层）。
- **谁定**：LLM 照 `DESIGN.md` 写；分组、层、对端位置都是前面阶段用户批过的。`DESIGN.md` 没定某组走哪层时，带着层用途表问用户。
- **写成什么**：

  ```toml
  [[group]]
  name = "u1_byte0"
  bga = "U1"
  nets = ["DDR_DQ[0-7]", "DDR_DM0", "DDR_DQS0_[PN]"]
  layers = ["L1", "L6"]
  sides = ["W"]
  peer = "U2"
  swap = ["DDR_DQ[0-7]"]
  ```

- **RK3568 上是怎么定的**：
  - U1：字节组 0、1 → 颗粒 A（西），2、3 → 颗粒 B（北）（#34）；每个字节组一个线组，层 L1、L6（数据只走 L1 / L6，#33 结论 3，#53），`swap` 组内 DQ（#51）。`u1_tee`：T 型的 27 根，层 L1、L6，边 N、W（#59）。
  - U2、U3：每个字节组一个线组，各一层（字节组 0、3 L1，1、2 L6，#53），边朝 SoC；L1 的字节组给两边（`u2_byte0` E、S，`u3_byte3` S、E），因为只给朝 SoC 一边时出不全（`DESIGN.md` 第 3 节，试解 `out/stage4c`、`out/stage4d`）。T 型分支一组，L4（#59）。
  - 不写 `target`：写了目标点时线头挤进角落，几何一步发现 130 / 135 / 195 处（fan.toml 注释，`out/stage4` 第 1 轮）。
  - 低优先级球、电源球没有线组。
- **常见错法**：
  - 线组写了 `spare`：退出 2（issue 234 改成 `[bga.<ref>.low]`）。
  - `sides` / `layers` 写错：退出 2，`sides … / layers …`。
  - 写目标点：见上。
  - 线组的网络上有背面器件：那颗器件得不到多出过孔（第 5 节）。

<a id="pairs"></a>
## 7. 差分对

- **问题**：哪些网络成对；每对归哪一类、线宽和间隙、可以走哪些层；一对作为一个单元出线时允许单独走多长。
- **判据**：
  - 哪些成对：`board.toml [pairs] detect = true` 按名字认（`_P` / `_N`、最后一个字母 P / N、`DP` / `DM`、`P_IN` / `N_IN`），名字认不出的写 `[[pairs.pair]]`，认错的写 `[[pairs.not]]`。存储总线另在 `[[pairs.group]]` 写（长度规则也读它）。一对的两个球必须同为高优先级或同为低优先级。
  - 归类：开了 `detect` 每一对都必须落进一个 `[[pairs.class]]`（第一个 `match` 命中的）。类的线宽、间隙：`netclass` 指向 `board.toml [netclasses]` 的差分类（数值在 `[project.diff_pairs]`，按叠层的阻抗算），或直接写 `width`、`gap`，或都不写（用 `fan.toml` 的 `pair_width` / `pair_gap`）。
  - `layers`：不写 = 旁边有地层、没有电源层的信号层。厂商要求某接口走某层时写。
  - `late = true`：只要求同层同边、不要求耦合（参考时钟、AUX 一类，用户定）。`uncoupled_l1` / `uncoupled_via`：单独走的长度上限，缺省 0.95 / 3.8 mm。
  - `fan.toml [pairs]`：`join`（两根单独走到汇合点的最长距离，缺省 1.0 mm）、`uncoupled`（扇出检查判单独走的上限，缺省 1.0 mm）；按官方板用检查自己的量法量。
  - “一对作为一个单元出线”：模型里一对占一条带里 `k` 根窄线的位置，两个过孔在正交相邻的两个孔位，单元不从两个相邻过孔之间穿；低优先级的对要么整对出、要么不出。`strict`、`ready` 不是键（是 `data.py` 里的两个函数名：能不能成单元、低优先级的对必须整对）。
- **依据去哪找**：`board.toml [netclasses]`、`[project.diff_pairs]`；`DESIGN.md` 第 6、8 节；wiki [差分对](../../../../docs/wiki/diff-pair.md)、[BGA 扇出](../../../../docs/wiki/bga-fanout.md)（官方板球区里差分对的中心距、非耦合段）；wiki [板厂工艺能力](../../../../docs/wiki/fab-capability.md)（计算器核过的线宽）。
- **谁定**：哪些网络成对：LLM（名字）。线宽、间隙：**用户**（阻抗线宽是板子事实，RK3568 用户 2026-12-10 按嘉立创计算器定）。`late`：**用户**。`uncoupled`：LLM 照官方板实测，写出处。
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

- **RK3568 上是怎么定的**：`detect = true`；五类（`board.toml`）：`ddr3`（`DDR_*`，层 L1、L4、L6：L4 给颗粒上 CK 的 T 型分支；`uncoupled_l1` / `uncoupled_via` 1.67），`dp100_late`（参考时钟、eDP AUX，`late = true`），`dp100`（HDMI、eDP 数据、MIPI），`dp90`（USB2、USB3），`dp85`（PCIe）；后四类的线宽间隙由网络类给（用户 2026-12-10，嘉立创计算器）。`[[pairs.group]] ddr3_pair`（`DDR_DQS*`、`DDR_CK`）。U1 的差分对共 48 对（含低优先级的），全部成对出（J8、F）。`fan.toml [pairs] uncoupled = 1.67`：官方板按检查的量法，LP4X 每对 0.75–1.665、EVB1 0.73–2.62（`DESIGN.md` 第 8 节）。
- **常见错法**：
  - 有一对不在任何类里：退出 2，`[[pairs.class]]: N pair(s) of <ref> in no class (a pair is never a single line): …`。
  - 一对里一个高优先级、一个低优先级：退出 2，`pair …: … is a … ball, … a … one (fan.toml [bga.<ref>.low]): a pair is both or neither`。
  - 类的层和球能走的层没有交集：退出 2，`pair … : its balls may leave on …, its class … on …: no layer in common`。
  - 在 `fan.toml` 里声明差分对（`[[bga.<ref>.pair]]`）：退出 2，指到 `board.toml`。
  - 第 3 级挪了平面过孔后差分对拆开：差分对记录有 `moved`、`moved_count`，报告点名挪过的过孔（#263 之后挪出的过孔已不得站在高优先级单元留空的孔位上；[GUIDE-keys.md](GUIDE-keys.md#key-plane-move)）。

<a id="priority"></a>
## 8. 高优先级和低优先级

- **问题**：哪些球先解（高优先级：第 1 级的信号球、第 2 级的电源），哪些在器件和线带定了以后才解（低优先级，第 3 级）；没有网络的球怎么办。
- **判据**：
  - **规则**（推荐配置）：高优先级 = 存储接口 + 晶振 + 电源（地、大电源、小电源，连同它们的去耦器件）；其余全部低优先级。存储接口和晶振通了板子就能启动，电源一并算高优先级。电源的反馈线、取样线（例如 RK3568 的 `VDD_CPU_COM`）跟着它的电源，也算高优先级：不列进 `low`。
  - 在工具里：第 1、2 级合起来是“高优先级”，第 3 级是“低优先级”。电源不用写：地、大电源、小电源的球和去耦器件接到的球都在第 2 级（`data.power_level`），`low` 也不收它们。要写的只有信号球：存储接口（数据、地址、命令、控制、时钟、DQS，接器件的 ZQ、VREF 等）和晶振（时钟输入、输出）的球不列，其余每个信号球都列进 `[bga.<ref>.low]`。
  - 例外：别的接口要先解（对端器件很近、时序或等长要求严），由用户定，报告里写明理由。
  - 为什么分级：人工扇出也是先走要求最严的（用户 2026-12-12，#234）；三级的顺序是高优先级信号 → 电源和器件 → 低优先级信号（#243）。
  - 写法：没写的信号球都是高优先级。`[bga.<ref>.low]` 用 `nets`（网络名或通配）、`netclasses`（板子的网络类）、`balls`（球名）点名；只收信号球。一对差分对的两个球必须同级。
  - `unconnected`：没有网络的球。`"skip"`（缺省）= 不管；`"low"` = 每个当作一个低优先级球规划出路，不画。
- **依据去哪找**：`DESIGN.md` 第 1 节（范围：哪些接口在这块板上接了）、第 2.3 节（没用到的球）；原理图（哪些是存储接口、晶振）；`nets_<ref>.csv`；#234、#243。
- **谁定**：LLM 按上面的规则列名单；规则以外的例外归**用户**。带去：按接口的表（接口、网络数、球数、高 / 低、板上有没有对端器件、有没有时序或等长要求），和全按规则时第 1 级的模型规模（[拆分判断](GUIDE-keys.md#split)）。
- **写成什么**：

  ```toml
  [bga.U1]
  unconnected = "low"
  [bga.U1.low]                     # 存储接口、晶振以外的全部信号球（用户 2026-12-19）
  nets = ["CIF_*", "HDMI_TX_*"]
  netclasses = ["SLOW_IO"]
  balls = ["A3"]
  ```

- **RK3568 上是怎么定的**：版本 F 早于这条规则。高优先级 = 没列进 `low` 的信号球加电源：产物数的 119 个是 DDR 信号 71、小电源 41、只要过孔的球 5、`VDD_CPU_COM`、`DDR_VREFOUT`（按 `nets_u1.csv` 数；地和大电源的球不在这个数里）。低优先级 = 253 个网络（`[bga.U1.low] nets` 逐个列出）：没用到的接口的球，每个一个以引脚名命名的单引脚网络（用户定每个球都要引出球区，#99、#205，`DESIGN.md` 第 2.3 节）。`unconnected = "low"`，但已没有不带网络的球（全部起了名或列进 `unused`）。和规则不一致的两处：名单里有晶振的 `XIN24M`、`XOUT24M`（按规则应移出 `low`；晶振还没加到板上，`OPEN.md` #46）；`VDD_CPU_COM`（VDD_CPU 的反馈线，信号球）规则没有点到，F 把它放在高优先级。两处都是板子数据，下次整跑前带给用户。
- **常见错法**：
  - `low` 里的条目一个信号球也找不到、球名不存在、网络类不存在：退出 2，`finds no signal ball: …` / `… is no ball of …` / `… is no net class of …`。
  - 点了电源、地、小电源或只要过孔的球：退出 2，`… is a … ball, not a signal ball`。
  - 把晶振放进 `low`，或把存储接口以外的接口留在高优先级而没有用户的例外：违反规则。
  - 用旧写法 `unconnected = "plan"` 或线组的 `spare`：退出 2（`data.GONE`），指到新键。
  - 一对差分对拆在两级：退出 2，见第 7 节。

<a id="via-only"></a>
## 9. 只要过孔的球、不用的球

- **问题**：哪些信号球只要一个过孔、不要线头；哪些球完全不管。
- **判据**：
  - `[[bga.<ref>.via_only]]`：信号球的网络只接到一颗背面器件（第 5 节）的焊盘上，除此没有别的连接。必须是信号球。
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

- **RK3568 上是怎么定的**：U1 `via_only`：`PCIE30_RESREF`、`HDMI_TX_REXT`、`HDMI_TX_HPDIN`、`NPOR_U`（各接 R8、R9、C104、C105），`DDR_RZQ`（R3）；U2 `DDR_ZQ_A`、U3 `DDR_ZQ_B`（R1、R2）。`unused` = 11 个 ECC 球（M4、M5、M7、P1、P2、P4、P5、P7、R4、R5、R7）：用户 2026-12-08，两块官方板上都没有铜。
- **常见错法**：
  - `via_only` 点到不是信号球的球：退出 2，`via_only … names balls that are not signal balls: …`。
  - `unused` 列了有网络的球：拒绝。
  - 只要过孔的球没写 `via_only`：照普通信号出一段线头（`OPEN.md` #55 第 3 条，issue 153 之前）。

<a id="pins"></a>
## 10. 人工指定：钉住项、通道、预留、块

- **问题**：什么时候可以手工钉住一个球的层或孔位，什么时候写通道、预留、块。
- **判据**：`[[pin]]` 是唯一的人工干预，尽量少用；只在下面三种情况写，每条旁边必须写理由（出处、或量到的现象）：
  1. `DESIGN.md` 或厂商指南有一条模型里没有键的层规则（例：外两圈从焊盘层直出、第 3 圈起换内层，wiki BGA 扇出的 HDG p.152–153）；
  2. 某个球不钉时走法明显不对，且量得出来（例：穿过多少圈）；
  3. 一颗背面器件站在某个球的过孔上，逼得那个球换层。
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
  ```

  键：`bga`、`balls` 或 `nets`（可加 `rings`，1 = 最外圈）、`layer`、`site`（`NE` / `NW` / `SE` / `SW`）。

- **RK3568 上是怎么定的**：
  - U1 的 DDR 网络第 1、2 圈钉 L1，第 3–14 圈钉 L6（HDG p.152–153，#53、#59）。
  - U1 的 M15（`VDD_CPU_COM`）钉 L4：不钉时在 L1 上焊盘之间穿 11 圈（阶段 4 自查第 1 轮）；HDG p.153 第 3 圈起换内层。
  - U1 的 `DDR_VREFOUT`（P8）钉 L4：C26 站在 P8 的过孔上，P8 因此走 L4（`DESIGN.md` 第 8 节“扇出：背面件的摆法”）。
  - U2、U3 的 `DDR_VREFCA`、`DDR_VREFOUT` 钉 L6（背面 1 nF 加走线）。
  - 删掉过的：R20 的 `site = "SE"`（绕开 `OPEN.md` #69 的几何缺陷，#167 修好后删）。
  - 没有 `[[channel]]`：#52 的 16 条软通道由规划工具的走廊代替（`DESIGN.md` 第 8 节“扇出：L3 五路大电源的出路”）。
- **常见错法**：
  - 一个球被两条钉住项命中：退出 2，`ball … is pinned twice`。
  - 给平面网络球或只要过孔的球钉层：退出 2，`… only its site can be pinned`。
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

- **RK3568 上是怎么定的**：U1 写 `edge_vias`（wiki SoC实测 3b：0 / 1）、`track_gap`（4d：0.102）、`planes.GND`（3a：14 / 15 块、194 / 193 球；过孔 179 / 188，官方§8.5）、`ring1_blocked = [0, 0]`（wiki 没有这一口径：无出处；fan.toml 注释引的对照报告在仓库外的临时目录）。U2、U3 不写（颗粒的对照报告没有这些口径的数）。
- **常见错法**：键名错：退出 2，`takes boards, edge_vias, …`。把对照数当验收值：它们不是阈值。

<a id="settings"></a>
## 12. 设置块和权重

- **问题**：`[solve]`、`[caps]` 的参考键、`[[plane]] fill` 写什么；`[caps]` 其余的键和 `[cost]` 的权重写什么。
- **判据**：设置块整块照 [GUIDE.md 第 5 节](GUIDE.md#reference-settings)抄，标 `[按板子]` 的行按 [GUIDE-keys.md 第 2 节](GUIDE-keys.md#judge)判；新板子照 [GUIDE.md 第 5.1 节](GUIDE.md#new-board)（`limit = "seconds"`；没有大电源不写 `plan`；没有背面器件时 `plane_move` 不起作用）。#259 删掉的键不得写（[GUIDE-keys.md](GUIDE-keys.md#gone)）。`[caps]` 的板子数据见第 5 节。`[cost]` 的权重：**没有成文的取值判据**；RK3568 的值在 [GUIDE-keys.md 第 8 节](GUIDE-keys.md#board-values)，含义在 `data.py` 开头。
- **依据去哪找**：GUIDE.md 第 5 节、GUIDE-keys.md。
- **谁定**：LLM。新板子的 `[cost]` 照抄 RK3568 的值时在报告里写明“照 RK3568，未在本板验证”。
- **写成什么**：见 GUIDE.md 第 5 节。
- **RK3568 上是怎么定的**：版本 F 用 J8 的设置（只差 `limit = "nodes"`；里面 11 个键 #259 删了，在 68d79e3 上要去掉）；`[cost]` 的值 fan.toml 注释逐行写了出处（issue 167、169 的试解 K124、K126、K130；`ring_out` issue 211 第 4 轮；`cap_share` issue 229）。
- **常见错法**：见 GUIDE.md 第 6 节；键名写错：退出 2，`[solve] unknown key(s) [...]`；写了删掉的键：退出 2，`key(s) or value(s) of an old way, gone (issue 259; take them out): …`。

<a id="after"></a>
## 13. 第一次运行之后：按缺什么改数据

先按 [GUIDE.md 第 7 节](GUIDE.md)的顺序看结果，先排除设置的原因（GUIDE.md 第 6 节：没证明、撞时限、速率 0）。确认不是设置的问题后，按下表改**数据**。两轮没有进展就停下，带着数字找用户（PROC-3，GUIDE.md 第 6 节末段）；不得为了某几个球或器件放宽规则。

| 缺什么 | 在产物哪里看 | 先查的数据（节） | 什么时候找用户 |
|---|---|---|---|
| 高优先级球没出 | `assign` 的 `  left: …`；`fan_assign.txt` | 钉住项把它钉死在出不去的层或孔位（10）；线组的 `layers` / `sides` 太少（6、1）；规划后它没有孔位（`fan_plan.txt`，K350，3） | 要多给一层或一边（层用途、出边是板子事实） |
| 低优先级球没出 | `low-priority balls a / b (bound c, …)` | 上界没证明的先当设置问题；证明了还少：它是否该是低优先级（8）、是否该 `unused`（9） | 改名单、少引出球：都归用户 |
| 差分对拆开 | `  pair <名> (…): …`；差分对记录的 `fail`（有 `moved` 时是第 3 级挪了平面过孔） | 类的 `layers`（7）；线组的边（6）；钉住项只钉了一根（10） | 要改类的层或线宽 |
| 器件没摆上 | `capacitors.not` 的 `why`：`"site"` / `"room"` / `"ball"` / `"time"` | `"site"`：另一端是信号网络没写 `signal`、或在差分对 / 线组的网络上（5）；`"room"`：器件太大、间距（5）；`"ball"`：给球让路，见 `plane_move`；`"time"`：设置 | 器件挪到“靠近封装”、换封装、改间距：都归用户 |
| 小电源细段 | `fan_geom.txt` 的小电源一行；`small_line.thin` 的 `class` | A 类：几何一步的问题（应为空，不改数据）；B 类：分配就细，查 `layers` / `prefer`（3）、`join`（3） | 改 `must` 名单、档宽 |
| 大电源出路不够 | `plan` 退出 1、`fan_plan.txt`；产物 `power[].least` 低于 `neck`；`fanout.check` 的 `neck` | `exit`（3）；别的电源的走廊、钉住项（10） | 改出边或 `neck`：都归用户 |
| 有自己过孔的球不够（`assign` 退出 1） | 产物 `own_via.<网络>` 的 `short`、`lacking`；扇出检查的 `own_via` 项 | `own_via` 的数有没有出处（4）；`lacking` 的 `why`：`shares` / `tied` 多时看 `per_via`、`reach`、规划的预留（4、3） | 减少要求的数是偏离厂商：归用户（PROC-16） |
| 几何发现、DRC 硬错误 | `fan_geom.txt`；KiCad DRC（填充后） | 几何值是否在区内范围（2） | 规则例外归用户（RUL-5） |

RK3568 上的例子：颗粒的字节组只给一边时少出球，给两边（6）；M15 在 L1 上穿 11 圈，钉 L4（10）；7 颗器件没摆上时没有放宽规则，等工具（#252 的 `more_vias`、`one_more`）后 64 / 64（`OPEN.md` #81）。

<a id="checklist"></a>
## 清单

每项一行；“定了吗”在开始扇出前逐项填。

| 项 | 定了吗 | 写在哪 | 依据 |
|---|---|---|---|
| 哪几颗 BGA | | `[bga.<ref>]` | `DESIGN.md` 第 1 节 |
| 每颗的层 | | `[bga.<ref>] layers` | `DESIGN.md` 第 3 节 |
| 整颗限边（一般不写） | | `[bga.<ref>] sides` | `DESIGN.md` 第 5 节 |
| 规则区和区内值 | | `place.toml [rule_areas]`，重跑 `make_project` | 规格档；`DESIGN.md` 第 7 节（用户批） |
| 几何值（`wide`、`bone`、`tie`、`stub`、差分对、`space`） | | `[bga.<ref>]`、`[geometry]` | 官方板、厂商指南（wiki） |
| 地、电源网络 | | `board.toml [power]` | 原理图 |
| 大 / 小电源的划分 | | `[[bga.<ref>.supply]]` / `[[bga.<ref>.track]]` | 官方板、厂商指南（用户定） |
| 大电源出边 | | `[[bga.<ref>.supply]] exit` | 布局（用户定） |
| `neck`、`gap` | | `[[bga.<ref>.supply]]`（缺省 0.6 / 0.2） | 验收值（用户定） |
| 小电源档宽、层、并线 | | `[[bga.<ref>.track]]` | 官方板实测 |
| 必保的小电源 | | `[[bga.<ref>.track]] must` | 官方板（用户确认） |
| 规划过关、用户看过 | | `fan_plan.toml`（产物） | `plan` 退出 0；#204 |
| 每个电源、地网络有自己过孔的球数（按网络） | | `[[bga.<ref>.plane]]`、`[[bga.<ref>.track]]` 的 `own_via` | 厂商指南加仿真；比厂商少的用户定 |
| 平面网络的过孔怎么连 | | `[[bga.<ref>.plane]]` 的 `per_via`、`reach`、`mesh`、`link`、`thin`、`fill`；`[share]` | 厂商指南、官方板（wiki） |
| 背面器件清单 | | `[[bga.<ref>.cap]]` | 参考原理图；`DESIGN.md` 第 2.2 节 |
| 器件间距、外框 | | `[caps]` 的 `part_gap`、`body_gap` | 板厂能力（用户定） |
| 线组 | | `[[group]]` | `DESIGN.md` 第 2.3、3、5、6 节 |
| 差分对和类 | | `board.toml [pairs]`、`[[pairs.class]]` | 名字；线宽（用户定） |
| 差分对单独走的上限 | | `fan.toml [pairs]` | 官方板实测 |
| 低优先级名单 | | `[bga.<ref>.low]`、`unconnected` | 存储、晶振以外的信号球（用户 2026-12-19）；例外用户定 |
| 只要过孔的球 | | `[[bga.<ref>.via_only]]` | 原理图 |
| 不用的球 | | `[bga.<ref>] unused` | 官方板（用户定） |
| 钉住项（每条带理由） | | `[[pin]]` | `DESIGN.md`、厂商指南 |
| 官方板对照 | | `[reference.<ref>]` | wiki |
| 设置块 | | `[solve]`、`[caps]`、`[[plane]] fill` | GUIDE.md 第 5 节 |
| 权重 | | `[cost]` | RK3568 的值（无成文判据） |
