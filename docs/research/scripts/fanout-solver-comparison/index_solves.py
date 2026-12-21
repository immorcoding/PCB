"""List G's dumped solves: file, class, limit, hard, info (vars, cons, seconds, status, objective, bound), nodes,
integer variables, non-zeros, file time. Light (unpickling only). Anaconda python:
    python index_solves.py > solves_index.txt"""
import glob, os, pickle, time
import numpy as np

D = "E:/Projects/claude_workspace/temp/pcb-scratch/G-work/solves"
for p in sorted(glob.glob(D + "/solve_*.pkl")):
    d = pickle.load(open(p, "rb"))
    c, A, lo, hi, integ, lb, ub, opts = d["args"]
    i = d["info"]
    print("%s %s cls=%s limit=%.0f hard=%s vars=%d int=%d cons=%d nnz=%d sec=%s st=%s obj=%s bnd=%s nodes=%s opts=%s" % (
        os.path.basename(p), time.strftime("%H:%M:%S", time.localtime(os.path.getmtime(p))), d["cls"], d["limit"], d["hard"],
        len(c), int(np.sum(integ)), A.shape[0], A.nnz, i.get("seconds"), i.get("status"), i.get("objective"), i.get("bound"),
        d["nodes"], {k: v for k, v in opts.items()}), flush=True)
