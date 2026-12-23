"""Regression benchmark for core/heavy.py: the limiter every kicad-cli and KiCad-python launch goes through.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.heavy.check

This process is first put back to normal priority on every core (a tool started by hand), then expects:
  - a child started by heavy.run reads its own priority class BELOW_NORMAL (0x4000) and affinity mask 0xF;
  - the lock is re-entrant: nested in this process, and in a child that takes it again with wait=0 (it finds the
    holder's token); a child without the token gives up at once (another run holds the lock); the lock file is as it
    was afterwards (removed, or still the outer holder's when regress holds it);
  - exit codes: exit 3 with check=True raises HeavyError (returncode 3); a missing output file raises; a timeout
    returns 124; kicad-cli DRC on a board file that does not exist raises HeavyError (failed to run);
  - the gap: a command starts no earlier than the gap after the previous one ended (1.5 s after one that ran 2 s,
    0.3 s after one that ran 0.3 s: the pause is never longer than the previous command ran);
  - a stop ends the whole process tree (issue 317, trees()), on a lock file of its own in a temporary folder: a command
    that starts a child which would live on, stopped by the timeout (its output captured by the call, or not), by an
    exception in this process, or because the process that called heavy.run is killed; the same with a second heavy.run
    in between. Every process of the tree is gone, the call returns at once with the output read so far, the slot is
    free; a process started outside the tree lives. Not stopped: a child the command leaves behind lives on, as before.
    Nothing here ends a process by its pid: the scripts end by themselves (a file, LIVES seconds at most).
Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. About 30 s (one kicad-cli start).
"""
import json, os, shutil, subprocess, sys, tempfile, time

from Tools.KiCadDesignTools.core import heavy, paths

PY = sys.executable
PROBE = r"""
import ctypes, json, os, time
from ctypes import wintypes
k = ctypes.WinDLL("kernel32")
k.GetCurrentProcess.restype = wintypes.HANDLE
k.GetPriorityClass.argtypes = [wintypes.HANDLE]
k.GetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
h = k.GetCurrentProcess()
pm, sm = ctypes.c_size_t(), ctypes.c_size_t()
k.GetProcessAffinityMask(h, ctypes.byref(pm), ctypes.byref(sm))
print(json.dumps({"priority": k.GetPriorityClass(h), "affinity": pm.value, "t": time.time(),
                  "token": os.environ.get("PCB_HEAVY_TOKEN")}))
"""
TAKE = r"""
from Tools.KiCadDesignTools.core import heavy
with heavy.HeavyLock("bench child", wait=0):
    print("taken")
"""
NORMAL = 0x20
LIVES = 25.0           # seconds a script of trees() lives at most
# argv: folder, name, seconds to live, then what to start first, one letter each: c a child that keeps the output open,
# q one with its output closed, h one through heavy.run. Writes <name>.pid, prints its name, lives until the file `stop`
SCRIPT = r"""
import os, subprocess, sys, time
d, name, lives, kids = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4:]
end = time.time() + lives
if kids:
    a = [sys.executable, os.path.join(d, "script.py"), d, name + "x", "%s", *kids[1:]]
    if kids[0] == "h":
        sys.path.insert(0, os.getcwd())
        from Tools.KiCadDesignTools.core import heavy
    else:
        null = subprocess.DEVNULL if kids[0] == "q" else None
        subprocess.Popen(a, stdin=subprocess.DEVNULL, stdout=null, stderr=null)
with open(os.path.join(d, name + ".tmp"), "w") as f:
    f.write(str(os.getpid()))
os.replace(os.path.join(d, name + ".tmp"), os.path.join(d, name + ".pid"))
print("this is " + name, flush=True)
if kids and kids[0] == "h":
    heavy.run(a, stdout=None, stderr=None)
while time.time() < end and not os.path.exists(os.path.join(d, "stop")):
    time.sleep(0.05)
""" % LIVES


