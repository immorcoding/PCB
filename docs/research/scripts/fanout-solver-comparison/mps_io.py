"""Free-format MPS for the dumped models (numpy only; both pythons). The model: minimise c x, lo <= A x <= hi,
lb <= x <= ub, x_j integer where integ_j = 1. Every bound is written explicitly (no reader defaults involved); rows
without a finite side are left out (none in these models); a row with lo < hi both finite is G lo with RANGE hi - lo.

    write(path, c, A, lo, hi, integ, lb, ub)      A: scipy sparse (csr / csc) or (indptr, indices, data, shape) by column
    read(path) -> dict(c, lo, hi, integ, lb, ub, cols: (indptr, indices, data) by column, shape)
    python mps_io.py <model.pkl> <out.mps>   (Anaconda: writes the dumped args' model, reads it back, compares)"""
import sys
import numpy as np

INF = float("inf")


def _f(v):
    v = float(v)
    return str(int(v)) if v.is_integer() and abs(v) < 1e15 else repr(v)


def write(path, c, A, lo, hi, integ, lb, ub):
    A = A.tocsc()
    n, m = len(c), A.shape[0]
    kinds = []
    with open(path, "w", newline="\n") as f:
        f.write("NAME fanout\nROWS\n N obj\n")
        for i in range(m):
            l, h = lo[i], hi[i]
            k = "E" if l == h else "G" if np.isfinite(l) else "L" if np.isfinite(h) else None
            if k is None:
                raise ValueError("free row %d" % i)
            kinds.append(k)
            f.write(" %s r%d\n" % (k, i))
        f.write("COLUMNS\n")
        intmode = False
        for j in range(n):
            if bool(integ[j]) != intmode:
                f.write(" M%d 'MARKER' '%s'\n" % (j, "INTORG" if integ[j] else "INTEND"))
                intmode = bool(integ[j])
            parts = []
            if c[j] != 0:
                parts.append("obj %s" % _f(c[j]))
            for p in range(A.indptr[j], A.indptr[j + 1]):
                parts.append("r%d %s" % (A.indices[p], _f(A.data[p])))
            if not parts:
                parts.append("obj 0")
            for q in parts:
                f.write(" x%d %s\n" % (j, q))
        if intmode:
            f.write(" M%d 'MARKER' 'INTEND'\n" % n)
        f.write("RHS\n")
        for i in range(m):
            v = lo[i] if kinds[i] in "EG" else hi[i]
            if v != 0:
                f.write(" rhs r%d %s\n" % (i, _f(v)))
        f.write("RANGES\n")
        for i in range(m):
            if kinds[i] == "G" and np.isfinite(hi[i]):
                f.write(" rng r%d %s\n" % (i, _f(hi[i] - lo[i])))
        f.write("BOUNDS\n")
        for j in range(n):
            l, u = lb[j], ub[j]
            if l == u:
                f.write(" FX bnd x%d %s\n" % (j, _f(l)))
                continue
            if np.isfinite(l):
                f.write(" LO bnd x%d %s\n" % (j, _f(l)))
            else:
                f.write(" MI bnd x%d\n" % j)
            if np.isfinite(u):
                f.write(" UP bnd x%d %s\n" % (j, _f(u)))
            else:
                f.write(" PL bnd x%d\n" % j)
        f.write("ENDATA\n")


def read(path):
    rows, kinds, cols = {}, [], {}
    c, integ, ci, cr, cv = [], [], [], [], []
    rhs, rng, bnd = {}, {}, {}
    sec, intmode = None, False
    with open(path) as f:
        for line in f:
            if not line.strip():
                continue
            if not line.startswith(" "):
                sec = line.split()[0]
                continue
            t = line.split()
            if sec == "ROWS":
                if t[0] != "N":
                    rows[t[1]] = len(kinds)
                    kinds.append(t[0])
            elif sec == "COLUMNS":
                if len(t) == 3 and t[1] == "'MARKER'":
                    intmode = t[2] == "'INTORG'"
                    continue
                j = cols.get(t[0])
                if j is None:
                    j = cols[t[0]] = len(c)
                    c.append(0.0)
                    integ.append(1 if intmode else 0)
                for k in range(1, len(t), 2):
                    if t[k] == "obj":
                        c[j] = float(t[k + 1])
                    else:
                        ci.append(j), cr.append(rows[t[k]]), cv.append(float(t[k + 1]))
            elif sec == "RHS":
                for k in range(1, len(t), 2):
                    rhs[rows[t[k]]] = float(t[k + 1])
            elif sec == "RANGES":
                for k in range(1, len(t), 2):
                    rng[rows[t[k]]] = float(t[k + 1])
            elif sec == "BOUNDS":
                bnd.setdefault(cols[t[2]], []).append((t[0], float(t[3]) if len(t) > 3 else None))
    n, m = len(c), len(kinds)
    lo, hi = np.full(m, -INF), np.full(m, INF)
    for i, k in enumerate(kinds):
        v = rhs.get(i, 0.0)
        if k == "E":
            lo[i] = hi[i] = v
        elif k == "G":
            lo[i] = v
            if i in rng:
                hi[i] = v + abs(rng[i])
        else:
            hi[i] = v
    integ = np.array(integ)
    lb, ub = np.zeros(n), np.where(integ == 1, INF, INF)
    for j, bs in bnd.items():
        for k, v in bs:
            if k == "FX":
                lb[j] = ub[j] = v
            elif k == "LO":
                lb[j] = v
            elif k == "UP":
                ub[j] = v
            elif k == "MI":
                lb[j] = -INF
            elif k == "PL":
                ub[j] = INF
    ci, cr, cv = np.array(ci), np.array(cr), np.array(cv)
    order = np.lexsort((cr, ci))
    ci, cr, cv = ci[order], cr[order], cv[order]
    indptr = np.zeros(n + 1, dtype=np.int64)
    np.add.at(indptr, ci + 1, 1)
    indptr = np.cumsum(indptr)
    return {"c": np.array(c), "lo": lo, "hi": hi, "integ": integ, "lb": lb, "ub": ub, "cols": (indptr, cr, cv), "shape": (m, n)}


if __name__ == "__main__":
    import pickle, time
    from scipy.sparse import csc_matrix
    d = pickle.load(open(sys.argv[1], "rb"))
    c, A, lo, hi, integ, lb, ub, opts = d["args"]
    t = time.time()
    write(sys.argv[2], c, A, lo, hi, integ, lb, ub)
    print("written %.1f s" % (time.time() - t))
    t = time.time()
    r = read(sys.argv[2])
    print("read %.1f s" % (time.time() - t))
    B = csc_matrix((r["cols"][2], r["cols"][1], r["cols"][0]), shape=r["shape"])
    A = A.tocsc()
    ok = {"c": np.array_equal(r["c"], c), "lo": np.array_equal(r["lo"], lo), "hi": np.array_equal(r["hi"], hi),
          "integ": np.array_equal(r["integ"], integ), "lb": np.array_equal(r["lb"], lb), "ub": np.array_equal(r["ub"], ub),
          "A": A.shape == B.shape and (A != B).nnz == 0}
    print("SAME", ok, "vars", len(c), "int", int(integ.sum()), "rows", A.shape[0], "nnz", A.nnz)
