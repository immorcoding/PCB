"""The rule fixture cases of rk3568_ddr3_core's own rules (Tools.KiCadDesignTools.rules.fixture, RUL-2): each rule of the
board's rule file that is not the profile's, or whose values the board changed, broken once and obeyed once. The
profile's rules are tested by templates/C-bga-065/rules_cases.py ([board] template); the fixture calls the hook below
from there, in its case order.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.rules.fixture rk3568_ddr3_core <out dir>

The board's rules (DESIGN 7, issue 48):
    via_size             the profile's rule with this board's smallest via outside the rule areas: 0.40 / 0.20 (the
                         profile's 0.45 / 0.20); the profile's cases v01, v02, v04 still hold
    ddr3_via_clearance   a DDR line (net classes DDR3, DDR3_DIFF) keeps 0.15 mm from another net's via pad outside
                         the rule areas; inside them it does not apply
    ddr3_width_outer     net class DDR3 outside the rule areas on F.Cu / B.Cu (L1 / L6): exactly 0.15
    ddr3_width_l4        net class DDR3 outside the rule areas on In3.Cu (L4): exactly 0.134
    ddr3_diff_width_outer  net class DDR3_DIFF outside the rule areas on F.Cu / B.Cu: exactly 0.104
    ddr3_diff_width_l4   net class DDR3_DIFF outside the rule areas on In3.Cu: exactly 0.103
                         (user 2026-12-02, issue 96; a track that touches a rule area keeps the area rules)

Cases beyond broken-once / obeyed-once (review of stage 1, 2026-12-03): d06, d07 a DDR line exactly 0.150 from the via
pad (the approved layouts of #47 / #53 sit on the limit: no violation); a13 - a15 each width rule broken from the other
side (above 0.15 on L1, below 0.134 / 0.103 on L4); m01 - m04 a net in two net classes, DDR3 or DDR3_DIFF and PWR (as
VDD_CPU_COM by PWR's pattern VDD*): KiCad 10.0.8 names its class 'PWR,DDR3', and A.NetClass == 'DDR3' (and == 'PWR')
still matches it, as A.hasNetclass('DDR3') does (the rules switched to hasNetclass once: the same results,
out/stage1_fix_has), so the rule file keeps '=='.

cases(f, cfg, X) places the objects on the fixture board f (layers by L name, mm; X: the x of the cases outside the
rule areas; the rule areas are the board's, in the profile's AREAS boxes and order); a case's expected violations
per phase are {(violation type, rule name or None)}: static = the hand-written rules only, window = after len_rules
(the same here: no length groups yet).
"""

from Tools.KiCadDesignTools.project import make_project

# the profile's rule-area boxes (templates/C-bga-065/rules_cases.py AREAS): BGA_SOC, BGA_DDR_A, BGA_DDR_B in that order
AREA_SPOTS = [(19.0, 20.0), (37.0, 17.0), (94.0, 12.0)]     # a free spot in each, clear of the profile's cases


