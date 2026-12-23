"""Heavy-process discipline (the PC hard-reset twice on 2026-11-23 under parallel KiCad load).

Every kicad-cli and KiCad-python launch of the package goes through run() (or one of its two shorthands), however
the tool was started: by the driver, by regress, by hand, or by another tool.

    run(argv, ...)          one heavy command in the foreground, from start to end:
                            - priority: the calling process goes to below-normal priority on four cores
                              (low_priority); the child is created below normal (creationflags) and gets the
                              four-core affinity mask itself
                            - at most SLOTS at a time (three since issue 190; one before): one of the machine-wide
                              lock's slots (HeavyLock) is held while it runs, each slot on its own four cores; re-entrant, in
                              one process and across processes (a holder puts its token into the environment
                              variable PCB_HEAVY_TOKEN, so its children find the lock theirs and do not wait for
                              their own parent); waits up to WAIT seconds for another holder (below)
                            - a gap: it starts no earlier than GAP seconds after the previous heavy command ended
                              (or as long as that one ran, when it ran shorter), in whatever process that ran (the
                              end time is kept in a file next to the lock); PCB_HEAVY_GAP=<seconds> or gap= changes it
                            - the exit code: with check=True a command that did not run through raises HeavyError:
                              an exit code outside `ok` (ok=None: any code), a timeout, or an expected output file
                              (outputs=[...], removed before the run) missing afterwards. Without check the caller
                              reads returncode (TIMED_OUT = 124 after a timeout) and .missing
                            - a stop (timeout, exception, interrupt, this process killed) ends the command's whole
                              process tree, solver workers too, before the slot is given back; the output read so far
                              is kept (issue 317, class _Tree). A command that ends by itself: nothing is ended
    kicad_cli(*args)        run([KICAD_CLI, *args]) with check=True: kicad-cli exits 0 when it ran, whatever DRC / ERC
                            found (violations give a non-zero code only with --exit-code-violations, then 5 is
                            accepted too)
    kicad_py(module, *args) run([KICAD_PY, "-m", module, *args]) from the repository root (a path that does not start
                            with "Tools." runs as a script), check=False: the tools' exit codes are their verdicts,
                            the caller judges them
    low_priority()          this process to below-normal priority on four cores (inherited by its children); the
                            driver and regress call it once at their start
    HeavyLock(what, wait)   the lock itself, for a driver or regress that holds it around a whole run. Another live
                            holder: wait (queue) up to `wait` seconds (default WAIT, PCB_HEAVY_WAIT=<seconds> changes
                            it; the driver's and regress's --no-wait: 0), saying at once and then every TELL seconds
                            who holds it (task, pid, since when); still held at the limit: the last line says so
                            ("no heavy lock after ...") and the process exits BUSY (75), not 1, so that a run that
                            never started is not read as a failed or a passed one. A lock whose holder process is gone
                            (stale) is taken over at once, one without a readable holder (left by a reset, issue 313)
                            once it is older than STALE seconds. The holder looks at its own file every WATCH seconds:
                            gone, it says so and puts it back when the slot is free. PCB_HEAVY_LOCK=<file> puts the lock somewhere else (the
                            benchmark tests/lock_wait; never set it for real work)
    rest(seconds)           a pause between heavy commands (the finish step's 20 s after each refill)
    kicad_lock(folder)      the KiCad lock files (*.lck, hidden ones too) in a board folder: KiCad has the project open,
                            so nothing may write the board or the project file
    running(names)          the processes of those names that are running now (tasklist), e.g. a stray kicad-cli.exe

Windows only for the priority, the affinity and the job object of a command's tree (ctypes, kernel32); elsewhere
low_priority() only lowers the nice value, and a stop ends the command's process group (not that of a run() inside it).
"""
import json, os, subprocess, sys, tempfile, threading, time, uuid

from Tools.KiCadDesignTools.core import paths

BELOW_NORMAL = 0x00004000
CORES = 4
SLOTS = 3             # heavy runs at a time on this machine (issue 190, the user 2026-12-07, on trial; one before).
                      # PCB_HEAVY_SLOTS=<n> changes it; with PCB_HEAVY_LOCK set (a benchmark's own lock) 1 unless
                      # PCB_HEAVY_SLOTS says otherwise. Slot 0's lock file is LOCK_FILE (a holder running older code
                      # counts as slot 0), slot k's is <LOCK_FILE stem>.<k>.lock; slot k's processes run on the
                      # logical processors CORES * k .. CORES * k + CORES - 1 (all on the first CORES when the
                      # machine has fewer than CORES * (k + 1)); the gap after a heavy command is kept per slot
