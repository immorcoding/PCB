"""Regression benchmark for reading a rule file's meaning: rules/condition.py, busroute.profile (cfg.rules()) and
rules/dru_match.py's probe condition (issue 132).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.rule_reading.check

  A  A rule file in the shape of a board with its own outside-area rules (the RK3568 board's of issue 96): the
     profile's in-area rules (rule areas AREA_1, AREA_2; track exactly 0.09 when enclosed, clearance 0.09 when
     touched, via 0.30 / 0.15 when enclosed) and after them, so that they would win, the board's outside-area rules
     written with negated area terms: a DDR-like clearance 0.15 to vias (`!A.intersectsArea(..) && ...`), widths
     exactly 0.15 on F.Cu / B.Cu and 0.134 on In3.Cu (`!(A.enclosedByArea(..) || ..)`), a via 0.50 / 0.25 outside;
     an edge rule (touching but not enclosed, exactly 0.10), a via-size rule on `A.Type != 'Via'`, a plated-hole
     clearance on `A.Pad_Type != 'Through-hole'`, a length rule with an unclear area term.
     Expected: clr_area 0.09 (the reader before issue 132: 0.15), w_area 0.09 (before: 0.10), via_area
     (0.30, 0.15) (before: (0.80, 0.40), from `A.Type != 'Via'`), pth_hole_clr 0.30 (before: 0.50); each rule's
     area kind; the area names AREA_1, AREA_2.
  B  Five rule files whose one rule has an area term the reader cannot classify (`A.intersectsArea(X) || A.NetClass
     == 'PWR'`, in || out, && and || at one level without parentheses, an area call in a comparison, an unknown
     area function) on a clearance, width or via constraint: the reader refuses each and names the rule.
  C  rules.condition on a table of conditions: area kind, touch / enclosed, objects A / B (a quoted 'B.Cu' is not
     B), required equalities.
  D  dru_match.probe_condition: `(A.Layer == 'F.Cu' || A.Layer == 'B.Cu')` and `A.Layer == 'B.Cu'` are kept (no B
     clause); a real B clause is dropped ("A side only"); B inside || is not probed.
Pure Python, no KiCad run. Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass.
"""
import os, shutil, sys, tempfile

from Tools.KiCadDesignTools.core.config import ConfigError
from Tools.KiCadDesignTools.routing.busroute.profile import Profile
from Tools.KiCadDesignTools.rules import condition, dru_match

AREAS = "A.%s('AREA_1') || A.%s('AREA_2')"
IN_T, IN_E = AREAS % ("intersectsArea", "intersectsArea"), AREAS % ("enclosedByArea", "enclosedByArea")
OUT_T = "!A.intersectsArea('AREA_1') && !A.intersectsArea('AREA_2')"

DRU_A = """(version 1)
# the profile's rules
(rule "signal_width"
  (condition "A.Type == 'Track'")
  (constraint track_width (min 0.1016mm) (opt 0.2032mm) (max 0.8128mm)))
(rule "via_size"
  (condition "A.Type == 'Via'")
  (constraint hole_size (min 0.2mm) (max 0.762mm))
  (constraint via_diameter (min 0.4mm) (max 1.27mm)))
(rule "pth_hole_clearance"
  (condition "A.Type == 'Pad' && A.Pad_Type == 'Through-hole'")
  (constraint hole_clearance (min 0.3mm)))
(rule "area_width"
  (condition "A.Type == 'Track' && (%(in_t)s)")
  (constraint track_width (min 0.09mm) (opt 0.09mm) (max 2.54mm)))
(rule "area_width_inside"
  (condition "A.Type == 'Track' && A.NetClass != 'PWR' && (%(in_e)s)")
  (constraint track_width (min 0.09mm) (opt 0.09mm) (max 0.09mm)))
(rule "area_via"
  (condition "A.Type == 'Via' && (%(in_e)s)")
  (constraint hole_size (min 0.15mm) (max 0.762mm))
  (constraint via_diameter (min 0.3mm) (max 1.27mm)))
(rule "area_clearance"
  (condition "A.Type != 'Zone' && B.Type != 'Zone' && (%(in_t)s)")
  (constraint clearance (min 0.09mm)))
# the board's own rules, after the area rules
(rule "ddr_via_clearance"
  (condition "A.Type == 'Track' && (A.NetClass == 'DDR' || A.NetClass == 'DDR_DIFF') && B.Type == 'Via' && %(out_t)s")
  (constraint clearance (min 0.15mm)))
(rule "ddr_width_outer"
  (condition "A.Type == 'Track' && A.NetClass == 'DDR' && (A.Layer == 'F.Cu' || A.Layer == 'B.Cu') && %(out_t)s")
  (severity error)
  (constraint track_width (min 0.15mm) (opt 0.15mm) (max 0.15mm)))
(rule "ddr_width_l4"
  (condition "A.Type == 'Track' && A.NetClass == 'DDR' && A.Layer == 'In3.Cu' && !(%(in_e)s)")
  (constraint track_width (min 0.134mm) (opt 0.134mm) (max 0.134mm)))
(rule "ddr_via_outside"
  (condition "A.Type == 'Via' && !A.enclosedByArea('AREA_1') && !A.enclosedByArea('AREA_2')")
  (constraint hole_size (min 0.25mm))
  (constraint via_diameter (min 0.5mm)))
(rule "edge_width"
  (condition "A.Type == 'Track' && A.intersectsArea('AREA_1') && !A.enclosedByArea('AREA_1')")
  (constraint track_width (min 0.1mm) (opt 0.1mm) (max 0.1mm)))
(rule "not_via"
  (condition "A.Type != 'Via' && A.enclosedByArea('AREA_1')")
  (constraint hole_size (min 0.4mm))
  (constraint via_diameter (min 0.8mm)))
(rule "smd_hole_clearance"
  (condition "A.Type == 'Pad' && A.Pad_Type != 'Through-hole'")
  (constraint hole_clearance (min 0.5mm)))
(rule "pwr_or_area_length"
  (condition "A.intersectsArea('AREA_1') || A.NetClass == 'PWR'")
  (constraint length (max 50mm)))
""" % {"in_t": IN_T, "in_e": IN_E, "out_t": OUT_T}

