"""Regression benchmark of the sch step's two lists (issue 205): schematic.check's single-pin nets against
[schematic] single_pin_nets, schematic.erc_gate against [schematic] erc_expected, project.make_project's ERC setting.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.erc_gate.check [--keep]

Fixture: tests/table_symbol/bga16_3units (a 4 x 4 BGA U1 drawn from nets.csv, its two open signals GPIO0 / GPIO1 each
with a test point). Each case is a copy in out/bench_erc_gate/<case> of the repository (git-ignored; a board folder is
imported as a package), built by schematic.build as the driver's sch step builds it; the checks run as commands.

Cases built (three schematic builds):
  plain     the fixture as it is, no list, project file {} (KiCad's own ERC severities): ERC 0; erc_gate exit 0
            ("报告 0 条"); check exit 0 with item 4 as before ("4. 只有一个引脚的命名网络 0 个：无")
  listed    A3 on TXD_NC and A4 on RXD_NC (nets.csv), GPIO1's test point left out: three single-pin nets, GPIO1 (U1 A2,
            bidirectional), TXD_NC (U1 A3, output), RXD_NC (U1 A4, input: not driven); lists single_pin.csv (GPIO1
            without a pin, TXD_NC U1 A3, RXD_NC U1 A4) and erc_expected.csv (pin_not_driven U1 A4); the project file
            as make_project's erc_settings writes it for the board ({"erc": {"rule_severities": {"isolated_pin_label":
            "ignore"}}}): ERC 1 message, pin_not_driven U1 A4; erc_gate exit 0; check exit 0, "3 个，名单 single_pin.csv
            3 个，0 处不符"
  two_pins  listed with GPIO1's test point back and the project file {}: ERC 3 messages (isolated_pin_label on TXD_NC
            and RXD_NC, pin_not_driven U1 A4); erc_gate exit 1, two extra isolated_pin_label and the line saying to
            run the project step; check exit 1 naming GPIO1 with 2 pins (U1 A2, TP2 1) and nothing else

Variants on listed's netlist and report (lists edited in the copy, nothing built again):
  must fail check   GPIO1 left out of the list ("名单外的单引脚网络（U1 A2）"); NOPE listed ("网表里没有这个网络");
                    TXD_NC listed on U1 A4 ("名单写 U1 A4，网表里是 U1 A3"); each exit 1 naming that net alone; a net
                    listed twice: exit 2
  must fail gate    erc_expected.csv with no row (the message is extra: "多出：[pin_not_driven] Symbol U1 Pin A4");
                    with pin_not_driven U1 A3 added (missing: "缺少：[pin_not_driven] U1 A3"); each exit 1; a row
                    without a pin: exit 2
  no lists          both keys taken out: check exit 0, item 4 as before ("3 个：GPIO1、RXD_NC、TXD_NC"); erc_gate
                    exit 1 ("没有预期消息名单", the one message extra): without a list the gate wants 0 messages
  make_project      erc_settings: with the key isolated_pin_label "ignore", the other severities as they were; without
                    it the dict unchanged
  driver            `build <listed> sch --dry-run` prints the erc_gate command before schematic.check; with
                    single_pin.csv deleted the pre-flight stops (exit 2) naming it

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. --keep leaves out/bench_erc_gate/.
"""
import contextlib, io, json, os, re, shutil, sys

from Tools.KiCadDesignTools.core import config, heavy, paths

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(os.path.dirname(HERE), "table_symbol", "bga16_3units")
SCRATCH = "out/bench_erc_gate"
SINGLE = "net,ref,pin,note\nGPIO1,,,an open signal without its test point\nTXD_NC,U1,A3,\nRXD_NC,U1,A4,\n"
EXPECTED = "type,ref,pin,note\npin_not_driven,U1,A4,RXD_NC: an input on its own\n"
LISTS = 'single_pin_nets = "single_pin.csv"\nerc_expected = "erc_expected.csv"\n'


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def edit(path, old, new):
    text = open(path, encoding="utf-8").read()
    if old not in text:
        raise AssertionError("%s: %r not found" % (path, old))
    write(path, text.replace(old, new))