LOCK_FILE = os.environ.get("PCB_HEAVY_LOCK") or os.path.join(tempfile.gettempdir(), "pcb_tools_heavy.lock")
LAST_FILE = os.path.splitext(LOCK_FILE)[0] + ".last"    # when the last heavy command ended, how long it ran
TOKEN_VAR = "PCB_HEAVY_TOKEN"
GAP = 2.0             # seconds between the end of one heavy command and the start of the next (PCB_HEAVY_GAP); a
                      # command that ran shorter is followed by a pause as long as it ran
WAIT = 3600.0         # seconds HeavyLock and run() wait for another holder of the lock (PCB_HEAVY_WAIT)
TELL = 60.0           # seconds between the lines that say who holds the lock while waiting
POLL = 2.0            # seconds between two looks at the lock file
WATCH = 2.0           # seconds between two looks of a holder at its own lock file (issue 313)
ENDING = 5.0          # seconds a stopped command's processes get to be gone before the slot is given back (issue 317)
STALE = 5.0           # seconds: a lock file without a readable holder is stale when it is older (issue 313; a holder
                      # writes its content right after it creates the file)
BUSY = 75             # exit code: no lock within the wait (EX_TEMPFAIL: nothing ran, try again)
TIMED_OUT = 124
VIOLATIONS = 5        # kicad-cli's exit code for "ran, found violations" (only with --exit-code-violations)
PIPE, STDOUT, DEVNULL = subprocess.PIPE, subprocess.STDOUT, subprocess.DEVNULL


class HeavyError(RuntimeError):
    """A heavy command that did not run through. returncode: its exit code (TIMED_OUT, or 0 when only an output is
    missing); output: the tail of what it printed."""

    def __init__(self, message, returncode=None, output=""):
        super().__init__(message)
        self.returncode, self.output = returncode, output


# ---------------------------------------------------------------------------------------------------- priority
def _kernel32():
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetCurrentProcess.restype = wintypes.HANDLE                  # the pseudo-handle -1: a 64-bit value on x64
    k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    return k


def slots():
    """How many heavy runs may hold the lock at a time (SLOTS, PCB_HEAVY_SLOTS; 1 with a benchmark's PCB_HEAVY_LOCK)."""
    try:
        n = int(os.environ["PCB_HEAVY_SLOTS"])
    except (KeyError, ValueError):
        n = 1 if os.environ.get("PCB_HEAVY_LOCK") else SLOTS
    return max(1, n)


def slot_file(k):
    return LOCK_FILE if k == 0 else "%s.%d.lock" % (os.path.splitext(LOCK_FILE)[0], k)


def _last_file(k):
    return os.path.splitext(slot_file(k))[0] + ".last"


def _mask(cores, slot=None):
    """The affinity mask of a slot: `cores` logical processors from cores * slot (from 0 when the machine is too small)."""
    k = _slot if slot is None else slot
    if cores * (k + 1) > (os.cpu_count() or cores):
        k = 0
    return ((1 << cores) - 1) << (cores * k)


_slot = 0                            # the slot this process holds (or its parent holds for it); 0 before any lock
_low = None                          # the cores low_priority() was called with in this process (None: never)


def low_priority(cores=CORES):
    """Below-normal priority and an affinity of `cores` logical processors for this process (inherited by children):
    those of the slot this process holds, the first slot's before it holds one (HeavyLock moves a process that
    called this to its slot's processors when it gets the lock). Returns a short description of what was set."""
    global _low
    _low = cores
    if os.name != "nt":
        try:
            os.nice(10)
        except Exception:
            pass
        return "nice +10"
    import ctypes
    k = _kernel32()
    h = k.GetCurrentProcess()
    pr = k.SetPriorityClass(h, BELOW_NORMAL)
    mask = _mask(cores)
    ok = k.SetProcessAffinityMask(h, mask)
    return "below-normal priority%s, affinity 0x%X%s" % ("" if pr else " (refused)", mask,
                                                         "" if ok else " (refused, error %d)" % ctypes.get_last_error())


