# finishing: finish, pour, stitch, silk, teardrops, silk_refs (the finish step)

什么时候读这页：running the finish step (fiducials, inner ground pours, stitching vias, silkscreen, teardrops, final
DRC), or one of its sub-steps alone.

The rules: [docs/shape/finishing.md](../../../docs/shape/finishing.md) (FIN-1 .. FIN-4).

**收尾一步**（驱动 `finish`）：`route` 之后，可重复：剥掉上次收尾写的东西 → 光学定位点 → 内层铺地和禁止铺铜区 → 窄铜和小碎片加禁止铺铜区（最多两轮）→ 缝合地过孔两轮 → 没处放过孔的内层碎片加禁止铺铜区 → 铜皮报告 → 丝印 → 泪滴 → 带原理图一致性的 DRC、金丝雀、渲染图；H743 板上约 500 s。

- `FINISH_BOARD=<副本>` 在副本上跑：副本目录里要有同名的 `.kicad_pro`、`.kicad_dru`，查原理图一致性还要原理图（根图和各页）和库表（`sym-lib-table`、`fp-lib-table`）；这时不看锁文件、不重写工程文件。
- `--no-render` 不出 3D 图。
- 驱动的 `route` 一步不剥收尾写的铺铜区和禁止铺铜区（K28）。泪滴最后做（K7）。

## `finish`

    -m ...finishing.finish <board dir> strip|fiducials|teardrops <board>
    -m ...finishing.finish <board dir> pours|silk <board> <out>
    -m ...finishing.finish <board dir> clean <refilled board> <out> shape|anchor
    -m ...finishing.finish <board dir> report|pieces <refilled board> <out> <name>
    -m ...finishing.finish <board dir> stitch <refilled board> <out> [--pieces]

The finish step's sub-steps: `strip` removes what the last run wrote (`<board>.finish.json`; the fiducials by the
references of `[finish.fiducials]`); `fiducials` (`[finish.fiducials]`, their Fab reference `ref_text`, `ref_offset`);
the others dispatch to the modules below. `clean` exits 10 when it added keep-outs: refill and run it again. Copper
is added by text writes (no pcbnew save, so no stale fill pulls a via's net, K20); what finish wrote is listed in
`<board>.finish.json`. Rules FIN-4, PWR-5. Benchmark `tests/finishing` (fiducials); demo. Pitfalls
K22, K28.

## Libraries and commands

| Tool | Command | What | Rules | Benchmark | Pitfalls |
|---|---|---|---|---|---|
| `pour` | (library; `finish pours/clean/report`) | inner ground pours, keep-outs over the BGA rule areas and serpentines, clean-up of narrow copper and small pieces (`[finish.pour]`: `min_width`, `island_min`), pour report (the return paths over the gaps of every plane layer with drawn blocks, `[copper.slots] ref_layers`) | PWR-5, FIN-4 | `tests/copper_planes` (report); demo | K22, K23 |
| `stitch` | (library; `finish stitch/pieces`) | ground stitching vias: piece anchors, then greedy coverage (`[finish.stitch]`); on every plane layer with other nets' fills a via sits in one of them with `plane_web` round it or in that layer's ground fill | PWR-5, FIN-4 | `tests/copper_planes` (via sites); demo | K22, K89 |
| `silk` | (library; `finish silk`) | references to Fab, fine-pitch mask expansion, labels, glyphs, title blocks (`silk.toml`) | FIN-1, FIN-2, FIN-3 | demo | K8 |
| `teardrops` | `-m ...finishing.teardrops <board>` or `<board dir> <board>` | teardrops, last: every pad and via, or outside `[finish.teardrops] skip_boxes`; the shape `[finish.teardrops] params` (of the board file's folder in the first form) | FIN-4 | `tests/finishing`; demo | K7 |
| `silk_refs` | `-m ...finishing.silk_refs [<board dir>] <board>` | reference designators on sparse boards (`silk.toml [refs]`: size, pad_gap, silk_gap, edge) | FIN-1 | `tests/finishing` | |

Silk text sizes are ours to choose within what the fab prints (FIN-3); there is no check against the silk minimum of
[docs/design-rules.md](../../../docs/design-rules.md). Occlusion is judged by looking at the render
([views.md](views.md) `finish_view`).
