"""Regression benchmark for queueing on the heavy lock (core/heavy.py HeavyLock; regress and the build driver, issue 124).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.lock_wait.check

Never touches the machine-wide lock: every case uses a lock file of its own in a temporary folder (PCB_HEAVY_LOCK for
the child processes, heavy.LOCK_FILE patched in this process) with a fake holder written into it (this process's pid:
alive; or the pid of a process that has ended: stale), and limits of a few seconds (PCB_HEAVY_WAIT). No KiCad is
started: the children are `regress --board nosuch` (it takes the lock, then stops with exit 2 "no whole-board bench")
and `build <copy of the demo board> project`, which never gets the lock here (the case would run make_project on the
copy if the lock let it through). The children are started through heavy.run (the real lock, re-entrant under
regress) with PCB_HEAVY_TOKEN emptied, so that they do not count as children of a holder.

  S  two slots, the first held: the second is taken and given back; both held: it gives up. Run against stand-ins for
     the machine-wide files (issue 313: its clean-up removed the real slot 1 lock): none of them touched.
  U  a lock without a readable holder: NUL bytes a minute old are taken over, a fresh empty file is waited for
     ("unreadable lock"); one that a live run took between the two looks stays.
  H  the holder's own lock file removed under it: a line, and put back; another live run in the slot: a line, its file
     left alone, the own one back after it. Read by another run just when the holder lets go: gone all the same.
  At the end the machine-wide slot files are as they were at the start (real_locks).
  A  in this process, a live holder, wait 1.6 s, TELL 0.4 s, POLL 0.1 s: SystemExit(BUSY) after 1.6-3 s; at least three
     "waiting for the heavy lock" lines naming the holder (task, pid, since), the last line "no heavy lock after";
     the holder's lock file left as it was.
  B  regress, lock free: exit 2 and its message (the reference output), no waiting line, no lock file left.
  C  regress, a live holder that lets go after 3 s, limit 60 s: a waiting line naming the holder, then the same exit
     and output as B, after 3 s or more.
  D  regress, a live holder that keeps it, limit 2 s: exit 75 (not 1), the last line "no heavy lock after", 2 s or
     more; the holder's lock file left as it was.
  E  regress --no-wait (with --board, and without: the default run) and limit 60 s: exit 75 at once, no waiting line.
  F  regress, a stale lock (its holder's process has ended), limit 60 s: taken over, exit 2 and B's output, no
     waiting line, well under the limit.
  G  build: a live holder, limit 2 s: a waiting line, exit 75, the last line "no heavy lock after"; --no-wait: exit
     75 at once, no waiting line.

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. About 30 s (KiCad's python starts about 12 times).
"""
import contextlib, io, json, os, shutil, subprocess, sys, tempfile, threading, time

from Tools.KiCadDesignTools import build
from Tools.KiCadDesignTools.core import heavy, paths

PY = sys.executable
SCRATCH = "out/bench_lock_wait"
WAITING = "waiting for the heavy lock"
GAVE_UP = "no heavy lock after"


def fake(lock, pid, what="bench fake holder"):
    with open(lock, "w", encoding="utf-8") as f:
        json.dump({"pid": pid, "what": what, "since": "12:34:56", "token": "fake:%d" % pid}, f)
    return open(lock, encoding="utf-8").read()


def child(lock, wait, *args):
    """-> (exit code, lines of stdout + stderr, seconds): a Tools module run by KiCad's python on lock file `lock`."""
    t = time.time()
    r = heavy.run([PY, "-m"] + list(args), cwd=paths.REPO, stdout=heavy.PIPE, stderr=heavy.STDOUT, text=True,
                  encoding="utf-8", errors="replace",
                  env={"PCB_HEAVY_LOCK": lock, "PCB_HEAVY_WAIT": wait, heavy.TOKEN_VAR: "", "PCB_HEAVY_GAP": "0"})
    lines = [l for l in r.stdout.splitlines() if l.strip() and "image handler" not in l]
    return r.returncode, lines, time.time() - t