def normal_priority():
    """This process as a tool started by hand: normal priority, every core."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
    k.GetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
    h = k.GetCurrentProcess()
    pm, sm = ctypes.c_size_t(), ctypes.c_size_t()
    k.GetProcessAffinityMask(h, ctypes.byref(pm), ctypes.byref(sm))
    k.SetPriorityClass(h, NORMAL)
    k.SetProcessAffinityMask(h, sm.value)


def probe(**kw):
    r = heavy.run([PY, "-c", PROBE], check=True, text=True, **kw)
    return json.loads(r.stdout)


def trees(tmp, fails):
    """What a stop of heavy.run ends (issue 317): the command's whole process tree, nothing else."""
    lock = os.path.join(tmp, "trees.lock")
    env = {"PCB_HEAVY_LOCK": lock, "PCB_HEAVY_SLOTS": "1", "PCB_HEAVY_GAP": "0"}
    keep = heavy.LOCK_FILE, heavy._slot, heavy._depth, {k: os.environ.get(k) for k in [*env, heavy.TOKEN_VAR]}
    took = []

    def folder(name):
        d = os.path.join(tmp, name)
        os.makedirs(d)
        with open(os.path.join(d, "script.py"), "w", encoding="utf-8") as f:
            f.write(SCRIPT)
        return d

    def cmd(d, lives, *kids):
        return [PY, os.path.join(d, "script.py"), d, "a", str(lives), *kids]

    def pids(d, names, wait=15.0):
        """The scripts' pids, waited for: name -> pid."""
        t, got = time.time(), {}
        while len(got) < len(names) and time.time() - t < wait:
            for n in names:
                if n not in got and os.path.exists(os.path.join(d, n + ".pid")):
                    got[n] = int(open(os.path.join(d, n + ".pid")).read())
            time.sleep(0.02)
        return got

    def judge(case, d, names, since, limit):
        """After a stop: every script of the tree had started and is gone, in time, the slot free; then the end of any left."""
        dt, got = time.time() - since, pids(d, names, 0.5)
        left = [n for n in names if n in got and heavy._alive(got[n])]
        if len(got) < len(names):
            fails.append("%s: only %s of %s had started" % (case, sorted(got), names))
        if left:
            fails.append("%s: %s of %s still running after the stop" % (case, left, names))
        if dt > limit:
            fails.append("%s: came back %.1f s after the stop, expected %.1f at most" % (case, dt, limit))
        if os.path.exists(lock):
            fails.append("%s: the slot is still held" % case)
        if heavy._alive(outside.pid) is False:
            fails.append("%s: a process outside the tree is gone" % case)
        took.append(dt)
        over(d, got)

    def over(d, got):
        open(os.path.join(d, "stop"), "w").close()
        t = time.time()
        while any(heavy._alive(p) for p in got.values()) and time.time() - t < LIVES + 5:
            time.sleep(0.05)

    o = folder("outside")
    outside = subprocess.Popen(cmd(o, 300), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.environ.pop(heavy.TOKEN_VAR, None)
    os.environ.update(env)
    heavy.LOCK_FILE, heavy._depth = lock, 0
    try:
        # the timeout: the child holds the output pipe / has none / is a second heavy.run's (its own job in ours)
        for case, names, kids in (("timeout, output open", ["a", "ax"], "c"), ("timeout, output closed", ["a", "ax"], "q"),
                                  ("timeout, a heavy.run inside", ["a", "ax", "axx"], "hq"),
                                  ("timeout, the first process ended before", ["a", "ax"], "c")):
            d, t = folder(case.replace(" ", "_").replace(",", "")), time.time()
            r = heavy.run(cmd(d, 0 if "ended" in case else LIVES, *kids), timeout=5, text=True, cwd=paths.REPO, stderr=heavy.STDOUT)
            judge(case, d, names, t + 5, 1.5)
            if r.returncode != heavy.TIMED_OUT or not r.timed_out or "this is a\n" not in r.stdout:
                fails.append("%s: exit %d, output %r" % (case, r.returncode, r.stdout))
        # an exception in this process while the command runs
        d, real, at = folder("exception"), subprocess.Popen.communicate, []

        def communicate(self, *a, **kw):
            pids(d, ["a", "ax"])
            at.append(time.time())
            raise KeyboardInterrupt
        subprocess.Popen.communicate = communicate
        try:
            heavy.run(cmd(d, LIVES, "c"))
            fails.append("exception: it did not reach the caller")
        except KeyboardInterrupt:
            pass
        finally:
            subprocess.Popen.communicate = real
        judge("exception", d, ["a", "ax"], at[0], 1.5)
        # the caller of heavy.run killed from outside: nobody left to stop its command
        d = folder("caller_killed")
        p = subprocess.Popen(cmd(d, LIVES, "h", "q"), cwd=paths.REPO, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        pids(d, ["a", "ax", "axx"])
        p.kill()
        p.wait()
        t = time.time()
        while any(heavy._alive(x) for x in pids(d, ["ax", "axx"], 0.5).values()) and time.time() - t < 1.5:
            time.sleep(0.02)
        with heavy.HeavyLock("bench after", wait=0):                 # its lock is stale: taken over at once
            pass
        judge("caller killed", d, ["a", "ax", "axx"], t, 2.5)
        # not stopped: a child left behind with its output closed lives on, the exit is the command's
        d = folder("not_stopped")
        r = heavy.run(cmd(d, 0, "q"), timeout=20, text=True)
        got = pids(d, ["a", "ax"])
        if r.returncode != 0 or r.timed_out or r.stdout != "this is a\n" or r.stderr:
            fails.append("not stopped: exit %d, output %r, %r" % (r.returncode, r.stdout, r.stderr))
        if "ax" not in got or not heavy._alive(got["ax"]):
            fails.append("not stopped: the child the command left behind is gone")
        over(d, got)
    finally:
        heavy.LOCK_FILE, heavy._depth = keep[0], keep[2]
        for k, v in keep[3].items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        heavy._take_slot(keep[1])
        over(o, {})
        try:
            outside.wait(10)
        except subprocess.TimeoutExpired:
            outside.kill()                                            # by its handle: our own
            outside.wait()
    return max(took, default=0.0)


def main(argv):
    t0 = time.time()
    os.environ["PCB_HEAVY_GAP"] = "0"                    # no pauses here except where the gap is the test
    fails = []
    tmp = tempfile.mkdtemp(prefix="heavy_")
    try:
        # 1. priority and affinity of the child, read by the child itself
        normal_priority()
        p = probe()
        want = heavy._mask(heavy.CORES)                      # the slot the run held (issue 190): 0xF in slot 0
        if p["priority"] != heavy.BELOW_NORMAL or p["affinity"] != want:
            fails.append("child priority 0x%X, affinity 0x%X; expected 0x4000, 0x%X (slot %d)"
                         % (p["priority"], p["affinity"], want, heavy._slot))
        if not p["token"]:
            fails.append("the child got no lock token")
        # 2. re-entrancy
        with heavy.HeavyLock("bench", wait=0):
            mine = heavy.slot_file(heavy._slot)                # this run's slot (issue 190); free before, free after
            held = heavy._holder(heavy._slot).get("token")
            with heavy.HeavyLock("bench nested", wait=0):
                r = heavy.run([PY, "-c", TAKE], cwd=paths.REPO, text=True)
                if r.returncode != 0 or "taken" not in r.stdout:
                    fails.append("a child of the holder could not take the lock: exit %d %s" % (r.returncode, heavy._tail(r.stderr)))
                r = heavy.run([PY, "-c", TAKE], cwd=paths.REPO, text=True,     # a stranger on this slot's file alone
                              env={heavy.TOKEN_VAR: "", "PCB_HEAVY_LOCK": mine, "PCB_HEAVY_SLOTS": "1"})
                if r.returncode == 0 or "another heavy run holds" not in r.stderr:
                    fails.append("a child without the token took the lock: exit %d %s" % (r.returncode, r.stdout.strip()))
            if heavy._holder(heavy._slot).get("token") != held or not held:
                fails.append("the nested exit removed the lock")
        if not os.environ.get(heavy.TOKEN_VAR) and os.path.exists(mine) and heavy._holder(heavy._slot).get("token") == held:
            fails.append("the slot's lock file %s is still this run's after the run" % mine)
        # 3. exit codes: ran vs failed to run
        try:
            heavy.run([PY, "-c", "import sys; sys.exit(3)"], check=True)
            fails.append("exit 3 with check=True did not raise")
        except heavy.HeavyError as e:
            if e.returncode != 3:
                fails.append("HeavyError.returncode %r, expected 3" % e.returncode)
        try:
            heavy.run([PY, "-c", "pass"], check=True, outputs=[os.path.join(tmp, "never.json")])
            fails.append("a missing output did not raise")
        except heavy.HeavyError:
            pass
        r = heavy.run([PY, "-c", "import time; time.sleep(30)"], timeout=1)
        if r.returncode != heavy.TIMED_OUT or not r.timed_out:
            fails.append("timeout: exit %d, expected %d" % (r.returncode, heavy.TIMED_OUT))
        try:
            heavy.kicad_cli("pcb", "drc", "--format", "json", "-o", os.path.join(tmp, "drc.json"), os.path.join(tmp, "missing.kicad_pcb"),
                            outputs=[os.path.join(tmp, "drc.json")])
            fails.append("kicad-cli DRC of a missing board did not raise")
        except heavy.HeavyError as e:
            cli_exit = e.returncode
        # 4. the gap
        heavy.run([PY, "-c", "import time; time.sleep(2)"])
        end = time.time()
        p = probe(gap=1.5)
        if not 1.45 <= p["t"] - end:
            fails.append("a command started %.2f s after one of 2 s, gap 1.5 s" % (p["t"] - end))
        heavy.run([PY, "-c", "import time; time.sleep(0.3)"])
        end = time.time()
        p = probe(gap=1.5)
        if not 0.25 <= p["t"] - end < 1.4:
            fails.append("a command started %.2f s after one of 0.3 s, gap 1.5 s (expected about 0.3 s)" % (p["t"] - end))
        # 5. a stop ends the whole tree
        t_stop = trees(tmp, fails)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if fails:
        print("FAIL heavy (%d)" % len(fails))
        print("\n".join("  " + f for f in fails))
        return 1
    print("OK heavy: child below normal on 0xF, lock re-entrant (in process and in a child), exclusive without the token, "
          "exit / missing output / timeout / kicad-cli on a missing board (exit %s) caught, gap kept, a stopped command's whole process tree gone and nothing else (%.1f s at most); %.0f s"
          % (cli_exit, t_stop, time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
