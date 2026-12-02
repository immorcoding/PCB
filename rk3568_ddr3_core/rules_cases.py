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

cases(f, cfg, X) places the objects on the fixture board f (layers by L name, mm; X: the x of the cases outside the
rule areas; the rule areas are the board's, in the profile's AREAS boxes and order); a case's expected violations
per phase are {(violation type, rule name or None)}: static = the hand-written rules only, window = after len_rules
(the same here: no length groups yet).
"""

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
    f.case("d05", "DDR3 类的线到别的网络的贴片焊盘 0.14（区外）：只管过孔，焊盘按网络类的 0.127")
    f.pad("P85", "N85", X, 74, 0.5)
    f.trk(f.class_net("DDR3"), (X - 1.5, 74 + 0.25 + 0.14 + 0.075), (X + 1.5, 74 + 0.25 + 0.14 + 0.075), 0.15)

    # ---- inside each rule area the rule does not apply: a 0.09 DDR line 0.13 from another net's via pad (the hole
    # still 0.2 or more from the line). The SoC area with its small via, the DDR3 areas with 0.40 / 0.20.
    names = cfg.rule_areas()
    for i, (name, (x, y)) in enumerate(zip(names, AREA_SPOTS)):
        via = (0.30, 0.15) if i == 0 else (0.40, 0.20)
        near_via("d1%d" % i, "DDR3 类 0.09 的线到别的网络的过孔盘 0.13，在规则区 %s 内：不适用" % name, "DDR3", 0.09, 0.13, x, y,
                 via=via)
