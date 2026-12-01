"""A fab stackup: Tools/KiCadDesignTools/data/stackups/<name>.toml, shared by the boards that name it in board.toml
([board] stackup = "<name>").

    from Tools.KiCadDesignTools.core import stackup
    st = stackup.for_board(cfg)                   # or stackup.load("JLC06161H-3313E"), stackup.load_file(path)
    st.rows                                       # top to bottom: ("mask", name, t, material, er), ("cu", name, t),
                                                  # ("di", "prepreg" | "core", [(t, material, er), ...])
    st.thickness()                                # board thickness: copper and dielectric, mm (4 decimals)
    st.via_height("F.Cu", "In3.Cu")               # what KiCad adds to a net length for such a via, mm
    st.impedance                                  # the file's [impedance] table (the fab calculator's parameters), or {}
"""
import os, tomllib

from Tools.KiCadDesignTools.core import paths


class StackupError(ValueError):
    pass


class Stackup:
    def __init__(self, name, rows, impedance=None):
        self.name, self.rows = name, rows
        self.impedance = impedance or {}

    def thickness(self):
        t = 0.0
        for row in self.rows:
            if row[0] == "cu":
                t += row[2]
            elif row[0] == "di":
                t += sum(s[0] for s in row[2])
        return round(t, 4)

    def via_height(self, a, b):
        """Height KiCad adds to a net's length for a via between copper layers a and b (BOARD_STACKUP::GetLayerDistance):
        everything strictly between, plus the full thickness of an outer end layer and half of an inner end layer
        (core.netlength.layer_distance, the one formula of the length convention)."""
        from Tools.KiCadDesignTools.core import netlength
        stack = [(r[1], r[2]) if r[0] == "cu" else (None, sum(s[0] for s in r[2])) for r in self.rows if r[0] in ("cu", "di")]
        return round(netlength.layer_distance(stack, a, b), 4)


def _row(path, d):
    kind = d.get("kind")
    if kind == "mask":
        return ("mask", d["name"], d["thickness"], d["material"], d["epsilon_r"])
    if kind == "cu":
        return ("cu", d["name"], d["thickness"])
    if kind == "di":
        return ("di", d["type"], [tuple(s) for s in d["sublayers"]])
    raise StackupError("%s: unknown row kind %r" % (path, kind))


def load(name):
    return load_file(os.path.join(paths.DATA, "stackups", name + ".toml"), name)


def load_file(path, name=None):
    """A stackup file anywhere (a benchmark's own); name defaults to the file's stem."""
    name = name or os.path.splitext(os.path.basename(path))[0]
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except FileNotFoundError:
        raise StackupError("no stackup %s (%s)" % (name, path))
    return Stackup(name, [_row(path, d) for d in data["rows"]], data.get("impedance"))


def for_board(cfg):
    return load(cfg.need("board.stackup"))
