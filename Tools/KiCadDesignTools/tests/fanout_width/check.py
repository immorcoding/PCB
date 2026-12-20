"""Regression benchmark for a signal net's own width inside a BGA's rule area (issue 279): data.py ([[bga.<ref>.width]]
nets / balls, width, must; the rule file's check, routing.busroute.profile track_width_rule with rules.condition
evaluate), model.py (a must signal as a unit of k narrow tracks in every solve, no narrow way out), product.py
(fan_assign.json balls' "width", "widths", its own check), geometry.py (the lead and the dog-bone at the width where
clear, fan_geom "widths", the finding "width" for a must lead drawn narrower).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_width.check

Judged from outside: data files in, fan_assign.json / fan_geom.json and the exit codes out. The solves run in the
system Python (scipy) through core.heavy, one at a time; nothing is written into the repository.

Synthetic arrays (tests/fanout_caps/syn.py: pitch 0.65, pads 0.30, rules 0.09 / 0.09 in the rule area BGA, via 0.30 /
0.15; signal L1 (the balls) and L4). The board folder gets a rule file (syncaps.kicad_dru: signal_width 0.1016 - 0.8128,
bga_width_inside 0.09 in BGA, xtal_width 0.254 for net class XTAL after it, as profile C) and a project file whose
pattern puts the net X in class XTAL. X (0.254, k = 2 at track 0.09 + clearance 0.09, space the clearance) leaves north
on L1 (a [[group]] with layers L1, sides N) among ground balls:
   straight    X at A3 (ring 1, between the pads A2 and A4), must: out straight north from its outer corner (no strip
               crossed), a unit ("wide"), its lead 0.254 all the way, nothing narrower, no finding.
   straight_b  the same best effort: out, at 0.254 all the way.
   behind      X at B3 (ring 2), must: every pad-layer way out crosses a strip between two ring-1 pads, room for one
               narrow track: left, listed in "widths" with its reason ("assign"); geometry: no lead, no finding.
   behind_b    the same best effort: out narrow between the pads (the model as before), widened outside the field;
               fan_geom "widths" lists its length below 0.254 (> 0, inside the field) and at it (> 0), no finding.
   via         X alone at B3 among balls without a net, must, layers L4: out by a via on L4 as a unit, its lead and its
               dog-bone at 0.254, no finding.
   plain       straight without the key: no "widths", no ball "width" in either product (the products as before).
   refused     (data.load) no rule file: 0.254 outside the area's 0.09 to 0.09, refused naming the range; width 0.2 for
               X: refused naming xtal_width; a ground ball named; a pair's ball (board.toml [[pairs.group]]); must =
               "yes"; an unknown key; the old scalar [bga.U1] width = 0.09 still refused as gone (issue 259's table).

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import json, os, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data, geometry
from Tools.KiCadDesignTools.tests.fanout_caps import syn

DRU = """(version 1)
(rule "signal_width"
  (condition "A.Type == 'Track'")
  (constraint track_width (min 0.1016mm) (opt 0.2032mm) (max 0.8128mm)))

(rule "bga_width_inside"
  (condition "A.Type == 'Track' && A.NetClass != 'PWR' && A.enclosedByArea('BGA')")
  (constraint track_width (min 0.09mm) (opt 0.09mm) (max 0.09mm)))

(rule "xtal_width"
  (condition "A.Type == 'Track' && A.NetClass == 'XTAL'")
  (constraint track_width (min 0.254mm) (opt 0.254mm) (max 0.254mm)))
