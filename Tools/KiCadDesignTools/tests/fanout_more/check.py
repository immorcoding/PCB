"""Regression benchmark for issue 252, more vias (`[caps] more_vias`, `[caps] large`,
`[solve] engine = "highspy"`): a part's via beyond the balls' own, joined to a ball of its net by the half-diagonal
(model._policy's more dog-bones, model._more_track, model.more_vias_of, product / geometry / fill "more_vias").

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_more.check

A synthetic array (tests/fanout_caps/syn.py, pitch 0.65; L1 the pads, L4 the parts' side), two 0201 parts on one ball
of their supply, one pad on a supply via ([caps] per_via rail 1), the parts in two steps (part_gap):
   plane     VB a [[plane]] net (one ball): key off one part (one via per ball, and a via asked for per ball);
             more_vias = true with own_via = 0 (issue 267: written; before it more_vias took an entry's floor away when
             it had no ratio): both parts, the second on a more via at another corner of B3 (product "more_vias", the
             plane net's vias 2, asked for 0), the geometry draws its half-diagonal as a dog-bone (role "bone") with no
             problem, the product's own check clean; issue 267, own_via = "all" (written, issue 280) with more_vias:
             vias 2, asked 1, VB's own_via 1 of 1 (the part's more via is no second via of B3's own), exit 0
   track     VA a required small supply on B3 (small_first = "lanes"): key off one part (its lane's via), on: both,
             the second on the one more via of VA
   via       VX a via-only ball on B3 (issue 268, J9's NPOR_U on AH27: the check refused a more via on a "via" ball
             and the totals were one short): one part, its own via on the part's site and no more via; two parts on
             two corners, one more via, the check clean, totals "vias" as listed, its half-diagonal drawn
   large     [caps] large = { from = "4.7u", reach = 1.5 }: a 4.7 uF part is a type of its own with candidates past
             the normal reach (loose, reach_max 1.5) on the small supply; data refused: large without more_vias,
             engine = "x", engine_nodes without highspy
   one_more  [caps] one_more = true (issue 252), one_more.py in the solver's Python with the model patched from the
             test side: the placing's result one part short (one taken out before _one_more), the local question
             places it again (1 -> 2); the count after the extra part made to lose a ball: the state before stays (1)
   group     VA in a [[group]] (a high-speed line group): no more via on it, the parts named (caps.more_nets)
   engine    [solve] engine = "highspy": with PCB_HIGHSPY_PY a Python with highspy, the track case twice, the same
             product (node-limited); a Python without it and no PCB_HIGHSPY_PY: the FanError that says what to do

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import json, os, shutil, subprocess, sys, tempfile

from Tools.KiCadDesignTools.core import heavy, paths
from Tools.KiCadDesignTools.planning.fanout import assign, caps, data, geometry, highs
from Tools.KiCadDesignTools.tests.fanout_caps import syn

ROWS = """
A S1  S2  S3  S4  S5  S6  S7
B S8  GND %s  GND GND GND S9
C S10 GND GND GND GND GND S11
D S12 S13 S14 S15 S16 S17 S18
"""
BOARD = syn.BOARD


def fan(net, solve="", caps_="", extra="", refs=("C1", "C2"), own='own_via = "all"\n'):    # issue 280: own_via written
    track = net == "VA"
    return ('[solve]\ntime = 60\n%s%s[caps]\npart_gap = 0.28\nangles = [0, 90]\n%s'
            '[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n%s'
            '[[group]]\nname = "sig"\nbga = "U1"\nnets = ["S*"]\nsides = ["N", "E", "S", "W"]\n'
            '[[bga.U1.cap]]\nrefs = %s\n%s') % (
        'small_first = "lanes"\n' if track else "", solve, caps_,
        '[[bga.U1.track]]\nballs = ["B3"]\nmust = true\nlayers = ["L4"]\nwidth = 0.2\n' if track else
        '[[bga.U1.via_only]]\nnets = ["VX"]\n' if net == "VX" else      # issue 268: a via-only ball
        '[[bga.U1.plane]]\nnets = ["VB"]\nper_via = 2\n' + own, json.dumps(list(refs)), extra)


def parts(net, value=None, refs=("C1", "C2")):
    return {r: ("0201", net, "GND") for r in refs}


def folder(root, name, net, text, values=None, refs=("C1", "C2")):
    d = syn.folder(root, name, ROWS % net, text, parts(net, refs=refs), board=BOARD)
    if values:                                               # the footprints' values (planning.bga_dump, issue 252)
        p = os.path.join(d, "geo.json")
        g = json.load(open(p, encoding="utf-8"))
        for ref, v in values.items():
            g["parts"][ref]["value"] = v
        json.dump(g, open(p, "w", encoding="utf-8"), indent=0)
    return d


def run(root, name, net, text, geom=True, refs=("C1", "C2")):
    d = folder(root, name, net, text, refs=refs)
    code, prod, problems = assign.run(d, quiet=True)
    U = prod["bga"]["U1"] if prod else {}
    got = {"code": code, "problems": problems, "left": list(U.get("left", [])),
           "parts": ((U.get("capacitors") or {}).get("totals") or {}).get("placed"),
           "more": U.get("more_vias"), "planes": {k: (v["vias"], v["need"]) for k, v in (U.get("planes") or {}).items()},
           "via": (U.get("balls", {}).get("B3", {}).get("via") or {}).get("site"), "prod": prod,
           "vias": ((U.get("totals") or {}).get("vias"), len(U.get("vias") or [])),
           "sites": sorted(tuple(p["rail_pad"]["site"]) for p in (U.get("capacitors") or {}).get("placed", []) if p["rail_pad"].get("site"))}
    if geom and code == 0:
        gc, gp, _ = geometry.run(d, quiet=True)
        G = gp["bga"]["U1"]
        got["geom"] = (gc, [p["text"] for p in G["problems"]][:3])
        got["bones"] = sum(1 for t in G.get("tracks", []) if t["role"] == "bone" and t.get("ball") == "B3")
    return got


def main():
    root = tempfile.mkdtemp(prefix="fanmore_")
    bad, say = [], {}
    try:
        # data refused
        for name, net, text in (("large without more_vias", "VA", fan("VA", caps_='large = { from = "4.7u", reach = 1.5 }\n')),
                                ("engine x", "VA", fan("VA", 'engine = "x"\n')),
                                ("engine_nodes without highspy", "VA", fan("VA", "engine_nodes = 10\n")),
                                ("more_vias 1", "VA", fan("VA", caps_="more_vias = 1\n"))):
            try:
                data.load(folder(root, "e_" + name.replace(" ", "_"), net, text))
                bad.append("data: %s accepted" % name)
            except data.FanError:
                pass
        # plane: one VB ball, two parts on it
        off = run(root, "plane_off", "VB", fan("VB"), geom=False)
        if off["code"] != 0 or off["parts"] != 1 or off["more"] is not None or off["planes"].get("VB") != (1, 1):
            bad.append("plane off: %s" % {k: off[k] for k in ("code", "problems", "parts", "more", "planes")})
        # issue 267: own_via = 0 written (before it, more_vias took the floor of an entry without ratio away)
        on = run(root, "plane_on", "VB", fan("VB", caps_="more_vias = true\n", own="own_via = 0\n"))
        mv = on["more"] or []
        if on["code"] != 0 or on["problems"] or on["parts"] != 2 or len(mv) != 1 or mv[0]["ball"] != "B3" or mv[0]["site"] == on["via"] \
                or on["planes"].get("VB") != (2, 0) or on.get("geom", (1,))[0] != 0 or on["geom"][1] or on.get("bones") != 2:
            bad.append("plane on: %s" % {k: on.get(k) for k in ("code", "problems", "parts", "more", "via", "planes", "geom", "bones")})
        # issue 267: own_via = "all" (fan()'s, issue 280) with more_vias: the part's more via is no second via of B3's
        # own (VB: 1 ball, 2 vias, 1 with a via of its own, met)
        fl = run(root, "plane_floor", "VB", fan("VB", caps_="more_vias = true\n"), geom=False)
        ov = ((fl["prod"] or {}).get("bga", {}).get("U1", {}).get("own_via") or {}).get("VB")
        if fl["code"] != 0 or fl["problems"] or fl["parts"] != 2 or fl["planes"].get("VB") != (2, 1) or not ov \
                or (ov["balls"], ov["need"], ov["have"], ov["short"], ov["lacking"]) != (1, 1, 1, 0, []):
            bad.append("plane floor: %s, own_via %s" % ({k: fl.get(k) for k in ("code", "problems", "parts", "more", "planes")}, ov))
        say["plane"] = "off %s part, VB vias / asked %s; on (own_via = 0) %s parts, more %s, VB %s, B3's dog-bones drawn %s; " \
            "default floor: VB vias / asked %s, with a via of its own %s" % (
                off["parts"], off["planes"].get("VB"), on["parts"], [(m["ball"], m["site"]) for m in mv], on["planes"].get("VB"),
                on.get("bones"), fl["planes"].get("VB"), ov and ov["have"])
        # one more (issue 252, [caps] one_more): one_more.py in the solver's Python, the model patched from there: the
        # placing's result one part short, the local question finds it again; the count after it losing a ball: the
        # state before stays
        d = folder(root, "one_more", "VB", fan("VB", caps_="more_vias = true\none_more = true\n"))
        r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_more.one_more", d], cwd=paths.REPO,
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
        txt = heavy.decode(r.stdout or b"")
        try:
            om = json.loads(txt.strip().splitlines()[-1])
        except Exception:
            om = None
        if not om or {k: om["drop"].get(k) for k in ("before", "after")} != {"before": 1, "after": 2} or \
                {k: om["lose"].get(k) for k in ("before", "after")} != {"before": 1, "after": 1} or \
                {k: om["lose_once"].get(k) for k in ("before", "after")} != {"before": 1, "after": 2} or om["lose_once"]["tries"] < 2:
            bad.append("one more: %s" % (om if om else txt[-800:]))
        elif ({k: om["drop"]["record"][k] for k in ("kept", "gained")} != {"kept": 1, "gained": 1} or om["drop"]["record"]["why"][-1:] != ["kept"]
              or om["lose"]["record"]["kept"] != 0 or "left" not in om["lose"]["record"]["why"]
              or om["lose_once"]["record"]["kept"] != 1 or om["lose_once"]["record"]["why"][:1] != ["left"]
              or any(om[m]["record"]["rounds"] != om[m]["tries"] for m in om)):     # issue 259: capacitors.one_more's form
            bad.append("one more record: %s" % {m: om[m]["record"] for m in om})
        say["one_more"] = ("one part taken out: %s -> %s parts; as if every extra part cost a ball: %s -> %s (the state "
                           "before); as if the first one did: %s -> %s in %s tries") % (
            (om or {}).get("drop", {}).get("before"), (om or {}).get("drop", {}).get("after"),
            (om or {}).get("lose", {}).get("before"), (om or {}).get("lose", {}).get("after"),
            (om or {}).get("lose_once", {}).get("before"), (om or {}).get("lose_once", {}).get("after"),
            (om or {}).get("lose_once", {}).get("tries"))
        # track: a required small supply on one ball
        toff = run(root, "track_off", "VA", fan("VA"), geom=False)
        ton = run(root, "track_on", "VA", fan("VA", caps_="more_vias = true\n"))
        tm = ton["more"] or []
        if toff["code"] != 0 or toff["parts"] != 1 or toff["more"] is not None:
            bad.append("track off: %s" % {k: toff[k] for k in ("code", "problems", "parts", "more")})
        if ton["code"] != 0 or ton["problems"] or ton["parts"] != 2 or len(tm) != 1 or tm[0]["net"] != "VA" or ton["left"] \
                or ton.get("geom", (1,))[0] != 0 or ton["geom"][1] or ton.get("bones") != 2:
            bad.append("track on: %s" % {k: ton.get(k) for k in ("code", "problems", "parts", "more", "left", "geom", "bones")})
        say["track"] = "off %s part; on %s parts, more %s" % (toff["parts"], ton["parts"], [(m["ball"], m["site"]) for m in tm])
        # issue 268 (J9: NPOR_U's AH27): a via-only ball. One part: its own via on the part's site, no more via; two
        # parts on two of its corners: one more via, the product's check passes it, the totals match
        v1 = run(root, "via_one", "VX", fan("VX", caps_="more_vias = true\n", refs=("C1",)), refs=("C1",))
        v2 = run(root, "via_two", "VX", fan("VX", caps_="more_vias = true\n"))
        vm = v2["more"] or []
        if v1["code"] != 0 or v1["problems"] or v1["parts"] != 1 or v1["more"] != [] or v1["sites"] != [tuple(v1["via"] or ())]:
            bad.append("via one: %s" % {k: v1.get(k) for k in ("code", "problems", "parts", "more", "via", "sites")})
        if v2["code"] != 0 or v2["problems"] or v2["parts"] != 2 or len(vm) != 1 or vm[0]["ball"] != "B3" or vm[0]["site"] == v2["via"] \
                or sorted([tuple(vm[0]["site"]), tuple(v2["via"] or ())]) != v2["sites"] or v2["vias"][0] != v2["vias"][1] \
                or v2.get("geom", (1,))[0] != 0 or v2["geom"][1] or v2.get("bones") != 2:
            bad.append("via two: %s" % {k: v2.get(k) for k in ("code", "problems", "parts", "more", "via", "sites", "vias", "geom", "bones")})
        say["via"] = "one part: its site %s, B3's own via %s, more %s; two: sites %s, B3's via %s, more %s, vias %s / %s" % (
            v1["sites"], v1["via"], v1["more"], v2["sites"], v2["via"], [(m["ball"], m["site"]) for m in vm], *v2["vias"])
        # large: a 4.7 uF part's candidates past the normal reach on the small supply
        d = folder(root, "large", "VA", fan("VA", caps_='more_vias = true\nlarge = { from = "4.7u", reach = 1.5 }\n'),
                   values={"C1": "100nF", "C2": "4.7uF"})
        P = data.load(d)
        C = caps.build(P, P.bgas["U1"])
        big = [t for t in C.types if "C2" in t["refs"]][0]
        loose = [k for k in big["cands"] if C.cands[k].get("loose")]
        small = [t for t in C.types if "C1" in t["refs"]][0]
        if len(C.types) != 2 or big["refs"] != ["C2"] or not loose or any(C.cands[k].get("loose") for k in small["cands"]) or \
                any(not (C.two_step["reach_supply"] < C.cands[k]["reach"]["rail"] <= 1.5 + 1e-9) for k in loose):
            bad.append("large: types %s, loose %d" % ([t["refs"] for t in C.types], len(loose)))
        say["large"] = "C2 a type of its own, %d of its %d candidates past %.2f mm (to 1.5)" % (len(loose), len(big["cands"]), C.two_step["reach_supply"])
        # a line-group net gets no more via (named): VA in a [[group]]
        d = folder(root, "group", "VA", fan("VA", caps_="more_vias = true\n").replace(
            '[[group]]\nname = "sig"', '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA"]\nsides = ["E"]\n[[group]]\nname = "sig"'))
        P = data.load(d)
        C = caps.build(P, P.bgas["U1"])
        if caps.more_nets(P.bgas["U1"], C) != {"GND"} or C.more_refused != {"VA": ["C1", "C2"]}:
            bad.append("group: more nets %s, refused %s" % (caps.more_nets(P.bgas["U1"], C), getattr(C, "more_refused", None)))
        say["group"] = "VA in a [[group]]: no more via, named (%s)" % C.more_refused
        # plane_move: a low-priority ball out only when a plane via off its corners moves (units.py)
        rows5 = "\nA GND GND GND GND GND\nB GND GND GND GND GND\nC GND GND LX GND GND\nD GND GND GND GND GND\nE GND GND GND GND GND\n"
        d = syn.folder(root, "move", rows5, '[solve]\ntime = 60\n[bga.U1]\nlayers = ["L1"]\noutward = false\n'
                       '[bga.U1.low]\nnets = ["LX"]\n[[group]]\nname = "x"\nbga = "U1"\nnets = ["LX"]\nsides = ["N", "E", "S", "W"]\n', {})
        r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_more.units", d], cwd=paths.REPO,
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
        txt = (r.stdout or b"").decode("utf-8", "replace") if isinstance(r.stdout, bytes) else (r.stdout or "")
        try:
            mv = json.loads(txt.strip().splitlines()[-1])
        except Exception:
            mv = None
        mv = mv or {}
        if (mv.get("off") != [] or mv.get("all") != ["C3"] or not mv.get("moved") or len(mv["moved"]) > 2
                or (mv.get("narrow") or {}).get("out") != ["C3"] or (mv.get("narrow") or {}).get("full")
                or (mv.get("fallback") or {}).get("out") != ["C3"] or not (mv.get("fallback") or {}).get("full")
                or (mv.get("floor") or {}).get("out") != ["C3"] or ((mv.get("floor") or {}).get("floor") or {}).get("out") != 1
                or (mv.get("stuck") or {}).get("out") != ["C3"] or (mv.get("stuck") or {}).get("taken") != "count"):
            bad.append("plane_move: %s" % (mv if mv else txt[-800:]))
        # issue 263, the constraint: the sites the free moves took, marked as a pair unit's way: no via moves onto one
        fr, bn = mv.get("free") or {}, mv.get("ban") or {}
        if fr.get("out") != ["C3"] or not fr.get("banned") or len(bn.get("ban") or []) != len(fr["banned"]) or \
                {tuple(x) for x in bn.get("banned") or []} & {tuple(x) for x in fr["banned"]} or \
                {tuple(x) for x in bn.get("to", {}).values()} & {tuple(x) for x in fr["banned"]}:
            bad.append("plane_move constraint: free %s, ban %s" % (fr, bn))
        # issue 270, the exemption: a via on a low-priority ball's corner, exempt in level 3 (its units held), not in the back-off
        ex = mv.get("exempt") or {}
        if ex.get("level 3") != {"exempt": ["B3"], "banned": ["B2"]} or ex.get("back-off") != {"exempt": [], "banned": ["B2", "B3"]} \
                or ex.get("level 3 count") != {"exempt": ["B3"], "B3 banned": False, "coupled": [["X1", "X2"]], "B3 free": True} \
                or ex.get("back-off count") != {"exempt": [], "B3 banned": True, "coupled": [], "B3 free": True}:
            bad.append("plane_move exemption: %s" % ex)
        # issue 275: the fewest-moved solve in the back-off's all-out count only, none in level 3's own strict count
        mm = mv.get("min_move") or {}
        l3_, bo_ = mm.get("level 3") or {}, mm.get("back-off") or {}
        if (l3_.get("asked") != 0 or l3_.get("solved") is not False or l3_.get("out") != ["C3"] or l3_.get("list") != l3_.get("count")
                or bo_.get("asked") != 1 or bo_.get("solved") is not True or bo_.get("out") != ["C3"]
                or bo_.get("list") is None or bo_.get("count") is None or bo_["list"] > bo_["count"]):
            bad.append("plane_move fewest-moved solve: %s" % mm)
        say["move"] = ("LX (C3) behind GND vias off its corners: out %s without the key, %s with plane_move = \"all\"; the count's "
                       "fewest moves %s (%s); level 3 with them %s (full set: %s), with none of them %s (falls back: %s)") % (
            mv.get("off"), mv.get("all"), mv.get("moved"), mv.get("moved_stat"), (mv.get("narrow") or {}).get("out"),
            (mv.get("narrow") or {}).get("full"), (mv.get("fallback") or {}).get("out"), (mv.get("fallback") or {}).get("full")) + (
            "; batch 1 with the count's number held %s (%s); stopped with nothing: %s (taken: %s)" % (
                (mv.get("floor") or {}).get("out"), (mv.get("floor") or {}).get("floor"), (mv.get("stuck") or {}).get("out"),
                (mv.get("stuck") or {}).get("taken"))) + (
            "; every plane via free (no list): out %s, moved %s; those sites a pair unit's: out %s, moved %s" % (
                (mv.get("free") or {}).get("out"), (mv.get("free") or {}).get("to"), (mv.get("ban") or {}).get("out"),
                (mv.get("ban") or {}).get("to"))) + (
            "; a via on LX's corner: exempt in level 3's count %s (units held %s), banned in the back-off's %s" % (
                ((mv.get("exempt") or {}).get("level 3 count") or {}).get("exempt"),
                ((mv.get("exempt") or {}).get("level 3 count") or {}).get("coupled"),
                ((mv.get("exempt") or {}).get("back-off count") or {}).get("B3 banned"))) + (
            "; the fewest-moved solve: back-off %s, level 3 %s" % (
                ((mv.get("min_move") or {}).get("back-off") or {}).get("asked"),
                ((mv.get("min_move") or {}).get("level 3") or {}).get("asked")))
        # engine
        env = os.environ.get("PCB_HIGHSPY_PY")
        try:
            os.environ["PCB_HIGHSPY_PY"] = os.path.join(root, "no_python.exe")
            highs.python()
            msg = "highspy importable here"
        except data.FanError as e:
            msg = "refused" if "PCB_HIGHSPY_PY" in str(e) else "other error: %s" % e
            if msg != "refused":
                bad.append("engine: %s" % msg)
        finally:
            if env is None:
                os.environ.pop("PCB_HIGHSPY_PY", None)
            else:
                os.environ["PCB_HIGHSPY_PY"] = env
        say["engine"] = "missing package %s" % msg
        try:
            highs.python()
            have = True
        except data.FanError:
            have = False
        if have:
            runs = [run(root, "hs%d" % i, "VA", fan("VA", 'engine = "highspy"\nengine_nodes = 50\n', "more_vias = true\n"), geom=False)
                    for i in (1, 2)]
            def clean(v):                                    # the product less its seconds
                if isinstance(v, dict):
                    return {k: clean(x) for k, x in v.items() if k != "seconds"}
                return [clean(x) for x in v] if isinstance(v, list) else v
            strip = lambda p: json.dumps(clean(p["bga"]["U1"]), sort_keys=True, default=str)
            if any(r["code"] != 0 or r["parts"] != 2 for r in runs) or strip(runs[0]["prod"]) != strip(runs[1]["prod"]):
                bad.append("engine: %s" % [{k: r[k] for k in ("code", "problems", "parts")} for r in runs])
            say["engine"] += "; highspy twice: %s parts, the same product" % runs[0]["parts"]
        else:
            say["engine"] += "; highspy not here (no PCB_HIGHSPY_PY): the two runs skipped"
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_more: " + "; ".join(str(b) for b in bad))
        return 1
    print("OK fanout_more: data refused (large without more_vias, engine x, engine_nodes alone, more_vias 1); plane: %s; "
          "track: %s; via-only (issue 268): %s; large: %s; %s; %s; one more: %s; engine: %s" % (
              say["plane"], say["track"], say["via"], say["large"], say["group"], say["move"], say["one_more"], say["engine"]))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
