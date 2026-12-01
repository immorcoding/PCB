"""A fab stackup: Tools/KiCadDesignTools/data/stackups/<name>.toml, shared by the boards that name it in board.toml
([board] stackup = "<name>").

    from Tools.KiCadDesignTools.core import stackup
    st = stackup.for_board(cfg)                   # or stackup.load("JLC06161H-3313E"), stackup.load_file(path)
    st.rows                                       # top to bottom: ("mask", name, t, material, er), ("cu", name, t),
                                                  # ("di", "prepreg" | "core", [(t, material, er), ...])
    st.loss_tangent, st.mask_loss_tangent, st.copper_finish    # what make_project writes into the board's stackup
    st.thickness()                                # board thickness: copper and dielectric, mm (4 decimals)
    st.via_height("F.Cu", "In3.Cu")               # what KiCad adds to a net length for such a via, mm
    st.impedance                                  # the file's [impedance] table (the fab calculator's parameters), or {}
"""
import os, tomllib

from Tools.KiCadDesignTools.core import paths


class StackupError(ValueError):
    pass


class Stackup:
    def __init__(self, name, rows, impedance=None, board_table=None, path="<data>"):
        self.name, self.rows = name, rows
        self.impedance = impedance or {}
        self.path = path
        self._board = dict(board_table or {})       # loss_tangent, mask_loss_tangent, copper_finish (make_project)

    def need(self, key):
        """A value of the board's stackup table: loss_tangent (every dielectric sublayer), mask_loss_tangent,
        copper_finish (as KiCad names it: "ENIG", "HAL lead-free" ...). Only make_project needs them; a stackup file
        that lacks one stops it there, naming the key (none is built in)."""
        if key not in self._board:
            raise StackupError("%s: %s missing (the board's stackup table needs it)" % (self.path, key))
        return self._board[key]

    @property
    def loss_tangent(self):
        return self.need("loss_tangent")

    @property
    def mask_loss_tangent(self):
        return self.need("mask_loss_tangent")

    @property
    def copper_finish(self):
        return self.need("copper_finish")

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
        everything strictly between, plus the full thickness of an outer end layer and half of an inner end layer."""
        names = [r[1] if r[0] == "cu" else None for r in self.rows]
        i, j = sorted((names.index(a), names.index(b)))
        h = 0.0
        for k in range(i, j + 1):
            r = self.rows[k]
            if r[0] == "di":
                h += sum(s[0] for s in r[2])
            elif r[0] == "cu":
                end = k in (i, j)
                h += r[2] / 2 if end and r[1] not in ("F.Cu", "B.Cu") else r[2]
        return round(h, 4)


def _row(path, d):
    kind = d.get("kind")
    if kind == "mask":
        return ("mask", d["name"], d["thickness"], d["material"], d["epsilon_r"])
    if kind == "cu":
        return ("cu", d["name"], d["thickness"])
    if kind == "di":
        return ("di", d["type"], [tuple(s) for s in d["sublayers"]])
    raise StackupError("%s: unknown row kind %r" % (path, kind))


BOARD_TABLE = ("loss_tangent", "mask_loss_tangent", "copper_finish")


def from_data(name, data, path="<data>"):
    """A stackup from a parsed stackup file: rows, the [impedance] table, the values of the board's stackup table."""
    if "rows" not in data:
        raise StackupError("%s: rows missing" % path)
    return Stackup(name, [_row(path, d) for d in data["rows"]], data.get("impedance"),
                   {k: data[k] for k in BOARD_TABLE if k in data}, path)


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
    return from_data(name, data, path)


def for_board(cfg):
    return load(cfg.need("board.stackup"))
