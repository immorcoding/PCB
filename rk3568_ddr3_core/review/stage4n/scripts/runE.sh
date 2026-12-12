#!/bin/sh
# Stage 4n, version E: assign (its solver worker through core.heavy), geometry, draw, refill + DRC, fan-out check,
# one step after another, with the tools of the board worktree itself (merge of integration/fanout-tools 8b807a9).
# sh runE.sh <log prefix>
WT=E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools
B=$WT/rk3568_ddr3_core
PY=E:/Anaconda/Anaconda3/python
T=C:/Users/22137/.claude/jobs/bf26d5cb/tmp/stage4n
cd "$WT" || exit 9
export PCB_FANOUT_DUMP="$T/dump"
export FANOUT_TRACE=1
O=$B/out/stage4n/E
mkdir -p "$O"
{
git rev-parse HEAD
git status --short
date
s=$(date +%s)
"$PY" -m Tools.KiCadDesignTools.planning.fanout.assign "$B" > "$1.assign.out" 2>&1
echo "assign exit $?"
e=$(date +%s)
"$PY" -m Tools.KiCadDesignTools.planning.fanout.geometry "$B" > "$1.geom.out" 2>&1
echo "geometry exit $?"
g=$(date +%s)
echo "assign seconds $((e - s)) geometry seconds $((g - e))"
date
"$PY" $T/acc.py "$WT" "$B/core"
} > "$1.log" 2>&1
grep -q "assign exit 0" "$1.log" || { echo "assign failed" > "$1.post"; exit 2; }
grep -q "geometry exit 0" "$1.log" || { echo "geometry failed" > "$1.post"; exit 3; }
d0=$(date +%s)
"$PY" $T/hpy.py Tools.KiCadDesignTools.planning.fanout.draw "$B" --check "$O/drawcheck" > "$1.draw.log" 2>&1
echo "draw exit $? seconds $(( $(date +%s) - d0 ))" > "$1.post"
d0=$(date +%s)
"$PY" $T/drc.py "$B/rk3568_ddr3_core.kicad_pcb" "$O/drc.json" --refill > "$1.drc.log" 2>&1
echo "drc exit $? seconds $(( $(date +%s) - d0 ))" >> "$1.post"
d0=$(date +%s)
"$PY" $T/hpy.py Tools.KiCadDesignTools.planning.fanout.check "$B" --json "$O/fanout_check.json" --txt "$O/fanout_check.txt" > "$1.check.log" 2>&1
echo "check exit $? seconds $(( $(date +%s) - d0 ))" >> "$1.post"
date >> "$1.post"
