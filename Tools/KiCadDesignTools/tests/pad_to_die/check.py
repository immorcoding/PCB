"""Regression benchmark of schematic.pad_to_die (package lengths written into a footprint's pads, issue 136) and of
how KiCad 10.0.8 counts them (docs/tools.md K76).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.pad_to_die.check [--keep]

Fixture: tests/table_symbol/bga16_3units (its board.toml [schematic.pad_to_die]: the 4 x 4 BGA bench.pretty saved by
KiCad 10.0.8, lengths.json with 10 of the 16 balls), copied into a temp folder.

Expected:
  write     "10 of 16 pads with a length"; each written as KiCad writes it, `(die_length <mm>)` on its own line before the
            pad's uuid; a second run: the same bytes ("unchanged"); --check exit 0
  KiCad     the footprint loaded by pcbnew: GetPadToDieLength of every pad = the table (0 for the six others)
  must fail --check exit 1 naming the pad: A2 changed by 0.001 (1.1504 -> 1.1514); B2's length deleted; a length on C2
            that the table does not have; A4 changed by 0.0004 passes (below 0.0005). A ball E9 in the table that the
            footprint has no pad for: write exit 2, the file untouched. The write removes C2's stray length.
  board     U1 placed from the written footprint and U2 (one pad, no length) on a two-layer board; N1 from U1.A1
            (die 1.2) and N2 from U1.D3 (none) straight to U2's pads on F.Cu. DRC's `length` (a probe rule per net, one
            DRC) = track + pad-to-die: N1 = 10.0 + 1.2 = 11.2, N2 = 10.0; core.netlength (Board.net_length) the same,
            its `die` 1.2 / 0. --check with the board exit 0 ("on the board U1"); A1's length edited in the board file:
            exit 1 naming U1 pad A1
  note      a copy of the footprint in lib/bench.pretty (as on the RK3568 board branch) checked from there: the output
            says KiCad loads bench:<footprint> on this board from bench.pretty, not from that copy

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. --keep leaves the temp folder.
"""
import contextlib, io, os, re, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(os.path.dirname(HERE), "table_symbol", "bga16_3units")
FP = "BGA-16_4x4mm_Layout4x4_P0.8mm"
import pcbnew                                                                     # noqa: E402
from Tools.KiCadDesignTools.core import heavy                                     # noqa: E402
from Tools.KiCadDesignTools.rules import drc_probe                                # noqa: E402
from Tools.KiCadDesignTools.routing.busroute.board import Board                   # noqa: E402
from Tools.KiCadDesignTools.schematic import pad_to_die                           # noqa: E402

LENGTHS = {"A1": 1.2, "A2": 1.1504, "A3": 2.0001, "A4": 0.875, "B1": 3.25, "B2": 0.5, "B3": 1.0, "C1": 0.6125,
           "D2": 4.4, "D4": 0.0995}


