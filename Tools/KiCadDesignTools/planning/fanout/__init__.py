"""The BGA fan-out for any orthogonal ball array (spec #64 C). So far the assignment step (issue 74) and the check
that reads the board (issue 73):

    assign.py    the command: data in, the solver worker through core.heavy, product, product check, report out
    data.py      fan.toml + board.toml + geo.json -> the problem (the format of fan.toml is described there)
    model.py     the solver worker (numpy, scipy): the integer program per BGA, then one path per ball's layer
    product.py   fan_assign.json (its format), the product's own check, the report
    check.py     the fan-out check (KiCad's python): the board's copper against the five failures, independent of the
                 solver; the route step of the build runs it

Still to come: the geometry and the reader for routes files (issue 75), back-side capacitors (issue 76). Staggered arrays, blind and buried vias, parts that are not BGAs: refused with a
message, the data format leaves room for them (`[bga.<ref>] via`).
"""
