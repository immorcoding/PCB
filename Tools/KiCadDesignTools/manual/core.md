# core: paths, config, heavy, stackup, netlength, uuids, boardtext

什么时候读这页：writing or changing a tool that reads `board.toml`, launches KiCad, measures a net's length, writes a
board deterministically, or edits a `.kicad_pcb` as text.

All in `Tools/KiCadDesignTools/core/`. Arguments in detail: each module's docstring.

## `paths` (library)

KiCad, Edge and repository paths. `KICAD_BIN` overrides KiCad's folder (default `D:\KiCad\bin\`).

## `config`

    -m ...core.config <board dir>

Reads and checks `board.toml` (layer roles -> L1..Ln and KiCad names: L1 is F.Cu, Ln is B.Cu, the inner layers
In1.Cu .. In(n-2).Cu top to bottom), the board's data files and modules. The core block (issue 71): `[core] origin`
checked (translation only), `cfg.core`, `data_path`, `frame`, `placement`, `rule_area_decls`, `length_groups` (see
[board-folder.md](board-folder.md)). `cfg.rules()` reads the rule values from the board's `.kicad_pro` / `.kicad_dru`
(see [values.md](values.md)). `core.config.find` finds a board folder from a board file.
Rules: —. Benchmark `tests/core_block`. Pitfalls: K27 (`GetLayerName` gives the custom name), K79.

## `heavy` (library)

Every kicad-cli / KiCad-python launch: below-normal priority on four cores, at most `SLOTS` (3) at a time by a
machine-wide re-entrant lock, a queue with `WAIT`, exit `BUSY` = 75, a gap between runs, exit codes checked (`run`,
`kicad_cli`, `kicad_py`); `kicad_lock(folder)`: KiCad's lock files. Details and the do-not: [build.md](build.md).
Rules PROC-6, RUL-4. Benchmarks `tests/heavy`, `tests/lock_wait`. Pitfalls K2, K30, K72.

## `stackup` (library)

A fab stackup from `data/stackups/<name>.toml` (`board.toml [board] stackup`): thickness, via heights, the fab
calculator's parameters (`[impedance]`), loss tangents and copper finish. Benchmarks `tests/planning`,
`tests/impedance`. Pitfall K15.

## `netlength` (library)

The length convention (spec #64 J): a net's or a path's length as KiCad's DRC measures it: tracks, via heights by the
layers joined, pad-to-die, a bend inside a pad or a track end inside a via folded. The one length function behind
`busroute.routes.lengths`, `planning.measure` / `plan`, `rules.len_rules` (`Board.net_length`). Arcs about KiCad's own
snapped centre when the board origin is given (`kicad_arc_centre`, K65); `layer_distance` for `stackup` and
`Board.via_height`. Rules RTE-19, RTE-2. Benchmarks `tests/len_rules`, `tests/pair_check`. Pitfalls K15 (a via joined
on one layer only adds no length), K53 (a bend inside a pad: DRC counts that piece short), K65.

## `uuids` (library)

Deterministic uuids (uuid5 of a stable key) for what the board writers add: the same build gives the same board file.
Rule PROC-13. Benchmark `tests/uuids`.

## `boardtext`

    -m ...core.boardtext <board dir> unfill|strip|orphans <board> [GROUP ...]

Text edits of a `.kicad_pcb`, no pcbnew: copper rows of the layer table; `unfill` drops the saved fills; `strip` removes
what busroute groups wrote (from `<board>.busroute.json`); `orphans` removes copper no group owns. Rule RTE-12.
Benchmark `tests/boardtext` (not `strip`). Pitfalls K20 (a stale fill pulls a track's net when pcbnew reads the board),
K25, K44 (before experimenting on a copy of a poured board, `unfill` it first), K50, K51.