def cases(f, cfg, X):
    D, A, C = "via_diameter", "annular_width", "clearance"
    # ---- via_size: the smallest via outside the rule areas is 0.40 / 0.20 (rows y 68 at x = X)
    f.case("e01", "区外过孔 0.40 / 0.20（本板区外的信号过孔）"); f.via("N80", X, 68, 0.40, 0.20)
    f.case("e02", "区外过孔 0.38 / 0.20：盘小于 0.40", {(D, "via_size"), (A, "via_size")}); f.via("N81", X + 2, 68, 0.38, 0.20)

    # ---- ddr3_via_clearance: track edge to another net's via pad, outside the rule areas (rows y 70 to 75)
    def near_via(cid, what, cls, w, gap, x, y, expect=(), via=(0.40, 0.20)):
        f.case(cid, what, expect)
        f.via("V_" + cid.upper(), x, y, *via)
        yt = y + via[0] / 2 + gap + w / 2
        f.trk(f.class_net(cls), (x - 1.5, yt), (x + 1.5, yt), w)

    near_via("d01", "DDR3 类 0.15 的线到别的网络的过孔盘 0.14（区外）：低于 0.15", "DDR3", 0.15, 0.14, X + 6, 70,
             {(C, "ddr3_via_clearance")})
    near_via("d02", "DDR3 类 0.15 的线到别的网络的过孔盘 0.16（区外）", "DDR3", 0.15, 0.16, X + 12, 70)
    near_via("d03", "DDR3_DIFF 类 0.104 的线到别的网络的过孔盘 0.14（区外）：低于 0.15", "DDR3_DIFF", 0.104, 0.14, X + 18, 70,
             {(C, "ddr3_via_clearance")})
    near_via("d04", "DDR3_DIFF 类 0.104 的线到别的网络的过孔盘 0.16（区外）", "DDR3_DIFF", 0.104, 0.16, X + 24, 70)
    # exactly on the limit (the approved layouts of #47 / #53 sit there): edge 0.150 in whole nm, not a violation
    near_via("d06", "DDR3 类 0.15 的线到别的网络的过孔盘正好 0.150（区外）：等于下限", "DDR3", 0.15, 0.15, X + 30, 70)
    near_via("d07", "DDR3_DIFF 类 0.104 的线到别的网络的过孔盘正好 0.150（区外）：等于下限", "DDR3_DIFF", 0.104, 0.15, X + 36, 70)
    f.case("d05", "DDR3 类的线到别的网络的贴片焊盘 0.14（区外）：只管过孔，焊盘按网络类的 0.127")
    f.pad("P85", "N85", X, 74, 0.5)
    f.trk(f.class_net("DDR3"), (X - 1.5, 74 + 0.25 + 0.14 + 0.075), (X + 1.5, 74 + 0.25 + 0.14 + 0.075), 0.15)

    # ---- inside each rule area the rule does not apply: a DDR line at the area's narrowest width 0.13 from another
    # net's via of the area's size (0.13 is at least each area's clearance; the hole still 0.2 or more from the line).
    # Each area's own values (issue 130, place.toml [rule_areas]): the SoC area 0.09 with 0.30 / 0.15, the DDR3 areas
    # 0.1016 with 0.40 / 0.20 (OPEN.md #4).
    names = cfg.rule_areas()
    grp = {n: (sfx, v) for sfx, ns, v in make_project.area_groups(cfg) for n in ns}
    for i, (name, (x, y)) in enumerate(zip(names, AREA_SPOTS)):
        a = grp[name][1]
        near_via("d1%d" % i, "DDR3 类 %g 的线到别的网络的过孔盘 0.13，在规则区 %s 内：不适用" % (a.w, name), "DDR3", a.w, 0.13,
                 x, y, via=tuple(a.via))

    # ---- DDR track widths outside the rule areas, per layer (ddr3_width_outer / _l4, ddr3_diff_width_outer / _l4):
    # rows y 72 (L1), 76 (L4), 78 (L6) at x = X, X + 6, ...; each a 3 mm track of a class net
    W = "track_width"
    # each rule broken from both sides: a13 above the outer DDR3 width, a14 / a15 below the L4 widths
    rows = [
        ("L1", 72, [("a01", "DDR3", 0.15, None), ("a02", "DDR3", 0.1016, "ddr3_width_outer"),
                    ("a03", "DDR3_DIFF", 0.104, None), ("a04", "DDR3_DIFF", 0.15, "ddr3_diff_width_outer"),
                    ("a13", "DDR3", 0.16, "ddr3_width_outer")]),
        ("L4", 76, [("a05", "DDR3", 0.134, None), ("a06", "DDR3", 0.15, "ddr3_width_l4"),
                    ("a07", "DDR3_DIFF", 0.103, None), ("a08", "DDR3_DIFF", 0.104, "ddr3_diff_width_l4"),
                    ("a14", "DDR3", 0.12, "ddr3_width_l4"), ("a15", "DDR3_DIFF", 0.102, "ddr3_diff_width_l4")]),
        ("L6", 78, [("a09", "DDR3", 0.15, None), ("a10", "DDR3", 0.134, "ddr3_width_outer"),
                    ("a11", "DDR3_DIFF", 0.104, None), ("a12", "DDR3_DIFF", 0.103, "ddr3_diff_width_outer")]),
    ]
    want = {("DDR3", "L1"): 0.15, ("DDR3", "L6"): 0.15, ("DDR3", "L4"): 0.134,
            ("DDR3_DIFF", "L1"): 0.104, ("DDR3_DIFF", "L6"): 0.104, ("DDR3_DIFF", "L4"): 0.103}
    for layer, y, row in rows:
        for k, (cid, cls, w, rule) in enumerate(row):
            if rule:
                what = "%s 类 %g 在 %s 区外：%s 上只能 %g" % (cls, w, layer, layer, want[cls, layer])
            else:
                what = "%s 类 %g 在 %s 区外" % (cls, w, layer)
            f.case(cid, what, {(W, rule)} if rule else ())
            f.trk(f.class_net(cls), (X + 6 * k, y), (X + 6 * k + 3, y), w, layer)

    # ---- inside the rule areas the outside widths do not apply: the area rules stay in force
    for i, (name, (x1, y1)) in enumerate(zip(names, [(12, 17), (32, 15), (88, 10)])):
        w = grp[name][1].w                                   # the area's narrowest width (issue 130)
        f.case("a2%d" % i, "DDR3 类 %g 整段在规则区 %s 内（L1）：区外线宽规则不适用" % (w, name))
        f.trk(f.class_net("DDR3"), (x1, y1), (x1 + 4, y1), w)
    first = names[0]
    f.case("a23", "DDR3_DIFF 类 0.09 整段在规则区 %s 内（L4）：区外线宽规则不适用" % first)
    f.trk(f.class_net("DDR3_DIFF"), (12, 18), (16, 18), 0.09, "L4")
    f.case("a24", "DDR3 类 0.09 出规则区 %s 0.3 mm 后换成 0.15（脚本的换宽做法）" % first)
    net = f.class_net("DDR3")
    f.trk(net, (19, 13), (22.3, 13), 0.09); f.trk(net, (22.3, 13), (26, 13), 0.15)
    f.case("a25", "DDR3 类 0.15 整段在规则区 %s 内：报的是区内规则，不是区外线宽" % names[1],
           {(W, "bga_width_inside" + grp[names[1]][0])})
    f.trk(f.class_net("DDR3"), (32, 16), (36, 16), 0.15)

    # ---- a net in two net classes (a DDR class and PWR, as VDD_CPU_COM would be by PWR's pattern VDD*): the DDR
    # rules must still catch it (OPEN.md 30). The fixture API gives a class_net one class; the second pattern is put
    # into the fixture's own pattern list f.classes (net pattern -> class) as "<net>*" -> PWR. Row y 82 at x = X.
    def two_class(cls):
        net = f.class_net(cls)
        f.classes[net + "*"] = "PWR"
        return net

    f.case("m01", "DDR3 类加 PWR 类（两个网络类）0.20 在 L1 区外：L1 上只能 0.15", {(W, "ddr3_width_outer")})
    f.trk(two_class("DDR3"), (X, 82), (X + 3, 82), 0.20)
    f.case("m02", "DDR3 类加 PWR 类 0.15 在 L1 区外")
    f.trk(two_class("DDR3"), (X + 6, 82), (X + 9, 82), 0.15)
    f.case("m03", "DDR3_DIFF 类加 PWR 类 0.104 的线到别的网络的过孔盘 0.14（区外）：低于 0.15", {(C, "ddr3_via_clearance")})
    f.via("V_M03", X + 14, 82, 0.40, 0.20)
    yt = 82 + 0.20 + 0.14 + 0.052
    f.trk(two_class("DDR3_DIFF"), (X + 12.5, yt), (X + 15.5, yt), 0.104)
    # the same net is in PWR too: on L3 (no DDR width rule there) PWR's rule catches it
    f.case("m04", "DDR3 类加 PWR 类 0.127 在 L3 区外：这根网络也在 PWR 类，L3 没有 DDR 线宽规则，按 PWR 的下限 0.1524",
           {(W, "pwr_width")})
    f.trk(two_class("DDR3"), (X + 18, 82), (X + 21, 82), 0.127, "L3")
