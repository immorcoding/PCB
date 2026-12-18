"""Copper trial, step 4: result.md / result.csv from the logs (plain Python).

    python result.py <trial dir>
"""
import collections, csv, json, os, re, sys

T = sys.argv[1]
LG = os.path.join(T, "logs")
P = json.load(open(os.path.join(T, "plan_data.json"), encoding="utf-8"))
M = json.load(open(os.path.join(LG, "measure.json"), encoding="utf-8"))
K = json.load(open(os.path.join(LG, "conn_l3.json"), encoding="utf-8"))
NETS = list(P["nets"])
mz = {z["net"]: z for z in M["zones"]}


def drc(f):
    R = json.load(open(os.path.join(LG, f), encoding="utf-8"))
    by = collections.Counter(v["type"] for v in R["violations"])
    un = collections.Counter()
    for x in R.get("unconnected_items", []):
        m = re.search(r"\[([^\]]+)\]", x["items"][0]["description"])
        un[m.group(1) if m else "?"] += 1
    return R, by, un


Rb, bb, ub = drc("drc_before.json")
Ra, ba, ua = drc("drc_after.json")


def key(x):
    return (x["type"], x["description"], tuple((i.get("description"), round(i["pos"]["x"], 4), round(i["pos"]["y"], 4))
                                               for i in x["items"]))


rows = []
for n in NETS:
    pr = [r for r in P["rows"] if r["net"] == n]
    k, z = K["nets"][n], mz[n]
    pas = k["passages_065"]
    rows.append({
        "net": n, "zone": k["zone"], "layer": "L3",
        "territory_mm2": P["nets"][n]["product_area"], "asked_mm2": k["asked_mm2"], "filled_mm2": k["filled_mm2"],
        "filled_share": round(k["filled_mm2"] / k["asked_mm2"], 3), "pieces_after_fill": k["pieces"],
        "measure_fragments": z["fragments"], "measure_unconnected_pieces": z["unconnected_pieces"],
        "vias_joined": k["vias_joined"], "vias_in_zone": k["vias_inside"], "vias_in_field": k["vias_in_field"],
        "balls_joined": len(k["balls_joined"]), "balls": k["balls"],
        "neck_measure_mm": z["neck_mm"], "neck_at": "(%g, %g)" % tuple(z["neck_at"]),
        "neck_lets_go": " ".join(z["neck_lets_go"]),
        "planner_least_mm": "/".join(sorted({"%g" % p["least"] for p in P["nets"][n]["power"]})),
        "other_vias_inside": sum(len(r["foreign"]) for r in pr),
        "passages_065_with_cu": pas["with_copper"], "passages_065_empty": pas["without"],
        "empty_at": "; ".join("(%g, %g)-(%g, %g) %s/%s" % (a[0], a[1], b[0], b[1], na, nb) for a, b, na, nb in pas["list_without"]),
        "cut_off": "none" if not k["vias_not_joined"] and not k["balls_not_joined"] else
                   "vias %s; balls %s" % (k["vias_not_joined"], k["balls_not_joined"]),
    })
