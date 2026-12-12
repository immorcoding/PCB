"""Stage 4n data tables (issue 99): official EVB1 / LP4X vs C vs E, markdown + csv, and the unplaced parts of E.
Reads counts_raw.json (count2.py), extra_raw.json (extra.py), small.txt (chk_small.py), the products of C and E, their
DRC JSON, fan-out check text and run logs. python -I scripts/tables.py -> counts.md, counts.csv, unplaced_E.md"""
import collections, csv, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clib2 import BASE, S4M, MUST

WT = "E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools/rk3568_ddr3_core"
J = lambda p: json.load(open(p, encoding="utf-8"))
CNT = J(os.path.join(BASE, "counts_raw.json"))
EXT = J(os.path.join(BASE, "extra_raw.json"))
SMALL = open(os.path.join(BASE, "small.txt"), encoding="utf-8").read()
PROD = {"C": os.path.join(S4M, "verC"), "E": os.path.join(BASE, "verE")}
DRC = {"C": WT + "/review/stage4m/logs_C/drc.json", "E": os.path.join(BASE, "logs_E", "drc.json")}
CHK = {"C": WT + "/review/stage4m/logs_C/fanout_check.txt", "E": os.path.join(BASE, "logs_E", "fanout_check.txt")}
LOG = {"C": WT + "/review/stage4m/logs_C/solve.log", "E": os.path.join(BASE, "logs_E", "solve.log")}
POST = {"E": os.path.join(BASE, "logs_E", "post.txt")}
COLS = ["evb1", "lp4x", "C", "E"]
HEAD = {"evb1": "EVB1", "lp4x": "LP4X", "C": "C (stage4-verC)", "E": "E (stage4-verE)"}
CLASS_W = {"M20": 0.3, "R20": 0.3, "R21": 0.3, "U20": 0.3, "U21": 0.3, "V17": 0.3, "V18": 0.3, "V19": 0.4}
U = {b: J(os.path.join(PROD[b], "fan_assign.json"))["bga"]["U1"] for b in PROD}
G = {b: J(os.path.join(PROD[b], "fan_geom.json"))["bga"]["U1"] for b in PROD}
rows = []


def row(name, f):
    rows.append([name] + [f(b) for b in COLS])


def st(s):
    return "—" if not s else "%.3f / %.3f / %.3f" % (s["min"], s["p10"], s["median"])


def ours(fn):
    return lambda b: fn(b) if b in PROD else "—"


row("Real balls out", ours(lambda b: "%s / %s" % (U[b]["solve"]["real"]["out"], U[b]["solve"]["real"]["of"])))
row("Pairs out as a unit (of the pairs the tool knows)", ours(lambda b: "%s (of %s; classes %s)" % (
    U[b]["totals"]["pairs_unit"], U[b]["totals"]["pairs"],
    U[b]["totals"].get("pairs_detail", {}).get("classes", "DDR CK, DQS0-3 only"))))
row("Placeholders out", ours(lambda b: "%s / %s" % (U[b]["totals"]["placeholder_out"], U[b]["totals"]["placeholder"])))
row("Pairs by net name, non-DDR: split by layer or edge (board)", lambda b: (
    "%d of %d" % (len(EXT[b]["pairs_split"]), EXT[b]["pairs_named"])) if b != "lp4x" else "not measured (exits not on tracks)")


def parts(b):
    p = EXT[b]["parts_by_pkg"]
    n = sum(p.values())
    s = "0201 %d, 0402 %d, 0603 %d" % (p.get("0201", 0), p.get("0402", 0), p.get("0603", 0))
    if b in PROD:
        return "%d / %d (%s)" % (U[b]["capacitors"]["totals"]["placed"], U[b]["capacitors"]["totals"]["wanted"], s)
    return "%d in field (%s)" % (n, s)


row("Back-side parts placed / wanted (by package, in field)", parts)
row("Body overlaps / courtyard (body + 0.15) overlaps / pad overlaps", lambda b: "%d / %d / %d" % (
    len(EXT[b]["overlap_body"]), len(EXT[b]["overlap_courtyard_body015"]), len(EXT[b]["overlap_pad"])))
