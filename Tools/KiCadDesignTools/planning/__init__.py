"""Planning of BGA escapes (bga_dump; fanout/: the fan-out for any ball array, data in <board dir>/fan.toml, products
fan_assign.json and fan_geom.json; the frozen
H743 planners bga_grid, bga_fan, bga_plan: offline, not run by the build; their data in <board dir>/bga_block.toml)
and length matching on paper (measure: net lengths on a board; check: clearance
check of planned paths, free area; serp: serpentine geometry and block rules; plan: a plan from hand waypoints in a
plan data file; board data in board.toml [length] / [plan])."""
