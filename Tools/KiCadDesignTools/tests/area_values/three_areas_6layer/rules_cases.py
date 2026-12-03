"""The rule cases of the benchmark tests/area_values (issue 130) beside the profile's (templates/C-bga-065/rules_cases.py,
which already gives each area its own values' cases): the ticket's table, the same seven cases in each of the three
rule areas, every object wholly inside the area, with the expectation written by hand (not computed from the values):

    case                         AREA_A (template)        AREA_B (0.09-0.1016)       AREA_C (0.1016, via 0.4/0.2, 0.127)
    t1  track 0.09               passes                   passes                     bga_width_inside_g3
    t2  track 0.1016             bga_width_inside         passes                     passes
    t3  track 0.11               bga_width_inside         bga_width_inside_g2        bga_width_inside_g3
    t4  via 0.30 / 0.15          passes                   passes                     bga_via_g3 (diameter, drill, ring)
    t5  via 0.40 / 0.20          passes                   passes                     passes
    t6  two tracks 0.10 apart    passes                   passes                     bga_clearance_g3
    t7  two tracks 0.13 apart    passes                   passes                     passes

The two tracks of t6 / t7 are each area's narrowest width (0.09, 0.09, 0.1016). Case ids t<k>.<area letter>; places:
in AREA_A the free corner x 17.2 .. 20.5, y 19.2 .. 21.7 of the profile's first area, in the others the south-east
corner (from x2 - 5, y2 - 3 in AREA_B, y2 - 4.5 in AREA_C: clear of the profile's cases there).
"""

W, C = "track_width", "clearance"
D, H, A = "via_diameter", "drill_out_of_range", "annular_width"

# area -> (pair width, {case: expected rule (or None: passes)})
TABLE = {
    "AREA_A": (0.09, {"t1": None, "t2": "bga_width_inside", "t3": "bga_width_inside", "t4": None, "t5": None,
                      "t6": None, "t7": None}),
    "AREA_B": (0.09, {"t1": None, "t2": None, "t3": "bga_width_inside_g2", "t4": None, "t5": None, "t6": None,
                      "t7": None}),
    "AREA_C": (0.1016, {"t1": "bga_width_inside_g3", "t2": None, "t3": "bga_width_inside_g3", "t4": "bga_via_g3",
                        "t5": None, "t6": "bga_clearance_g3", "t7": None}),
}
TEXT = {"t1": "线宽 0.09", "t2": "线宽 0.1016", "t3": "线宽 0.11", "t4": "过孔 0.30 / 0.15", "t5": "过孔 0.40 / 0.20",
        "t6": "两条线间距 0.10", "t7": "两条线间距 0.13"}


def cases(f, cfg, X):
    names = cfg.rule_areas()
    for i, name in enumerate(names):
        x1, y1, x2, y2 = f.areas[name]
        x0, y0 = [(17.2, 19.2), (x2 - 5, y2 - 3), (x2 - 5, y2 - 4.5)][min(i, 2)]
        w, exp = TABLE[name]
        tag = "." + name[-1]

        def case(k):
            rule = exp[k]
            want = set() if rule is None else {(D, rule), (H, rule), (A, rule)} if k == "t4" else \
                {(C, rule)} if k in ("t6", "t7") else {(W, rule)}
            f.case(k + tag, "规则区 %s 内%s" % (name, TEXT[k]), want)
            return "T%s_%s" % (k[1:], name[-1])
        n = case("t1"); f.trk(n, (x0, y0 + 0.2), (x0 + 2, y0 + 0.2), 0.09)
        n = case("t2"); f.trk(n, (x0, y0 + 0.7), (x0 + 2, y0 + 0.7), 0.1016)
        n = case("t3"); f.trk(n, (x0, y0 + 1.2), (x0 + 2, y0 + 1.2), 0.11)
        n = case("t4"); f.via(n, x0 + 3.1, y0 + 0.4, 0.30, 0.15)
        n = case("t5"); f.via(n, x0 + 3.1, y0 + 1.4, 0.40, 0.20)
        n = case("t6"); f.pair(n + "A", n + "B", x0, y0 + 1.7, w, 0.10, 2)
        n = case("t7"); f.pair(n + "A", n + "B", x0, y0 + 2.2, w, 0.13, 2)
