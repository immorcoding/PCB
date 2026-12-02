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
which starts with the fan-out's lead (planning.fanout.read `lead`). Each BGA is drawn round the centre of the part
as it stands on the board; the part must be the one the fan-out was made for (same array, same net on every ball
that carries copper), else nothing is written (exit 2).

Exit code: 0 written; 2 data (no product, another part, KiCad's lock); 3 --check: the product is not what the
geometry step gives.
"""
import argparse, os, sys

from Tools.KiCadDesignTools.core import config
from Tools.KiCadDesignTools.planning.fanout import data, read

GROUP = "fanout"


def copper(fan, board):
    """The product as busroute's writer takes it: ([(net, layer, a, b, width)], [(net, pos, diameter, drill, False)])."""
    segs, vias = [], []
    for ref in fan.refs:
        D = fan.prod["bga"][ref]
        pads = {p.num: p for p in board.by_ref[ref]}
        for t in D["tracks"]:
            for name in t["ball"].split("-"):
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
    return segs, vias


def run(board_dir, board_path=None, geom=None, check=None, ignore_lock=False, log=print):
    from Tools.KiCadDesignTools.routing.busroute.board import Board, write
    cfg = config.load(board_dir)
    if GROUP in [g["name"] for g in cfg.groups]:
        raise read.ReadError("%s: a [[route.group]] named %s: that name is the fan-out's own group" % (cfg.toml, GROUP))
    path = geom or os.path.join(cfg.dir, "fan_geom.json")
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
    b = Board(board_path, cfg.origin)
    if b.locked() and not ignore_lock:
        raise read.ReadError("KiCad has this project open (~*.lck next to the board): nothing was written")
    fan = read.load(cfg.dir, board=b, geom=path)
    segs, vias = copper(fan, b)
    w = write(board_path, board_path, GROUP, segs, vias, [], cfg.origin, b.cu, shared=True)
    log("fanout draw: %s: %d segments, %d vias written (group %s; %d old items removed); BGAs %s" % (
        os.path.basename(board_path), w["segments"], w["vias"], GROUP, w["removed"],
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