def dead_pid():
    p = subprocess.Popen(["cmd", "/c", "exit 0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    p.wait()
    return p.pid


def real_locks():
    """The machine-wide slot files, as they are now -> a check for the end of the benchmark: each still there with the
    same content. A run may end meanwhile and take its own lock away: a file that changed counts when its holder still
    lives and its slot had no command end since (the .last file, written before a lock goes). And no removal of one by
    this process at any time (an audit hook: a holder may have put its file back by the end)."""
    t0, removed = time.time(), []
    files = [(heavy.slot_file(k), heavy._last_file(k)) for k in range(heavy.SLOTS)]

    def read(f):
        try:
            return open(f, encoding="utf-8").read()
        except OSError:
            return None

    def alive(text):
        try:
            return json.loads(text)["pid"] != os.getpid() and heavy._alive(json.loads(text)["pid"])
        except Exception:
            return False
    was = {f: read(f) for f, _ in files}
    names = {os.path.normcase(os.path.abspath(f)) for f in was}

    def hook(event, args):
        if event == "os.remove" and os.path.normcase(os.path.abspath(os.fspath(args[0]))) in names and alive(read(args[0])):
            removed.append(os.path.basename(args[0]))
    sys.addaudithook(hook)

    def check():
        gone = [os.path.basename(f) for f, last in files if was[f] is not None and alive(was[f]) and read(f) != was[f]
                and not (os.path.exists(last) and os.path.getmtime(last) >= t0)]
        return ["the machine-wide lock of another run %s: %s" % x for x in (("removed", removed), ("no longer as it was", gone)) if x[1]]
    return check


def slots_case(tmp, me, fails):
    # S. slots (issue 190): with two slots and slot 0 held by a live holder the lock is taken at once in slot 1
    #    (its own file, the holder's file untouched, the affinity mask of slot 1 where the machine has the cores),
    #    released afterwards; with both held it waits and gives up
    slock = os.path.join(tmp, "slots.lock")
    real, slot = heavy.LOCK_FILE, heavy._slot
    heavy.LOCK_FILE, os.environ["PCB_HEAVY_SLOTS"] = slock, "2"
    own = [heavy.slot_file(k) for k in range(2)]         # (issue 313: before LOCK_FILE is put back)
    try:
        fake(slock, me)
        t = time.time()
        with heavy.HeavyLock("bench S", wait=0):
            h1 = heavy._holder(1)
            if heavy._slot != 1 or h1.get("pid") != me or h1.get("slot") != 1:
                fails.append("S: slot %r, holder %r, expected slot 1 held by this process" % (heavy._slot, h1))
            want = 0xF0 if (os.cpu_count() or 0) >= 8 else 0xF
            if heavy._mask(4) != want:
                fails.append("S: affinity mask 0x%X, expected 0x%X" % (heavy._mask(4), want))
            code = None
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    heavy._depth, d = 0, heavy._depth          # a second taker (as another process would be)
                    tok = os.environ.pop(heavy.TOKEN_VAR)
                    try:
                        with heavy.HeavyLock("bench S2", wait=0):
                            fails.append("S: a third run got a lock with both slots held")
                    finally:
                        heavy._depth = d
                        os.environ[heavy.TOKEN_VAR] = tok
            except SystemExit as e:
                code = e.code
            if code != heavy.BUSY:
                fails.append("S: exit %r with both slots held, expected %d" % (code, heavy.BUSY))
        if os.path.exists(heavy.slot_file(1)) or not os.path.exists(slock) or time.time() - t > 2:
            fails.append("S: slot 1 not released, the holder's file gone, or it waited (%.1f s)" % (time.time() - t))
    finally:
        heavy.LOCK_FILE, heavy._slot = real, slot
        os.environ.pop("PCB_HEAVY_SLOTS", None)
        for f in own:
            if os.path.exists(f):
                os.remove(f)


def at(lock, wait, inside=None):
    """This process on lock file `lock`, one slot, as a run without a parent -> (exit code or None, what it said)."""
    keep = heavy.LOCK_FILE, heavy._slot, heavy._depth, heavy.WATCH, heavy.POLL, os.environ.pop(heavy.TOKEN_VAR, None)
    heavy.LOCK_FILE, heavy._depth, heavy.WATCH, heavy.POLL, os.environ["PCB_HEAVY_SLOTS"] = lock, 0, 0.1, 0.1, "1"
    err, code = io.StringIO(), None
    try:
        with contextlib.redirect_stderr(err):
            with heavy.HeavyLock("bench own", wait=wait):
                if inside:
                    inside()
    except SystemExit as e:
        code = e.code
    finally:
        heavy.LOCK_FILE, heavy._slot, heavy._depth, heavy.WATCH, heavy.POLL = keep[:5]
        os.environ.pop("PCB_HEAVY_SLOTS", None)
        if keep[5] is not None:
            os.environ[heavy.TOKEN_VAR] = keep[5]
    return code, err.getvalue()


def unreadable(lock, me, fails):
    """U. A lock without a readable holder (issue 313): old NUL bytes are taken over, a fresh empty file is waited for."""
    with open(lock, "wb") as f:
        f.write(b"\0" * 215)
    os.utime(lock, (time.time() - 60, time.time() - 60))
    code, said = at(lock, 0.5)
    if code is not None or said or os.path.exists(lock):
        fails.append("U: a lock of NUL bytes a minute old: exit %r, %r" % (code, said))
    open(lock, "wb").close()
    code, said = at(lock, 0.5)
    if code != heavy.BUSY or "unreadable lock" not in said or not os.path.exists(lock):
        fails.append("U: a fresh empty lock: exit %r, %r, there %s" % (code, said, os.path.exists(lock)))
    os.remove(lock)
    # taken by a live run between the two looks: it stays
    seen, look = [], heavy._stale
    fake(lock, dead_pid())

    def between(path):
        r = look(path)
        if not seen:
            fake(lock, me)
        seen.append(r)
        return r
    heavy._stale = between
    try:
        if heavy._drop_stale(lock) or not os.path.exists(lock):
            fails.append("U: a lock taken between the two looks was removed")
    finally:
        heavy._stale = look
        os.remove(lock)


def holder(lock, me, fails):
    """H. The holder's lock file removed under it (issue 313): said and put back; another live run in the slot: said, its
    file left alone, the holder's own back once that one is gone; nothing left at the end."""
    got = {}
    read = lambda: json.load(open(lock, encoding="utf-8")) if os.path.exists(lock) else {}

    def until(ok):
        for _ in range(50):
            try:
                if ok(read()):
                    return True
            except ValueError:
                pass
            time.sleep(0.05)
        return False

    def drop():
        for _ in range(50):                                  # (Windows: refused while the holder looks at it)
            try:
                return os.remove(lock)
            except PermissionError:
                time.sleep(0.01)

    def inside():
        mine = read()["token"]
        drop()
        got["back"] = until(lambda h: h.get("token") == mine)
        time.sleep(0.3)
        drop()
        other = fake(lock, me)
        time.sleep(0.5)
        got["other"] = open(lock, encoding="utf-8").read() == other
        drop()
        got["again"] = until(lambda h: h.get("token") == mine)
    code, said = at(lock, 0, inside)
    if code is not None or got != {"back": True, "other": True, "again": True} or os.path.exists(lock) \
            or "put back" not in said or "the slot is taken by bench fake holder" not in said or len(said.splitlines()) > 4:
        fails.append("H: exit %r, %s, left behind %s, said %r" % (code, got, os.path.exists(lock), said))
    if os.path.exists(lock):
        os.remove(lock)
    f = []
    code, _ = at(lock, 0, lambda: (f.append(open(lock, "rb")), threading.Timer(0.3, f[0].close).start()))
    if code is not None or os.path.exists(lock):
        fails.append("H: exit %r, the lock left behind by a holder whose file was being read" % code)
        f[0].close()
        os.remove(lock)


def main(argv):
    t0 = time.time()
    check_real = real_locks()
    os.environ["PCB_HEAVY_GAP"] = "0"
    fails = []
    tmp = tempfile.mkdtemp(prefix="lock_wait_")
    lock = os.path.join(tmp, "bench.lock")
    me = os.getpid()
    REG = "Tools.KiCadDesignTools.regress"
    scratch = os.path.join(paths.REPO, *SCRATCH.split("/"))
    try:
        # S. against stand-ins for the machine-wide slot files, each with a live holder: none touched by its clean-up
        stand, real, slot = os.path.join(tmp, "real.lock"), heavy.LOCK_FILE, heavy._slot
        heavy.LOCK_FILE = stand
        try:
            was = {heavy.slot_file(k): fake(heavy.slot_file(k), me) for k in range(heavy.SLOTS)}
            slots_case(tmp, me, fails)
            now = {f: open(f, encoding="utf-8").read() if os.path.exists(f) else None for f in was}
            if now != was or heavy.LOCK_FILE != stand:
                fails.append("S: its clean-up touched the locks of other runs: %s" % sorted(
                    os.path.basename(f) for f in was if now[f] != was[f]))
        finally:
            heavy.LOCK_FILE, heavy._slot = real, slot
        unreadable(lock, me, fails)
        holder(lock, me, fails)
        # A. in this process: the waiting lines at intervals, the give-up
        real, tell, poll = heavy.LOCK_FILE, heavy.TELL, heavy.POLL
        held = fake(lock, me)
        err, code, t = io.StringIO(), None, time.time()
        heavy.LOCK_FILE, heavy.TELL, heavy.POLL = lock, 0.4, 0.1
        os.environ["PCB_HEAVY_SLOTS"] = "1"      # one holder at a time here (the children: PCB_HEAVY_LOCK does it)
        try:
            with contextlib.redirect_stderr(err):
                with heavy.HeavyLock("bench A", wait=1.6):
                    fails.append("A: the lock was taken from a live holder")
        except SystemExit as e:
            code = e.code
        finally:
            heavy.LOCK_FILE, heavy.TELL, heavy.POLL = real, tell, poll
            os.environ.pop("PCB_HEAVY_SLOTS", None)
        dt = time.time() - t
        lines = err.getvalue().strip().splitlines()
        waits = [l for l in lines if l.startswith(WAITING)]
        if code != heavy.BUSY or not 1.6 <= dt < 3:
            fails.append("A: exit %r after %.1f s, expected %d after 1.6-3 s" % (code, dt, heavy.BUSY))
        if len(waits) < 3 or not all("bench fake holder (pid %d, since 12:34:56)" % me in l for l in waits):
            fails.append("A: %d waiting lines naming the holder, expected 3 or more: %s" % (len(waits), lines))
        if not lines or not lines[-1].startswith(GAVE_UP):
            fails.append("A: last line %r" % (lines[-1:] or [""])[0])
        if open(lock, encoding="utf-8").read() != held:
            fails.append("A: the holder's lock file was changed")
        os.remove(lock)

        # B. the lock free: the reference
        rc_b, out_b, _ = child(lock, "60", REG, "--board", "nosuch")
        if rc_b != 2 or not out_b or "no whole-board bench nosuch" not in out_b[-1] or any(WAITING in l for l in out_b):
            fails.append("B: exit %d %s" % (rc_b, out_b))
        if os.path.exists(lock):
            fails.append("B: the lock file was left behind")

        # C. held, then let go after 3 s
        fake(lock, me)
        timer = threading.Timer(3.0, lambda: os.path.exists(lock) and os.remove(lock))
        timer.start()
        rc, out, dt = child(lock, "60", REG, "--board", "nosuch")
        timer.join()
        waits = [l for l in out if WAITING in l]
        if rc != rc_b or [l for l in out if WAITING not in l] != out_b or dt < 3:
            fails.append("C: exit %d after %.1f s, output %s; expected B's (exit %d) after 3 s or more" % (rc, dt, out, rc_b))
        if not waits or "bench fake holder (pid %d, since 12:34:56)" % me not in waits[0]:
            fails.append("C: no waiting line naming the holder: %s" % out)
        c_dt = dt

        # D. held for good, limit 2 s
        held = fake(lock, me)
        rc, out, dt = child(lock, "2", REG, "--board", "nosuch")
        if rc != heavy.BUSY or rc == 1 or dt < 2 or not out or not out[-1].startswith(GAVE_UP) or not any(WAITING in l for l in out):
            fails.append("D: exit %d after %.1f s, output %s" % (rc, dt, out))
        if not os.path.exists(lock) or open(lock, encoding="utf-8").read() != held:
            fails.append("D: the holder's lock file was changed")
        d_dt = dt

        # E. --no-wait: at once
        for args in (["--no-wait", "--board", "nosuch"], ["--no-wait", "nosuch_bench"]):
            rc, out, dt = child(lock, "60", REG, *args)
            if rc != heavy.BUSY or any(WAITING in l for l in out) or not out or not out[-1].startswith(GAVE_UP) or dt > 15:
                fails.append("E %s: exit %d after %.1f s, output %s" % (" ".join(args), rc, dt, out))
        os.remove(lock)

        # F. a stale lock: taken over
        fake(lock, dead_pid(), "bench dead holder")
        rc, out, dt = child(lock, "60", REG, "--board", "nosuch")
        if rc != rc_b or out != out_b or dt > 15:
            fails.append("F: exit %d after %.1f s, output %s; expected B's" % (rc, dt, out))
        if os.path.exists(lock):
            fails.append("F: the lock file was left behind")

        # G. the build driver on a copy of the demo board (never gets the lock here)
        if os.path.exists(scratch):
            shutil.rmtree(scratch)
        with contextlib.redirect_stdout(io.StringIO()):
            if build.init("lockbench", os.path.join(paths.REPO, "templates", "demo_board"), SCRATCH) != 0:
                fails.append("G: init of the demo board copy refused")
        rel = SCRATCH + "/lockbench"
        held = fake(lock, me)
        rc, out, dt = child(lock, "2", "Tools.KiCadDesignTools.build", rel, "project")
        if rc != heavy.BUSY or dt < 2 or not out or not out[-1].startswith(GAVE_UP) or not any(WAITING in l for l in out):
            fails.append("G build: exit %d after %.1f s, output %s" % (rc, dt, out))
        rc, out, dt = child(lock, "60", "Tools.KiCadDesignTools.build", rel, "project", "--no-wait")
        if rc != heavy.BUSY or any(WAITING in l for l in out) or not out or not out[-1].startswith(GAVE_UP) or dt > 15:
            fails.append("G build --no-wait: exit %d after %.1f s, output %s" % (rc, dt, out))
        if open(lock, encoding="utf-8").read() != held:
            fails.append("G: the holder's lock file was changed")
        if os.path.exists(os.path.join(scratch, "lockbench", "lockbench.kicad_pro")):
            fails.append("G: the project step ran (a project file was written)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if not fails:
            shutil.rmtree(scratch, ignore_errors=True)
    fails += check_real()
    if fails:
        print("FAIL lock_wait (%d)" % len(fails))
        print("\n".join("  " + f for f in fails))
        return 1
    print("OK lock_wait: queued and went on when the holder let go (%.1f s, same result as with the lock free), gave up "
          "at the limit with exit %d (%.1f s, last line says so), --no-wait at once, stale and unreadable locks taken over, a holder's own lock put back, build the "
          "same; never the machine-wide lock; %.0f s" % (c_dt, heavy.BUSY, d_dt, time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
