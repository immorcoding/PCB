"""Before a timing run: every python / kicad process with its CPU seconds, sampled twice 5 s apart; a process that used
more than 0.5 CPU s in those 5 s is busy. Prints the list and BUSY / QUIET. Anaconda python (psutil)."""
import os, time
import psutil

names = ("python", "kicad", "pcbnew", "eeschema")


def snap():
    out = {}
    for p in psutil.process_iter(["pid", "name", "cmdline", "cpu_times", "create_time"]):
        n = (p.info["name"] or "").lower()
        if any(n.startswith(k) for k in names) and p.info["pid"] != os.getpid():
            ct = p.info["cpu_times"]
            out[p.info["pid"]] = (n, (ct.user + ct.system) if ct else 0.0, " ".join(p.info["cmdline"] or [])[:150])
    return out


a = snap()
time.sleep(5)
b = snap()
busy = []
for pid, (n, cpu, cmd) in sorted(b.items()):
    d = cpu - a.get(pid, (n, cpu, cmd))[1]
    print("%6d %-14s cpu %8.1f s (+%.1f in 5 s) %s" % (pid, n, cpu, d, cmd))
    if d > 0.5:
        busy.append(pid)
print("BUSY %s" % busy if busy else "QUIET", "| system cpu %.0f %%" % psutil.cpu_percent(interval=2))
