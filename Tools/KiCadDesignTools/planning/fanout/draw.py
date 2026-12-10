"""BGA fan-out onto the board (spec #64 C, issue 75): the geometry step's product fan_geom.json written into a board
file as tracks and vias. KiCad's python (the board is read with pcbnew; the copper is written as text by busroute's
board writer, so everything else in the file stays byte for byte and a re-run writes the same bytes).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.planning.fanout.draw <board dir> [board] [--geom FILE]
                                                                        [--check DIR] [--ignore-lock]

    board           the board file written (default the board folder's own)
    --geom FILE     another product than <board dir>/fan_geom.json
    --check DIR     first draw the geometry again from <board dir>/fan_assign.json into DIR and compare it with the
                    product byte for byte: a product that was edited by hand, or is older than its assignment or its
                    data, stops the step (exit 3, nothing is written). The route step of the build runs it so. Without
                    the geometry file fan.toml names (bga_dump's geo.json is not a committed file) the comparison is
                    left out and said so.
    --ignore-lock   write although KiCad has the project open

The copper is one busroute group, GROUP ("fanout"), of the kind that owns no net: a re-run replaces only what the
group wrote last time (found by position, recorded in <board>.busroute.json), so the copper of other groups on the
same nets stays, and a routes file that owns a net replaces the fan-out's copper of that net with its own route,
which starts with the fan-out's lead (planning.fanout.read `lead`). Each BGA is drawn round the centre the data give
it (the product's centre; a core block's product in the block's coordinates, moved by board.toml [core] origin, issue
71); the part on the board must stand there and be the one the fan-out was made for (same array centred on that
point, same net on every ball that carries copper), else nothing is written (exit 2). The board folder's own
fan_geom.json, or its core block's (core/).

Shared vias (issue 128): the dog-bones of the balls that share one via (of the via's net, ending on it) go into a KiCad
group of their own, fanout_shared_via_<ref>_<ball>_<ball> (written with the copper, removed with it on the next run).
The profile-C rule file's corner_shared_via lets two tracks meet at 90 degrees when both are members of such a group:
DRC's corner check compares the two tracks of a corner (A and B), and nothing else on a track tells a dog-bone at a
shared via from the same two tracks without the via (docs/tools.md K68). A routes file that later owns the via's net
replaces those dog-bones with its own tracks, outside the group: their corner is reported again.

Issue 179: the pad-layer copper of each net of a [[plane]] entry with mesh = "lattice" goes into a KiCad group of its
own, fanout_lattice_<ref>_<net> (its shared vias get no fanout_shared_via group then): the rule file's corner_lattice
lets two tracks that are both in such groups meet at 44 degrees and more, the lattice's crossings and turns at its
nodes (docs/tools.md K145).

Issue 171: a link of issue 169 names its two ends and its number ("<ball>-<ball>#<k>"); each end's pad is checked as a
tie's are (before, the number was taken for a ball and every product with links was refused).

Issue 223 (with issue 215): a pad block is drawn as one zone per connected piece (planning.fanout.outline), and a draw
on a board that has the zones already keeps those wanted as they are and replaces the rest (_pad_zones).

Issue 76: the back-side capacitors of fan_geom.json "capacitors" are placed first (pcbnew: each turned to its side,
orientation and position, every pad checked against the product's (CAP_TOL) and its net; the board saved, the project
file kept byte for byte, as the place step does), then the copper is written as above (their stubs among it, role
"cap", no ball checked).

Exit code: 0 written; 2 data (no product, another part, KiCad's lock); 3 --check: the product is not what the
geometry step gives.
"""
import argparse, math, os, re, sys

from Tools.KiCadDesignTools.core import config
from Tools.KiCadDesignTools.planning.fanout import data, read

GROUP = "fanout"
# The KiCad groups of the dog-bones of each shared via: "<SHARED>_<ref>_<ball>_<ball>...". The profile-C rule file's
# exception corner_shared_via (issue 128) lets two tracks that are both in such a group meet at 90 degrees.
SHARED = "fanout_shared_via"
# Issue 179: the KiCad group of a lattice net's pad-layer copper, "<LATTICE>_<ref>_<net>". The profile-C rule file's
# exception corner_lattice lets two tracks that are both in such groups meet at 44 degrees and more (the lattice's
# crossings and turns at its nodes); planning.fanout.check holds every such group to tracks of a lattice net whose every
# vertex is a node of the lattice (docs/tools.md K145).
LATTICE = "fanout_lattice"