def _limit_child(proc, cores):
    """The child's own priority class and affinity (not only what it inherits)."""
    if os.name != "nt":
        return
    k = _kernel32()
    h = int(proc._handle)
    k.SetPriorityClass(h, BELOW_NORMAL)
    k.SetProcessAffinityMask(h, _mask(cores))


def _alive(pid):
    if os.name == "nt":
        from ctypes import wintypes, byref
        k = _kernel32()
        h = k.OpenProcess(0x1000, False, pid)                      # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = wintypes.DWORD()
        try:
            return bool(k.GetExitCodeProcess(h, byref(code))) and code.value == 259     # STILL_ACTIVE
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


# ---------------------------------------------------------------------------------------------------- the lock
_thread_lock = threading.RLock()     # threads of one process: one heavy command at a time as well
_depth = 0                           # HeavyLock nesting in this process


def _holder(k=0):
    try:
        return json.load(open(slot_file(k), encoding="utf-8"))
    except Exception:
        return {}


def _stale(path):
    """What a stale lock file holds, (bytes, time written): its holder process is gone, or it names none and is older than
    STALE seconds (a reset leaves NUL bytes); None: held, just being written, or not there."""
    try:
        with open(path, "rb") as f:
            raw = f.read()
        t = os.path.getmtime(path)
    except OSError:
        return None
    try:
        pid = int(json.loads(raw.decode("utf-8"))["pid"])
    except Exception:
        pid = 0
    return (raw, t) if (not _alive(pid) if pid else time.time() - t > STALE) else None


def _drop_stale(path):
    """A stale lock file removed; looked at again right before, so that a lock taken meanwhile stays. -> removed."""
    seen = _stale(path)
    if seen is None or _stale(path) != seen:
        return False
    try:
        os.remove(path)
        return True
    except OSError:
        return False


def _create(path, text):
    """The lock file written if there is none. -> written."""
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except (FileExistsError, PermissionError):               # (Windows: refused while a removed one is still open)
        return False
    os.write(fd, text)
    os.close(fd)
    return True


def _mine(tok):
    """The slot whose lock file holds this token with a live holder (the lock of this process's parent), else None."""
    for k in range(slots()):
        h = _holder(k)
        if h.get("token") == tok and _alive(int(h.get("pid", 0) or 0)):
            return k
    return None


def _take_slot(k):
    """This process is in slot k from now on: its children's affinity, and its own when it called low_priority()."""
    global _slot
    _slot = k
    if _low is not None and os.name == "nt":
        kk = _kernel32()
        kk.SetProcessAffinityMask(kk.GetCurrentProcess(), _mask(_low))


def wait_seconds(wait=None):
    """How long to wait for another holder: `wait` when given, else PCB_HEAVY_WAIT, else WAIT."""
    if wait is not None:
        return float(wait)
    try:
        return float(os.environ.get("PCB_HEAVY_WAIT", WAIT))
    except ValueError:
        return WAIT


def _who(h):
    if not h.get("pid"):
        return "unreadable lock"
    return "%s (pid %s, since %s)" % (h.get("what", "?"), h.get("pid", "?"), h.get("since", "?"))


