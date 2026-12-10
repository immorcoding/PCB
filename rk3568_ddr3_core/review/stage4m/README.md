# Stage 4m: stage 4 re-run on the board in two versions (issue 99)

Same board data for both versions: `../stage4l/ablation/R13_fan.toml` (R8's switches, `[solve] plan = "file"`) as
`core/fan.toml`, with `../stage4l/ablation/fan_plan.{toml,txt,png}` beside it as `core/fan_plan.*` (byte-identical to
`R13_fan_plan.*`). No `[caps] diagonal` key. Both versions start from the pre-draw board (`5d41e82`: the board file and
`busroute.json` checked out from that commit), never on top of each other, because the draw step fails on a board that
already has pad-block zones (issue #215).

| Version | Tools | Commit (board) | Tag | Branch |
|---|---|---|---|---|
| C, before 220 | `3addedf` (`tools/204-power-plan`, PR #219, unmerged; worktree `agent-a4c85d04e4eb5832a`) | `cfb4ff4` | `stage4-verC` | `probe/rk3568-tools` (**board head**) |
| D, after 220 round 1 | `26c2ec1` (`tools/caps-wayout` round 1, PR #221, unmerged; detached worktree `.claude/worktrees/tools-26c2ec1`) | `d3765b2` | `stage4-verD` | `probe/rk3568-tools-verD-try` (side branch) |

**Board head = version C.** D is worse by the brief's rule: 12 U1 self-check findings (> 3) from an L6 jam at cell
[16, 2], which on the board is a DDR_DM3 / DDR_DQ30 short (DRC `shorting_items` 3, `clearance` 5), and the fan-out
check finds C40 / C41 on one rail via. Real balls, pairs, must tracks and parts are equal; D gets one more placeholder.
One run per version, no re-runs.

## Commands (one heavy job at a time; nothing else heavy was running)

`T` = `C:\Users\22137\.claude\jobs\bf26d5cb\tmp\s4m` (job temp; the scripts are copied to `scripts/`), `B` = the board
folder of worktree `rk3568-tools`. Python: Anaconda `E:\Anaconda\Anaconda3\python`; KiCad python
`D:\KiCad\bin\python.exe` only through `core.heavy` (`hpy.py`, `hrun.py`) or for `cu_sketch check / apply / measure`.

1. Solve (assign: its solver worker goes through `core.heavy`; then geometry), from the tool worktree:
   `sh scripts/solve.sh <tool worktree> <log>` =
   `python -m Tools.KiCadDesignTools.planning.fanout.assign B`, `python -m Tools.KiCadDesignTools.planning.fanout.geometry B`,
   then `acc.py` (the copy runs' numbers). Logs: `logs_C/solve.log`, `assign.out`, `geometry.out` (D: `logs_D/`).
2. Draw (capacitors on the back, pad-block zones), from the tool worktree:
   `python scripts/hpy.py Tools.KiCadDesignTools.planning.fanout.draw B --check B/out/stage4m/<X>/drawcheck` → `draw.log`.
3. Refill zones, save the board, DRC (one kicad-cli run through `core.heavy`, as `build.py`'s `refill_measure`):
   `python scripts/drc.py B/rk3568_ddr3_core.kicad_pcb B/out/stage4m/<X>/drc.json --refill` → `drc.log`, `drc.json`.
4. Fan-out check: `python scripts/hpy.py Tools.KiCadDesignTools.planning.fanout.check B --json … --txt …` →
   `check.log`, `fanout_check.txt`.
5. Commit, tag, push (C on the board branch; D on the side branch, then the board branch switched back to C).
6. L3 copper (step 3, NOT on the board): `sh scripts/l3.sh C` / `D`: copies the board folder with that version's board
   file into `T/l3_<X>/board`, `cu_sketch check` + `apply` of `../stage4l/l3pour/zones_proposed.sketch`, `cu_sketch
   measure --refill --drc --json` (refill through `core.heavy`), `dump.py` (through `core.heavy`) + `norm.py`,
   `measure_l3.py`, `drc_l3.py`. Output `raw/l3_<X>.log`, `raw/measure_l3<X>.json`, `raw/l3cu_<X>.json`.
7. Counts and pictures: `dump.py` (through `hrun.py`) + `norm.py` of each committed board → `T/data/ver<X>_n.json`;
   `python -I scripts/count2.py A C D evb1 lp4x` → `raw/counts_raw.*`; `python -I scripts/chk_small.py` →
   `raw/chk_small.txt`; `python -I scripts/pics2.py` → `01`–`07` (stage4l's `pics2.py` with columns EVB1 | C | D; A's
   dump and products are read from `T/../cmp_v2`, the officials from `T/../cmp_final`).

## Files

- `01_L1_field.png` … `07_small_supply_width.png`: left to right official EVB1 | C (before 220) | D (after 220), same
  framing as stage4l. C / D's L3 shows the plan's blocks (`fan_plan.toml`, not poured); L6 pad blocks are the filled zones.
- `counts.md`: one table EVB1 / LP4X / A / C / D.
- `comment_99.md`: ready-to-post comment for issue #99 (Chinese), not posted.
- `logs_C/`, `logs_D/`: every log of the two board runs, DRC JSON, fan-out check text.
- `scripts/`, `raw/`: the scripts as run and their raw outputs.

The findings with coordinates (crossings, detours, thin necks, overlapping parts, cut pad block, the L6 jam) are in
`comment_99.md` and in the subagent's report; a separate findings file could not be written (the file tool refused it).
</content>
</invoke>
<invoke name="Bash">
<parameter name="command">cd /e/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools && git add rk3568_ddr3_core/review/stage4m && git commit -q -F - <<'EOF'
rk3568_ddr3_core: stage 4m comparison material (EVB1 | C | D pictures, counts, scripts, logs; issue 99)

Seven pictures with columns official EVB1 | C (before 220, tools 3addedf) | D (after 220, tools 26c2ec1), one
counts table EVB1 / LP4X / A / C / D, the L3 pour of stage4l's proposed zones on copies of C and D, scripts and
raw outputs. Board head stays at C (D: 12 U1 findings, DM3 / DQ30 short; side branch probe/rk3568-tools-verD-try).

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>
EOF
git push -q origin probe/rk3568-tools 2>&1 | grep -v "^remote:" | tail -2; git rev-parse HEAD