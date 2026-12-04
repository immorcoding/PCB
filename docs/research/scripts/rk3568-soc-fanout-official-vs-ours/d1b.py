import json, collections, sys
sys.path.insert(0, "scripts")
from graph import ball_rc
R = {b: json.load(open("data/%s_a.json" % b)) for b in ["ours", "lp4x", "evb1"]}
def ex(x):
    if not x["copper"]:
        return "无铜"
    e = x.get("exit")
    if not e:
        return "区内止"
    return "%s %s%s" % (e["layer"], e["side"], "" if e["vias"] == 0 else " %d孔" % e["vias"])
balls = sorted([n for n, x in R["ours"]["balls"].items() if x["kind"] == "ddr" or n == "M15"], key=lambda n: (R["ours"]["balls"][n]["ring"], ball_rc(n)))
lines = ["| 球 | 圈 | 本板网络 | 本板 | LP4X 网络 | LP4X | EVB1 网络 | EVB1 | 本板和 EVB1 |", "|---|---|---|---|---|---|---|---|---|"]
cnt = collections.Counter()
for n in balls:
    o, l, e = R["ours"]["balls"][n], R["lp4x"]["balls"][n], R["evb1"]["balls"][n]
    so, sl, se = ex(o), ex(l), ex(e)
    lay = lambda s: s.split()[0]
    side = lambda s: s.split()[1] if len(s.split()) > 1 else ""
    if so == se:
        v = "同"
    elif lay(so) == lay(se):
        v = "同层异边"
    else:
        v = "异层"
    cnt[(v, o["ring"] <= 2)] += 1
    cl = "同" if so == sl else ("同层异边" if lay(so) == lay(sl) else "异层")
    cnt[("lp4x " + cl, o["ring"] <= 2)] += 1
    lines.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (n, o["ring"], o["net"], so, l["net"], sl, e["net"], se, v))
open("data/ddr_balls.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
print(dict(cnt))
# details of differing ones
for n in balls:
    o, e, l = R["ours"]["balls"][n], R["evb1"]["balls"][n], R["lp4x"]["balls"][n]
    if ex(o).split()[0] != ex(e).split()[0] or ex(o).split()[0] != ex(l).split()[0]:
        print(n, o["ring"], o["net"], ex(o), "| lp4x", l["net"], ex(l), "| evb1", e["net"], ex(e))