def copy(case, listed=True, tp2=False, project=None):
    """The fixture copied to out/bench_erc_gate/<case>; listed: the three single-pin nets and the two lists; tp2:
    GPIO1's test point kept; project: the project file's content (None: as make_project's erc_settings writes it)."""
    d = os.path.join(paths.REPO, *SCRATCH.split("/"), case)
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(FIXTURE, d, ignore=shutil.ignore_patterns("__pycache__"))
    with open(os.path.join(d, "fp-lib-table"), "w", encoding="utf-8") as f:      # as make_project writes it
        f.write('(fp_lib_table\n\t(version 7)\n\t(lib (name "bench") (type "KiCad") (uri "${KIPRJMOD}/bench.pretty") '
                '(options "") (descr "Project footprints"))\n)\n')
    if listed:
        edit(os.path.join(d, "nets.csv"), "A3,UART_LOOP\nA4,UART_LOOP\n", "A3,TXD_NC\nA4,RXD_NC\n")
        if not tp2:
            edit(os.path.join(d, "sch", "main.py"), 'enumerate(("GPIO0", "GPIO1"))', 'enumerate(("GPIO0",))')
        edit(os.path.join(d, "board.toml"), 'power_symbols = ["GND", "+3V3", "+1V8"]\n',
             'power_symbols = ["GND", "+3V3", "+1V8"]\n' + LISTS)
        write(os.path.join(d, "single_pin.csv"), SINGLE)
        write(os.path.join(d, "erc_expected.csv"), EXPECTED)
    if project is None:
        from Tools.KiCadDesignTools.project import make_project
        project = json.dumps(make_project.erc_settings(config.load(d), {}), indent=2)
    write(os.path.join(d, "bench.kicad_pro"), project)
    return d


