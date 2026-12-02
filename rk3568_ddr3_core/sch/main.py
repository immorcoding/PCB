"""A schematic page of rk3568_ddr3_core: empty. Drawn by Tools.KiCadDesignTools.schematic.generate once board.toml
[schematic] pages lists it ({ name = "main", number = <n>, title = "<text>" }); rename the file and add one module per
page as the design needs.

A page defines build(sh), sh a Tools.KiCadDesignTools.schematic.sheet.Sheet: sh.ic(...) for a part with its pin nets,
sh.C / sh.R / sh.caps / sh.tp / sh.link for the small parts, sh.title / sh.note / sh.box for text. Every pin ends in a
power symbol or a global label; coordinates are grid units P(i, j) of 2.54 mm; references are numbered by page. The
conventions and the board.toml keys the helpers read are in the docstring of schematic/sheet.py; a filled page is
templates/demo_board/sch/main.py.
"""


def build(sh):
    pass
