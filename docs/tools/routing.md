# 已知的坑：走线、等长和差分对

什么时候读这页：用 busroute 走线、补蛇形、写等长规则、查差分对时。

编号总表在 [docs/tools.md](../tools.md)。条目从原来的 `docs/tools.md` 照搬，编号不变；模块名省略前缀 `Tools.KiCadDesignTools.`。

- **K15 只接了一层的过孔不计入网络长度**（过孔高度按实际换层算），但 `via_count` 照样数它。
- **K40 `busroute` 不在平面层上画线**（2026-11-23 起）：板文件层表里类型是 `power` 的铜层（层表由 `project.make_project` 按 `board.toml` 的 `[layers]` 写；H743 板 L2、L5）算平面层，走线描述里有线放在这些层上直接报错（`RouteError`）；其余铜层都能走线（H743 板 L1、L3、L4、L6）。
- **K41 `busroute` 在规则区内默认把线宽改成 0.09**：电源类的狗骨线、背面短线要保留给定线宽，在走线描述里写 `PROFILE = {"area_free_classes": ["PWR"]}`（规则文件 `bga_width_inside` 本来就不管 PWR 类）。
- **K46 RTE-7 的"半径 0.25"和数据线"腿中心距 0.3"不能同时成立**：弯顶、弯底是半圆，RTE-2 的 0.858·p 也是按半圆（半径 = p / 2）算的。`routing/busroute/tune.py` 取半径 = 腿间距 / 2（数据 0.15，时钟 0.5 时 0.25），`TUNING` 的 `radius` 只当上限，腿间距大于 2 × radius 报错。
- **K47 腿间距 0.5（半径 0.25）时摆幅 0.5–0.605 画不出**：腿长 a − 2r 落在 0 和 0.105 mm 之间，短于 `min_segment`（0.1 整在斜线上会被 DRC 量成 0.0999999）。`tune.py` 跳过这些高度，改用少一个弯、高一点的块（基准板上 3 个 0.5014 改成 2 个 0.6985）。
- **K48 `Bundle.slot(free=…)` 让位的折线要离下一个拐角够远**：外侧的线在 s1 之后再走 dV 加嵌套量才折回，离拐角近时报 `runs backwards` 或短于 0.1 的线段（蛇形基准板第一次 s1 离拐角约 0.6 mm 就报了）；折回段和拐角挤在 2 mm 内时 `analysis.track_shape` 报 crowded。
- **K49 蛇形和线束的线距**（2026-11-22，H743 板停点 6）：线束里 0.25 mm 线距的两根线边到边 0.148 mm，低于 `TUNING` 的 `clr` 0.19。`tune.py` 以前因此拒绝任何紧挨邻线的补线位置（弯朝另一侧也不行）；现在某个采样点离别的网络不比同一位置的原直线更近时不按 `clr` 查，所以弯这一侧仍要让出 `clr`（`Bundle.slot(free=…)` / `widen`），背面的邻线可以留在原线距。`tune.py` 不画规则区里的蛇形（`area_gap` 对区内一律不过）；线束里一根线的 jog 离前一个拐角不到 2 mm 时 `analysis.track_shape` 报 crowded（圆弧不算折弯）。
- **K52 蛇形组先建、别的组后建时，蛇形看不到后建的铜**：SDRAM 组在剥光的板上先建，电源组和各局部组后建；不给 `TUNE_OBSTACLES`，蛇形会画到它们的线上（DRC 才发现）。驱动的 `route` 一步先把板子拷一份、去掉 SDRAM 组自己的铜（`[route] obstacles_group`，`out/<route>/obstacles.kicad_pcb`），SDRAM 组的蛇形就避开随后才重建的组。迭代时在带全部组的板子副本上（先 `core.boardtext <板目录> strip <副本> sdram`）用 `SDRAM_BOARD=<副本>` 跑 `routing.busroute.build ... --fast`，看到的空间和真板一样。
- **K54 差分对间隙检查把平行而不相邻的两段也当成耦合段**：`ETH_TX_P` 绕 RJ45 2 脚的 45° 小段和 `ETH_TX_N` 进 2 脚的 45° 斜线在投影上重叠 0.35 mm、相距 1.66 mm，报 `diff_pair_gap_out_of_range`（最大 0.8）。让两段的投影不重叠即可。
- **K56 `busroute` 的快速检查读封装里的禁布区，也把同号的第二个焊盘当障碍**（2026-11-22 起；以前 RJ45 的屏蔽片只认一个、`Shield-board contact area` 不读）。封装里的禁布区在发现里叫 `位号:区名`。
- **K57 基准板拷真板的 `.kicad_dru` 时要清掉 `rules.len_rules` 的生成段**（2026-11-23）：生成段的窗口是按真板量出的长度算的（`sdram_addr_window` 按真板 SDCLK 39.34 mm 卡 `FMC_A*` ≥ 19.34），基准板上同名的网络落在窗口外，busroute 基准的蛇形各例因此报 `length_out_of_range: 1`（`FMC_A3`）。`tests/busroute/check.py` 的 `bench_dru()` 和 `rules.fixture` 的静态阶段都只留手写规则、生成段置空；基准要窗口就自己写。
- **K58 蛇形块的弯数由补线位置的长度决定，要的量不到 n 个最矮的弯时会少画弯**（2026-11-24，H743 板 50 mil 等长）：`tune.py` 取“摆幅不低于 amp、正好补够”的最多弯数，要补 1.18 mm 时画一个 0.72 高的弯而不是两个 0.5 的（两个 0.5 的补 1.485）。规划里写了 n 个弯而量不够时，补线位置加 `humps=n`（`job.slot(..., humps=n)` / `Bundle.slot(..., humps=n)`，只用于单侧）：正好 n 个弯，摆幅按要补的量算、不低于 amp；不低于 amp 也多补时照画，多补多少记一条 NOTE（这根线会比目标长，DRC 的 skew 规则仍是判据）。基准 `tests/busroute/check.py` 的 humps 一例。
- **K59 `analysis.track_shape` 把同一直线上的两段（线宽变化处，规则区边外 0.3 mm）当成拐角**（2026-11-24 修正）：蛇形的第一个圆弧离线宽变化处不到 0.35 mm 时报 `sharp`。现在同向的两段不算拐角，基准 `tests/track_shape/check.py` 的 E 例。
- **K60 `analysis.track_shape` 以前遇到圆弧就断开走线**：拐点后 0.1 mm 接同向圆弧的地方报 0 处（RTE-8 的信号）。现在跟着圆弧走；四层板（有圆弧）只多一行 `arc-joint: 0`，其余各项不变，两块没有圆弧的板输出逐字相同（2026-11-22 对比）。
- **K95 线束的线距检查以前不算 `widen`，按腿上写的 `gaps` 判**（2026-12-04，issue 150，读代码得出、`tests/busroute` 的 `bench_midleg` 核对）：`Bundle` 加进总线时的 `PitchError` 检查用的是各腿 `gaps` 给出的固定中心距，`widen` 让开的量不算，所以“这条腿的间距写小、在合入处 `widen` 让开”的写法（issue 150 定的直腿中间合入）一律报间距不够。现在沿腿每 0.1 mm 取在场的相邻两根，按那一处的中心距（含 `widen`）判，规则区查找的位置仍按 `gaps` 的横向位置（和以前一样）。`widen` 只会拉大间距，所以已有走线文件的结果不变。
- **K96 有线在直腿中间进出的线束，线带行（`band_metrics`）的数没有意义**（2026-12-04，issue 150，`bench_midleg` 实测）：线带行按线束首尾两根网络在这一层的整条线算，首线只在后半段在场（还带着它从别处合入的那段）时，线距波动、宽度一致性、面积比都被拉大：夹具的 `main` 线带线距波动 5.941、宽度中位 1.900。线带行只列出（RTE-20 试行），这种线束看图，不看这几个数。
- **K103 `rules.len_rules` 按 DRC 报告的未连接列表判“没走完”，列表数满 499 条后没列进去的网络被当成走完了**（2026-12-04，issue 158，RK3568 核心板阶段 4 `OPEN.md` #63；`tests/len_rules` 实测）：只有扇出线头的板上，DRC 报告列满 499 条未连接（K24），`DDR_DQS0_P` / `_N`、`DDR_DQS1_P` / `_N` 不在里面，于是按线头长度给 `ddr3_lane0`、`ddr3_lane1` 写了长度窗口（基准 16.8662、18.0363 mm）（2、3 组在列表里，照常不写）。报告按网络编号列未连接，网络编号是 KiCad 读文件时按焊盘出现的先后给的，而存盘时封装按 uuid（随机）排序，所以哪些网络被截掉每次存盘都可能不同：夹具要把 626 条未连接的那颗封装挪到文件最前面才能稳定复现。现在 `unrouted_nets` 用 pcbnew 读存盘的板子（含已存的填充），一根网络的焊盘、线、弧、过孔不全在第一个元素连着的那片铜里就算没走完，和 ratsnest、DRC 的未连接项同一个来源，没有条数上限；`len_rules` 也不再为此跑一次 DRC。核心板上四个字节组都写“has unconnected ends”，不写窗口。
