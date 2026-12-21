"""Regression benchmark (issue 301): the assign worker's progress file, written while it runs.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_progress.check

tests/fanout's synthetic 8 x 8 array (its folder(), written to a temp folder) solved twice by planning.fanout.assign
through core.heavy: once with --progress "-" (no progress file, the worker gets no --progress) and once with the
default (fan_assign.live.log in the output folder), then once more into the same file (appended).
  - without: no fan_assign.live.log anywhere;
  - with: the file holds the run header (`== run starts`, the run's options, the worker's command with --progress),
    the worker's start and end, `U1 starts; level 1 starts`, the levels' lines, one `solve N` line per solve (N 1, 2,
    3, ... in order, as many as the product's levels record: levels' solves added up), `worker ended: exit 0` and
    `== run ends`; every line but the blank one before a header starts with a time stamp YYYY-MM-DD HH:MM:SS;
  - the second run appends: two headers, the first run's lines kept as they were;
  - fan_assign.json, fan_assign.txt and fan_assign.log the same as without but for their seconds (the product records
    each level's wall seconds: two runs without the file differ there too);
    fan_assign.progress.log (issue 259) the same but for its digits (times).

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass.
"""
import json, os, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign
from Tools.KiCadDesignTools.tests.fanout import check as base

STAMP = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d ")


def no_seconds(x):
    if isinstance(x, dict):
        return {k: no_seconds(v) for k, v in x.items() if "seconds" not in k and k != "used"}
    if isinstance(x, list):
        return [no_seconds(v) for v in x]
    return x


def read(path, binary=False):
    with open(path, "rb" if binary else "r", **({} if binary else {"encoding": "utf-8"})) as f:
        return f.read()


def main():
    root = tempfile.mkdtemp(prefix="fanout_progress_")
    bad = []
    try:
        d = base.folder(root, "board")
        a, b = os.path.join(root, "without"), os.path.join(root, "with")
        ca, pa, _ = assign.run(d, out=a, quiet=True, progress="-")
        cb, pb, _ = assign.run(d, out=b, quiet=True)
        live = os.path.join(b, assign.LIVE)
        if os.path.exists(os.path.join(a, assign.LIVE)) or os.path.exists(os.path.join(d, assign.LIVE)):
            bad.append("a progress file written with --progress -")
        if ca != cb:
            bad.append("exit %s without, %s with" % (ca, cb))
        if no_seconds(json.loads(read(os.path.join(a, "fan_assign.json")))) != no_seconds(json.loads(read(os.path.join(b, "fan_assign.json")))):
            bad.append("fan_assign.json differs with the progress file (seconds aside)")
        secs = lambda p: re.sub(r"\d+(\.\d+)? s\b", "# s", read(p))
        if secs(os.path.join(a, "fan_assign.txt")) != secs(os.path.join(b, "fan_assign.txt")):
            bad.append("fan_assign.txt differs with the progress file (seconds aside)")
        if no_seconds(json.loads(read(os.path.join(a, "fan_assign.log")))) != no_seconds(json.loads(read(os.path.join(b, "fan_assign.log")))):
            bad.append("fan_assign.log differs (seconds aside)")
        dig = lambda p: re.sub(r"\d+", "#", read(p))
        if dig(os.path.join(a, assign.PROGRESS)) != dig(os.path.join(b, assign.PROGRESS)):
            bad.append("fan_assign.progress.log differs (digits aside)")
        if not os.path.isfile(live):
            bad.append("no %s" % live)
            raise RuntimeError
        first = read(live)
        lines = first.splitlines()
        unstamped = [l for l in lines if l and not STAMP.match(l)]
        if unstamped or lines[0] != "":
            bad.append("lines without a time stamp: %s" % unstamped[:3])
        body = [STAMP.sub("", l) for l in lines if l]
        need = ["== run starts", "worker starts (pid", "U1 starts; level 1 starts", "U1 L1 | level 1:",
                "level 1 ends; level 2 starts", "U1 L2 | level 2:", "level 2 ends", "U1 ends:", "worker ends",
                "worker ended: exit 0", "== run ends: products written, exit %d" % cb]
        at = 0
        for n in need:
            k = next((i for i in range(at, len(body)) if body[i].startswith(n) or body[i].lstrip().startswith(n)
                      or n in body[i]), None)
            if k is None:
                bad.append("no line %r in order" % n)
                break
            at = k + 1
        if not any("--progress" in l and l.lstrip().startswith("worker: ") for l in body):
            bad.append("the header has no worker command with --progress")
        nums = [int(m.group(1)) for m in (re.match(r"solve (\d+) \(U1 #\d+\) L[\d+]+ ", l) for l in body) if m]
        levels = pb["bga"]["U1"].get("levels") or {}
        want = sum(v.get("solves", 0) for v in levels.values())
        if nums != list(range(1, len(nums) + 1)) or not nums:
            bad.append("solve lines not numbered 1 .. n: %s" % nums[:10])
        elif want and len(nums) < want:
            bad.append("%d solve lines, the product's levels record %d solves" % (len(nums), want))
        assign.run(d, out=b, quiet=True)
        again = read(live)
        if not again.startswith(first) or again.count("== run starts") != 2:
            bad.append("the second run did not append (%d headers)" % again.count("== run starts"))
    except RuntimeError:
        pass
    finally:
        if not bad:
            shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_progress (kept %s): %s" % (root, "; ".join(bad)))
        return 1
    print("OK fanout_progress: %d solve lines numbered in order (levels record %d), time-stamped lines, header and ends, "
          "appended on a second run; products and logs the same as without the file" % (len(nums), want))
    return 0


if __name__ == "__main__":
    sys.exit(main())
