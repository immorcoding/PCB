"""The runs' tables and curves from their JSON results and logs. Anaconda python: python parse.py <exp> (e1 | e2 | e3)
HiGHS (1.2 in scipy's stdout log, 1.16 in <tag>.json.log): every B&B table row (BestBound, BestSol, time); presolve
time from the report; the root ends at the last row with 0 nodes processed. CP-SAT: the callback's solutions, the
log's presolve. Times are the solver's own (from the solve's start). Writes <exp>_table.md and <exp>_curves.png."""
import glob, json, os, re, sys

HIGH = 120
exp = sys.argv[1]
X = os.path.dirname(os.path.abspath(__file__))
row = re.compile(r"^\s*([A-Za-z]?)\s+(\d+k?)\s+(\d+k?)\s+(\d+k?)\s+[\d.]+%\s+(\S+)\s+(\S+)\s+(\S+)\s+\S+\s+\S+\s+\S+\s+\S+\s+([\d.]+)s\s*$")


def fnum(s):
    try:
        return float(s)
    except ValueError:
        return {"inf": float("inf"), "-inf": float("-inf")}.get(s.lower(), None)


def out(v):
    return None if v is None or v in (float("inf"), float("-inf")) else round(-v - HIGH, 1)


if exp == "e3":                                             # the cost model: objective and bound as they are
    out = lambda v: None if v is None or v in (float("inf"), float("-inf")) else v


def highs_log(path):
    rows, pres = [], None
    for ln in open(path, encoding="utf-8", errors="replace"):
        m = row.match(ln)
        if m:
            rows.append({"src": m.group(1), "proc": int(m.group(2).rstrip("k")) * (1000 if m.group(2).endswith("k") else 1), "bound": fnum(m.group(5)), "sol": fnum(m.group(6)), "t": float(m.group(8))})
        m2 = re.match(r"^\s+([\d.]+) \((?:presolve|Presolve)\)", ln)
        if m2:
            pres = float(m2.group(1))
    root = max([r["t"] for r in rows if r["proc"] == 0] or [None]) if rows else None
    curve, best = [], None
    for r in rows:
        if r["sol"] is not None and r["sol"] != float("inf") and (best is None or r["sol"] < best):
            best = r["sol"]
            curve.append({"t": r["t"], "out": out(r["sol"]), "bound_out": out(r["bound"])})
    return {"presolve": pres, "first_row": rows[0]["t"] if rows else None, "root_end": root, "curve": curve,
            "bounds": [(r["t"], out(r["bound"])) for r in rows]}


def cpsat_log(path):
    pres = None
    for ln in open(path, encoding="utf-8", errors="replace"):
        m = re.search(r"Presolve summary|presolve.*?([\d.]+)s", ln)
        m2 = re.match(r"^#(?:Model|Bound|Done|\d+)\s+([\d.]+)s", ln)
        if m2 and pres is None and ln.startswith("#Model"):
            pres = float(m2.group(1))
    return {"presolve": pres}


res = []
for jp in sorted(glob.glob(os.path.join(X, "%s_*.json" % exp))):
    tag = os.path.basename(jp)[:-5]
    d = json.load(open(jp))
    e = {"tag": tag, "solver": d["solver"], "status": d.get("status"), "out": d.get("out"), "solve_s": d.get("solve_s"),
         "read_build_s": d.get("build_s"), "nodes": d.get("nodes", d.get("branches")), "peak_mb": d.get("peak_working_set_mb"),
         "bound_out": out(d.get("bound"))}
    if d["solver"] == "scipy-highs":
        L = highs_log(os.path.join(X, tag + ".log"))
    elif d["solver"] == "highspy":
        L = highs_log(jp + ".log")
    else:
        L = cpsat_log(jp + ".log")
        L["curve"] = [{"t": q["t"], "out": q["out"], "bound_out": out(q.get("bound"))} for q in d.get("curve", [])]
    e.update({k: L.get(k) for k in ("presolve", "first_row", "root_end")})
    e["curve"] = L.get("curve") or []
    full = [q["t"] for q in e["curve"] if q["out"] is not None and q["out"] >= 251 - 1e-6]
    e["first_all_out"] = full[0] if full else None
    e["first_sol"] = e["curve"][0]["t"] if e["curve"] else None
    e["proof"] = e["solve_s"] if str(e["status"]) in ("0", "HighsModelStatus.kOptimal", "OPTIMAL") else None
    res.append(e)
with open(os.path.join(X, exp + "_table.md"), "w") as f:
    f.write("| run | solver | status | out | bound | first solution s | first all-out s | proof s | presolve s | root ends s | nodes | peak MB | read+build s |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|\n")
    for e in res:
        f.write("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |\n" % tuple(e.get(k) for k in (
            "tag", "solver", "status", "out", "bound_out", "first_sol", "first_all_out", "proof", "presolve", "root_end", "nodes",
            "peak_mb", "read_build_s")))
    f.write("\ncurves (solver seconds: balls out of 251)\n\n")
    for e in res:
        f.write("- %s: %s\n" % (e["tag"], ", ".join("%.1f: %s" % (q["t"], q["out"]) for q in e["curve"])))
print(open(os.path.join(X, exp + "_table.md")).read())
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for e in res:
        if e["curve"]:
            ts = [q["t"] for q in e["curve"]] + [e["solve_s"]]
            ys = [q["out"] for q in e["curve"]] + [e["curve"][-1]["out"]]
            ax.step(ts, ys, where="post", label="%s (%s)" % (e["tag"], e["solver"]))
    ax.set_xlabel("seconds from the solve's start")
    ax.set_ylabel("low-priority balls out (of 251)")
    ax.set_title("%s: incumbents" % exp)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(X, exp + "_curves.png"), dpi=110)
except Exception as ex:
    print("no png:", ex)
