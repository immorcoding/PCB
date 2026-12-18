#!/bin/sh
# Stage 4o, version F: assign (its solver worker through core.heavy, no wrapper), then geometry; one after the other,
# with the tools of the board worktree itself (merge of integration/fanout-tools 8a7fce1). Run from the worktree root:
#   sh rk3568_ddr3_core/review/stage4o/scripts/runF.sh
WT=E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools
B=$WT/rk3568_ddr3_core
L=$B/review/stage4o/logs_F
PY=E:/Anaconda/Anaconda3/python
cd "$WT" || exit 9
{
git rev-parse HEAD
git status --short
date
s=$(date +%s)
"$PY" -m Tools.KiCadDesignTools.planning.fanout.assign "$B" > "$L/assign.out" 2>&1
echo "assign exit $?"
e=$(date +%s)
"$PY" -m Tools.KiCadDesignTools.planning.fanout.geometry "$B" > "$L/geometry.out" 2>&1
echo "geometry exit $?"
g=$(date +%s)
echo "assign seconds $((e - s)) geometry seconds $((g - e))"
date
} > "$L/run.log" 2>&1
echo done > "$L/done"
