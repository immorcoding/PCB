"""Regression benchmark for issue 267: per net, how many balls have a via of their own ([[bga.<ref>.plane]] and
[[bga.<ref>.track]] own_via / ratio; data.floor_of, data._floors, model._own_terms, product.own_via_record, the
assignment's exit code).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_floor.check

A ball has a via of its own when it can be matched to a via that carries its assigned dog-bone and is credited to no
other ball: two balls on one via count once, a part's more via and a fill via never count.

The array (tests/fanout/planes.py folder: pitch 0.65, pad 0.30, via 0.30 / 0.15, clearance 0.09): rows A and C balls
without a net (pads, nothing more), row B five balls of the supply VA (B1 .. B5, centres (-1.3 .. 1.3, 0)); [[plane]]
nets = ["VA"], per_via 1, reach 1 (orthogonal ties), tie 0.254; [cost] plane_via 30 above tied 20 (issue 167), so
that without a floor the vias go down: a via of its own costs 10 more than a ball on a tie. Every VA ball has two
inner corner sites (j = 1, 2). A ball on a tie to a neighbour with a via: tie 0.65 (pad centre to pad centre) + the
neighbour's dog-bone, the half-diagonal 0.65 x sqrt(2) / 2 = 0.4596: 1.1096 mm on the pad layer. By hand:
   all       own_via = "all" (issue 280: written): 5 vias, 5 of 5 with a via of their own, none lacking, exit 0 (the
             costs would cut the vias: the floor holds)
   ratio     ratio = 1.25 (5 / 1.25 = 4): 4 vias, 4 of 5, one ball on a tie (1.1096 mm through one neighbour), exit 0
   none      own_via = 0 (no floor): the fewest vias that reach every ball within one tie: 2 ({B2, B4}, {B2, B5} or
             {B1, B4}: three ties either way), 2 of 5, three balls lacking, each 1.1096 mm through one neighbour, exit 0
   short     own_via = "all", B3's four corner sites reserved for VB (a rectangle 0.3 round B3's centre; the sites at
             (+-0.325, +-0.325) lie 0.035 from it, under the via's 0.15 + 0.09): at most 4 vias: 4 of 5, short 1 (judged
             against the full 5, exit 1), B3 lacking on a tie (1.1096 mm)
   more      the product's count alone (no solve): VA at B1 and B2 (a 3 x 3 array), B1 with its own via and a part's more
             via, B2 on a tie to B1: 2 vias, 1 with a via of its own, short 1, B2 lacking ("tied" to B1, 1.1096 mm): a
             ball's second via counts for no one
   data      refused, each message naming the file, the entry, the net and the numbers: own_via = 4.5, own_via = 6 (5
             balls), ratio = 1.5 (5 / 1.5 = 3.333: write 3 or 4, ratio = 1.25 gives 4), own_via and ratio together, a
             table naming a net the entry does not hold; issue 280: neither own_via nor ratio (no default: the message
             names the entry, VA with its 5 balls and every form that may be written)

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data, product
from Tools.KiCadDesignTools.tests.fanout import planes

ROWS = ["- - - - -", "VA VA VA VA VA", "- - - - -"]
TOP = "[cost]\nplane_via = 30\n"
OWN_ALL = 'own_via = "all"\n'   # issue 280: written, no longer the default
TIED = 1.1096          # mm: a tie (0.65) and the neighbour's half-diagonal dog-bone (0.4596)


def entry(extra=""):
    return '[[bga.U1.plane]]\nnets = ["VA"]\nreach = 1\n' + extra


def run(root, name, extra, rows=ROWS):
    d = planes.folder(root, name, rows, entry(extra), top=TOP)
    code, prod, problems = assign.run(d, quiet=True)
    D = prod["bga"]["U1"]
    return code, problems, D["planes"]["VA"], D["own_via"]["VA"]


def main():
    root = tempfile.mkdtemp(prefix="fanfloor_")
    bad, said = [], []
    try:
        # want: (exit, vias, have, need, short, lacking, through counts)
        for name, extra, want in (("all", OWN_ALL, (0, 5, 5, 5, 0, 0)),
                                  ("ratio", "ratio = 1.25\n", (0, 4, 4, 4, 0, 1)),
                                  ("none", "own_via = 0\n", (0, 2, 2, 0, 0, 3)),
                                  ("short", OWN_ALL + planes.reserve("VB", [-0.3, -0.3, 0.3, 0.3]), (1, 4, 4, 5, 1, 1))):
            code, problems, S, O = run(root, name, extra)
            got = (code, S["vias"], O["have"], O["need"], O["short"], len(O["lacking"]))
            ways = [(x["why"], len(x["through"]), x["mm"], x["via_kind"]) for x in O["lacking"]]
            if problems or got != want or any(w_ != ("tied", 1, TIED, "own") for w_ in ways) \
                    or (S["own"], S["need"], S["short"]) != (O["have"], O["need"], O["short"]):
                bad.append("%s: %r, by hand %r; lacking %r; planes %r; problems %r" % (name, got, want, ways, S, problems[:2]))
            if name == "short" and [x["ball"] for x in O["lacking"]] != ["B3"]:
                bad.append("short: lacking %r, by hand B3" % O["lacking"])
            said.append("%s %d of %d (%d vias%s)" % (name, O["have"], O["balls"], S["vias"], ", short %d, exit %d" % (O["short"], code) if O["short"] else ""))
        # more: the product's count alone
        d = planes.folder(root, "more", ["- - -", "VA VA -", "- - -"], entry(OWN_ALL))
        B = data.load(d).bgas["U1"]
        balls = {n: {"via": None} for n in B.balls}
        balls["B1"]["via"] = {"site": [1, 1]}
        O = product.own_via_record(B, balls, [["B1", "B2"]], [{"ball": "B1", "site": [0, 2], "net": "VA"}])["VA"]
        x = O["lacking"][0] if O["lacking"] else {}
        if (O["balls"], O["need"], O["have"], O["short"], len(O["lacking"]), x.get("ball"), x.get("why"), x.get("with"), x.get("mm")) != \
                (2, 2, 1, 1, 1, "B2", "tied", "B1", TIED):
            bad.append("more: %r" % O)
        said.append("more: 1 of 2 with B1's more via")
        # data refused
        for name, extra, words in (("4.5", "own_via = 4.5\n", ["own_via = 4.5", "a whole number of balls"]),
                                   ("6", "own_via = 6\n", ["own_via = 6 for VA", "5 balls"]),
                                   ("ratio 1.5", "ratio = 1.5\n", ["VA, 5 balls: 5 / 1.5 = 3.333", "write 3 or 4", "ratio = 1.25 gives 4",
                                                                   "own_via = { VA = 3|4 }"]),
                                   ("both", "own_via = 4\nratio = 1.25\n", ["own_via and ratio"]),
                                   ("table", "own_via = { VA = 5, VB = 1 }\n", ["own_via names VB", "VA (5 balls)"]),
                                   ("neither", "", ["writes neither own_via nor ratio", "issue 280", "Its nets on U1: VA (5 balls)",
                                                    "own_via = n", "own_via = { VA = n }", 'own_via = "all"', "own_via = 0",
                                                    "ratio = r", "the vendor's", "free via sites", "user's review"])):
            d = planes.folder(root, "e_" + name.replace(" ", "_").replace(".", "_"), ROWS, entry(extra), top=TOP)
            try:
                data.load(d)
                bad.append("data %s accepted" % name)
            except data.FanError as e:
                msg = str(e)
                if not all(w_ in msg for w_ in words + ["fan.toml [[bga.U1.plane]] entry 1"]):
                    bad.append("data %s: %s" % (name, msg))
        said.append("6 data errors")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_floor: " + "; ".join(bad))
        return 1
    print("OK fanout_floor: " + "; ".join(said))
    return 0


if __name__ == "__main__":
    sys.exit(main())
