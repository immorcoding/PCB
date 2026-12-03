"""Package lengths (pad to die) written into the pads of a board's own copy of a footprint (RTE-19: the SoC side's
in-package length enters every length through its pads, core.netlength; decision #35).

    python -m Tools.KiCadDesignTools.schematic.pad_to_die <board dir>                       write the lengths
    python -m Tools.KiCadDesignTools.schematic.pad_to_die <board dir> --check [board]       compare, write nothing
    (any Python >= 3.11; text only)

    [schematic.pad_to_die]
    footprint = "lib/<lib>.pretty/<footprint>.kicad_mod"   # the board's own copy of the footprint
    table = "lib/<lengths>.json"                           # {"<ball>": <length mm>, ...}

Write: every pad whose number the table has gets its length as KiCad 10 writes the field, `(die_length <mm>)` (mm, at
most six decimals, trailing zeros dropped; measured by saving a pad with pcbnew, docs/tools.md K76), before the pad's
`(uuid ...)` or at its end (KiCad reads a pad's fields in any order); a pad the table does not have keeps none (a
length left from before is removed and counted). The rest of the file is kept byte for byte; a second run writes the
same bytes. A ball of the table that the footprint has no pad for, a length that is not a number above 0: listed,
exit 2, nothing written.

--check: each pad of the footprint (and, with a board file, of every footprint on the board with that footprint's
name: the parts placed from it) against the table; listed with the pad (and reference), exit 1: a length off by
0.0005 mm or more, a ball of the table whose pad has no length, a pad with a length the table does not have, a ball
of the table without a pad, no such footprint on the given board.

Either way it says when the footprint file is not the one KiCad loads for `<library>:<footprint>` on this board (the
library of that name in the board's fp-lib-table, which make_project points at <board dir>/<[board] lib>.pretty): the
lengths would then not reach the board through net2pcb or KiCad's own update.
"""
import json, os, re, sys

from Tools.KiCadDesignTools.core import config
from Tools.KiCadDesignTools.schematic import table_symbol

TOL = 0.0005                     # mm: a length off by this or more fails the check
FIELD = "die_length"


def span(text, start):
    """The end (exclusive) of the s-expression that opens at text[start] == "(", strings respected."""
    depth, i, n, quoted = 0, start, len(text), False
    while i < n:
        c = text[i]
        if quoted:
            if c == "\\":
                i += 1
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError("unbalanced s-expression from offset %d" % start)


def pads(text, start=0, end=None):
    """[(pad number, (start, end) of the pad's text, length mm or None)] of the pads in text[start:end], in order."""
    end = len(text) if end is None else end
    out, i = [], start
    rx = re.compile(r'\(pad\s+"((?:[^"\\]|\\.)*)"')
    while True:
        m = rx.search(text, i, end)
        if not m:
            return out
        e = span(text, m.start())
        d = re.search(r"\(%s\s+([^\s)]+)\s*\)" % FIELD, text[m.start():e])
        out.append((m.group(1), (m.start(), e), float(d.group(1)) if d else None))
        i = e