def run(module, *args):
    r = heavy.kicad_py("Tools.KiCadDesignTools.schematic." + module, *args, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


def build(d):
    """schematic.build -> (exit, output, {message type: count} of the report)."""
    code, out = run("build", d, os.path.join(d, "out"))
    rpt = os.path.join(d, "out", "erc.rpt")
    kinds = {}
    if os.path.isfile(rpt):
        for k in re.findall(r"^\[(\w+)\]", open(rpt, encoding="utf-8", errors="replace").read(), re.M):
            kinds[k] = kinds.get(k, 0) + 1
    return code, out, kinds


def gate(d):
    return run("erc_gate", d, os.path.join(d, "out", "erc.rpt"))


def check(d):
    return run("check", d, os.path.join(d, "out", "bench.net"))


def lines(out, start):
    return [l.strip() for l in out.splitlines() if l.strip().startswith(start)]


def expect(fails, what, got, code, must=(), named=None, marker="："):
    """got = (exit, output): exit `code`, every text of `must` in the output; named: the nets the failure lines name
    (lines indented under item 4), exactly."""
    c, out = got
    bad = c != code or any(m not in out for m in must)
    if named is not None:
        nets = sorted({l.split(marker)[0].strip() for l in out.splitlines() if l.startswith("   ") and marker in l})
        bad = bad or nets != sorted(named)
    if bad:
        fails.append("%s: exit %s (expected %s%s%s)\n      %s" % (what, c, code, ", " + " / ".join(must) if must else "",
                                                             ", naming %s" % named if named is not None else "",
                                                             out.strip()[-1200:].replace("\n", "\n      ")))


def main(keep=False):
    fails = []
    from Tools.KiCadDesignTools.project import make_project

    # make_project: the setting with and without the key
    d = copy("listed")
    sev = {"isolated_pin_label": "warning", "pin_not_driven": "error"}
    got = make_project.erc_settings(config.load(d), {"erc": {"rule_severities": dict(sev)}})
    if got["erc"]["rule_severities"] != {"isolated_pin_label": "ignore", "pin_not_driven": "error"}:
        fails.append("erc_settings with the key: %s" % got)
    p = copy("plain", listed=False, project="{}")
    got = make_project.erc_settings(config.load(p), {"erc": {"rule_severities": dict(sev)}})
    if got != {"erc": {"rule_severities": sev}}:
        fails.append("erc_settings without the key: %s" % got)

    # plain: no list, as before
    code, out, kinds = build(p)
    if code != 0 or kinds:
        fails.append("plain: build exit %s, ERC %s (expected 0, none)\n%s" % (code, kinds, out[-800:]))
    expect(fails, "plain erc_gate", gate(p), 0, ["报告 0 条", "没有预期消息名单", "OK：0 处不符"])
    expect(fails, "plain check", check(p), 0, ["4. 只有一个引脚的命名网络 0 个：无", "OK：0 处不符"])

    # listed
    code, out, kinds = build(d)
    if code != 0 or kinds != {"pin_not_driven": 1}:
        fails.append("listed: build exit %s, ERC %s (expected 0, pin_not_driven 1)\n%s" % (code, kinds, out[-800:]))
    expect(fails, "listed erc_gate", gate(d), 0, ["报告 1 条（pin_not_driven 1）", "预期消息名单 erc_expected.csv 1 条",
                                                  "OK：0 处不符"])
    expect(fails, "listed check", check(d), 0, ["4. 只有一个引脚的命名网络 3 个，名单 single_pin.csv 3 个，0 处不符",
                                                "OK：0 处不符"], named=[])

    # must fail: check
    sp = os.path.join(d, "single_pin.csv")
    write(sp, SINGLE.replace("GPIO1,,,an open signal without its test point\n", ""))
    expect(fails, "GPIO1 not listed", check(d), 1, ["GPIO1：名单外的单引脚网络（U1 A2）", "名单 single_pin.csv 2 个，1 处不符"],
           named=["GPIO1"])
    write(sp, SINGLE + "NOPE,,,\n")
    expect(fails, "NOPE listed", check(d), 1, ["NOPE：名单里有，网表里没有这个网络"], named=["NOPE"])
    write(sp, SINGLE.replace("TXD_NC,U1,A3", "TXD_NC,U1,A4"))
    expect(fails, "TXD_NC on another pin", check(d), 1, ["TXD_NC：名单写 U1 A4，网表里是 U1 A3"], named=["TXD_NC"])
    write(sp, SINGLE + "GPIO1,,,\n")
    expect(fails, "a net twice", check(d), 2, ["GPIO1 a second time"])
    write(sp, SINGLE)

    # must fail: gate
    ep = os.path.join(d, "erc_expected.csv")
    write(ep, "type,ref,pin,note\n")
    expect(fails, "expected list one short", gate(d), 1, ["多出：[pin_not_driven] Symbol U1 Pin A4", "FAIL：1 处不符（多出 1、缺少 0）"])
    write(ep, EXPECTED + "pin_not_driven,U1,A3,\n")
    expect(fails, "expected list one over", gate(d), 1, ["缺少：[pin_not_driven] U1 A3", "FAIL：1 处不符（多出 0、缺少 1）"])
    write(ep, EXPECTED + "pin_not_driven,U1,,\n")
    expect(fails, "a row without a pin", gate(d), 2, ["line 3: type, ref and pin are all needed"])
    write(ep, EXPECTED)

    # the driver: the gate in the sch step; a list file missing stops the pre-flight
    from Tools.KiCadDesignTools import build as driver
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = driver.main([d, "sch", "--dry-run"])
    o = buf.getvalue()
    g, c = o.find("schematic.erc_gate"), o.find("schematic.check")
    if rc != 0 or g < 0 or c < 0 or g > c:
        fails.append("driver dry run: exit %s, erc_gate at %d, check at %d (expected 0, the gate first)\n%s" % (rc, g, c, o[-800:]))
    os.rename(sp, sp + ".off")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = driver.main([d, "sch", "--dry-run"])
    os.rename(sp + ".off", sp)
    if rc != 2 or "the file single_pin.csv" not in buf.getvalue():
        fails.append("pre-flight without single_pin.csv: exit %s (expected 2 naming it)\n%s" % (rc, buf.getvalue()[-600:]))

    # no lists: check as before, the gate wants 0 messages
    bt = os.path.join(d, "board.toml")
    edit(bt, LISTS, "")
    expect(fails, "no lists check", check(d), 0, ["4. 只有一个引脚的命名网络 3 个：GPIO1、RXD_NC、TXD_NC", "OK：0 处不符"])
    expect(fails, "no lists erc_gate", gate(d), 1, ["没有预期消息名单", "多出：[pin_not_driven] Symbol U1 Pin A4",
                                                    "FAIL：1 处不符"])

    # two_pins: GPIO1 back on two pins, KiCad's own severities
    t = copy("two_pins", tp2=True, project="{}")
    code, out, kinds = build(t)
    if code != 0 or kinds != {"isolated_pin_label": 2, "pin_not_driven": 1}:
        fails.append("two_pins: build exit %s, ERC %s (expected 0, isolated_pin_label 2, pin_not_driven 1)\n%s" % (
            code, kinds, out[-800:]))
    expect(fails, "two_pins erc_gate", gate(t), 1, ["多出：[isolated_pin_label] Global Label 'TXD_NC'",
                                                    "多出：[isolated_pin_label] Global Label 'RXD_NC'",
                                                    "先跑 project 一步", "FAIL：2 处不符（多出 2、缺少 0）"])
    expect(fails, "two_pins check", check(t), 1, ["GPIO1：名单里有，网表里有 2 个引脚（TP2 1、U1 A2）"], named=["GPIO1"])

    if not keep and not fails:
        shutil.rmtree(os.path.join(paths.REPO, *SCRATCH.split("/")), ignore_errors=True)
    if fails:
        print("FAIL erc_gate: %d problems" % len(fails))
        for f in fails:
            print("  " + f)
        return 1
    print("OK erc_gate: plain ERC 0 and item 4 as before; listed ERC pin_not_driven U1 A4 only, gate and 3 single-pin "
          "nets clean; must fail: a net not listed, listed but absent, on another pin, on two pins, a message extra, "
          "one missing; no lists: the gate wants 0; the driver runs the gate, its pre-flight names a missing list")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    heavy.low_priority()
    sys.exit(main("--keep" in sys.argv))