def tool(*argv):
    """(exit code, output) of pad_to_die.main in this process."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = pad_to_die.main(list(argv))
    return code, buf.getvalue()


def edit(path, pad, fn):
    """Change the text of one pad of a footprint or board file: fn(pad text) -> new text."""
    t = open(path, encoding="utf-8", newline="").read()
    (a, b), = [s for n, s, _ in pad_to_die.pads(t) if n == pad][:1]
    open(path, "w", encoding="utf-8", newline="").write(t[:a] + fn(t[a:b]) + t[b:])


def board(tmp, fp_dir):
    """The two-part board (module docstring) -> its path."""
    mm = pcbnew.FromMM
    V = lambda x, y: pcbnew.VECTOR2I(mm(x), mm(y))
    b = pcbnew.BOARD()
    nets = {}
    for n in ("N1", "N2"):
        nets[n] = pcbnew.NETINFO_ITEM(b, n); b.Add(nets[n])
    u1 = pcbnew.FootprintLoad(fp_dir, FP)
    u1.SetFPID(pcbnew.LIB_ID("bench", FP)); u1.SetReference("U1"); u1.SetPosition(V(110, 110)); b.Add(u1)
    u2 = pcbnew.FOOTPRINT(b); u2.SetReference("U2"); u2.SetPosition(V(119.6, 110)); b.Add(u2)
    for num, x, y in (("1", 118.8, 108.8), ("2", 120.4, 111.2)):     # 10 mm east of U1.A1 (108.8, 108.8), U1.D3 (110.4, 111.2)
        p = pcbnew.PAD(u2); p.SetNumber(num); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD); p.SetLayerSet(pcbnew.PAD.SMDMask())
        p.SetShape(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.PAD_SHAPE_RECT)
        p.SetSize(pcbnew.PADSTACK.ALL_LAYERS, V(0.4, 0.4)); p.SetPosition(V(x, y)); u2.Add(p)
    pads = {(f.GetReference(), p.GetNumber()): p for f in (u1, u2) for p in f.Pads()}
    for net, a, c in (("N1", ("U1", "A1"), ("U2", "1")), ("N2", ("U1", "D3"), ("U2", "2"))):
        pads[a].SetNet(nets[net]); pads[c].SetNet(nets[net])
        t = pcbnew.PCB_TRACK(b); t.SetStart(pads[a].GetPosition()); t.SetEnd(pads[c].GetPosition())
        t.SetWidth(mm(0.15)); t.SetLayer(pcbnew.F_Cu); t.SetNet(nets[net]); b.Add(t)
    path = os.path.join(tmp, "die.kicad_pcb")
    pcbnew.SaveBoard(path, b)
    return path


def run(tmp, fails):
    for f in ("board.toml", "lengths.json"):
        shutil.copyfile(os.path.join(FIXTURE, f), os.path.join(tmp, f))
    shutil.copytree(os.path.join(FIXTURE, "bench.pretty"), os.path.join(tmp, "bench.pretty"))
    fp = os.path.join(tmp, "bench.pretty", FP + ".kicad_mod")
    clean = open(fp, "rb").read()

    code, out = tool(tmp)
    if code != 0 or "10 of 16 pads with a length" not in out or "note:" in out:
        fails.append("write: exit %s\n%s" % (code, out))
    once = open(fp, "rb").read()
    text = once.decode("utf-8")
    pad = [text[a:b] for n, (a, b), _ in pad_to_die.pads(text) if n == "A2"][0]
    if not re.search(r"\(layers [^)]*\)\r?\n\t\t\(die_length 1\.1504\)\r?\n\t\t\(uuid ", pad):
        fails.append("A2 not written as KiCad writes it:\n%s" % pad)
    code, out = tool(tmp)
    if code != 0 or "unchanged" not in out or open(fp, "rb").read() != once:
        fails.append("second write: not the same bytes (exit %s)\n%s" % (code, out))
    code, out = tool(tmp, "--check")
    if code != 0:
        fails.append("--check after the write: exit %s\n%s" % (code, out))
    got = {p.GetNumber(): round(pcbnew.ToMM(p.GetPadToDieLength()), 6) for p in pcbnew.FootprintLoad(os.path.dirname(fp), FP).Pads()}
    want = {n: LENGTHS.get(n, 0.0) for n in got}
    if got != want or len(got) != 16:
        fails.append("pcbnew reads %s, expected %s" % (got, want))

    # must fail
    cases = [("A2 changed by 0.001", "A2", lambda p: p.replace("(die_length 1.1504)", "(die_length 1.1514)"),
              "pad A2: length 1.1514, the table has 1.1504"),
             ("B2 deleted", "B2", lambda p: pad_to_die.set_length(p, None), "pad B2: no length, the table has 0.5"),
             ("C2 not in the table", "C2", lambda p: pad_to_die.set_length(p, 0.25), "pad C2: length 0.25, the table has no such ball")]
    for what, num, fn, says in cases:
        open(fp, "wb").write(once)
        edit(fp, num, fn)
        code, out = tool(tmp, "--check")
        if code != 1 or says not in out or out.count("\n  ") != 1:
            fails.append("%s: exit %s, expected 1 saying %r alone\n%s" % (what, code, says, out))
    code, out = tool(tmp)
    if code != 0 or "1 old lengths removed" not in out:
        fails.append("write over C2's stray length: exit %s\n%s" % (code, out))
    if open(fp, "rb").read() != once:
        fails.append("write over C2's stray length: not the bytes of the first write")
    edit(fp, "A4", lambda p: p.replace("(die_length 0.875)", "(die_length 0.8754)"))
    code, out = tool(tmp, "--check")
    if code != 0:
        fails.append("A4 off by 0.0004: exit %s (expected 0)\n%s" % (code, out))
    open(fp, "wb").write(once)
    t = open(os.path.join(tmp, "lengths.json"), encoding="utf-8").read()
    open(os.path.join(tmp, "lengths.json"), "w", encoding="utf-8").write(t.replace('"D4"', '"E9": 1.0,\n"D4"'))
    code, out = tool(tmp)
    if code != 2 or "no pad for (1): E9" not in out or open(fp, "rb").read() != once:
        fails.append("E9 in the table: exit %s, expected 2 and the file untouched\n%s" % (code, out))
    shutil.copyfile(os.path.join(FIXTURE, "lengths.json"), os.path.join(tmp, "lengths.json"))

    # KiCad: DRC's length and core.netlength on a board placed from the written footprint
    pcb = board(tmp, os.path.dirname(fp))
    drc = drc_probe.measure_lengths(pcb, {"N1": "A.NetName == 'N1'", "N2": "A.NetName == 'N2'"})
    n1, n2 = drc["N1"].get("N1"), drc["N2"].get("N2")
    b = Board(pcb)
    nl1, nl2 = b.net_length("N1"), b.net_length("N2")
    if n1 is None or n2 is None or abs(n1 - 11.2) > 1e-4 or abs(n2 - 10.0) > 1e-4:
        fails.append("DRC lengths N1 %s, N2 %s, expected 11.2 (10 + pad-to-die 1.2) and 10.0" % (n1, n2))
    if abs(nl1["length"] - 11.2) > 1e-6 or abs(nl1["die"] - 1.2) > 1e-9 or abs(nl2["length"] - 10.0) > 1e-6 or nl2["die"]:
        fails.append("core.netlength N1 %s (die %s), N2 %s (die %s), expected 11.2 (1.2), 10.0 (0)" % (
            nl1["length"], nl1["die"], nl2["length"], nl2["die"]))
    code, out = tool(tmp, "--check", pcb)
    if code != 0 or "on the board U1" not in out:
        fails.append("--check with the board: exit %s\n%s" % (code, out))
    t = open(pcb, encoding="utf-8", newline="").read()
    a = t.index('(footprint "bench:%s"' % FP)
    (pa, pb), = [s for n, s, _ in pad_to_die.pads(t, a, pad_to_die.span(t, a)) if n == "A1"]
    open(pcb, "w", encoding="utf-8", newline="").write(t[:pa] + t[pa:pb].replace("(die_length 1.2)", "(die_length 1.3)") + t[pb:])
    code, out = tool(tmp, "--check", pcb)
    if code != 1 or "U1 (%s on die.kicad_pcb) pad A1: length 1.3, the table has 1.2" % FP not in out:
        fails.append("A1 edited on the board: exit %s, expected 1 naming U1 pad A1\n%s" % (code, out))

    # the library note: a copy outside the library KiCad loads for bench:<footprint>
    os.makedirs(os.path.join(tmp, "lib", "bench.pretty"))
    shutil.copyfile(fp, os.path.join(tmp, "lib", "bench.pretty", FP + ".kicad_mod"))
    t = open(os.path.join(tmp, "board.toml"), encoding="utf-8").read()
    open(os.path.join(tmp, "board.toml"), "w", encoding="utf-8").write(t.replace('footprint = "bench.pretty/', 'footprint = "lib/bench.pretty/'))
    code, out = tool(tmp, "--check")
    if code != 0 or "note: KiCad loads bench:%s on this board from" % FP not in out:
        fails.append("the library note: exit %s\n%s" % (code, out))
    return n1, n2


def main(keep=False):
    tmp = tempfile.mkdtemp(prefix="pad_to_die_")
    fails = []
    try:
        n1, n2 = run(tmp, fails)
    except Exception as e:                       # a crash is a failure with its cause
        import traceback
        fails.append("%s\n%s" % (e, traceback.format_exc()))
        n1 = n2 = None
    if fails:
        print("FAIL pad_to_die: %d problems (temp %s)" % (len(fails), tmp))
        for f in fails:
            print("  " + f)
    else:
        print("OK pad_to_die: 10 of 16 pads written as (die_length mm), the same bytes twice, --check passes and fails on "
              "a changed, a deleted and a stray length; DRC length = track + pad-to-die (N1 %s, N2 %s), core.netlength "
              "the same; the board's U1 checked" % (n1, n2))
    if not keep and not fails:
        shutil.rmtree(tmp, ignore_errors=True)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    heavy.low_priority()
    sys.exit(main("--keep" in sys.argv))