def number(v):
    s = ("%.6f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def set_length(pad, mm):
    """A pad's text with its die_length removed and, unless mm is None, written anew."""
    pad = re.sub(r"[ \t]*(?:\r?\n)?[ \t]*\(%s\s+[^\s)]+\s*\)" % FIELD, "", pad) if "\n" in pad else \
        re.sub(r"\s*\(%s\s+[^\s)]+\s*\)" % FIELD, "", pad)
    if mm is None:
        return pad
    item = "(%s %s)" % (FIELD, number(mm))
    if "\n" in pad:                                   # one child per line, as KiCad writes (LF or CRLF as the file)
        nl = "\r\n" if "\r\n" in pad else "\n"
        ind = re.search(r"\n([ \t]+)\(", pad).group(1)
        m = re.search(r"%s%s\(uuid\s" % (re.escape(nl), re.escape(ind)), pad)
        k = m.start() if m else pad.rindex(nl)
        return pad[:k] + nl + ind + item + pad[k:]
    m = re.search(r"\s\(uuid\s", pad)                 # a pad on one line
    k = m.start() if m else len(pad) - 1
    return pad[:k] + " " + item + pad[k:]


def read_lengths(path):
    """{ball: mm} of the table; ConfigError listing what is not a length above 0."""
    try:
        data = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise config.ConfigError("pad_to_die table %s: %s" % (path, e))
    if not isinstance(data, dict):
        raise config.ConfigError("pad_to_die table %s: a JSON object {ball: length mm} expected" % path)
    bad = ["%s: %r" % (k, v) for k, v in data.items()
           if isinstance(v, bool) or not isinstance(v, (int, float)) or not v > 0]
    if bad:
        raise config.ConfigError("pad_to_die table %s: lengths that are not a number above 0 (%d): %s" % (path, len(bad), ", ".join(bad)))
    return {str(k): float(v) for k, v in data.items()}


def write(text, lengths):
    """(new text, written, removed) -> the footprint text with the table's lengths in its pads."""
    out, k, written, removed = [], 0, 0, 0
    for num, (a, b), old in pads(text):
        mm = lengths.get(num)
        out.append(text[k:a])
        out.append(set_length(text[a:b], mm))
        k = b
        written += mm is not None
        removed += mm is None and old is not None
    out.append(text[k:])
    return "".join(out), written, removed


def compare(found, lengths, where):
    """[text] for each pad of `found` [(number, _, mm)] that disagrees with the table; `where` names the footprint."""
    out, seen = [], set()
    for num, _, mm in found:
        seen.add(num)
        want = lengths.get(num)
        if want is None and mm is not None:
            out.append("%s pad %s: length %s, the table has no such ball" % (where, num, number(mm)))
        elif want is not None and mm is None:
            out.append("%s pad %s: no length, the table has %s" % (where, num, number(want)))
        elif want is not None and abs(mm - want) >= TOL - 1e-9:
            out.append("%s pad %s: length %s, the table has %s (off by %s)" % (where, num, number(mm), number(want), number(mm - want)))
    for num in sorted(set(lengths) - seen):
        out.append("%s: no pad %s (a ball of the table)" % (where, num))
    return out


def footprint_name(text):
    m = re.match(r'\s*\(footprint\s+"((?:[^"\\]|\\.)*)"', text)
    if not m:
        raise config.ConfigError("not a footprint file (no `(footprint \"...\"` at its start)")
    return m.group(1).split(":")[-1]


def board_footprints(path, name):
    """[(reference, pads)] of the footprints on a board file placed from footprint `name` (any library)."""
    text = open(path, encoding="utf-8").read()
    out = []
    for m in re.finditer(r'\n\t\(footprint\s+"(?:[^"\\:]*:)?%s"' % re.escape(name), text):
        a = m.start() + 1
        b = span(text, a)
        ref = re.search(r'\(property\s+"Reference"\s+"((?:[^"\\]|\\.)*)"', text[a:b])
        out.append((ref.group(1) if ref else "?", pads(text, a, b)))
    return out


def library_note(cfg, fp_path, name):
    """A line when KiCad would load `<library>:<name>` for this board from another file than fp_path, else None."""
    lib = os.path.basename(os.path.dirname(os.path.abspath(fp_path)))
    lib = lib[:-len(".pretty")] if lib.endswith(".pretty") else lib
    try:
        used = table_symbol.footprint_file(cfg, "%s:%s" % (lib, name))
    except config.ConfigError as e:
        return "note: KiCad will not load this file for %s:%s on this board: %s" % (lib, name, e)
    if os.path.normcase(os.path.abspath(used)) != os.path.normcase(os.path.abspath(fp_path)):
        return "note: KiCad loads %s:%s on this board from %s, not from %s" % (lib, name, used, fp_path)
    return None


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    check = "--check" in argv
    rest = [a for a in argv[1:] if a != "--check"]
    try:
        cfg = config.load(argv[0])
        fp = cfg.path(cfg.need("schematic.pad_to_die.footprint"))
        lengths = read_lengths(cfg.path(cfg.need("schematic.pad_to_die.table")))
        if not os.path.isfile(fp):
            raise config.ConfigError("pad_to_die: no footprint file %s" % fp)
        text = open(fp, encoding="utf-8", newline="").read()
        name = footprint_name(text)
    except config.ConfigError as e:
        print("pad_to_die: %s" % e)
        return 2
    found = pads(text)
    note = library_note(cfg, fp, name)
    if check:
        bad = compare(found, lengths, name)
        boards = []
        for b in rest:
            on = board_footprints(cfg.path(b), name)
            if not on:
                bad.append("%s: no footprint %s on the board" % (b, name))
            for ref, ps in on:
                boards.append(ref)
                bad += compare(ps, lengths, "%s (%s on %s)" % (ref, name, os.path.basename(b)))
        print("pad_to_die --check %s: %d pads, %d balls in the table%s: %s" % (
            name, len(found), len(lengths), "; on the board %s" % ", ".join(boards) if boards else "",
            "%d disagree" % len(bad) if bad else "OK"))
        for line in bad:
            print("  " + line)
        if note:
            print(note)
        return 1 if bad else 0
    have = {n for n, _, _ in found}
    miss = sorted(set(lengths) - have)
    if miss:
        print("pad_to_die: balls of the table the footprint %s has no pad for (%d): %s; nothing written" % (
            name, len(miss), " ".join(miss)))
        return 2
    new, written, removed = write(text, lengths)
    if new != text:
        with open(fp, "w", encoding="utf-8", newline="") as f:
            f.write(new)
    print("pad_to_die %s: %d of %d pads with a length%s; %s" % (
        name, written, len(found), ", %d old lengths removed" % removed if removed else "",
        "written" if new != text else "unchanged"))
    if note:
        print(note)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