row("Pad-to-pad gap to the nearest other part, mm (min / 10th pct / median)", lambda b: st(EXT[b]["gap_pad"]))
row("Pad-to-pad gap, other-net pads only, mm (min / 10th pct / median)", lambda b: st(EXT[b]["gap_pad_other_net"]))
row("Body-to-body gap, mm (min / 10th pct / median)", lambda b: st(EXT[b]["gap_body"]))
row("Parts at 45 deg", lambda b: "%d" % len(EXT[b]["at45"]))
row("GND vias serving 1 / 2 / 3+ parts", lambda b: "%(1)d / %(2)d / %(3+)d" % EXT[b]["vias_serving"]["gnd"])
row("Supply vias serving 1 / 2 / 3+ parts", lambda b: "%(1)d / %(2)d / %(3+)d" % EXT[b]["vias_serving"]["supply"])


def stub(k):
    def f(b):
        s = EXT[b]["stubs"][k]
        L = s["stub_len"]
        x = "%d on via / %d on stub" % (s["on_via"], s["on_stub"])
        if s["by_pour"]:
            x += " / %d by pour" % s["by_pour"]
        if s["none"] + s["track_no_via"]:
            x += " / %d other" % (s["none"] + s["track_no_via"])
        return x + ("; stub median %.2f, max %.2f" % (L["median"], L["max"]) if L else "")
    return f


row("GND pads: on via / on stub; stub length mm", stub("gnd"))
row("Supply pads: on via / on stub; stub length mm", stub("supply"))


def must(b):
    m = CNT[b]["must"]
    tot = ok = ge = 0.0
    seen = set()
    for n, r in m.items():
        k = r.get("via") and tuple(r["via"])
        if not k or k in seen or r.get("pieces") is None:
            continue
        seen.add(k)
        for w, L, Ly in r["pieces"]:
            tot += L
            ok += L if w >= CLASS_W[n] - 1e-6 else 0
            ge += L if w >= 0.2 - 1e-6 else 0
    return "class width %.1f %% / >= 0.2 %.1f %% of %.1f mm" % (ok / tot * 100, ge / tot * 100, tot) if tot else "—"


row("Must small supplies (M20 R20 R21 U20 U21 V17 V18 V19), non-L1 in field", must)
sm = dict(re.findall(r"^(\w+) nets \d+ balls \d+ len [\d.]+ share ([\d.]+)%", SMALL, re.M))
row("Small supplies >= 0.2 mm share (per-net method, chk_small)", lambda b: sm.get({"evb1": "EVB1", "lp4x": "LP4X"}.get(b, b), "—") + " %")


def way(b):
    if b not in PROD:
        return "not comparable"
    return " / ".join("%s %s (%s)" % (p["net"].replace("VDD_", "").replace("VCC_", ""), p.get("ball_least", "—"), p["least"])
                      for p in G[b]["power"])


row("L3 way out per supply, per ball (per via), mm", way)


def l3(b):
    a = CNT[b]["L3_area"]
    order = ["VCC_DDR", "VDD_CPU", "VDD_GPU", "VDD_LOGIC", "VDD_NPU"]
    if b in PROD:
        return " / ".join("%s" % a.get(n, ["—", "—"])[1] for n in order) + " (plan blocks clear of other nets)"
    return " / ".join("%s" % a.get(n, "—") for n in order) + " (poured)"


row("L3 copper per supply in field, mm2 (DDR / CPU / GPU / LOGIC / NPU)", l3)


def widths(k):
    def f(b):
        w = EXT[b]["width_len"].get(k, {})
        tot = sum(w.values())
        top = sorted(w.items(), key=lambda x: -x[1])[:4]
        return "; ".join("%s: %.0f %%" % (x, L / tot * 100) for x, L in top) + " (of %.0f mm)" % tot if tot else "—"
    return f


row("Signal track width in field (share of length, top 4)", widths("signal"))
row("Supply track width in field (share of length, top 4)", widths("supply"))


def seg(k):
    def f(b):
        s = EXT[b]["segment"].get(k)
        if not s:
            return "—"
        return "min %.3f, p10 %.3f, median %.3f; < 0.09: %d, < 0.1: %d of %d" % (s["min"], s["p10"], s["median"], s["lt009"], s["lt01"], s["n"])
    return f


