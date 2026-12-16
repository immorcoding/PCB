# project: make_project, footprint, fp_find, fp_view, spec_check

什么时候读这页：writing a board's project file and rule file from its template, making footprints from data, looking
for a stock footprint, or checking `DESIGN.md`'s table 本板取值 against the profile.

## `make_project` (the driver's `project` step)

    -m ...project.make_project <board dir> [--new-pcb]

- `.kicad_pro` from the profile's template (`templates/<[board] template>/`) plus `board.toml` (`[project]`,
  `[netclasses]`, `[netclass_patterns]`). A class with `diff_pair = "<pair>"` gets that `[project.diff_pairs]` entry's
  width, gap and `via_gap` as `diff_pair_width` / `diff_pair_gap` / `diff_pair_via_gap`.
- An empty board with the stackup (every number from the stackup file, loss tangents and copper finish too), derived
  footprints (`[[footprints.derived]]`), footprints made from data (`[[footprints.made]]`, below: checked first, a fault
  stops the step before anything is written), the layer table (only the copper rows of an existing board file).
- The rule file is copied from the template once, then it is the board's, except its rule-area block (between the
  `# >>> rule areas` / `# <<< rule areas` markers): the template's area rules are written on every run for the names of
  `place.toml [rule_areas]` (none: no area rule). An area may give its own in-area values (`width = [min, max]`,
  `via = [diameter, drill]`, `clearance`; the template's where left out, issue 130): areas with the same values are one
  group, each template area rule written once per group, group 1 under the template's name, group N with the suffix
  `_gN` (`area_values`, `area_groups`). Hand-written rules outside the block are left alone.
- Lists template rule names missing from the board's rule file.
- With `[schematic] single_pin_nets` the project file ignores `isolated_pin_label` (see [schematic.md](schematic.md)).

Rules RUL-1, RUL-11, PROC-13, RUL-5. Benchmarks `tests/make_project` (stackup table, pair classes), `tests/init`
(rule-area block), `tests/area_values` (groups); demo. Pitfalls K2 (never write `.kicad_pro` while KiCad has it open),
K12, K33 (`SaveBoard` rewrites `.kicad_pro`), K75 (per-area values as groups).

## `footprint` (library; used by `make_project`)

Footprints made from data, `board.toml [[footprints.made]]` (issue 143).

**Known defect (K81, issue 145): a `grid` footprint is rewritten whole by every `project` step, so `die_length` values
written into it by `pad_to_die` are lost without a message. Keep a BGA that carries package lengths hand-drawn or
vendor-supplied; BGA footprints normally come from the vendor, this tool is meant for small passives.**

- Kinds `chip2` (pad [along, across], pitch, body, courtyard; optional `silk = "sides"` with `silk_clearance`: KiCad's
  two silk lines between the pads, left out with a note when shorter than 0.2) and `grid` (round pad, pitch [x, y],
  rows (a string or a list of names), cols, `skip` cols / rows / balls); optional mask_margin, paste, model; `source`
  required.
- Written in KiCad 10's format as the stock chips / BGAs are (no uuids: the same bytes every time; generator
  `KiCadDesignTools.project.footprint`).
- Stops naming: an unknown kind (the supported listed), no source, pads overlapping or closer than the board's minimum
  clearance, a name made twice, also derived, or held by a file this tool did not write; a note when the body does not
  reach the pads.
- Also the `.kicad_mod` reader and pad patterns of `fp_find` / `fp_view`.

The board's own footprints must be in the folder its fp-lib-table names (K77). Rules RUL-1, PROC-13. Benchmark
`tests/footprint`. Pitfalls K80 (what a pcbnew save changes; an empty `.pretty` folder), K81.

## `fp_find`

    -m ...project.fp_find --pads N --size A [B] --pitch P [Q] [--tol 0.02] [--board DIR] [--lib L ...] [--top 3]
    -m ...project.fp_find <board dir> <made name>          (any Python >= 3.11)

A stock footprint (and the board's own library) with the same SMD land pattern: count, pad size, pitch, a grid's
centre span (from a made table), within the tolerance. No match: said, with the nearest three and every difference
(two pads also gap and outer length). Exit 0 match, 1 none, 2 bad arguments or data. About 4 s over the 15 000 stock files. Look for a stock
footprint before making one. Benchmark `tests/footprint`.

## `fp_view`

    -m ...project.fp_view <board dir> [name ...] --out DIR [--against <lib>:<fp> | file.kicad_mod ...] [--placed NAME]

KiCad's python. One PNG per footprint (made from the board's table, or of its library): pads, Fab, courtyard, silk,
dimensioned (pad, pitch, gap, outer, body, courtyard; a grid's span and corner balls); a reference in blue with a table
of differences (a grid: balls by name). `--placed NAME`: a scratch board in DIR with each made footprint above its
reference, KiCad's rendering of copper, mask and silk (via kicad-cli and Edge). Holds the heavy lock. Pictures are
qualitative only (PROC-14). Benchmark `tests/footprint`.

## `spec_check`

    -m ...project.spec_check <board dir> [--profile <md>] [--stage N]          (any Python >= 3.11)

`DESIGN.md`'s table 本板取值 against the profile's table 布局和走线的取值 and the data files it names; which side rules
is in `templates/C-bga-065/README.md` (spec_check only reports that the two disagree). Pending cells "待定：阶段 N"
(in the whole table) are listed with their stage; one without a stage fails; with `--stage N` one due by stage N fails
(issue 131). Only this table is checked. The `layout` step runs it first and passes the driver's `--stage` on.
Rules PROC-8, RUL-1. Benchmark `tests/spec_check`.
