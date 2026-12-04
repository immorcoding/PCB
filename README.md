# PCB

让 AI agent 做硬件设计的一次实验：用 KiCad 10 画板子，原理图、布局、走线、丝印都由 agent（Claude）完成，人只负责定方向和审查。仓库里除了板子，更主要的是为此搭起来的三样东西：agent 用的工具、从纠正里长出来的规则、带出处的事实。

> **实验性项目。** 这些板子主要用来验证设计流程和工具，**都没有打样验证过**，可能有错误。不保证可用，使用后果自负。
>
> **Experimental.** These boards exist to test a design flow and its tools. None has been fabricated or verified; they may contain errors. No warranty of any kind; use at your own risk.

## 理念

**打造属于 agent 的交互环境和工具。**

人类工程师和 EDA 软件的交互是界面：用鼠标拉线，眼睛看板子，点一下 DRC 看报错，再回去改。agent 也需要同样的一圈交互，只是形式不同：它的手是脚本，眼睛是检查出来的数字和按需生成的局部图。

| 一圈交互 | 人类工程师（界面） | agent（脚本） |
|---|---|---|
| 动手 | 鼠标摆器件、拉线、画铜皮 | 写坐标和线序，调工具：成组拉线、扇出、摆位、铺铜 |
| 检查 | 点 DRC，看报错列表 | 跑 DRC 和各步的检查，读结果里的数字和坐标 |
| 看 | 缩放、切层、高亮网络 | 出草图、某一层、某一块的局部图，或直接读板文件里的坐标 |
| 改 | 拖动、删掉重画 | 改数据文件，重新生成 |

画成闭环是这样：

<p><img src="docs/img/readme/loop-human.svg" alt="人类工程师的闭环：想好意图，鼠标动一小步，当场看结果，不对就地改" width="880"></p>
<p><img src="docs/img/readme/loop-agent.svg" alt="agent 的闭环：意图写成数据，调工具做一小步，读检查结果，不对就改数据重新生成这一步" width="880"></p>
<p><img src="docs/img/readme/loop-auto.svg" alt="自动布局和自动布线：意图写成约束，把一批网络或一个区域交给黑盒，拿到这一批的结果后检查、手改，不满意就调参数重跑这一批；批越大代价越高" width="880"></p>

前两个闭环步子小，每一步都知道自己想要什么、做出来对不对，错了知道错在哪。第三个的差别不在“自动”两个字，而在一步交出去多大一批、这一批里面看不看得见。下面是我们的判断，来自几块板上的体会，不是普遍结论：

- **批小的时候，也只是能拉通。** 没有人会把整板一次交给自动布线，实际是一组网络、一个区域地交。批小时它通常能把线拉通、DRC 干净，但拉通不等于拉好：线形、成不成组、绕不绕远，仍然要看过再改。
- **规模越大，闭环的代价越高。** 交出去的一批越大，拿回来要检查的越多，出了问题越难说清是哪个约束、哪一步造成的；重跑一次，原来好的部分也会跟着变。找问题和返工的代价随规模涨得比线数快，到一定规模就不比一小步一小步做便宜了。
- **它的“优”是有条件的。** 自动工具优化的是它自己的代价函数（线长、过孔数、布通率），而且多半是一根一根、一处一处地求：先走的线占了位置，后走的只能绕，所以常常是局部最优，或者只在某类情形下最优（规则的总线、空旷的区域）。成组的整齐、回流路径、给后面的蛇形和铜皮留位置，这些它不知道。DRC 通过不等于合格：我们在四层板上用过自动布线：线都连上了，但审查时判为不整齐，之后返工了几轮。
- **意图很难写成约束。** “这个字节组走 L3、从芯片北边绕、线序照球的顺序”这类全局的安排，正是走线里最要紧的部分，却最难用间距、长度、层的权重表达出来。交不进去，就只能事后改。
- **对 agent 来说并不省事。** 调一次自动布线和调一次成组拉线的工具，成本差不多；但后者每一步的意图是 agent 自己写下的，出了错能对着意图查，前者只能对着结果猜。

我们自己的成组拉线、扇出这些工具不属于这一类，不能和常规的自动布线归在一起：

