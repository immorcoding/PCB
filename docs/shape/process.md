# 推进流程

一块板子按什么顺序做、每一步怎样算做完、什么时候停下来回退、怎么交给用户审查，以及工具和构建怎么管。

依据里说的"六层废弃板"是 2026-11 中止的 RK3568 + LPDDR4X 板，留档在分支 `integration-rk3568`（不合并）；"双层板""四层板"是 `stm32f411_minsys/` 和 `steval_fcu001v2/`。

Next id: PROC-21

## Pillars

- 上游的问题回到上游改，不在下游补。
- 每一步的"做完"都能用数字说清。
- 反馈回路要快：等一小时才知道结果的做法本身就是问题。
- Claude 画，用户审；用户看不到的东西等于没做。
- 规则跟着事实走：shape 顺应事实，不歪曲事实。

## Titles

- [stages](process.stages.md): 阶段顺序、完成标准和回退。
- [review](process.review.md): 和用户的交接：审查、报告、提交。
- [tooling](process.tooling.md): 指标、工具选型和构建速度。
- [facts](process.facts.md): 资料和事实：按什么先后取、记在哪里、谁能改。
