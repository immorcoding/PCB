"""Regression benchmark for schematic/sheet.py: the page helpers take the board's values from board.toml.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.sheet.check

A board.toml in a temp folder with a ground net that is not GND ([power] ground = "VSS"), its own capacitor sizes by
value ([schematic] cap_sizes), default footprints ([schematic.defaults]) and link ratings ([schematic.link_ratings]).
One page drawn with sh.C (no footprint, no bottom net), sh.R, sh.tp, sh.link:
  C1 1uF  -> the footprint of the size whose limit first holds (C0603 here, up to 2.2 uF), bottom pin on VSS, and the
             VSS power symbol drawn as a ground (rotation 0 below a pin, as GND was before)
  C2 22uF -> beyond every limit but the last (inf): C1206
  R1      -> the default resistor footprint R0603;  TP1 -> the default test point TP_1.0
  R2 link -> R0805 with the rating board.toml gives for that size
A board.toml without cap_sizes: sh.C without a footprint stops with a message naming the key.
Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. Nothing is written into the repository.
"""
import os, shutil, sys, tempfile

from Tools.KiCadDesignTools.core import config
from Tools.KiCadDesignTools.schematic import kisch, sheet

TOML = '''[board]
name = "bench"
title = "sheet bench"
rev = "A"
lib = "bench"

[layers]
roles = ["signal", "signal"]

[power]
ground = "VSS"

[schematic]
date = "2026-11-30"
power_symbols = ["VSS", "+3V3"]
%s
[schematic.footprints]
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
R0603 = "Resistor_SMD:R_0603_1608Metric"
R0805 = "Resistor_SMD:R_0805_2012Metric"
"TP_1.0" = "TestPoint:TestPoint_Pad_D1.0mm"

[schematic.defaults]
resistor = "R0603"
test_point = "TP_1.0"
link = "R0805"

[schematic.link_ratings]
R0805 = "jumper, 3 A or more"
'''
SIZES = 'cap_sizes = [[0.1, "C0402"], [2.2, "C0603"], [inf, "C1206"]]\n'


def props(page):
    """{reference: {property: value}} and [(power symbol name, rotation)] of a drawn page."""
    parts, power = {}, []
    for it in page.items:
        if it[0] != "symbol":
            continue
        p = {str(x[1]): str(x[2]) for x in it if isinstance(x, list) and x and x[0] == "property"}
        lib = str(kisch.find(it, "lib_id")[1])
        if lib.startswith("power:"):
            power.append((p["Value"], int(kisch.find(it, "at")[3])))
        else:
            parts[p["Reference"]] = p
    return parts, power


def main():
    tmp = tempfile.mkdtemp(prefix="sheet_")
    fails = []
    try:
        open(os.path.join(tmp, "board.toml"), "w", encoding="utf-8").write(TOML % SIZES)
        sheet.configure(config.load(tmp))
        d = kisch.Design("bench", "sheet bench")
        sh = sheet.Sheet(d.page("p", "page"), 0)
        sh.C("C1", "1uF", 10, 10, "+3V3")
        sh.C("C2", "22uF", 20, 10, "+3V3")
        sh.R("R1", "10k", 30, 10, "A", "B")
        sh.tp("TP1", "A", 40, 10)
        sh.link("R2", "+3V3", "+3V3_X", 50, 10)
        parts, power = props(sh.page)
        got = {r: (p.get("Footprint"), p.get("Rating")) for r, p in parts.items()}
        want = {"C1": ("Capacitor_SMD:C_0603_1608Metric", None), "C2": ("Capacitor_SMD:C_1206_3216Metric", None),
                "R1": ("Resistor_SMD:R_0603_1608Metric", None), "TP1": ("TestPoint:TestPoint_Pad_D1.0mm", None),
                "R2": ("Resistor_SMD:R_0805_2012Metric", "jumper, 3 A or more")}
        if got != want:
            fails.append("footprints / rating %r, expected %r" % (got, want))
        vss = sorted({rot for n, rot in power if n == "VSS"})
        if vss != [0]:
            fails.append("VSS symbols at rotations %r, expected [0] (a ground below the capacitors); power symbols %r" % (vss, power))
        if "GND" in {n for n, _ in power}:
            fails.append("a GND symbol was drawn: %r" % power)

        open(os.path.join(tmp, "board.toml"), "w", encoding="utf-8").write(TOML % "")
        sheet.configure(config.load(tmp))
        sh = sheet.Sheet(kisch.Design("bench", "sheet bench").page("p", "page"), 0)
        try:
            sh.C("C1", "1uF", 10, 10, "+3V3")
            fails.append("no cap_sizes: sh.C without a footprint did not stop")
        except config.ConfigError as e:
            if "cap_sizes" not in str(e):
                fails.append("no cap_sizes: the message does not name the key: %s" % e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if fails:
        print("FAIL sheet: " + "; ".join(fails))
        return 1
    print("OK sheet: capacitor sizes by value, ground net, default resistor / test point / link and the link rating from "
          "board.toml; a missing cap_sizes is named")
    return 0


if __name__ == "__main__":
    sys.exit(main())
