"""The BGA fan-out for any orthogonal ball array (spec #64 C): the assignment step (issue 74), the geometry step with
the board writer and the reader of the track ends (issue 75), and the check that reads the board (issue 73):

    assign.py    the command: data in, the solver worker through core.heavy, product, product check, report out
    data.py      fan.toml + board.toml + geo.json -> the problem (the format of fan.toml is described there)
    model.py     the solver worker (numpy, scipy): the integer program per BGA, then one path per ball's layer
    caps.py      (issue 76) the back-side capacitors' candidate positions, pure geometry, for model.py's placing model
    product.py   fan_assign.json (its format), all the flows of a layer laid out without crossings, the product's own
                 check, the report
    geometry.py  the command: fan_assign.json drawn (vias, dog-bones, leads, ties, track ends) -> fan_geom.json; plain
                 geometry, no solver; the product's own check (clearances, hole to track, segments, corners)
    draw.py      fan_geom.json into a board file (KiCad's python; busroute's text writer, group "fanout"); the route
                 step of the build runs it before the groups
    read.py      the track ends and each ball's lead for routes files and the fork tool
    check.py     the fan-out check (KiCad's python): the board's copper against the five failures, independent of the
                 solver and of the geometry step; the route step of the build runs it

Order on a board: planning.bga_dump (geo.json) -> assign -> geometry -> (route step) draw -> the groups -> check. The two
products are committed and never edited by hand; a human intervention is a `[[pin]]` in fan.toml.
Since issue 153 the plane nets' vias follow per-net entries (ratio, balls per via, ties on the pad layer within a
reach) as the vendor's guide asks, power channels may be soft, via sites may be kept for a back-side pad's net,
signal balls may need a via alone, and balls without a net may be planned (data.py).
Since issue 76 the back-side capacitors of fan.toml [[bga.<ref>.cap]] are placed with the supply and ground vias (the
signals after them); the draw step puts them on the board, the place step leaves them alone. Staggered arrays, blind and buried vias, parts that are not BGAs, arrays
whose pitch differs in x and y (the geometry step): refused with a message, the data format leaves room for them
(`[bga.<ref>] via`).
"""