with open(os.path.join(T, "result.csv"), "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

L = []
a = L.append
a("# Copper trial, step 4: numbers (filled copy, KiCad 10.0.8)")
a("")
a("Board: the copy `E:/Projects/claude_workspace/PCB-copper-trial/rk3568_ddr3_core/rk3568_ddr3_core.kicad_pcb` after")
a("`cu_sketch apply` and `scripts/drc.py --refill` (saved; committed here as `rk3568_ddr3_core_trial.kicad_pcb`).")
a("`result.csv` holds the same rows. Which tool gives which number:")
a("")
a("- **`cu_sketch measure`** (`logs/measure.json` / `.log`): filled area, pieces / fragments / pieces touching no anchor,")
a("  and the *narrowest connection* = the widest strip w such that the fill shrunk by w/2 still holds all the zone's")
a("  anchors (the net's vias in it) in one part; its place and the anchors that let go first.")
a("- **`scripts/conn_l3.py`** (KiCad's python through `core.heavy`; `logs/conn_l3.json`): asked area (zone outline),")
a("  filled area and pieces (pcbnew's filled polygons), vias of the net in the outline joined by the fill / total, U1's")
a("  balls of the net joined (pad → its L1 fan-out tracks → a via the fill touches), passages between two other-net")
a("  vias 0.65 mm apart inside the outline with / without copper at their midpoint.")
a("- **`scripts/probe_passage.py`** (`logs/probe_passage.log`): the copper across such a passage, measured on the line")
a("  between the two via centres in 1 µm steps.")
a("- **`copper.supply_check`: not run.** It measures each ball's narrowest cross-section *to the board edge* and needs")
a("  `board.toml [supply_check]` (absent on this board). The trial copper stops at the rule area `BGA_SOC`, nothing of")
a("  these nets reaches the board edge, so every ball would come out 0 ways (cut off); it cannot measure ball → zone.")
a("- **`copper.copper_table`: refused** (`logs/copper_table.log`): `E:\\Projects\\claude_workspace\\PCB-copper-trial\\rk3568_ddr3_core\\board.toml:")
a("  copper.table.nets is missing` (`Tools.KiCadDesignTools.core.config.ConfigError`, exit 1 from `config.need`). It also")
a("  reads `<out>/measure.json` and `<out>/drc.json`. The board data was not changed to make it run.")
a("")
a("## Per supply (U1, L3)")
a("")
a("| Net | Territory (product) mm² | Zone asked mm² | Filled mm² (share) | Pieces after fill | Vias of the net joined / in zone (in `BGA_SOC`) | Balls joined | Narrowest connection mm (`measure`), at | Planner's least neck mm | Other-net vias inside | 0.65 passages with copper / empty | Cut off |")
a("|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in rows:
    a("| %s | %g | %g | %g (%d %%) | %d (fragments %d, unanchored %d) | %d / %d (%d) | %d / %d | %g at %s (lets go: %s) | %s | %d | %d / %d | %s |" % (
        r["net"], r["territory_mm2"], r["asked_mm2"], r["filled_mm2"], round(100 * r["filled_share"]),
        r["pieces_after_fill"], r["measure_fragments"], r["measure_unconnected_pieces"], r["vias_joined"], r["vias_in_zone"],
        r["vias_in_field"], r["balls_joined"], r["balls"], r["neck_measure_mm"], r["neck_at"], r["neck_lets_go"],
        r["planner_least_mm"], r["other_vias_inside"], r["passages_065_with_cu"], r["passages_065_empty"], r["cut_off"]))
a("")
a("Notes:")
a("")
a("- **Asked vs territory**: the zone is the territory less the half gap and the four corner squares (plan.md).")
a("  **Asked vs filled** (%d–%d %%): the fill keeps clear of the other nets' vias inside (zone clearance) and of the" % (
    round(100 * min(r["filled_share"] for r in rows)), round(100 * max(r["filled_share"] for r in rows))))
a("  outline's own edge.")
a("- **Nothing is cut off**: every zone fills as one piece, every via of the net in `BGA_SOC` is in its zone and touched")
a("  by the fill, every U1 ball of the five nets reaches its zone (14 + 10 + 10 + 5 + 5 = 44 / 44).")
a("- **Copper between two other-net vias 0.65 apart is 0.094–0.096 mm wide** (`logs/probe_passage.log`, four samples")
a("  in VCC_DDR's zone: copper from 0.278 to 0.372 mm along the 0.65 line), i.e. the via pad (0.15) + 0.127 on each")
a("  side: the PWR net class clearance 0.127 governs the fill (the rule file's 0.09 in `BGA_SOC` excludes zones), not")
a("  the planner's 0.09 / hole 0.2 (which leave 0.10). KiCad kept these 0.096 passages although the zone's minimum")
a("  width is 0.1; no DRC item reports it. 4 passages filled empty (listed in `result.csv`, `empty_at`).")
a("- **Narrowest between the balls and the vias**: on L1 the balls reach their vias over the fan-out tracks, not over")
a("  the zone; their narrowest drawn width is the product's (`../supply_table.md`: VCC_DDR 0.1234, the other four")
a("  0.254 mm). No tool here gives one number from ball to zone across layers (supply_check goes to the board edge).")
a("")
a("## DRC (refilled, `--severity-all`), board level")
a("")
a("Before = the copy before `apply` (byte-equal to version F's board; refill + DRC again on the copy: same counts as")
a("`../logs_F/drc.json`, and the saved board stayed byte-equal, `logs/board_sha_before_apply.txt`). After = after `apply`.")
a("")
a("| Type | Before | After |")
a("|---|---|---|")
for t in sorted(set(bb) | set(ba)):
    a("| %s | %d | %d |" % (t, bb[t], ba[t]))
a("| **violations** | **%d** | **%d** |" % (sum(bb.values()), sum(ba.values())))
a("| unconnected | %d | %d |" % (sum(ub.values()), sum(ua.values())))
a("")
a("No new type; no hard type (clearance, shorting, isolated_copper, starved_thermal: 0 before and after).")
a("")
cb, ca = collections.Counter(map(key, Rb["violations"])), collections.Counter(map(key, Ra["violations"]))
gone = [k for k in cb - ca]
new = [k for k in ca - cb]
a("Item by item (type, description, items with positions):")
a("")
real_gone = [k for k in gone if k[0] != "skew_out_of_range"]
a("- **Gone (real)**: %s." % "; ".join("%s %s at (%g, %g)" % (k[0], k[2][0][0], k[2][0][1], k[2][0][2]) for k in real_gone))
a("- **Unconnected by net** where it changed: %s; the five large supplies before → after: %s." % (
    ", ".join("%s %d → %d" % (n, ub[n], ua[n]) for n in sorted(set(ub) | set(ua)) if ub[n] != ua[n]),
    ", ".join("%s %d → %d" % (n, ub[n], ua[n]) for n in NETS)))
a("  The item gone: VDD_LOGIC between the L1 tracks at (127.45, 125.5) and (125.5, 125.5) (the zone joins them).")
a("- **\"New\" items that are not new**: %d `skew_out_of_range` and %d unconnected items differ from the before list only in" % (
    len([k for k in new if k[0] == "skew_out_of_range"]),
    sum((collections.Counter(map(key, Ra.get("unconnected_items", []))) - collections.Counter(map(key, Rb.get("unconnected_items", [])))).values())))
a("  which item of the same pair KiCad names (same nets, same skew numbers; the unconnected counts per net are equal")
a("  but VDD_LOGIC's). `logs/drc_diff.txt` lists every changed line.")
a("")
open(os.path.join(T, "result.md"), "w", encoding="utf-8", newline="\n").write("\n".join(L))
D = []
for k in sorted(ca - cb):
    D.append("NEW  %s" % (k,))
for k in sorted(cb - ca):
    D.append("GONE %s" % (k,))
ucb = collections.Counter(map(key, Rb.get("unconnected_items", [])))
uca = collections.Counter(map(key, Ra.get("unconnected_items", [])))
for k in sorted(uca - ucb):
    D.append("NEW  %s" % (k,))
for k in sorted(ucb - uca):
    D.append("GONE %s" % (k,))
open(os.path.join(LG, "drc_diff.txt"), "w", encoding="utf-8", newline="\n").write("\n".join(D) + "\n")
print("\n".join(L))
