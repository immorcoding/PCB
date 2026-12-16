# Board folder, templates, core block

什么时候读这页：starting or reading a board folder, deciding where a number or a file goes, or moving a core block
(`core/`) from board to board.

## What a board folder holds

A board folder holds data only, no tool logic: `board.toml` (layer roles, template, net classes, every step's
parameters), `place.toml`, `silk.toml`, `rules_cases.py`, `bga_block.toml`, `copper.sketch`, `length_groups.json`,
`routes_*.py`, `sch/<page>.py`, `DESIGN.md`, `OPEN.md` (`unverified.md` on the H743 board), `TOOLS.md`, `pins.csv`,
`swap.csv`, `probes/` (trials, not built by the driver), `core/` (a core block, below), and for a BGA fan-out
`fan.toml` with its products (see [fanout/index.md](fanout/index.md)).

- A number that another board would choose differently lives in the board's data, never in a module (stage-3 rule).
  Numbers of the rule profile that a tool needs are given by the board too: where each is read is
  [values.md](values.md).
- No tool keeps a board value of its own (issue 72): a tool that takes only a board file finds its board folder with
  `core.config.find` (the nearest `board.toml` at or above the file), and a missing value stops it with the key's name.
- Every `board.toml` key: the skeleton `templates/skeleton/board.toml` (a commented line each) and the docstring of the
  tool that reads it.
- Board files (routes files, schematic pages) import `from Tools.KiCadDesignTools.routing.busroute import ...`;
  busroute loads a routes file of a board folder as a module of that folder's package (`<board>.<stem>`;
  `<board>.probes.<stem>` for the trial files in `probes/`). So a board folder must be inside the repository.
- The rules the tools serve are in `docs/shape/`, their numbers in `docs/rule-profiles/` and each board's `DESIGN.md`.
  Which tool covers which rule: [rules-map.md](rules-map.md).

## Templates

- `templates/skeleton/`: what `build init NAME` copies (see [build.md](build.md)): every data file of a board folder
  and `DESIGN.md`, `OPEN.md`, `TOOLS.md` with their format and keys, no part, net or coordinate.
- `templates/demo_board/`: a test piece for the tool chain (an H743-sized MCU with an SDRAM), not a reference design
  and not for fabrication; kept small and quick to build, its placement and routing not polished or reviewed.
  `build init NAME --from templates/demo_board` copies it whole; `regress --board demo` builds it.
- `templates/C-bga-065/` (the profile-C project template) names no board: its rule-area rules are written into the
  board's rule file for the names of the board's `place.toml [rule_areas]`, and its rule cases take the areas from
  there and the nets of a class from the fixture (`project.make_project`, `rules.fixture`).
- The worked example of layout and routing is `stm32h743_sdram/`, frozen at the tag `h743-toolchain`: read it on `main`
  as an example only; check out the tag to rebuild it.

## Core block (`core/`)

A core block (decision #60, issue 71) is a folder `core/` in the board folder whose data move from board to board
unchanged (`build init --from` copies it byte for byte):

- `core/place.toml` (the block's parts, back-side capacitors too, their `[bodies]`, `[rule_areas]` with its own margin,
  `[pads]`), `core/fan.toml` with the fan-out's products, `core/tee.toml`, routes files
  (`[[route.group]] file = "core/routes_<x>.py"`, no `BOARD`), `core/length_groups.json`;
- all in the block's coordinates: the SoC centre at (0, 0), x east, y south;
- `board.toml [core] origin = [x, y]` (local mm) places it; translation only (a rotation or mirror key, or a third
  number, is an error).

A tool finds the block's files through `core.config`: `cfg.core` (`.dir`, `.origin`), `cfg.data_path(name)` (the
board folder's file or the block's, never both), `cfg.frame(path)` (the block origin for a file of `core/`),
`cfg.placement()`, `cfg.rule_area_decls()`, `cfg.length_groups()` (the block's entries first, a name in both is an
error).

What each step does with it:

- `placement.place` / `place_check` place and judge the block's parts moved by the origin (a board part may stand
  beside a block part);
- `planning.fanout.*` read `core/fan.toml`, write the products next to it with each BGA's centre in the block's
  coordinates (the same bytes on every board), and draw / read them moved by the origin;
- `busroute` builds a routes file of `core/` in the block's frame (`[board] origin` + `[core] origin`: pads, track
  ends, findings in block mm);
- `len_rules` and `planning.measure` read the block's length groups with the board's.

A board without `core/` and `[core]` reads exactly what it would without the feature. Three things silently carry board
coordinates or the board's name when a block moves: K79. A `fan.toml` outside `core/` writes products whose centre is
in board coordinates: K100. Benchmark `tests/core_block`.

## Known limits of the tool set

- `views.publish` handles at most 6 copper layers (a colour table by layer name). Left as it is on purpose (user,
  2026-11-30): boards above 6 layers are not planned, and when they are, the fix is an interface for any layer count
  across the tools, not a longer table.
- Still to come from spec #64: placement and `busroute` generalised, the block comparison check (#60 7), the pair
  generator (#82), via arrays, ground guard, `tee_plan`, lengths by path, the high-speed checks.