KINDS_A = {"area_width": "in", "area_width_inside": "in", "area_via": "in", "area_clearance": "in",
           "ddr_via_clearance": "out", "ddr_width_outer": "out", "ddr_width_l4": "out", "ddr_via_outside": "out",
           "edge_width": "in", "not_via": "in", "pwr_or_area_length": "unclear"}

# B: (rule name, condition, constraint) the reader must refuse
REFUSE = [
    ("area_or_class", "A.Type != 'Zone' && (A.intersectsArea('AREA_1') || A.NetClass == 'PWR')", "clearance (min 0.09mm)"),
    ("in_or_out", "A.intersectsArea('AREA_1') || !A.intersectsArea('AREA_2')", "clearance (min 0.09mm)"),
    ("no_parentheses", "A.Type == 'Track' && A.enclosedByArea('AREA_1') || A.Type == 'Arc'",
     "track_width (min 0.09mm) (max 0.09mm)"),
    ("area_compared", "A.Type == 'Via' && A.enclosedByArea('AREA_1') == 0", "via_diameter (min 0.3mm)"),
    ("unknown_function", "A.Type == 'Track' && A.insideRoomArea('AREA_1')", "clearance (min 0.09mm)"),
]

# C: condition -> (kind, touch, enclosed, objects)
TABLE = [
    ("", ("none", False, False, set())),
    ("A.Type == 'Track' && A.Layer == 'B.Cu'", ("none", False, False, {"A"})),
    ("A.intersectsArea('X')", ("in", True, False, {"A"})),
    ("A.Type == 'Via' && (A.enclosedByArea('X') || A.enclosedByArea('Y'))", ("in", False, True, {"A"})),
    ("A.enclosedByArea('X') || A.intersectsArea('Y')", ("in", False, False, {"A"})),
    ("A.intersectsArea('X') && A.enclosedByArea('Y')", ("in", True, True, {"A"})),
    ("A.intersectsArea('X') && !A.enclosedByArea('X')", ("in", True, False, {"A"})),
    ("B.Type == 'Via' && !A.intersectsArea('X') && !A.intersectsArea('Y')", ("out", False, False, {"A", "B"})),
    ("!(A.intersectsArea('X') || A.intersectsArea('Y'))", ("out", False, False, {"A"})),
    ("!(!A.intersectsArea('X'))", ("in", True, False, {"A"})),
    ("!A.intersectsArea('X') || !A.intersectsArea('Y')", ("unclear", False, False, {"A"})),
    ("!A.intersectsArea('X') && A.NetClass == 'B.Cu'", ("out", False, False, {"A"})),
    ("A.intersectsArea('X') || A.NetClass == 'PWR'", ("unclear", False, False, {"A"})),
    ("A.Layer == 'B.Cu' && B.intersectsArea('X')", ("in", True, False, {"A", "B"})),
    ("A.Type == 'Track' && A.Width > 0.2mm && A.intersectsArea('X')", ("in", True, False, {"A"})),
    ("A.intersectsArea('X') &&", ("unclear", False, False, {"A"})),
]
REQUIRES = [
    ("A.Type == 'Via' && A.enclosedByArea('X')", "A.Type", "Via", True),
    ("A.Type != 'Via' && A.enclosedByArea('X')", "A.Type", "Via", False),
    ("B.Type == 'Via' && A.Type == 'Track'", "A.Type", "Via", False),
    ("A.Type == 'Via' || A.Type == 'Pad'", "A.Type", "Via", False),
    ("!(A.Type != 'Via' || A.NetClass == 'PWR')", "A.Type", "Via", True),
    ("A.Type == 'Pad' && A.Pad_Type == 'Through-hole'", "A.Pad_Type", "Through-hole", True),
    ("A.Type == 'Pad' && A.Pad_Type != 'Through-hole'", "A.Pad_Type", "Through-hole", False),
]
# D: condition -> (probe condition, note)
PROBES = [
    ("A.Type == 'Track' && A.NetClass == 'DDR' && (A.Layer == 'F.Cu' || A.Layer == 'B.Cu') && %s" % OUT_T,
     ("A.Type == 'Track' && A.NetClass == 'DDR' && (A.Layer == 'F.Cu' || A.Layer == 'B.Cu') && %s" % OUT_T, "")),
    ("A.Layer == 'B.Cu'", ("A.Layer == 'B.Cu'", "")),
    ("A.Layer == 'B.Cu' && B.Type == 'Via'", ("A.Layer == 'B.Cu'", "A side only")),
    ("A.Type == 'Track' && (B.Type == 'Via' || B.Type == 'Pad')", ("A.Type == 'Track'", "A side only")),
    ("A.NetClass == 'X' || B.NetClass == 'X'", (None, "not probed (B inside ||)")),
    ("B.Type == 'Via'", (None, "not probed (only B clauses)")),
]