def shared_name(ref, balls):
    return "%s_%s_%s" % (SHARED, ref, "_".join(balls))


def balls_of(name):
    """The balls a track of the product names: "<ball>" (a lead, a dog-bone), "<ball>-<ball>" (a tie, a mesh dog-bone)
    or "<ball>-<ball>#<k>" (issue 169's links, numbered per net: issue 171, #70 of the RK3568 core board); issue 179:
    a lattice track or a thin line names the balls at its ends, an end without a ball (an empty site or position, a
    via) left empty ("A1-#3", "-#4")."""
    return [q for q in name.split("#")[0].split("-") if q]


def lattice_name(ref, net):
    """Issue 179: the KiCad group of a lattice net's pad-layer fan-out copper on one BGA."""
    return "%s_%s_%s" % (LATTICE, ref, re.sub(r"[^A-Za-z0-9_+.-]", "_", net))


def copper(fan, board):
    """The product as busroute's writer takes it: ([(net, layer, a, b, width)], [(net, pos, diameter, drill, False)],
    KiCad groups [(name, [index into the segments])]: one per shared via (two or more balls), its balls' dog-bones of
    the via's net that end on it; issue 179: one per net of a [[plane]] mesh = "lattice" entry, all its pad-layer
    tracks of the product (its shared vias get no group of their own: a track is in one group at most)."""
    segs, vias, kgroups = [], [], []
    for ref in fan.refs:
        D = fan.prod["bga"][ref]
        pads = {p.num: p for p in board.by_ref[ref]}
        lattice = sorted(n for n, m in D.get("mesh", {}).items() if "on_lattice" in m)      # issue 179
        lat_group = {}
        for n in lattice:
            kgroups.append((lattice_name(ref, n), []))
            lat_group[n] = len(kgroups) - 1
        shared = {}                                             # ball -> its shared via, (net, pos), group index
        for v in D["vias"]:
            if v["net"] in lat_group:
                continue
            if len(v["balls"]) + len(v.get("mesh", [])) > 1:      # issue 164: the mesh pass's dog-bones to the via too
                kgroups.append((shared_name(ref, v["balls"] + v.get("mesh", [])), []))
                for name in v["balls"]:
                    shared[name] = (v["net"], tuple(v["pos"]), len(kgroups) - 1)
                for name in v.get("mesh", []):
                    shared["%s-%s" % (name, v["balls"][0])] = (v["net"], tuple(v["pos"]), len(kgroups) - 1)
        for t in D["tracks"]:
            sv = shared.get(t["ball"]) if t["role"] in ("bone", "mesh") else None
            if sv and sv[0] == t["net"] and sv[1] in (tuple(t["pts"][0]), tuple(t["pts"][-1])):
                kgroups[sv[2]][1].extend(range(len(segs), len(segs) + len(t["w"])))
            elif t["net"] in lat_group and t["layer"] == D["pad_layer"]:
                kgroups[lat_group[t["net"]]][1].extend(range(len(segs), len(segs) + len(t["w"])))
            for name in ([] if t["role"] == "cap" else balls_of(t["ball"])):      # issue 76: a capacitor's stub
                if name not in pads or (pads[name].net or None) != t["net"]:
                    raise read.ReadError("%s.%s carries %s on the board, the fan-out was made for %s: run assign and geometry again" % (
                        ref, name, pads[name].net if name in pads else "no pad", t["net"]))
            if t["layer"] not in board.cu:
                raise read.ReadError("the board has no layer %s" % t["layer"])
            pts = [fan.at(ref, p) for p in t["pts"]]
            for a, b, w in zip(pts, pts[1:], t["w"]):
                segs.append((t["net"], t["layer"], a, b, w))
        for v in D["vias"]:
            vias.append((v["net"], fan.at(ref, v["pos"]), v["size"], v["drill"], False))
    return segs, vias, [g for g in kgroups if len(g[1]) > 1]


CAP_TOL = 2e-4        # mm: a capacitor's pad on the board this near where the product puts it (issue 76)
PARK_ABOVE, PARK_STEP = 6.0, 2.5    # mm: the capacitors not placed, in a row this far above the board's outline


