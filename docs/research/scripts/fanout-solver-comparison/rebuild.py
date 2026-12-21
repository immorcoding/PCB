"""Rebuild G's level-3 strict low-priority count (stage "level 3", model._low_level -> low_batch -> _low_count) from
G's dump U1_low.pkl on a freshly loaded problem, and write the model's arrays (the args model.Lp._solve1 hands to
milp) without solving it. Run with cwd = the 0234f6a snapshot (code_0234f6a), solver python, PYTHONHASHSEED=0:

    python rebuild.py <m1|m2> <out.pkl>

m1: the board's own data (a check of the rebuild: it must give solve_014's model).
m2: the same with L5 an allowed signal layer of U1: a copy of core/fan.toml (and fan_plan.toml beside it) in
    solver-exp/exp2 with [bga.U1] layers += L5, and board.toml's L5 (role "ground") also counted as a signal layer
    (config.Board.signal_layers patched; its role stays "ground" for everything else).

The dumped BGA's state is moved onto the fresh one: an attribute whose dumped value differs from the fresh load of the
board's own data (m1's) is state the run set (taken from the dump); an equal one is the data's (taken from the fresh
load, with L5 under m2). Each ball likewise, but its `layers` (fresh). Everything taken is listed."""
import copy, json, os, pickle, sys, time
os.environ["FANOUT_SOLVE_DUMP"] = "E:/Projects/claude_workspace/temp/pcb-scratch/solver-exp/nodump"   # labels only (raised before any dump)
sys.path.insert(0, os.getcwd())
from Tools.KiCadDesignTools.core import config
from Tools.KiCadDesignTools.planning.fanout import data, model

BOARD = "E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools/rk3568_ddr3_core"
DUMP = "E:/Projects/claude_workspace/temp/pcb-scratch/G-work/dump/U1_low.pkl"
EXP2 = "E:/Projects/claude_workspace/temp/pcb-scratch/solver-exp/exp2"


class Stop(Exception):
    pass


def pk(v):
    try:
        return pickle.dumps(v, protocol=4)
    except Exception:
        return None


def main():
    mode, outp = sys.argv[1], sys.argv[2]
    rep = {"mode": mode}
    t0 = time.time()
    P1 = data.load(BOARD)
    F1 = P1.bgas["U1"]
    if mode == "m2":
        o_sig = config.Board.signal_layers
        config.Board.signal_layers = lambda self: [l.L for l in self.layers if l.role in ("signal", "mixed") or l.L == "L5"]
        P = data.load(BOARD, fan_path=EXP2 + "/fan.toml")
        config.Board.signal_layers = o_sig
    else:
        P = data.load(BOARD)
    F = P.bgas["U1"]
    rep["layers"] = {"fresh_m1": list(F1.layers), "fresh": list(F.layers), "sig": list(F.sig_layers)}
    D = pickle.load(open(DUMP, "rb"))
    B = D["B"]
    rep["dump_layers"] = list(B.layers)
    taken, kept = [], []
    for k, v in vars(B).items():
        if k == "balls":
            continue
        if k in vars(F1) and pk(getattr(F1, k)) is not None and pk(getattr(F1, k)) == pk(v):
            kept.append(k)                                   # the data's: the fresh one (L5 under m2)
            continue
        taken.append(k)
        setattr(F, k, v)
    for k in vars(F1):
        if k not in vars(B) and k not in ("balls",):
            pass
    bt = {}
    for n, b in B.balls.items():
        fb, f1 = F.balls[n], F1.balls[n]
        for k, v in vars(b).items():
            if k in vars(f1) and pk(getattr(f1, k)) == pk(v):
                continue
            setattr(fb, k, v)
            bt[k] = bt.get(k, 0) + 1
    rep["taken"] = sorted(taken)
    rep["kept_fresh"] = sorted(kept)
    rep["ball_attrs_taken"] = bt
    rep["left"] = D.get("left")
    P.bgas["U1"] = F
    raw_high, rec, kept_, limit = copy.deepcopy(D["raw_high"]), D["rec"], D["kept"], D["limit"]
    caught = {}

    def cap_hard(args, lim):
        caught["args"], caught["limit"] = args, lim
        raise Stop()
    model._milp_hard = cap_hard
    model._milp = lambda *a: cap_hard(a, None)
    o_s1 = model.Lp._solve1

    def s1(self, limit, *a, **k):
        caught["cls"], caught["nominal"] = self.cls, limit
        caught["labels"] = getattr(self, "dump_labels", None)
        return o_s1(self, limit, *a, **k)
    model.Lp._solve1 = s1
    t1 = time.time()
    try:
        model._low_level(P, F, raw_high, rec, kept_, limit)
    except Stop:
        pass
    rep["build_seconds"] = round(time.time() - t1, 1)
    a = caught.get("args")
    if a is None:
        rep["error"] = "no solve caught"
    else:
        c, A, lo, hi, integ, lb, ub, opts = a
        rep["model"] = {"cls": caught.get("cls"), "nominal_limit": caught.get("nominal"), "vars": len(c), "int": int(integ.sum()),
                        "rows": A.shape[0], "nnz": int(A.nnz), "options": {k: v for k, v in opts.items()}}
        pickle.dump({"args": a, "cls": caught.get("cls"), "limit": caught.get("nominal"), "labels": caught.get("labels")},
                    open(outp, "wb"), protocol=4)
    rep["seconds"] = round(time.time() - t0, 1)
    json.dump(rep, open(outp + ".json", "w"), indent=1, default=str)
    print("REBUILD", json.dumps({k: rep.get(k) for k in ("mode", "layers", "model", "build_seconds", "error")}, default=str), flush=True)
    print("TAKEN", rep["taken"], rep["ball_attrs_taken"], flush=True)


if __name__ == "__main__":
    main()