def profile(tmp, text):
    open(os.path.join(tmp, "t.kicad_dru"), "w", encoding="utf-8", newline="\n").write(text)
    return Profile.from_project(os.path.join(tmp, "t.kicad_pcb"))


def main():
    fails = []

    def want(ok, text):
        if not ok:
            fails.append(text)
    tmp = tempfile.mkdtemp(prefix="rule_reading_")
    try:
        # A
        pr = profile(tmp, DRU_A)
        got = (pr.clr_area, pr.w_area, tuple(pr.via_area), pr.pth_hole_clr)
        want(got == (0.09, 0.09, (0.3, 0.15), 0.3), "A: clr_area, w_area, via_area, pth_hole_clr = %r; expected "
             "(0.09, 0.09, (0.3, 0.15), 0.3)" % (got,))
        kinds = {r: k for r, k in pr.area_rules if k != "none"}
        want(kinds == KINDS_A, "A: area kinds %r" % kinds)
        want(pr.area_names == ["AREA_1", "AREA_2"], "A: area names %r" % pr.area_names)
        want(pr.describe()["area_rules"] == KINDS_A, "A: describe()['area_rules'] %r" % pr.describe()["area_rules"])
        # B
        for name, cond, cons in REFUSE:
            try:
                pr = profile(tmp, '(version 1)\n(rule "%s"\n  (condition "%s")\n  (constraint %s))\n' % (name, cond, cons))
                want(False, "B %s: read without a word (clr_area %g, w_area %g, via_area %r)" % (name, pr.clr_area, pr.w_area, pr.via_area))
            except ConfigError as e:
                want(repr(name) in str(e), "B %s: the message does not name the rule: %s" % (name, e))
        # C
        for cond, (kind, touch, enc, objs) in TABLE:
            sc = condition.area_scope(cond)
            want((sc.kind, sc.touch, sc.enclosed) == (kind, touch, enc), "C %r: %r, expected %r" % (cond, sc, (kind, touch, enc)))
            want(sc.kind != "unclear" or sc.why, "C %r: unclear without a reason" % cond)
            want(condition.objects(cond) == objs, "C %r: objects %r, expected %r" % (cond, condition.objects(cond), objs))
        for cond, prop, value, exp in REQUIRES:
            want(condition.requires(cond, prop, value) == exp, "C requires(%r, %s == %s) is not %s" % (cond, prop, value, exp))
        # issue 130: the areas a condition names (in order, once each), the properties held to one value
        for cond, exp in (("A.Type == 'Via' && (A.enclosedByArea('X') || A.enclosedByArea('Y'))", ["X", "Y"]),
                          ("!A.intersectsArea('Y') && !A.intersectsArea('X') && A.Layer == 'B.Cu'", ["Y", "X"]),
                          ("A.intersectsArea('X') && !A.enclosedByArea('X')", ["X"]), ("A.Layer == 'B.Cu'", [])):
            want(condition.area_names(cond) == exp, "C area_names(%r) = %r" % (cond, condition.area_names(cond)))
        for cond, exp in (("A.Type == 'Track' && A.NetClass == 'DDR' && A.enclosedByArea('X')", {"a.type", "a.netclass"}),
                          ("A.Type == 'Track' && A.NetClass != 'PWR' && A.enclosedByArea('X')", {"a.type"})):
            want(condition.required_props(cond) == exp, "C required_props(%r) = %r" % (cond, condition.required_props(cond)))
        # D
        for cond, exp in PROBES:
            got = dru_match.probe_condition(cond)
            want(got == exp, "D %r: %r, expected %r" % (cond, got, exp))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if fails:
        print("FAIL rule_reading (%d)\n%s" % (len(fails), "\n".join("  " + f for f in fails)))
        return 1
    print("OK rule_reading: in-area values beside outside-area rules (clearance 0.09, width 0.09, via 0.30 / 0.15), "
          "%d unclear conditions refused, %d conditions, %d probes" % (len(REFUSE), len(TABLE) + len(REQUIRES), len(PROBES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
