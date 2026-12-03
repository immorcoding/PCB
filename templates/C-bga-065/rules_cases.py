"""The rule fixture cases of rule profile C (Tools.KiCadDesignTools.rules.fixture, RUL-2): for each of the template's
16 rules (C-bga-065.kicad_dru) and the Default class's clearance a case that breaks it and one that obeys it, and
what is measured instead of DRC (the pour's distance to tracks, the pour connection of pads). The exception
corner_shared_via (issue 128) has its case that it lets pass (k03), one that breaks it (k04) and three that it must
not let pass (k05 a right angle between two tracks like k03's without the via, k06 at a via no balls share, k07 a
third track at a shared via).

rules.fixture runs build(f, cfg, board) for every board whose board.toml has [board] template = "C-bga-065"; `board`
is the board's own rules_cases.py, which adds the cases of its own rules through two hooks, called in this order
between the profile's cases (both optional; X = the x of the cases outside the rule areas):
    widths(f, cfg, X)   after w13: the widths of its bus classes (y 35 and 36 at x = X are free)
    cases(f, cfg, X)    after the holes: pairs (y 68 to 76 at x = X), lengths and via counts (rows from y = 80 down
                        at x = 5)
The board may also set WHAT = {case id: text} (its own wording of a profile case), VIA_LENGTHS, LEN_RULES and more
POUR_GAPS / PAD_CONNECTIONS / MEASURED_RULES; the fixture adds them to the lists below (the profile's first).

No board's names here: the rule areas are the board's (cfg.rule_areas(), place.toml [rule_areas] areas, the names
make_project writes into the rule file's area block), placed in AREAS in that order; the nets of a class (PWR, XTAL:
the template's own classes, which its rule file names) come from f.class_net(), which the fixture puts into the class
by a pattern of its own. The first area gets every area case; each further one the cases that prove the area rules
name it (w12, w13, v06; ids with ".<area number>" from the third area on). A board without rule areas gets no area
case (its rule file has no area rule: make_project leaves them out).

A case's expected violations per phase are {(violation type, rule name or None)}: static = the hand-written rules
only, window = after len_rules. Layers by L name, mm.
"""

from Tools.KiCadDesignTools.planning.fanout.draw import SHARED
from Tools.KiCadDesignTools.rules import drc_probe

# rule areas x1 y1 x2 y2, the board's areas in order: the first two where the cases have always been, the others in a
# column east of every other case
AREAS = [(10, 10, 22, 22), (30, 10, 40, 25)] + [(86, 5 + 14 * k, 98, 17 + 14 * k) for k in range(5)]
X = 50.0                      # x of the cases outside the rule areas