def place_caps(board_path, origin, fan, caps):
    """Issue 76: the capacitors the fan-out placed (fan_geom.json "capacitors"), each turned to its side, orientation
    and position (pcbnew; the board saved, the project file next to it kept byte for byte, as the place step does).
    Each pad must then stand where the product puts it (CAP_TOL) and carry its net, else nothing is saved. -> a line."""
    import pcbnew
    from pcbnew import FromMM, ToMM, VECTOR2I
    board = pcbnew.LoadBoard(os.path.abspath(board_path))
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    moved = 0
    for ref, c in caps:
        f = fps.get(c["ref"])
        if f is None:
            raise read.ReadError("capacitor %s of %s is not on the board" % (c["ref"], ref))
        if c.get("lib") and f.GetFPID().GetUniStringLibId() != c["lib"]:
            raise read.ReadError("%s is %s on the board, the fan-out was made for %s: run bga_dump, assign and geometry again" % (
                c["ref"], f.GetFPID().GetUniStringLibId(), c["lib"]))
        back = c["side"] == "B"
        if (f.GetLayer() == pcbnew.B_Cu) != back:
            f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(float(c["theta"]))
        x, y = fan.at(ref, c["pos"])
        f.SetPosition(VECTOR2I(FromMM(origin[0] + x), FromMM(origin[1] + y)))
        pads = {p.GetNumber(): p for p in f.Pads()}
        for q in c["pads"]:
            p = pads.get(q["num"])
            want = fan.at(ref, q["centre"])
            if p is None or p.GetNetname() != q["net"]:
                raise read.ReadError("%s pad %s: %s on the board, %s in the fan-out" % (c["ref"], q["num"], p.GetNetname() if p else "no pad", q["net"]))
            got = (ToMM(p.GetPosition().x) - origin[0], ToMM(p.GetPosition().y) - origin[1])
            if math.hypot(got[0] - want[0], got[1] - want[1]) > CAP_TOL:
                raise read.ReadError("%s pad %s lands at (%.4f, %.4f), the fan-out has it at (%.4f, %.4f): the footprint differs from "
                                     "the geometry's (run bga_dump, assign and geometry again)" % (c["ref"], q["num"], *got, *want))
        moved += 1
    # the entries' parts the fan-out did not place: off the board on the top side (a row above the board's outline; the
    # place step parks below it), never left where an earlier draw put them (they would overlap the ones placed now)
    parked = sorted({r for ref in fan.refs for r in fan.prod["bga"][ref].get("capacitors", {}).get("unplaced", [])}, key=data._ref_key)
    if parked:
        bb = board.GetBoardEdgesBoundingBox()
        x, y = bb.GetLeft(), bb.GetTop() - FromMM(PARK_ABOVE)
        for r in parked:
            f = fps.get(r)
            if f is None:
                continue
            if f.GetLayer() == pcbnew.B_Cu:
                f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            f.SetOrientationDegrees(0.0)
            f.SetPosition(VECTOR2I(x, y))
            x += FromMM(PARK_STEP)
    nz = _pad_zones(board, origin, fan)                       # issue 196 part 2
    pro = os.path.splitext(board_path)[0] + ".kicad_pro"
    keep = open(pro, "rb").read() if os.path.isfile(pro) else None
    pcbnew.SaveBoard(os.path.abspath(board_path), board)
    if keep is not None:
        with open(pro, "wb") as fh:
            fh.write(keep)
    return "%d capacitors placed on the %s side (%s)%s%s" % (moved, caps[0][1]["side"], " ".join(c["ref"] for _, c in caps),
                                                          "; %d not placed, parked above the board (%s)" % (len(parked), " ".join(parked)) if parked else "",
                                                          "; %d pad-block zones (%s*)" % (nz, PAD_ZONE) if nz else "")


PAD_ZONE = "fanout-pad:"   # issue 196 part 2: the name of a pad block's zone (net after the colon)


def _ring_key(ring):
    """A ring (KiCad units) the same however it starts or runs."""
    r = [tuple(p) for p in ring]
    if len(r) > 1 and r[0] == r[-1]:
        r = r[:-1]
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1])) < 0:
        r = r[::-1]
    k = min(range(len(r)), key=lambda i: r[i]) if r else 0
    return tuple(r[k:] + r[:k])


def _zone_key(name, layer, net, rule, rings):
    return (name, layer, net, rule, _ring_key(rings[0]), tuple(sorted(_ring_key(h) for h in rings[1:])))