"""
PRO = {"net_settings": {"classes": [{"name": "Default", "track_width": 0.2032, "clearance": 0.127, "priority": 2147483647},
                                    {"name": "XTAL", "track_width": 0.254, "clearance": 0.127, "priority": 0}],
                        "netclass_patterns": [{"netclass": "XTAL", "pattern": "X"}]}}
GRID = """
A GND GND %s GND GND
B GND GND %s GND GND
C GND GND GND GND GND
"""
LONE = """
A - - - - -
B - - X - -
C - - - - -
"""
PAIRS = syn.BOARD + '[[pairs.group]]\nname = "d"\nbases = ["D"]\n'


def fan(width='[[bga.U1.width]]\nnets = ["X"]\nwidth = 0.254\nmust = true\n', layers='["L1"]', more=""):
    return ("[solve]\ntime = 60\n[bga.U1]\nlayers = [\"L1\", \"L4\"]\n" + more + width +
            '[[group]]\nname = "x"\nbga = "U1"\nnets = ["X"]\nlayers = %s\nsides = ["N"]\n' % layers)


def folder(root, name, rows, text, rules=True, board=syn.BOARD):
    d = syn.folder(root, name, rows, text, {}, board)
    if rules:
        open(os.path.join(d, "syncaps.kicad_dru"), "w", encoding="utf-8").write(DRU)
        json.dump(PRO, open(os.path.join(d, "syncaps.kicad_pro"), "w", encoding="utf-8"))
    return d


def run(root, name, rows, text, bad, code_want=(0,), geo_want=(0,)):
    d = folder(root, name, rows, text)
    code, prod, problems = assign.run(d, quiet=True)
    if code not in code_want or problems:
        bad.append("%s: assign exit %d %s" % (name, code, problems[:3]))
    gc, gp, _ = geometry.run(d, quiet=True)
    G = gp["bga"]["U1"]
    if gc not in geo_want or G["problems"]:
        bad.append("%s: geometry exit %d %s" % (name, gc, [p["text"] for p in G["problems"]][:3]))
    return prod["bga"]["U1"], G


def lead(G, ball):
    return [t for t in G["tracks"] if t["role"] == "lead" and t["ball"] == ball]


def widths_of(ts):
    return sorted({w for t in ts for w in t["w"]})


def synthetic(root, bad):
    got = {}
    # straight: a ring-1 ball, must: out straight from its outer corner, a unit, 0.254 all the way
    D, G = run(root, "straight", GRID % ("X", "GND"), fan(), bad)
    b, gw = D["balls"]["A3"], (G.get("widths") or {}).get("A3") or {}
    ent = (D.get("widths") or [{}])[0]
    if not b["layer"] or b.get("wide") is not True or (b.get("width") or {}).get("k") != 2 or ent.get("out") != ["A3"] or \
            widths_of(lead(G, "A3")) != [0.254] or gw.get("below_mm") != 0 or ent.get("rule") != ["xtal_width"]:
        bad.append("straight: layer %s wide %s width %s entry %s widths %s geometry %s" % (
            b["layer"], b.get("wide"), b.get("width"), ent, widths_of(lead(G, "A3")), gw))
    got["straight"] = "out %s, k %s, %s" % (b["layer"], (b.get("width") or {}).get("k"), "/".join("%g" % x for x in widths_of(lead(G, "A3"))))
    # straight_b: best effort, the same way, 0.254 all the way
    D, G = run(root, "straight_b", GRID % ("X", "GND"), fan(width='[[bga.U1.width]]\nnets = ["X"]\nwidth = 0.254\n'), bad)
    b, gw = D["balls"]["A3"], (G.get("widths") or {}).get("A3") or {}
    if not b["layer"] or "wide" in b or (b.get("width") or {}).get("must") is not False or widths_of(lead(G, "A3")) != [0.254] or gw.get("below_mm") != 0:
        bad.append("straight_b: layer %s width %s widths %s geometry %s" % (b["layer"], b.get("width"), widths_of(lead(G, "A3")), gw))
    # behind: ring 2, must: no strip holds its unit: left, with its reason
    D, G = run(root, "behind", GRID % ("GND", "X"), fan(), bad, code_want=(1,), geo_want=(1,))
    b = D["balls"]["B3"]
    ent = (D.get("widths") or [{}])[0]
    left = ent.get("left") or []
    if b["layer"] or "B3" not in D["left"] or [x.get("ball") for x in left] != ["B3"] or not left[0].get("why") or lead(G, "B3") or \
            not ((G.get("widths") or {}).get("B3") or {}).get("left"):
        bad.append("behind: layer %s, left %s, widths %s, geometry %s" % (b["layer"], D["left"], ent, (G.get("widths") or {}).get("B3")))
    got["behind"] = "left (%s)" % (left[0].get("why") if left else "-")
    # behind_b: best effort: out narrow between the pads, wide outside, the lengths listed
    D, G = run(root, "behind_b", GRID % ("GND", "X"), fan(width='[[bga.U1.width]]\nnets = ["X"]\nwidth = 0.254\n'), bad)
    b, gw = D["balls"]["B3"], (G.get("widths") or {}).get("B3") or {}
    if not b["layer"] or not gw.get("below_mm") or not gw.get("field_below_mm") or not gw.get("at_width_mm") or gw.get("narrowest") != 0.09:
        bad.append("behind_b: layer %s, geometry %s" % (b["layer"], gw))
    got["behind_b"] = "out, %.3f mm below 0.254 (%.3f in the field), %.3f at it" % (gw.get("below_mm") or 0, gw.get("field_below_mm") or 0,
                                                                                gw.get("at_width_mm") or 0)
    # via: alone, must, on L4 by a via: lead and dog-bone at 0.254
    D, G = run(root, "via", LONE, fan(layers='["L4"]'), bad)
    b, gw = D["balls"]["B3"], (G.get("widths") or {}).get("B3") or {}
    bones = [t for t in G["tracks"] if t["role"] == "bone" and t["ball"] == "B3"]
    if b["layer"] != "L4" or b.get("wide") is not True or widths_of(lead(G, "B3")) != [0.254] or widths_of(bones) != [0.254] or \
            (gw.get("bone") or {}).get("below_mm") != 0:
        bad.append("via: layer %s wide %s lead %s bone %s geometry %s" % (b["layer"], b.get("wide"), widths_of(lead(G, "B3")), widths_of(bones), gw))
    got["via"] = "out %s, lead %s, bone %s" % (b["layer"], "/".join("%g" % x for x in widths_of(lead(G, "B3"))),
                                             "/".join("%g" % x for x in widths_of(bones)))
    # plain: no key, products as before
    D, G = run(root, "plain", GRID % ("X", "GND"), fan(width=""), bad)
    if "widths" in D or "width" in D["balls"]["A3"] or "wide" in D["balls"]["A3"] or "widths" in G:
        bad.append("plain: new keys in the products")
    got["refused"] = refused(root, bad)
    return got


def refused(root, bad):
    cases =(("norule", GRID % ("X", "GND"), fan(), False, syn.BOARD, "0.09 to 0.09"),
             ("narrower", GRID % ("X", "GND"), fan(width='[[bga.U1.width]]\nnets = ["X"]\nwidth = 0.2\n'), True, syn.BOARD, "xtal_width"),
             ("ground", GRID % ("X", "GND"), fan(width='[[bga.U1.width]]\nballs = ["A1"]\nwidth = 0.09\n'), True, syn.BOARD, "not a signal"),
             ("pair", GRID.replace("A GND GND %s GND GND", "A D_P D_N %s GND GND") % ("X", "GND"),
              fan(width='[[bga.U1.width]]\nnets = ["D_*"]\nwidth = 0.09\n'), True, PAIRS, "pair_width"),
             ("must", GRID % ("X", "GND"), fan(width='[[bga.U1.width]]\nnets = ["X"]\nwidth = 0.254\nmust = "yes"\n'), True, syn.BOARD, "must"),
             ("key", GRID % ("X", "GND"), fan(width='[[bga.U1.width]]\nnets = ["X"]\nwidth = 0.254\nlayers = ["L1"]\n'), True, syn.BOARD, "unknown"),
             ("old", GRID % ("X", "GND"), fan(width="", more="width = 0.09\n"), True, syn.BOARD, "issue 259"))
    n = 0
    for name, rows, text, rules, board, say in cases:
        d = folder(root, "r_" + name, rows, text, rules, board)
        try:
            data.load(d)
            bad.append("refused %s: loaded" % name)
        except data.FanError as e:
            if say not in str(e):
                bad.append("refused %s: %s (expected %r in it)" % (name, e, say))
            n += 1
    return n


def main(argv):
    bad = []
    root = tempfile.mkdtemp(prefix="fanout_width_")
    try:
        got = synthetic(root, bad)
    except Exception as e:
        import traceback
        bad.append("crashed: %r\n%s" % (e, traceback.format_exc()))
        got = {}
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_width: %d problems" % len(bad))
        for b in bad:
            print("  " + b)
        return 1
    print("OK fanout_width: straight %s; behind %s; behind best effort %s; via %s; refused %d" % (
        got.get("straight"), got.get("behind"), got.get("behind_b"), got.get("via"), got.get("refused", 0)))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