class HeavyLock:
    """with HeavyLock("build stm32h743_sdram route"): ...   -- one heavy run at a time on this machine.

    Re-entrant: inside a with-block of this process, and in a child process of the holder (the holder's token in
    PCB_HEAVY_TOKEN names the lock file's content). Another live holder: wait up to `wait` seconds (None: wait_seconds(),
    0: give up at once), printing who holds it at once and every TELL seconds; then a last line "no heavy lock after
    ..." and SystemExit(BUSY)."""

    def __init__(self, what, wait=None):
        self.what, self.wait = what, wait_seconds(wait)
        self.owner, self.old_token, self.path = False, None, None
        self.text, self.token, self.done, self.watcher = b"", None, None, None

    def __enter__(self):
        global _depth
        _thread_lock.acquire()
        try:
            if _depth == 0:
                tok = os.environ.get(TOKEN_VAR)
                k = _mine(tok) if tok else None
                if k is None:
                    self._acquire()
                else:
                    _take_slot(k)
            _depth += 1
        except BaseException:
            _thread_lock.release()
            raise
        return self

    def _acquire(self):
        t0, told = time.time(), None
        token = "%d:%s" % (os.getpid(), uuid.uuid4().hex[:12])
        while True:
            other, stale = {}, False
            for k in range(slots()):                              # the first free slot
                path = slot_file(k)
                text = json.dumps({"pid": os.getpid(), "what": self.what, "since": time.strftime("%H:%M:%S"),
                                   "token": token, "slot": k}).encode()
                if not _create(path, text):
                    other = other or _holder(k)
                    stale = _drop_stale(path) or stale            # a process that died, a reset
                    continue
                self.owner, self.old_token, self.path = True, os.environ.get(TOKEN_VAR), path
                os.environ[TOKEN_VAR] = token                     # children inherit it: the lock is theirs too
                _take_slot(k)
                self.text, self.token, self.done = text, token, threading.Event()
                self.watcher = threading.Thread(target=self._watch, daemon=True)
                self.watcher.start()
                return
            if stale:
                continue
            if True:
                waited = time.time() - t0
                if waited >= self.wait:
                    try:
                        sys.stdout.flush()                        # the reason is the last line
                    except Exception:
                        pass
                    print("no heavy lock after %.0f s: another heavy run holds %s: %s; nothing ran (exit %d)"
                          % (waited, LOCK_FILE if slots() == 1 else "every one of the %d slots, the first" % slots(),
                             _who(other), BUSY), file=sys.stderr, flush=True)
                    raise SystemExit(BUSY)
                if told is None or time.time() - told >= TELL:
                    print("waiting for the heavy lock (%.0f of %.0f s): %s" % (waited, self.wait, _who(other)),
                          file=sys.stderr, flush=True)
                    told = time.time()
                time.sleep(max(0.05, min(POLL, self.wait - waited)))

    def _watch(self):
        """Issue 313: this holder's lock file is there as long as the lock is held: gone, it is put back when the slot is
        free; said once each time (another run in the slot: one more than SLOTS until one of them ends). No stop."""
        said = None
        while not self.done.wait(WATCH):
            try:
                with open(self.path, "rb") as f:
                    h = json.loads(f.read().decode("utf-8"))
                if h.get("token") == self.token:
                    said = None
                    continue
            except FileNotFoundError:
                h = None
            except Exception:                                     # being written, or left unreadable
                h = {}
            try:
                back = (h is None or _drop_stale(self.path)) and _create(self.path, self.text)
            except OSError:
                back = False
            if back:
                now = "put back"
            else:
                now = "the slot is taken by %s" % _who(h or {})
            if now != said:
                print("the heavy lock of this run (%s, pid %d) was gone from %s: %s"
                      % (self.what, os.getpid(), self.path, now), file=sys.stderr, flush=True)
            said = now

    def __exit__(self, *exc):
        global _depth
        _depth -= 1
        try:
            if self.owner:
                self.done.set()                                   # before the file goes: nobody puts it back
                self.watcher.join()
                try:
                    mine = json.load(open(self.path, encoding="utf-8")).get("token") == os.environ.get(TOKEN_VAR)
                except Exception:
                    mine = False
                for _ in range(20 if mine else 0):                # Windows refuses it while another run reads the file:
                    try:                                          # left there it would block the slot as long as this
                        os.remove(self.path)                      # process lives (issue 313); a second at most
                        break
                    except FileNotFoundError:
                        break
                    except OSError:
                        time.sleep(0.05)
                if self.old_token is None:
                    os.environ.pop(TOKEN_VAR, None)
                else:
                    os.environ[TOKEN_VAR] = self.old_token
                self.owner = False
        finally:
            _thread_lock.release()
        return False


# ---------------------------------------------------------------------------------------------------- the gap
def gap_seconds(gap=None):
    if gap is not None:
        return float(gap)
    try:
        return float(os.environ.get("PCB_HEAVY_GAP", GAP))
    except ValueError:
        return GAP


def _pause(gap):
    g = gap_seconds(gap)
    try:
        end, took = (float(x) for x in open(_last_file(_slot), encoding="utf-8").read().split())
    except Exception:
        return
    g = min(g, took)
    w = end + g - time.time()
    if 0 < w <= g:
        time.sleep(w)


def _ended(t0):
    try:
        t = time.time()
        with open(_last_file(_slot), "w", encoding="utf-8") as f:
            f.write("%.3f %.3f" % (t, t - t0))
    except OSError:
        pass