def _pad_zones(board, origin, fan):
    """Issue 196 part 2: each pad block of fan_geom.json ("capacitors" "pad_blocks") as zones of its net on its layer
    (named PAD_ZONE + net); not filled here. Issue 223: one zone per connected piece of the block (its outline, its
    holes as the zone's holes; planning.fanout.outline; an older product's rectangles are merged here), the minimum
    width outline.MIN_WIDTH written out. Issue 216: a yielding block's cuts (the other nets' parts grown by the
    clearance, as checked) as rule areas on that layer that keep the pour out (named PAD_ZONE + "cut:" + net).

    Issue 215 / 223, a draw on a board that has these zones already: a zone of an earlier draw that is wanted as it is
    (name, layer, net, outline, holes, kind) stays untouched (its fill too), the others are removed and the missing
    ones added, so that a second draw changes nothing. The new zones are added before any is removed and built with
    ZONE.AddPolygon: after BOARD.Remove of a filled zone KiCad 10.0.8's python returns a bare SwigPyObject for
    ZONE.Outline() ("'SwigPyObject' object has no attribute 'NewOutline'", docs/tools.md K274). -> count of the pad
    zones."""
    import pcbnew
    from pcbnew import FromMM
    from Tools.KiCadDesignTools.planning.fanout import outline
    ncu = board.GetCopperLayerCount()
    want = []                                                # (key, name, layer, net, rule area, rings in KiCad units)
    for ref in fan.refs:
        pbs = fan.prod["bga"][ref].get("capacitors", {}).get("pad_blocks", [])
        pcs = outline.of_records(pbs)
        for pb in pbs:
            k = int(pb["layer"][1:])
            lid = board.GetLayerID("F.Cu" if k == 1 else "B.Cu" if k == ncu else "In%d.Cu" % (k - 1))
            to_board = lambda ring: [(FromMM(origin[0] + fan.at(ref, p)[0]), FromMM(origin[1] + fan.at(ref, p)[1])) for p in ring]
            for pc in pcs[pb["net"]]:
                rings = [to_board(r) for r in outline.rings(pc)]
                want.append([PAD_ZONE + pb["net"], lid, pb["net"], False, rings])
            for poly in pb.get("cuts", []):                  # issue 216: a yielding block's cuts, kept out of its pour
                want.append([PAD_ZONE + "cut:" + pb["net"], lid, None, True, [to_board([tuple(q) for q in poly])]])
    todo = {}
    for w in want:
        todo.setdefault(_zone_key(w[0], w[1], w[2], w[3], w[4]), []).append(w)
    stale = []
    for z in list(board.Zones()):                           # read before anything is removed (K274)
        if not z.GetZoneName().startswith(PAD_ZONE):
            continue
        ol = z.Outline()
        rings = []
        for i in range(ol.OutlineCount()):
            rings.append([(ol.Outline(i).CPoint(j).x, ol.Outline(i).CPoint(j).y) for j in range(ol.Outline(i).PointCount())])
            for h in range(ol.HoleCount(i)):
                rings.append([(ol.Hole(i, h).CPoint(j).x, ol.Hole(i, h).CPoint(j).y) for j in range(ol.Hole(i, h).PointCount())])
        rule = bool(z.GetIsRuleArea())
        same = (ol.OutlineCount() == 1 and (rule or z.GetMinThickness() == FromMM(outline.MIN_WIDTH)) and
                (not rule or (z.GetDoNotAllowZoneFills() and not z.GetDoNotAllowTracks() and not z.GetDoNotAllowVias())))
        key = _zone_key(z.GetZoneName(), z.GetLayer(), None if rule else z.GetNetname(), rule, rings) if rings else None
        if same and key in todo and todo[key]:
            todo[key].pop()
        else:
            stale.append(z)
    n = sum(1 for w in want if not w[3])
    for key in todo:                                         # (in the product's order)
        for name, lid, net, rule, rings in todo[key]:
            z = pcbnew.ZONE(board)
            z.SetLayer(lid)
            z.SetZoneName(name)
            if rule:
                z.SetIsRuleArea(True)
                z.SetDoNotAllowZoneFills(True)
                z.SetDoNotAllowTracks(False)
                z.SetDoNotAllowVias(False)
                z.SetDoNotAllowPads(False)
                z.SetDoNotAllowFootprints(False)
            else:
                ni = board.FindNet(net)
                if ni is not None:
                    z.SetNet(ni)
                z.SetMinThickness(FromMM(outline.MIN_WIDTH))
            for ring in rings:                               # the outline, then its holes (ZONE.AddPolygon)
                c = pcbnew.SHAPE_LINE_CHAIN()
                for x, y in ring:
                    c.Append(int(x), int(y))
                c.SetClosed(True)
                z.AddPolygon(c)
            board.Add(z)
    for z in stale:                                          # last (K274)
        board.Remove(z)
    return n