- **画线的工具不搜索。** 哪组线走哪层、线序、从哪边绕由 agent 定好写进数据，工具只是照着把几何算出来，同样的输入每次得到同样的结果。
- **留下来的只有求解器，而且解的是拓扑，不是走线。** 扇出的分配步是一个整数规划：在 agent 给定的层和约束里，定每个球用哪个过孔位、从哪条通道出去。它固定了随机种子，但有时限，到时限给的是“目前最好”的解，所以结果同样要检查。
- **外部自动布线器默认不用。** 最早的两块测试板上用过一个（仓库里还留着它的包装，四层板上现在还有 21 个整理过的自动布线网络），之后的规则是默认不用，只在当板试一小组时作为例外。

所以分法是：**全局的安排（拓扑、线序、分层）由 agent 定并写成数据，局部的几何由确定性的工具照着算。**

现成的 EDA 软件是给人的界面设计的；这个仓库在做的，是给 agent 补齐它那一套。除了交互，agent 还有两个人没有的问题：做过的事下一次会话就忘了，同一个错会犯第二遍。所以还有这几条做法：

- **板子是数据，不是图。** agent 写的是数据文件（器件、网络、坐标、线序），原理图和板文件由工具从数据生成，可以重复构建；agent 改的是数据，人审的是生成出来的板子。这是逐步做到的：最早的两块板还是每块板一套脚本，从 H743 板起数据和工具才分开。
- **能检查的都写成检查。** 每一步都出数字：规则是否生效、网表和手册对不对得上、去耦离电源球多远、等长差多少。agent 靠这些数字知道自己做得对不对，不靠“看起来没问题”。
- **被纠正一次，就记下来。** 人指出的问题不停留在对话里，而是变成规则或工具，下一次会话照着做。
- **事实和决定分开放。** 厂商手册怎么说是事实，我们决定怎么做是规则；规则链到它依据的事实，事实变了规则跟着改。

这样搭起来的是三样东西：

| | 是什么 | 怎么来的 | 在哪 |
|---|---|---|---|
| **工具** | 基座。从数据文件生成原理图、摆位、扇出、走线、铺铜，并逐步检查；大多数工具带基准测试，改了工具就整套重跑 | 板子上缺什么就开一张票补什么；在板上发现工具不对，回到工具里修，不在板子上绕过去 | [`Tools/KiCadDesignTools/`](Tools/KiCadDesignTools/README.md)，踩过的坑在 [`docs/tools.md`](docs/tools.md) |
| **规则（shape）** | 项目自己长出来的做法：流程、验收标准、约定。每条带来历和级别（探索中、暂定、已定） | 大多来自人的纠正和做废的板子；有证据支持就升级，被事实推翻就改 | [`docs/shape/`](docs/shape/) |
| **事实（wiki）** | 项目碰到过的外部事实：厂商指南、官方参考板的实测、板厂能力、KiCad 的实际行为，每条带出处 | 做板时查到、量到的；实施阶段只读，改动由人发起 | [`docs/wiki/`](docs/wiki/index.md) |

