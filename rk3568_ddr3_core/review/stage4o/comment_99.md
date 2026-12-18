## 阶段 4 在板子上重跑：版本 F（工具 8a7fce1）

- **F**：工具是 `integration/fanout-tools` 的 `8a7fce1`（合进板子分支的提交 `c838eaf`）；`core/fan.toml` 用验证过的试解 J8 的设置（`c5dc52e`，和 J8 的文件解析出来相同，工具读进来的问题也相同）。从画之前的板子（`d72e924`，和 J8 用的板子逐字节相同）开始，重导 `bga_dump`，再依次跑分配、几何、画板、重铺 + DRC、扇出检查。**板子分支现在是 F**（标签 `stage4-verF`）。
- **注意：`core/fan_plan.toml` 不是规划工具直接写出的文件。** 它是规划工具的产物**手工删掉了 14 个预留孔位**（93 → 79），和 J8 一样（issue 252 的分析，K349：这 14 个空着的预留孔位单独拿掉、一起拿掉都不降低本路电源按球算的宽度）。规划工具现在还写不出这个文件（#261）；#261 做完后用工具写出的文件重跑版本 F。删掉的孔位列在文件开头和 `OPEN.md` #84。

跑之前核对了输入：工具读进来的整个问题和 J8 的相同（sha256 `6ff942ae…`）。跑完后的产物和 J8 的比（不计时间）：几何产物相同；分配产物只差 20 个窗口的秒数。

材料在 `rk3568_ddr3_core/review/stage4o/`（分支 `probe/rk3568-tools`）。图是 `views.layer_view` 出的，坐标是板子的局部 mm（1 mm 网格）。L2 / L5 只有过孔（阶段 5 才铺铜），没出图。

### 图

SoC（U1）L1
![u1_L1](https://raw.githubusercontent.com/immorcoding/PCB/444b874867f27a73720e993eae8e637cd5264a78/rk3568_ddr3_core/review/stage4o/views/u1_L1.png)

SoC（U1）L3
![u1_L3](https://raw.githubusercontent.com/immorcoding/PCB/444b874867f27a73720e993eae8e637cd5264a78/rk3568_ddr3_core/review/stage4o/views/u1_L3.png)

SoC（U1）L4
![u1_L4](https://raw.githubusercontent.com/immorcoding/PCB/444b874867f27a73720e993eae8e637cd5264a78/rk3568_ddr3_core/review/stage4o/views/u1_L4.png)

SoC（U1）L6
![u1_L6](https://raw.githubusercontent.com/immorcoding/PCB/444b874867f27a73720e993eae8e637cd5264a78/rk3568_ddr3_core/review/stage4o/views/u1_L6.png)

颗粒 A（U2）L1
![u2_L1](https://raw.githubusercontent.com/immorcoding/PCB/444b874867f27a73720e993eae8e637cd5264a78/rk3568_ddr3_core/review/stage4o/views/u2_L1.png)

颗粒 A（U2）L3
![u2_L3](https://raw.githubusercontent.com/immorcoding/PCB/444b874867f27a73720e993eae8e637cd5264a78/rk3568_ddr3_core/review/stage4o/views/u2_L3.png)

颗粒 A（U2）L4
![u2_L4](https://raw.githubusercontent.com/immorcoding/PCB/444b874867f27a73720e993eae8e637cd5264a78/rk3568_ddr3_core/review/stage4o/views/u2_L4.png)

颗粒 A（U2）L6
![u2_L6](https://raw.githubusercontent.com/immorcoding/PCB/444b874867f27a73720e993eae8e637cd5264a78/rk3568_ddr3_core/review/stage4o/views/u2_L6.png)

颗粒 B（U3）L1
![u3_L1](https://raw.githubusercontent.com/immorcoding/PCB/444b874867f27a73720e993eae8e637cd5264a78/rk3568_ddr3_core/review/stage4o/views/u3_L1.png)

颗粒 B（U3）L3
![u3_L3](https://raw.githubusercontent.com/immorcoding/PCB/444b874867f27a73720e993eae8e637cd5264a78/rk3568_ddr3_core/review/stage4o/views/u3_L3.png)

颗粒 B（U3）L4
![u3_L4](https://raw.githubusercontent.com/immorcoding/PCB/444b874867f27a73720e993eae8e637cd5264a78/rk3568_ddr3_core/review/stage4o/views/u3_L4.png)

颗粒 B（U3）L6
![u3_L6](https://raw.githubusercontent.com/immorcoding/PCB/444b874867f27a73720e993eae8e637cd5264a78/rk3568_ddr3_core/review/stage4o/views/u3_L6.png)

### 计数（除 DRC 和用时外都和 J8 相同）

| 项 | F |
|---|---|
| SoC 真实球出线 | 119 / 119（上界 119） |
| 成对出的差分对 | 48 / 48 |
| 低优先级球（没用到的单引脚网络）出线 | 253 / 253（上界已证） |
| 背面件摆上 | 64 / 64 |
| 颗粒 U2 / U3 出线 | 52 / 52、52 / 52 |
| 小电源球区内 0.2 mm 及以上的长度 | 窗口之前 73.2% → 几何之后 94.0% |
| GND 过孔（补孔前 → 补孔后） | 136 → 181（手册每 1.5 球一个是 140，官方板 179 / 188） |
| 几何自查 | 三颗都 0 处 |
| 画板 | 背面件 64 个、3138 段线、572 个过孔、6 块垫块铺铜 |
| DRC（先重铺） | 759 条：`silk_over_copper` 168、`silk_overlap` 199、`skew_out_of_range` 3、`track_dangling` 199、`via_dangling` 190；没有别的类；未连接 309（J8 是 768 / 310，因为它的 DRC 没重铺；把 J8 画好的板子复制一份同样重铺后也是 759 / 309） |
| 扇出检查 | U2、U3 成立；U1 不成立 1 处：`[pad_block]` VDD_LOGIC 在 L6 的垫块是 2 块（#248，`OPEN.md` #85） |
| 分配用时 | 8384 s（2 小时 19 分；J8 7895 s） |

完整的表在 `counts.md`；每路 SoC 电源一行的表（球、补孔前后的过孔、画了什么铜、只规划没画的、最窄线宽、0.2 及以上的占比、上面的背面件、剩下的孔位）在 `supply_table.md`。

### 看着不对或没做完的

1. **`core/fan_plan.toml` 是手改过的**（见上面），#261 之后要重跑。
2. VDD_LOGIC 的 L6 垫块分成两块，扇出检查报 1 处（#248）。
3. 有两次求解是被时间保险截止的（`low` 类，372.3 s、375.6 s，名义时限 60 s）。工具说这样的一次“不一定能重复”；这次和 J8 的结果相同，但机器更忙时这里可能不同。
4. 几个小电源最窄画到 0.09（MIPI_AVDD_0V9、VCC3V3_PMU、VCCA1V8_IMAGE、VCCA_1V8），全部画线里 0.2 及以上占 72–92%；其余小电源 97–100%（`supply_table.md`）。
5. DRC 的 `skew_out_of_range` 3 条（还没走线）、两类 dangling（线头和过孔还没接东西，KiCad 每类最多列 199）、丝印两类，都在预期里；没有硬错误类。
6. 背面件的外框还是补丁做的（`OPEN.md` #83，`d72e924` 的板子带着它，这次没跑 `make_project`）。
7. 构建入口没有阶段 4 的步骤（没有导出、分配、几何；`route` 一步因为本板没有走线组和铜皮草图而拒绝），这次和版本 E 一样经 `core.heavy` 的脚本跑，脚本在 `review/stage4o/scripts/`。