def build(f, cfg, board):
    names = cfg.rule_areas()
    if len(names) > len(AREAS):
        raise ValueError("the profile's rule cases place at most %d rule areas; place.toml [rule_areas] has %d"
                         % (len(AREAS), len(names)))
    f.edge((0, 0, 110, 150))
    for name, box in zip(names, AREAS):
        f.area(name, box)
    first = names[0] if names else None
    W, C = "track_width", "clearance"

    # ---- track width
    f.case("w01", "默认类 0.2032 在区外"); f.trk("N1", (X, 30), (X + 8, 30), 0.2032)
    f.case("w02", "默认类 0.09 在区外：低于 0.1016", {(W, "signal_width")}); f.trk("N2", (X, 31), (X + 8, 31), 0.09)
    if first:
        f.case("w03", "0.09 整段在规则区 %s 内" % first); f.trk("N3", (12, 12), (16, 12), 0.09)
        f.case("w04", "0.1016 整段在规则区 %s 内：区内只能 0.09" % first, {(W, "bga_width_inside")}); f.trk("N4", (12, 13), (16, 13), 0.1016)
        f.case("w05", "0.09 跨过规则区 %s 的边" % first); f.trk("N5", (20, 14), (23, 14), 0.09)
        f.case("w06", "0.09 出区 0.3 mm 后换成 0.1016（脚本的换宽做法）")
        f.trk("N6", (19, 15), (22.3, 15), 0.09); f.trk("N6", (22.3, 15), (26, 15), 0.1016)
    f.case("w07", "PWR 类 0.127 在区外：低于 0.1524", {(W, "pwr_width")}); f.trk(f.class_net("PWR"), (X, 32), (X + 8, 32), 0.127)
    if first:
        f.case("w08", "PWR 类 0.3 整段在规则区 %s 内（电源线在区内不限 0.09）" % first)
        f.trk(f.class_net("PWR"), (12, 16), (16, 16), 0.3)
        f.case("w09", "晶振线（XTAL 类）0.254 从区内直接出区"); f.trk(f.class_net("XTAL"), (10.6, 18), (8, 18), 0.254)
        f.case("w10", "晶振线 0.2 在区内：晶振线固定 0.254，没有区内例外", {(W, "xtal_width")})
        f.trk(f.class_net("XTAL"), (12, 19), (16, 19), 0.2)
    else:
        # no rule area: the crystal lines' rule outside
        f.case("w09", "晶振线（XTAL 类）0.254 在区外"); f.trk(f.class_net("XTAL"), (X + 12, 30), (X + 20, 30), 0.254)
        f.case("w10", "晶振线 0.2 在区外：晶振线固定 0.254", {(W, "xtal_width")})
        f.trk(f.class_net("XTAL"), (X + 12, 31.5), (X + 20, 31.5), 0.2)
    f.case("w11", "默认类 1.0 在区外：超过 0.8128", {(W, "signal_width")}); f.trk("N7", (X, 33.5), (X + 8, 33.5), 1.0)
    for i, name in enumerate(names[1:], 1):
        # each further area: the area rules name it (an inside track and a small via are allowed, a wide track is not)
        x1, y1 = AREAS[i][:2]
        tag = "" if i == 1 else ".%d" % (i + 1)
        n = "" if i == 1 else "_%d" % (i + 1)
        f.case("w12" + tag, "0.09 整段在规则区 %s 内" % name); f.trk("N8" + n, (x1 + 2, y1 + 2), (x1 + 6, y1 + 2), 0.09)
        f.case("w13" + tag, "0.1016 整段在规则区 %s 内" % name, {(W, "bga_width_inside")})
        f.trk("N9" + n, (x1 + 2, y1 + 3), (x1 + 6, y1 + 3), 0.1016)
    if hasattr(board, "widths"):
        board.widths(f, cfg, X)
    if first:
        f.case("w16", "0.05 跨过规则区 %s 的边：碰到规则区也不能低于 0.09" % first, {(W, "bga_width")}); f.trk("N17", (20, 17), (23, 17), 0.05)
    # L3 is a signal layer in profile C: no rule names a layer, so a track there is checked as on L4
    f.case("w17", "默认类 0.09 在 L3 区外：低于 0.1016", {(W, "signal_width")}); f.trk("N18", (X, 37), (X + 8, 37), 0.09, "L3")
    f.case("w18", "默认类 0.09 在 L4 区外：低于 0.1016", {(W, "signal_width")}); f.trk("N19", (X, 38), (X + 8, 38), 0.09, "L4")
    if first:
        f.case("w19", "0.1016 整段在规则区 %s 内、L3 上：区内只能 0.09" % first, {(W, "bga_width_inside")}); f.trk("N70", (12, 14), (16, 14), 0.1016, "L3")

    # ---- vias
    D, H, A = "via_diameter", "drill_out_of_range", "annular_width"
    f.case("v01", "过孔 0.45 / 0.2 在区外"); f.via("N10", X, 40)
    f.case("v02", "小过孔 0.30 / 0.15 在区外", {(D, "via_size"), (H, "via_size"), (A, "via_size")}); f.via("N11", X + 2, 40, 0.30, 0.15)
    if first:
        f.case("v03", "小过孔 0.30 / 0.15 整个在规则区 %s 内" % first); f.via("N12", 12, 20, 0.30, 0.15)
        f.case("v04", "小过孔压在规则区 %s 的边上：不算区内" % first, {(D, "via_size"), (H, "via_size"), (A, "via_size")}); f.via("N13", 22.0, 20, 0.30, 0.15)
        f.case("v05", "0.25 / 0.15 在区内：小于批准的 0.30", {(D, "bga_via"), (A, "bga_via")}); f.via("N14", 14, 20, 0.25, 0.15)
    for i, name in enumerate(names[1:], 1):
        x1, y1 = AREAS[i][:2]
        tag = "" if i == 1 else ".%d" % (i + 1)
        f.case("v06" + tag, "小过孔整个在规则区 %s 内" % name); f.via("N15" + ("" if i == 1 else "_%d" % (i + 1)), x1 + 2, y1 + 10, 0.30, 0.15)
    if first:
        f.case("v07", "0.30 / 0.10 在区内：孔小于 0.15", {(H, "bga_via")}); f.via("N16", 16, 20, 0.30, 0.10)

    # ---- clearance (edge to edge)
    if first:
        f.case("c01", "区内两根 0.09 的线，间距 0.10"); f.pair("N20", "N21", 17, 11, 0.09, 0.10, 3)
        f.case("c02", "区内间距 0.08：低于 0.09", {(C, "bga_clearance")}); f.pair("N22", "N23", 17, 12, 0.09, 0.08, 3)
    # KiCad names the net class in a clearance violation ("netclass 'Default'") only when the rule file has a clearance
    # rule of its own; without one (no rule area, so no bga_clearance) it names no source (docs/tools.md K67)
    cls = "Default" if any("clearance" in r[2] for r in drc_probe.parse_rules(open(cfg.dru, encoding="utf-8").read())) else None
    f.case("c03", "区外间距 0.10：低于网络类的 0.127", {(C, cls)}); f.pair("N24", "N25", X, 44, 0.1016, 0.10)
    f.case("c04", "区外间距 0.13"); f.pair("N26", "N27", X, 45, 0.1016, 0.13)
    f.case("c05", "L3 区外间距 0.10：低于网络类的 0.127（同 c03）", {(C, cls)}); f.pair("N28", "N29", X, 46.5, 0.1016, 0.10, layer="L3")

    # ---- corners, short segments
    f.case("k01", "90° 拐角", {("track_angle", "corner_angle")})
    f.trk("N30", (X, 48), (X + 3, 48), 0.2); f.trk("N30", (X + 3, 48), (X + 3, 50), 0.2)
    f.case("k02", "45° 拐角")
    f.trk("N31", (X + 6, 48), (X + 9, 48), 0.2); f.trk("N31", (X + 9, 48), (X + 11, 50), 0.2)
    # the exception corner_shared_via (issue 128, docs/tools.md K68): two dog-bones of one net that meet on the via
    # their two balls share, both in a fanout_shared_via* group (planning.fanout.draw groups them so). A board's rule
    # file without the rule (written before it) reports them as corner_angle.
    ex = any(r[0] == "corner_shared_via" for r in drc_probe.parse_rules(open(cfg.dru, encoding="utf-8").read()))
    K, H = ("track_angle", "corner_angle"), 0.325           # half the 0.65 pitch: a dog-bone 0.4596 long
    x, y = X + 14, 47.5
    f.case("k03", "两个球共用一个过孔，两条狗骨（同网络，在 %s* 组里）在过孔上成 90°：例外放行" % SHARED, set() if ex else {K})
    n = f.class_net("PWR")
    f.pad("K03A", n, x, y, 0.3); f.pad("K03B", n, x, y + 0.65, 0.3); f.via(n, x + H, y + H)
    f.group(SHARED + "_K03", [f.trk(n, (x, y), (x + H, y + H), 0.254), f.trk(n, (x, y + 0.65), (x + H, y + H), 0.254)])
    x = X + 17
    f.case("k04", "同上，两条狗骨成 45°：例外只放到 90°", {("track_angle", "corner_shared_via") if ex else K})
    n = f.class_net("PWR")
    f.pad("K04A", n, x, y, 0.3); f.pad("K04B", n, x - 0.1346, y + H, 0.3); f.via(n, x + H, y + H)
    f.group(SHARED + "_K04", [f.trk(n, (x, y), (x + H, y + H), 0.254), f.trk(n, (x - 0.1346, y + H), (x + H, y + H), 0.254)])
    x = X + 20
    f.case("k06", "另一网络的过孔（一个球，不共用）：狗骨和从过孔出去的线成 90°", {K})
    f.pad("K06", "N75", x, y, 0.3); f.via("N75", x + H, y + H)
    f.trk("N75", (x, y), (x + H, y + H), 0.2); f.trk("N75", (x + H, y + H), (x + H + 1, y + H - 1), 0.2)
    x = X + 23
    f.case("k07", "共用过孔（狗骨成组）上第三条线和一条狗骨成 90°", {K})
    n = f.class_net("PWR")
    f.pad("K07A", n, x, y, 0.3); f.pad("K07B", n, x, y + 0.65, 0.3); f.via(n, x + H, y + H)
    f.group(SHARED + "_K07", [f.trk(n, (x, y), (x + H, y + H), 0.254), f.trk(n, (x, y + 0.65), (x + H, y + H), 0.254)])
    f.trk(n, (x + H, y + H), (x + H + 1, y + H - 1), 0.254)
    # as k03 in every property of the two tracks (net class, width, length, direction, pads at the far ends, inside
    # the rule area), but no via where they meet and no group: a right angle along a track
    x, y = (17.6, 17.6) if first else (X + 26, y)
    f.case("k05", "两条和 k03 一样的狗骨在%s相交成 90°，交点没有过孔、不在组里" % ("规则区 %s 内" % first if first else "区外"), {K})
    n = f.class_net("PWR")
    f.pad("K05A", n, x, y, 0.3); f.pad("K05B", n, x, y + 0.65, 0.3)
    f.trk(n, (x, y), (x + H, y + H), 0.254); f.trk(n, (x, y + 0.65), (x + H, y + H), 0.254)
    f.case("s01", "0.05 mm 的短线段", {("track_segment_length", "min_segment")})
    f.trk("N32", (X, 52), (X + 3, 52), 0.2); f.trk("N32", (X + 3, 52), (X + 3.05, 52), 0.2); f.trk("N32", (X + 3.05, 52), (X + 6, 52), 0.2)

    # ---- holes
    f.case("h01", "过孔的孔到内层走线 0.19（过孔在该层没有焊盘）：低于 0.2", {("hole_clearance", None)})
    f.via("N40", X, 56, strip_inner=True); f.trk("N41", (X - 2, 56 + 0.1 + 0.19 + 0.0508), (X + 2, 56 + 0.1 + 0.19 + 0.0508), 0.1016, "L4")
    f.case("h02", "过孔的孔到内层走线 0.21")
    f.via("N42", X + 6, 56, strip_inner=True); f.trk("N43", (X + 4, 56 + 0.1 + 0.21 + 0.0508), (X + 8, 56 + 0.1 + 0.21 + 0.0508), 0.1016, "L4")
    f.case("h08", "过孔的孔到 L3 走线 0.19（同 h01 的 L4）：低于 0.2", {("hole_clearance", None)})
    f.via("N71", X + 12, 56, strip_inner=True); f.trk("N72", (X + 10, 56 + 0.1 + 0.19 + 0.0508), (X + 14, 56 + 0.1 + 0.19 + 0.0508), 0.1016, "L3")
    f.case("h09", "过孔的孔到 L3 走线 0.21")
    f.via("N73", X + 18, 56, strip_inner=True); f.trk("N74", (X + 16, 56 + 0.1 + 0.21 + 0.0508), (X + 20, 56 + 0.1 + 0.21 + 0.0508), 0.1016, "L3")
    f.case("h03", "插件孔（孔 1.0、盘 1.2）到走线 0.25：插件孔要 0.3", {("hole_clearance", "pth_hole_clearance")})
    f.pad("H3", "N44", X, 60, 1.2, 1.0); f.trk("N45", (X - 2, 60 + 0.5 + 0.25 + 0.0508), (X + 2, 60 + 0.5 + 0.25 + 0.0508), 0.1016)
    f.case("h04", "插件孔到走线 0.32")
    f.pad("H4", "N46", X + 6, 60, 1.2, 1.0); f.trk("N47", (X + 4, 60 + 0.5 + 0.32 + 0.0508), (X + 8, 60 + 0.5 + 0.32 + 0.0508), 0.1016)
    f.case("h05", "两个插件孔孔边到孔边 0.40：低于 0.45", {("hole_to_hole", "pth_hole_to_hole")})
    f.pad("H5A", "N48", X, 64, 1.2, 1.0); f.pad("H5B", "N48", X + 1.4, 64, 1.2, 1.0)
    f.case("h06", "两个插件孔孔边到孔边 0.50")
    f.pad("H6A", "N49", X + 6, 64, 1.2, 1.0); f.pad("H6B", "N49", X + 7.5, 64, 1.2, 1.0)
    f.case("h07", "孔径 3.5 mm：超过 3.3", {("drill_out_of_range", "hole_range")}); f.pad("H7", "N50", X + 14, 62, 5.0, 3.5)

    if hasattr(board, "cases"):
        board.cases(f, cfg, X)

    # ---- pour on L6 over the whole board, clearance 0.2: distance to tracks, pad connections
    f.case("z00", "整板铺地（L6，间距 0.2），盖住规则区")
    f.pour("GND", "L6", (1, 1, 109, 149), 0.2)
    f.case("z01", "区外的走线到铺地"); f.trk("N60", (70, 20), (80, 20), 0.2, "L6")
    if first:
        f.case("z02", "规则区 %s 内的走线到铺地" % first); f.trk("N61", (12, 21), (18, 21), 0.09, "L6")
    f.case("z03", "接地的插件焊盘：花焊盘"); f.pad("Z3", "GND", 70, 26, 1.7, 1.0)
    f.case("z04", "接地的贴片焊盘（L6）：全连接"); f.pad("Z4", "GND", 78, 26, 1.5, layer="L6")


# ---- what DRC cannot report, measured on the filled fixture board (a case not placed is not measured)
POUR_LAYER = "L6"                                    # the layer of the pour above (z00)
# first copper beyond a track's edge: (case, (x, y, track width) on the track), accepted range mm, note
POUR_GAPS = [("z01", (75, 20, 0.2)), ("z02", (15, 21, 0.09))]
POUR_GAP_RANGE = (0.19, 0.22)
POUR_GAP_NOTE = "铺铜区设 0.2；规则区的 0.09 不该用到铺铜上"
# pour connection of a pad: (case, (x, y, pad radius), "thermal" | "solid")
PAD_CONNECTIONS = [("z03", (70, 26, 0.85), "thermal"), ("z04", (78, 26, 0.75), "solid")]
# via height KiCad adds to a net length, and what len_rules must report: the board's (VIA_LENGTHS, LEN_RULES)
VIA_LENGTHS = []
LEN_RULES = []
# rules proven by a measurement above instead of a violation (left out of "rules no case triggered")
MEASURED_RULES = {"tht_thermal", "smd_solid"}