# ---------------------------------------------------------------------------------------------------- a command's processes
def _job_api():
    """kernel32 with the job object calls, ntdll, and the two structures they fill."""
    import ctypes
    from ctypes import wintypes as w

    class Basic(ctypes.Structure):                                 # JOBOBJECT_BASIC_LIMIT_INFORMATION
        _fields_ = [("PerProcessUserTimeLimit", w.LARGE_INTEGER), ("PerJobUserTimeLimit", w.LARGE_INTEGER),
                    ("LimitFlags", w.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", w.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", w.DWORD), ("SchedulingClass", w.DWORD)]

    class Limits(ctypes.Structure):                                # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        _fields_ = [("Basic", Basic), ("IoInfo", ctypes.c_ulonglong * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]

    class Count(ctypes.Structure):                                 # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION
        _fields_ = [("Times", w.LARGE_INTEGER * 4), ("TotalPageFaultCount", w.DWORD), ("TotalProcesses", w.DWORD),
                    ("ActiveProcesses", w.DWORD), ("TotalTerminatedProcesses", w.DWORD)]
    k = _kernel32()
    k.CreateJobObjectW.restype = w.HANDLE
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.QueryInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.c_void_p]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    k.TerminateJobObject.argtypes = [w.HANDLE, w.UINT]
    n = ctypes.WinDLL("ntdll")
    n.NtResumeProcess.argtypes = [w.HANDLE]
    n.NtResumeProcess.restype = ctypes.c_long
    return k, n, Limits, Count


class _Tree:
    """The processes of one command, to be ended together (issue 317): a solver worker that lived on after the timeout
    computed without a slot and held the output pipe open.

    Windows: a job object of its own, nested in the caller's when there is one (a run() inside a run()), with
    kill-on-close: this process killed, the last handle closes and the tree goes too. The command is created suspended
    (`flags`) and starts running only once it is in the job (`take`), so every process it starts is in it as well.
    Elsewhere: the command's process group."""

    def __init__(self):
        self.job, self.flags, self.stopped = None, 0, False
        if os.name != "nt":
            return
        self.k, self.n, self.Limits, self.Count = _job_api()
        self.flags = 0x4                                           # CREATE_SUSPENDED
        self.job = self.k.CreateJobObjectW(None, None)             # the handle is not inherited
        if self.job and not self._on_close(0x2000):                # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            self._close()

    def _on_close(self, flag):
        import ctypes
        x = self.Limits()
        x.Basic.LimitFlags = flag
        return self.k.SetInformationJobObject(self.job, 9, ctypes.byref(x), ctypes.sizeof(x))

    def _close(self):
        self.k.CloseHandle(self.job)
        self.job = None

    def take(self, p):
        """The command just created: into the job, then let run."""
        if os.name != "nt":
            return
        import ctypes
        h = int(p._handle)
        if self.job and not self.k.AssignProcessToJobObject(self.job, h):
            self._close()
        if not self.job:                                           # it runs all the same, as before issue 317
            print("no job object for pid %d (error %d): a stop would end this process only, not its children"
                  % (p.pid, ctypes.get_last_error()), file=sys.stderr, flush=True)
        if self.n.NtResumeProcess(h) < 0:
            raise HeavyError("pid %d could not be started (it was created suspended)" % p.pid)

    def end(self, p):
        """A stop: the whole tree; back when it is gone (ENDING seconds at most)."""
        self.stopped = True
        if os.name != "nt":
            import signal
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            return
        if not self.job:
            return p.kill()
        import ctypes
        self.k.TerminateJobObject(self.job, 1)
        c, t = self.Count(), time.time()
        while self.k.QueryInformationJobObject(self.job, 1, ctypes.byref(c), ctypes.sizeof(c), None) and c.ActiveProcesses:
            if time.time() - t > ENDING:
                print("%d processes of the stopped command (pid %d) are still ending" % (c.ActiveProcesses, p.pid),
                      file=sys.stderr, flush=True)
                break
            time.sleep(0.01)

    def let_go(self):
        """The command is over. It ended by itself: what it left behind lives on; after a stop the close ends any rest."""
        if self.job:
            if not self.stopped:
                self._on_close(0)
            self._close()


# ---------------------------------------------------------------------------------------------------- run
def decode(data):
    """A child's output bytes as text: UTF-8 (the Tools), else the console code page (kicad-cli's messages)."""
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("mbcs" if os.name == "nt" else "latin-1", "replace")


