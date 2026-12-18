#!/bin/sh
# Stage 4o F, after geometry: draw, refill + DRC, fan-out check, each through core.heavy (hpy.py, drc.py), one at a time.
WT=E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools
B=$WT/rk3568_ddr3_core
S=$B/review/stage4o/scripts
L=$B/review/stage4o/logs_F
O=$B/out/stage4o/F
PY=E:/Anaconda/Anaconda3/python
cd "$WT" || exit 9
mkdir -p "$O"
d0=$(date +%s)
"$PY" $S/hpy.py Tools.KiCadDesignTools.planning.fanout.draw "$B" --check "$O/drawcheck" > "$L/draw.log" 2>&1
echo "draw exit $? seconds $(( $(date +%s) - d0 ))" > "$L/post.txt"
d0=$(date +%s)
"$PY" $S/drc.py "$B/rk3568_ddr3_core.kicad_pcb" "$L/drc.json" --refill > "$L/drc.log" 2>&1
echo "drc exit $? seconds $(( $(date +%s) - d0 ))" >> "$L/post.txt"
d0=$(date +%s)
"$PY" $S/hpy.py Tools.KiCadDesignTools.planning.fanout.check "$B" --json "$L/fanout_check.json" --txt "$L/fanout_check.txt" > "$L/check.log" 2>&1
echo "check exit $? seconds $(( $(date +%s) - d0 ))" >> "$L/post.txt"
date >> "$L/post.txt"
