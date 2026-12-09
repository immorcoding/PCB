# 走线 · high-speed

高速接口的线：差分对、线距和包地、参考面和换层回流。 索引：[routing.md](routing.md)。

数值不写在这里：接口的起点值在接口档（DDR3 是 [if-ddr3.md](../rule-profiles/if-ddr3.md)），每块板的值在它的 `DESIGN.md`。

## Rules

- **RTE-16** · exploring · 差分对：P、N 走同一层，过孔数相同，过孔并排对称；对内偏差的目标和上限写在 `DESIGN.md`；对内补偿放在失配产生的那一端（从芯片一侧规则区内的展开段排起，排不下的顺着伸到规则区外的直线段），不放在对端；补偿用圆角矩形的小耳朵，画在短的那根上、向外凸，高度上限和腿间距写在接口档；整对一起绕沿用 RTE-7 的圆弧蛇形；KiCad 的间隙规则不写上限，并行段间隙恒定由工具查。 _Why:_ 瑞芯微要求 DQS、CLK 对内 < 12 mil，而 RK3568 字节 2 的 DQS 对在封装里就差 13.4 mil，必须在板上补；TI 要求补偿靠近失配端；ST 的“对内不许补”在这里做不到。 _Source:_ [DDR3 走线](../wiki/ddr3-routing.md) 的差分对一节、[差分对](../wiki/diff-pair.md)、[高速规则票](https://github.com/immorcoding/PCB/issues/43)、[差分对原型票](https://github.com/immorcoding/PCB/issues/37)、[差分对工具票](https://github.com/immorcoding/PCB/issues/36)
- **RTE-17** · exploring · 线距和包地照芯片厂的要求做：倍数按边到边算；BGA 规则区内豁免，每根线的收窄段长度列出；蛇形的腿间距用同一套倍数；间距用 KiCad 网络类之间的间距规则判，蛇形腿距由工具的参数保证。厂商要求表层包地的线（瑞芯微：DQS、CLK 全程包地，DQ / DM 走 G-S-S-G，地线按间隔打地过孔）默认照做，不拿“地不走线”或“线带要紧凑”否掉。 _Why:_ 各家的线距写法差一个线宽（中心距或边到边、按线宽或按介质厚度），不写明口径就没法判；我第一次的建议把包地推给原型去定做不做，用户纠正：以公开资料为准。 _Source:_ [DDR3 走线](../wiki/ddr3-routing.md) 的线距、包地两节、[高速规则票](https://github.com/immorcoding/PCB/issues/43)
- **RTE-18** · exploring · 有阻抗要求的线，最近的参考面是整层地，定叠层时写明每个信号层参考哪一层；不以分块的电源层为参考（电源层照 PWR-8 分块）。换层时信号过孔旁配地过孔，距离上限写在 `DESIGN.md`，一个地过孔可以被几个信号过孔共用，球区内旁边有地球的过孔就算数，放不下的逐处列给用户。球区外，高速线的换层过孔排开到避让圈之间留铜，线不跨、不沿着参考层上的槽走，跨了算不通过；球区内不查。线离参考面边缘的距离写在 `DESIGN.md`。 _Why:_ 瑞芯微对 DDR 的参考面、跨分割、离参考面边缘和换层地过孔都有要求，各文件给的数不全一致；RTE-5 的“槽不设上限”是 H743 板（SDRAM）上定的，规格档 C 写明更高速的接口另定。 _Source:_ [DDR3 走线](../wiki/ddr3-routing.md) 的参考面、换层和过孔一节、[高速规则票](https://github.com/immorcoding/PCB/issues/43)
- **RTE-21** · exploring · BGA 球区的地过孔分两批。必要的在扇出时打：每个地球按 `per_via` 接到孔，2×2 地球块的中心有孔。补充的等线和铜皮都走完以后，和缝合孔同一步补（FIN-4 的“地过孔”一步）；扇出阶段只报还能补多少，不画到板上。 _Why:_ 用户 2026-12-07 定（[issue 187](https://github.com/immorcoding/PCB/issues/187)）：扇出时全打会占掉后面电源铜皮和出线调整的位置；块中心是球正下方的回流孔，官方两块 RK3568 板 18 处里都有 14 处，留到最后多半已被占掉。

## Signals

- 2026-11-27 · cite · RTE-16 · [差分对原型票](https://github.com/immorcoding/PCB/issues/37)和[差分对工具票](https://github.com/immorcoding/PCB/issues/36)把规则里留给工具定的两处定了：补偿是圆角矩形小耳朵（上限 0.20 mm、腿间 3W），间隙规则不写上限；补偿的位置从“出规则区后的第一段直线”改成“从规则区内的展开段排起”（官方板两种位置都有）。规则正文已照改。都只有原型图，没有过 DRC、没有在板上走过。
- 2026-11-27 · correction · RTE-16 · 主会话把整对蛇形改成标准圆弧时，顺手把已定的小耳朵也改成了没有平顶的纯圆弧，没有问用户；小耳朵腿之间也没留 3W（只有约 0.22 mm）。用户看图指出，两处都改回。
- 2026-11-27 · cite · RTE-17 · [包地原型票](https://github.com/immorcoding/PCB/issues/47)定了画法：默认宽地线（对内 0.30、隔地 0.70、地铜 0.40 放 0.4 / 0.2 过孔，过孔间隔 ≤ 2.54 mm），地铜优先由铺铜形成，到不了的地方画同宽的地线；一个字节组的线带宽 7.51 mm（不包地 4.56）。数值在接口档。蛇形处的间隙没有定。
- 2026-11-27 · correction · RTE-17 · 同一张票上我两次把用户的话写过头：先写成“地不手画”（用户：只是尽量用覆铜，和电源区用铜皮一个意思），再写成“窄地线可以自选”（用户：优先宽地线，写进 SPEC，要换窄地线先修订 SPEC）。
- 2026-11-28 · cite · RTE-18 · [#53](https://github.com/immorcoding/PCB/issues/53)：“球区外换层过孔排开到避让圈之间留铜”这次定成了具体的阵型（排法 D：每排最多 2 个、排距 0.70 mm、回流地过孔 0.60 mm；数值在接口档）。
- 2026-11-28 · cite · RTE-18 · [#55](https://github.com/immorcoding/PCB/issues/55)：换层地过孔的 0.635 mm 写成了分叉过孔位分配的硬约束：每个信号过孔 0.635 mm 内至少一个地过孔，做不到算失败。
- 2026-11-28 · cite · RTE-18 · [#59](https://github.com/immorcoding/PCB/issues/59)：换层地过孔 0.635 mm 用到了分叉过孔上，并决定了默认摆法的格距（排内中心距 1.00 mm，不是 0.80）。
- 2026-11-30 · cite · RTE-19 · 长度口径做成了一个共用函数 `core/netlength.py`（封装内引线一比一、过孔按跨过的层、焊盘内折线按 KiCad 的折法），走线、规划、`len_rules` 都用它；夹具上 7 根网络和 KiCad DRC 一致到 0.0001 mm（[issue 69](https://github.com/immorcoding/PCB/issues/69)）。
- 2026-12-01 · contradiction · RTE-19 · [issue 81](https://github.com/immorcoding/PCB/issues/81)：“公用长度函数和 DRC 一致到 0.0001 mm”原先只对大圆弧成立；耳朵的小圆弧（半径约 0.09 mm）上 KiCad 把圆心吸附到网格，一条带五个耳朵的线差到 0.0002 mm。`core/netlength` 已照 KiCad 的圆心算法算（`docs/tools.md` K65），新夹具和 H743 板共 470 段圆弧逐段相等。
- 2026-11-30 · contradiction · RTE-16 · [差分对工具票](https://github.com/immorcoding/PCB/issues/36)定的“间隙规则按层各写一条”做不到：KiCad 10.0.8 命令行 DRC 里，限定到单层的 `diff_pair_gap` 规则不报任何违规（`docs/tools.md` K61）。`len_rules` 改成写一条取各层最小间隙、不设上限的规则，每层自己的间隙由差分对工具查（[issue 81](https://github.com/immorcoding/PCB/issues/81)、[issue 82](https://github.com/immorcoding/PCB/issues/82)）。
- 2026-12-01 · cite · RTE-16 · [issue 81](https://github.com/immorcoding/PCB/issues/81)：每层的标称间隙只由 `busroute.pair_check` 判（KiCad 不报，K61）；容差 0.0005 mm，不计入的段是耳朵、规则区内的段、接到本对过孔的段，这两处是工具自己的取值。
- 2026-12-02 · friction · RTE-16 · [issue 75](https://github.com/immorcoding/PCB/issues/75)：扇出只保证差分对同层、同边出；线头相邻和过孔对称只报不保证（RK3568 情形 4：49 对里 44 对相邻）。
- 2026-12-07 · cite · RTE-21 · [issue 187](https://github.com/immorcoding/PCB/issues/187)：副本上全补是 178 → 223 个（官方 179 / 188），只补块中心是 `fill = 9`（178 → 187，块中心 2 → 11 / 18）；靠后那一步的工具（对着板上全部真实的线和铜皮判断）还没有。
- 2026-12-08 · friction · RTE-21 · [issue 213](https://github.com/immorcoding/PCB/issues/213)：大电源“至少一条 0.6 mm 通路”只做事后报告时，求解器挪一个过孔就坏（VDD_LOGIC 0.37）；做成约束（`[solve] pinch`）后五路都保住，代价是背面器件 58 → 56。按用户定的次序（大电源通路在背面器件之前）取了约束。
- 2026-12-08 · friction · RTE-21 · [issue 211](https://github.com/immorcoding/PCB/issues/211)：小电源通道在分配之前先定：全部都定时 ≥ 0.2 mm 的长度到 95 %（官方 87 %），但背面器件只剩 39 / 63、丢要出线的球、大电源通路 0.37；只定必保的 8 个球时必保 95 %，丢 1 个球、少 2 颗器件。先定的通道对通路约束不可见，凡是先钉过孔的步骤都要过 `pinch`（K245）。通道、背面器件、大电源通路抢同一批孔位，要一次规划（issue 204）。
- 2026-12-08 · friction · RTE-21 · [issue 206](https://github.com/immorcoding/PCB/issues/206)：空球位上打孔和通路约束还不能一起用（打开后五路通路全是 0.37，自查 42 处）；板上这一版没有用。