def _tail(data, n=20):
    if isinstance(data, bytes):
        data = decode(data)
    return "\n".join((data or "").strip().splitlines()[-n:])


def run(argv, *, check=False, ok=(0,), outputs=(), env=None, cwd=None, timeout=None, stdout=PIPE, stderr=PIPE,
        input=None, text=False, encoding=None, errors=None, gap=None, wait=None, cores=CORES):
    """One heavy command (see the module text) -> subprocess.CompletedProcess with .timed_out and .missing.

    env: variables set on top of this process's environment. stdout / stderr: as for subprocess (PIPE: captured,
    None: passed through, a file). outputs: files the command must write (removed first)."""
    argv = [str(a) for a in argv]
    low_priority(cores)
    with HeavyLock(" ".join(os.path.basename(a) if i == 0 else a for i, a in enumerate(argv[:4])), wait=wait):
        _pause(gap)
        for f in outputs:
            if os.path.exists(f):
                os.remove(f)
        e = dict(os.environ)                                      # now with the token of the lock
        e.update({k: str(v) for k, v in (env or {}).items()})
        for s in (sys.stdout, sys.stderr):                        # a child that writes to the same console comes after
            try:
                s.flush()
            except Exception:
                pass
        t0 = time.time()
        tree, p, timed_out = _Tree(), None, False
        try:
            p = subprocess.Popen(argv, stdin=DEVNULL if input is None else PIPE, stdout=stdout, stderr=stderr, cwd=cwd,
                                 env=e, creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) | tree.flags,
                                 text=text, encoding=encoding, errors=errors,
                                 **({} if os.name == "nt" else {"process_group": 0}))
            _limit_child(p, cores)
            tree.take(p)
            try:
                out, err = p.communicate(input, timeout=timeout)
            except subprocess.TimeoutExpired:
                tree.end(p)
                out, err = p.communicate()                        # what it had printed until then
                timed_out = True
        except BaseException:
            if p is not None:
                tree.end(p)
                p.kill()                                          # (not in the job yet: nothing else started)
                p.wait()
            raise
        finally:
            tree.let_go()
            if p is not None:
                _ended(t0)
    r = subprocess.CompletedProcess(argv, TIMED_OUT if timed_out else p.returncode, out, err)
    r.timed_out = timed_out
    r.missing = [f for f in outputs if not os.path.isfile(f)]
    if check and (timed_out or (ok is not None and r.returncode not in ok) or r.missing):
        why = ("timed out after %s s" % timeout if timed_out else
               "exit %d" % r.returncode if ok is not None and r.returncode not in ok else
               "no %s" % ", ".join(r.missing))
        said = "\n".join(x for x in (_tail(out), _tail(err)) if x)
        raise HeavyError("%s failed to run: %s%s" % (" ".join(argv), why, ("\n" + said) if said else ""), r.returncode, said)
    return r


def kicad_cli(*args, check=True, ok=None, **kw):
    """kicad-cli <args> through run(); check=True: a non-zero exit (5 too with --exit-code-violations) or a missing
    output raises HeavyError."""
    if ok is None:
        ok = (0, VIOLATIONS) if "--exit-code-violations" in args else (0,)
    return run([paths.KICAD_CLI] + [str(a) for a in args], check=check, ok=ok, **kw)


def kicad_py(target, *args, check=False, cwd=None, **kw):
    """KiCad's python on a Tools module ("Tools.KiCadDesignTools.x.y", run with -m from the repository root) or a
    script file, through run(); check=False: the exit code is the tool's verdict."""
    head = ["-m", target] if target.startswith("Tools.") else [target]
    return run([paths.KICAD_PY] + head + [str(a) for a in args], check=check, cwd=cwd or paths.REPO, **kw)


def rest(seconds=20):
    if seconds > 0:
        time.sleep(seconds)


# ---------------------------------------------------------------------------------------------------- KiCad's state
def kicad_lock(folder):
    """KiCad's lock files in `folder` (listdir sees hidden files too)."""
    try:
        return sorted(f for f in os.listdir(folder) if f.endswith(".lck"))
    except OSError:
        return []


def running(names=("kicad-cli.exe", "kicad.exe", "pcbnew.exe")):
    if os.name != "nt":
        return []
    r = subprocess.run(["tasklist", "/NH"], capture_output=True)
    out = r.stdout.decode("utf-8", "replace").lower()
    return [n for n in names if n.lower() in out]
