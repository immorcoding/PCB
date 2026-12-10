#!/bin/sh
# Stage 4m: assign + geometry on the board folder, with the tools of worktree $1; log to $2. sh solve.sh <tool worktree> <log>
WT=$1
B=E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools/rk3568_ddr3_core
PY=E:/Anaconda/Anaconda3/python
cd "$WT" || exit 9
{
git rev-parse HEAD
git status --short
date
s=$(date +%s)
"$PY" -m Tools.KiCadDesignTools.planning.fanout.assign "$B" > "$2.assign.out" 2>&1
echo "assign exit $?"
e=$(date +%s)
"$PY" -m Tools.KiCadDesignTools.planning.fanout.geometry "$B" > "$2.geom.out" 2>&1
echo "geometry exit $?"
g=$(date +%s)
echo "assign seconds $((e - s)) geometry seconds $((g - e))"
date
"$PY" C:/Users/22137/.claude/jobs/bf26d5cb/tmp/abl3/acc.py "$WT" "$B/core"
} > "$2" 2>&1