row("Shortest segment in field, signals (mm)", seg("signal"))
row("Shortest segment in field, supplies (mm)", seg("supply"))
row("Shortest segment in field, GND (mm)", seg("gnd"))
row("GND vias in field", lambda b: "%d" % CNT[b]["gnd_vias_field"])
row("Signal track ends by layer (L1 / L3 / L4 / L6)", ours(lambda b: " / ".join(str(G[b]["totals"]["by_layer"].get(L, 0)) for L in ("L1", "L3", "L4", "L6"))))


def drc(b):
    if b not in DRC:
        return {}
    R = J(DRC[b])
    c = collections.Counter(v["type"] for v in R["violations"])
    c["unconnected"] = len(R.get("unconnected_items", []))
    return c


DR = {b: drc(b) for b in COLS}
types = sorted(set().union(*[set(c) for c in DR.values()]))
for t in types:
    row("DRC " + t, ours(lambda b, t=t: str(DR[b].get(t, 0))))
row("Geometry self-check U1 (kinds)", ours(lambda b: "%d %s" % (len(G[b]["problems"]), dict(collections.Counter(p["kind"] for p in G[b]["problems"])))))


def chk(b):
    s = open(CHK[b], encoding="utf-8").read()
    i = s.find("结论")
    m = re.findall(r"^\[(\w+)\][^：]*：(\d+ 处)", s, re.M)
    return "%s; findings: %s" % (s[i:s.find("\n", i)] if i >= 0 else "?", "; ".join("%s %s" % x for x in m) or "none")


row("Fan-out check U1 (first line)", ours(chk))


def times(b):
    s = open(LOG[b], encoding="utf-8").read()
    m = re.search(r"assign seconds (\d+) geometry seconds (\d+)", s)
    x = "assign %s s + geometry %s s" % m.groups() if m else "?"
    if b in POST and os.path.exists(POST[b]):
        p = open(POST[b], encoding="utf-8").read()
        for k in ("draw", "drc", "check"):
            mm = re.search(k + r" exit \d+ seconds (\d+)", p)
            if mm:
                x += ", %s %s s" % (k, mm.group(1))
    return x


row("Run times", ours(times))

with open(os.path.join(BASE, "counts.csv"), "w", encoding="utf-8-sig", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["row"] + [HEAD[b] for b in COLS])
    w.writerows(rows)
md = ["| Row | " + " | ".join(HEAD[b] for b in COLS) + " |", "|---" * (len(COLS) + 1) + "|"]
md += ["| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows]
open(os.path.join(BASE, "counts_table.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
# unplaced parts of E
K = U["E"]["capacitors"]
nets = {}
pcb = open(os.path.join(BASE, "verE", "rk3568_ddr3_core.kicad_pcb"), encoding="utf-8").read()
for m in re.finditer(r'\n\t\(footprint "[^"]*:(RK_\d+)"', pcb):
    blk = pcb[m.start(): pcb.find('\n\t(footprint "', m.start() + 10)]
    ref = re.search(r'\(property "Reference" "([^"]+)"', blk)
    if ref:
        nets[ref.group(1)] = (re.findall(r'\(net \d+ "([^"]*)"\)', blk) or re.findall(r'\(net "([^"]*)"\)', blk), m.group(1)[3:])
lib = {}
for r in K.get("placed", []):
    lib[r["ref"]] = r["lib"].split(":")[-1]
out = ["| Part | Nets | Package | Tool's reason | Blocking parts (first 4) | Blocking vias (first 4) |", "|---|---|---|---|---|---|"]
pk = {}
for f in J(os.path.join(BASE, "data", "verE_n.json"))["parts"]:
    if len(f["pads"]) == 2:
        import math
        dd = math.dist(f["pads"][0]["at"], f["pads"][1]["at"])
        pk[f["ref"]] = "0201" if dd < 0.7 else "0402" if dd < 1.15 else "0603"
for r in K["not"]:
    bl = r.get("blockers", {})
    out.append("| %s | %s | %s | %s: %s | %s | %s |" % (r["ref"], " / ".join(nets.get(r["ref"], [["?"]])[0]), nets.get(r["ref"], [0, "?"])[1],
                                                    r.get("why"), r.get("text", ""), " ".join(bl.get("caps", [])[:4]),
                                                    "; ".join(bl.get("vias", [])[:4])))
open(os.path.join(BASE, "unplaced_E.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(md))
print()
print("\n".join(out))