agent 每次会话从 [`CLAUDE.md`](CLAUDE.md) 进入，它指向上面三处。任务、决定和审查记录都在本仓库的 [issue](https://github.com/immorcoding/PCB/issues) 里，公开可查。

### 人和 agent 的分工

- **人**：定板子做什么，在决定关口上拍板，每个阶段结束时审查并批准。作者是 Altium 背景，所以交付的审查清单用 Altium 的说法解释 KiCad 的概念。
- **agent**：读手册取数、画原理图、布局、走线、写工具、互相复核。一个会话出决定，子任务照着做和查。
- 一块板分阶段做（方案、规则、原理图、草图、布局、铜皮、走线、收尾；顺序和每个阶段的完成标准在 [`docs/shape/process.md`](docs/shape/process.md)），每个阶段做完都停下来等人批准，不一口气做到底。

### 为什么需要强模型

在这个闭环里，计算是工具做的，模型提供的是意图和判断。工具越全，越显出这一点：能不能做成，卡在判断上，而判断正是强弱模型差得最多的地方。

- **意图要自己想出来。** 哪组线走哪层、器件围着哪块铜皮摆、扇出的过孔往哪边让，工具不会替你定。这是规划，要同时装着叠层、电源、线序、厂商要求好几样东西。
- **资料互相矛盾，要会读。** 厂商指南、参考原理图、官方板的实物常常对不上（同一路电源背面该放几颗电容，两份官方文件给的数不一样）。要能发现矛盾，分清哪个是依据，查不到的老实写“未核对”，而不是编一个看起来合理的数。
- **检查结果要会判。** DRC 报错是板子错了、规则写错了，还是工具有毛病？数字通过了，是真的对，还是检查没查到点上？这里最容易犯的错，是想办法让检查“过”，而不是弄清它为什么不过。
- **链条长，错会累积。** 一块板是几百步，每步都依赖前面的决定。前面一处想当然，后面全建在它上面。需要模型在很长的上下文里一直守着已经定下的约束。
- **工具本身是它造的。** 缺一个工具时，要有人把算法、接口、验收数字想清楚；这部分是整个项目里最吃能力的。

强模型也会犯上面这些错，我们的记录里有不少，所以才有每阶段的独立复核、人的审查和记下来的规则。区别在于犯的频率，以及被指出后能不能把一类问题改掉。

强模型贵，所以不是什么都让它做：它只出决定，照着做和复核交给次一档的模型，读手册取数、批量改动交给小模型（分工表在 [`CLAUDE.md`](CLAUDE.md)）。工具和规则攒得越多，需要强模型亲自上手的部分就越少，这也是搭这套环境的目的之一。

### 能力的界限

先把话说在前面，免得误会：

- **这套做法对模型有门槛。** 这个仓库现在的分工是：出决定的是 Claude Fable 5.2，照着做和复核的是 Claude Opus 5.5，取数和批量改动用小模型（分工表在 `CLAUDE.md`，型号见提交署名）。作者的判断是，要撑起上面那个反馈回路（自己定意图、读懂检查结果、在几百步里守住约束），至少要 Opus 5.5 这一档及之后的模型；更早或更小的模型，拿同样的工具和规则，大概率走不完一块板。这是使用中的体会，没有做过系统的对比测试。
- **工具和规则不能替代模型。** 它们是按这一档模型的能力搭的：假定使用者读得懂厂商手册、能自己规划、会怀疑检查结果。换成弱模型，工具照样能跑，但写进去的意图和对结果的判断没有保证。
- **不保证能复现。** 同样的模型、同样的仓库，换一个人来带，结果也可能不同：很多关口上的决定和纠正来自人的审查，规则是在这个过程里长出来的。
- **不便宜。** 一块板要很多次会话和大量 token。我们没有仔细量过，但目前的投入估计远高于一个熟练工程师手工画同一块板。这是在探索可行性，不是在证明划算。
- **没有实物验证。** 所有板子都没有打样，“做完”指的是通过了我们自己定的检查和人的审查，不等于板子能工作。

### 现在的状态

三块 STM32 板做完了（见下表）。正在做的是 RK3568 + DDR3 的核心块，用来验证这套工具能不能撑住 0.65 mm 间距的 636 球 BGA 和 DDR3，在分支 [`probe/rk3568-tools`](https://github.com/immorcoding/PCB/tree/probe/rk3568-tools) 上，进度见 [#110](https://github.com/immorcoding/PCB/issues/110)。

这条路还有很多没走通的地方：走线的整齐度离人工还有差距，没有一块板打过样，规则里还没有一条升到“已定”（现在 78 条：暂定 53，探索中 25）。做错的和没核对的也都留在仓库里（每块板的 `OPEN.md`、规则下面的 Signals）。

**In short:** an experiment in letting an AI agent do PCB design in KiCad while a human only steers and reviews. The aim is an interactive environment built for the agent: an engineer works with the EDA tool through its UI (draw, run DRC, look, fix); the agent does the same loop through scripts. Boards are data files; tools generate and check them; rules (`docs/shape/`) grow out of the human's corrections; facts from vendor documents and measurements (`docs/wiki/`) are kept apart from decisions, each with its source.

## 板子

| 目录 | 内容 | 层数 | 看点 |
|---|---|---|---|
| [`stm32f411_minsys/`](stm32f411_minsys/) | STM32F411 最小系统板，约 53.6 mm 长，双排针 | 2 | 工具链的第一块板 |
| [`steval_fcu001v2/`](steval_fcu001v2/) | 按 ST 评估板 STEVAL-FCU001V2（小四轴飞控）的原理图重新录入，自己画的 40 × 40 mm 板 | 4 | 整层地、电源层分块 |
| [`stm32h743_sdram/`](stm32h743_sdram/) | STM32H743 BGA（0.65 mm 间距）加 SDRAM | 6 | BGA 扇出、并行总线线序和分组等长、电源层按草图分块；布局和走线做法的范例 |

前两块板是每块板一套脚本。从 H743 板起，板子目录放的是数据（原理图页、`board.toml`、`place.toml`、`silk.toml`、走线描述等）和工具生成的 KiCad 文件，设计事实在板目录的 `DESIGN.md`（[`stm32h743_sdram/DESIGN.md`](stm32h743_sdram/DESIGN.md)）。新起的板（骨架在 `templates/skeleton/`）另有 `OPEN.md` 记未核对项和风险、`TOOLS.md` 记工具在这块板上的验证。

## 仓库结构

```
Tools/KiCadDesignTools/   设计工具：原理图生成、布局、总线走线、等长规划、铺铜、检查、构建入口
templates/                新板模板（common 通用、C-bga-065 用于 0.65 mm BGA、demo_board 工具链试验件）
docs/design-rules.md      设计规则的数值，以及和 Altium 规则的对照
docs/rule-profiles/       三套规格档：A 通用、B 0.8 mm BGA、C 0.65 mm 及以下 BGA
docs/shape/               规则（项目长出来的做法）：推进流程、规则与原理图、布局、电源与铜皮、走线、收尾
docs/wiki/                事实：厂商指南、官方参考板、板厂能力、KiCad 实测行为，按主题一页
docs/tools.md             KiCad / pcbnew 踩过的坑
```

工具的完整索引见 [`Tools/KiCadDesignTools/README.md`](Tools/KiCadDesignTools/README.md)。

## 使用

需要 KiCad 10（用它自带的 Python，里面有 `pcbnew` 模块）。下面假设 KiCad 装在 `D:\KiCad`，装在别处时设环境变量 `KICAD_BIN` 指向它的 `bin` 目录。命令都在仓库根目录下运行：

```powershell
# 构建一块板的某一步（--dry-run 只打印要执行的命令）
D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.build stm32h743_sdram <步骤> [--dry-run]

# 新建一块板（骨架：只有文件结构和必填项；加 --from templates/demo_board 复制整块演示板）
D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.build init <名字>

# 改了工具或规则文件后，跑全部基准测试
D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.regress
```

DRC、铺铜、渲染这类重活由构建入口排队，一次只跑一个、限四个核、低优先级。建议不要绕过构建入口直接并行调用 `kicad-cli`。

## 欢迎提想法

这个项目想探索的问题比这几块板子大：agent 做硬件设计，需要什么样的交互环境和工具。有想法欢迎[开一个 issue](https://github.com/immorcoding/PCB/issues/new)，中文英文都可以。特别想听到的：

- 你做板子时依赖、但这里没有的检查或做法；
- 规则（`docs/shape/`）或事实（`docs/wiki/`）里写错的、和你的经验不符的地方，最好带出处；
- 你自己让 agent 做硬件或别的工程设计的经验：哪些可行，哪些不行；
- 对审查方式的看法：人应该在哪些地方把关，哪些可以放手。

指出错误和泼冷水同样欢迎。

Ideas, corrections and scepticism are welcome: please open an issue, in Chinese or English.

## 协议 / License

Copyright © 2026 Immor

本仓库的原创内容（原理图、PCB、构建脚本、工具代码、文档）采用 [知识共享 署名-非商业性使用-相同方式共享 4.0 国际](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans)（CC BY-NC-SA 4.0）协议，全文见 [LICENSE](LICENSE)：

- 可以学习、复制、修改，但必须**署名**并注明来源链接；
- **不得用于商业目的**（包括销售板子或成品，或把设计用在商业产品里）；
- 修改后再发布的作品必须使用**相同协议**。

如需商用授权，请先联系作者。

Original content in this repository (schematics, PCB layouts, build scripts, tool code and documentation) is licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). See [LICENSE](LICENSE). For commercial use, contact the author first.

### 例外 / Exceptions

以下第三方内容**不在**上述协议范围内，版权归原作者，按原作者的条款使用：

- `steval_fcu001v2/ref/` 下的 PDF：STMicroelectronics 的文档；
- `steval_fcu001v2/` 的电路（原理图、位号、BOM）：根据 ST 公开的 STEVAL-FCU001V2 资料重新录入，原设计受 ST 的许可条款约束。本仓库只对自己画的 PCB 布局和工具代码授权。

Third-party material listed above is excluded and remains under its owners' terms.
