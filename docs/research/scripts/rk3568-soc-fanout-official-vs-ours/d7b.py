"""The 16 soft power channels' sites: our real / placeholder vias vs the official boards' vias at the same sites; and
straight via-free corridors from the field edge inward (what a "power channel" needs) on each board."""
import collections, json
FA = "E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools/rk3568_ddr3_core/core/fan_assign.json"
A = json.load(open(FA, encoding="utf-8"))["bga"]["U1"]
AN = {b: json.load(open("data/%s_a.json" % b)) for b in ("lp4x", "evb1", "ours")}


def site_map(b):
    m = {}
    for v in AN[b]["vias"]:
        if v["site"]:
            k = AN[b]["netkind"].get(v["net"], "?")
            if v["net"] in ("GND", "TVSS"):
                k = "gnd"
            m[tuple(v["site"])] = (k if k in ("gnd", "bigsup", "smallsup") else "sig", v["net"], v["balls"])
    return m


S = {b: site_map(b) for b in AN}
plan = {}
for v in A["vias"]:
    plan[tuple(v["site"])] = v["role"]
chan_sites = {}
for ch in A["channels"]:
    for s in ch["sites"]:
        chan_sites[tuple(s)] = "%s-%s" % (ch["from"], ch["to"])
rows = []
for s, ch in sorted(chan_sites.items()):
    ours = plan.get(s)
    rows.append((ch, s, ours, S["lp4x"].get(s, ("-",))[0], S["evb1"].get(s, ("-",))[0]))
print("channel sites:", len(rows))
c = collections.Counter((r[2] or "empty") for r in rows)
print(" ours:", dict(c))
for b, i in (("lp4x", 3), ("evb1", 4)):
    print(" %s at the 192 sites:" % b, dict(collections.Counter(r[i] for r in rows)))
    print("   where ours real (non-placeholder) via:", dict(collections.Counter(r[i] for r in rows if r[2] and r[2] != "placeholder")))
    print("   where ours placeholder via:", dict(collections.Counter(r[i] for r in rows if r[2] == "placeholder")))
    print("   where ours empty:", dict(collections.Counter(r[i] for r in rows if not r[2])))
# the 13 used by real balls, listed
print("our real vias on channel sites (13 expected):")
for ch in A["channels"]:
    for s in ch.get("used", []):
        s = tuple(s)
        if plan.get(s) != "placeholder":
            bl = [n for n, b in A["balls"].items() if b.get("via") and tuple(b["via"]["site"]) == s]
            print("   %s site %s ours %s %s | LP4X %s | EVB1 %s" % (chan_sites[s], s, plan.get(s), bl, S["lp4x"].get(s, "-")[:2], S["evb1"].get(s, "-")[:2]))
# occupancy in the band rings 3-7 (site depth 2..7) on channel vs non-channel sites
for b in ("lp4x", "evb1"):
    on = off = von = voff = 0
    for i in range(29):
        for j in range(29):
            dep = min(i, j, 28 - i, 28 - j)
            if not 2 <= dep <= 7:
                continue
            occ = (i, j) in S[b]
            if (i, j) in chan_sites:
                on += 1; von += occ
            else:
                off += 1; voff += occ
    print("%s occupancy in site depth 2-7: channel sites %d/%d = %.0f%%, other sites %d/%d = %.0f%%" % (b, von, on, 100 * von / on, voff, off, 100 * voff / off))
on = off = von = voff = 0
for i in range(29):
    for j in range(29):
        dep = min(i, j, 28 - i, 28 - j)
        if not 2 <= dep <= 7:
            continue
        occ = (i, j) in plan
        if (i, j) in chan_sites:
            on += 1; von += occ
        else:
            off += 1; voff += occ
print("ours plan occupancy in site depth 2-7: channel sites %d/%d = %.0f%%, other sites %d/%d = %.0f%%" % (von, on, 100 * von / on, voff, off, 100 * voff / off))


# straight via-free corridors from the edge inward: for each side and each site line perpendicular to it, the number
# of consecutive empty sites from depth 0 inward (a corridor between two ball rows/columns on L3)
def corridors(occ):
    res = {}
    for side in "NSWE":
        best = []
        for k in range(1, 28):
            n = 0
            for dep in range(0, 15):
                s = {"N": (k, dep), "S": (k, 28 - dep), "W": (dep, k), "E": (28 - dep, k)}[side]
                if s in occ:
                    break
                n += 1
            best.append(n)
        res[side] = best
    return res


for b, occ in (("lp4x", set(S["lp4x"])), ("evb1", set(S["evb1"])), ("ours real", set(S["ours"])), ("ours plan", set(plan))):
    cor = corridors(occ)
    print("%-9s corridor depth (empty sites from the edge) per side: %s" % (b, {k: "max %d, lines >= 8: %d, >= 5: %d" % (max(v), sum(1 for x in v if x >= 8), sum(1 for x in v if x >= 5)) for k, v in cor.items()}))