def run(board_dir, board_path=None, geom=None, check=None, ignore_lock=False, log=print):
    from Tools.KiCadDesignTools.routing.busroute.board import Board, write
    cfg = config.load(board_dir)
    if GROUP in [g["name"] for g in cfg.groups]:
        raise read.ReadError("%s: a [[route.group]] named %s: that name is the fan-out's own group" % (cfg.toml, GROUP))
    path = geom or cfg.data_path("fan_geom.json") or os.path.join(cfg.dir, "fan_geom.json")   # or the core block's
    if check:
        from Tools.KiCadDesignTools.planning.fanout import geometry
        try:
            have = open(path, "rb").read()
        except FileNotFoundError:
            raise read.ReadError("no %s (planning.fanout.geometry writes it)" % path)
        try:
            _, prod, _ = geometry.run(cfg.dir, out=check, quiet=True)
        except data.FanError as e:
            if not str(e).startswith("no geometry "):
                raise
            log("fanout draw: not compared with a fresh geometry: %s" % e)    # geo.json is not a committed file
            prod = None
        if prod is not None and have.replace(b"\r\n", b"\n") != geometry.dumps(prod).encode("utf-8"):
            log("fanout draw: %s is not what the geometry step gives from fan_assign.json and the data (edited by hand, or "
                "out of date): run planning.fanout.geometry and commit its product; the fresh one is in %s" % (path, check))
            return 3
    board_path = board_path or cfg.pcb
    if not os.path.isfile(board_path):
        raise read.ReadError("no board %s" % board_path)
    pre =read.load(cfg.dir, geom=path)                     # issue 76: the capacitors first (pcbnew), then the copper
    caps = [(ref, c) for ref in pre.refs for c in pre.prod["bga"][ref].get("capacitors", {}).get("placed", [])]
    if caps:
        from Tools.KiCadDesignTools.core import heavy
        if heavy.kicad_lock(os.path.dirname(os.path.abspath(board_path))) and not ignore_lock:
            raise read.ReadError("KiCad has this project open (~*.lck next to the board): nothing was written")
        log("fanout draw: %s" % place_caps(board_path, cfg.origin, pre, caps))
    b = Board(board_path, cfg.origin)
    if b.locked() and not ignore_lock:
        raise read.ReadError("KiCad has this project open (~*.lck next to the board): nothing was written")
    fan = read.load(cfg.dir, board=b, geom=path)
    segs, vias, kgroups = copper(fan, b)
    w = write(board_path, board_path, GROUP, segs, vias, [], cfg.origin, b.cu, shared=True, kgroups=kgroups)
    nlat = sum(1 for g in kgroups if g[0].startswith(LATTICE))
    log("fanout draw: %s: %d segments, %d vias written (group %s; %d old items removed); %d shared vias' dog-bones "
        "grouped (%s*)%s; BGAs %s" % (
        os.path.basename(board_path), w["segments"], w["vias"], GROUP, w["removed"], len(kgroups) - nlat, SHARED,
        ", %d lattice nets' copper grouped (%s*)" % (nlat, LATTICE) if nlat else "",
        ", ".join("%s at (%.4f, %.4f)" % (r, fan.centre[r][0], fan.centre[r][1]) for r in fan.refs)))
    return 0


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("board_dir")
    ap.add_argument("board", nargs="?")
    ap.add_argument("--geom")
    ap.add_argument("--check")
    ap.add_argument("--ignore-lock", action="store_true")
    a = ap.parse_args(argv)
    try:
        return run(a.board_dir, a.board, a.geom, a.check, a.ignore_lock)
    except (read.ReadError, data.FanError, config.ConfigError) as e:
        print("fanout draw: %s" % e)
        return 2


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
