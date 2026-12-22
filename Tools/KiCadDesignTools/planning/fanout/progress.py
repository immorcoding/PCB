"""Issue 301: the assign worker's progress file, written while it runs (a 2-4 hour solve shows where it is on disk).

assign.run writes a run header (start time, the run's options, the worker's command) to the file and passes its path
to the worker as `--progress FILE` (an argument, never an environment variable: nothing of it reaches a benchmark that
does not ask for it). The worker (model.main, its main process only) opens it in append mode and writes one line per
event, each with a time stamp first and flushed at once, so that a crash or a kill leaves every line written so far:

    a BGA starts / ends (model.main); every _say line of model.py and window.py's rounds (the levels' ends, the parts'
    and paths' rounds, the back-off, the windows, ...); one line per solve (Lp._solve1): the running count, the BGA,
    the level, the solve class, the nominal limit and the wall seconds, the status and the objective / bound, and
    "TIME SAFETY" when [solve] limit = "nodes" and the time safety stopped it, "the same as solve N, not solved again" (issue 311).

The level is read from the _say lines (`level 1: ... out` ends level 1, then level 2 runs; `level 2: ... out` ends
level 2, "2+" after it: the low-priority back-off, the paths; `level 3...` is level 3): a label only, nothing is
decided by it. Child processes (multiprocessing spawn, model._milp_hard) import this module
afresh with no file open and write nothing. Not a product: no check reads it; nothing in the products depends on it.
"""
import re, sys, time

STATE = {"f": None, "bga": None, "level": None, "solves": 0, "bga_solves": 0, "t_bga": None}


def stamp():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def header(path, lines):
    """assign: a run header (append; the lines after a time-stamped `== run starts`). Errors are not raised."""
    try:
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write("\n%s == run starts\n" % stamp())
            for l in lines:
                f.write("%s    %s\n" % (stamp(), l))
    except OSError as e:
        print("progress file %s: %s" % (path, e), file=sys.stderr, flush=True)


def note(path, text):
    """assign: one line appended (the worker's end, the products written)."""
    try:
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write("%s %s\n" % (stamp(), text))
    except OSError:
        pass


def start(path):
    """The worker's main process: open the file (append) for the lines below."""
    import os
    try:
        STATE["f"] = open(path, "a", encoding="utf-8", newline="\n")
    except OSError as e:
        print("progress file %s: %s" % (path, e), file=sys.stderr, flush=True)
        return
    line("worker starts (pid %d)" % os.getpid())


def line(text):
    f = STATE["f"]
    if f is None:
        return
    try:
        f.write("%s %s\n" % (stamp(), text))
        f.flush()
    except (OSError, ValueError):                            # never stops a solve
        pass


def bga(ref, first="level1"):
    """model.main: a BGA starts (ref; issue 310: at the stage `first`) or the last one ends (None)."""
    if STATE["bga"] is not None:
        line("%s ends: %d solves, %.0f s" % (STATE["bga"], STATE["bga_solves"], time.time() - STATE["t_bga"]))
    STATE.update(bga=ref, level="1" if ref else None, bga_solves=0, t_bga=time.time())
    if ref is not None:
        line("%s starts; %s" % (ref, "level 1 starts" if first == "level1" else "the stages before %s are read" % first))


LEVEL_END = re.compile(r"level ([12]): \d+ / \d+ out")
LEVEL_ANY = re.compile(r"level (\d)\b")


def say(text):
    """A progress line of model._say / window's rounds; the level label follows the levels' own lines."""
    if STATE["f"] is None:
        return
    line("%s %s| %s" % (STATE["bga"] or "-", "L%s " % STATE["level"] if STATE["level"] else "", text))
    m = LEVEL_END.match(text)
    if m:                                                    # level 2 follows level 1; after level 2 ("2+") the
        STATE["level"] = "2" if m.group(1) == "1" else "2+"  # low-priority level's back-off, level 3, the paths
        line("%s level %s ends%s" % (STATE["bga"] or "-", m.group(1), "; level 2 starts" if m.group(1) == "1" else ""))
        return
    m = LEVEL_ANY.match(text)
    if m:
        STATE["level"] = m.group(1)


def solve(cls, limit, info, nodes, by, node_mode, vt, same=None):
    """Lp._solve1: one solve ended (`limit` nominal seconds, info its record, by the limit that stopped it;
    same, issue 311: the number of the solve of this process whose answer it is, not solved again). Counted with no
    file open too: the count is the one both module objects of model.py share (Lp._same_keep)."""
    STATE["solves"] += 1
    STATE["bga_solves"] += 1
    if STATE["f"] is None:
        return
    res = " ".join("%s %.6g" % (k, info[k]) for k in ("objective", "bound") if k in info)
    stop = ("TIME SAFETY (the run may not repeat)" if node_mode else "at its time limit") if by == "time" else \
        "node limit" if by == "nodes" else ""
    line("solve %d (%s #%d) L%s %s: limit %.0f s nominal, %.1f s wall%s; %d vars %d rows; status %d %s%s%s" % (
        STATE["solves"], STATE["bga"] or "-", STATE["bga_solves"], STATE["level"] or "-", cls,
        float(limit), info["seconds"], ", clock %.0f s" % vt if vt is not None else "", info["vars"], info["cons"],
        info["status"], info.get("message", "").rstrip("."), "; " + res if res else "",
        ("; " + stop if stop else "") + ("; the same as solve %d, not solved again" % same if same else "")))


def close():
    bga(None)
    line("worker ends")
    f, STATE["f"] = STATE["f"], None
    if f is not None:
        try:
            f.close()
        except OSError:
            pass
