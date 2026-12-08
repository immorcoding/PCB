"""The ERC gate (RUL-6: ERC clean): the messages of the ERC report against the board's list of expected messages.

    python -m Tools.KiCadDesignTools.schematic.erc_gate <board dir> <erc.rpt>

Reads the text report schematic.build writes (`kicad-cli sch erc --severity-all`, <out>/erc.rpt). Issue 205:

- A board without `board.toml [schematic] erc_expected`: the report must hold no message (as RUL-6 says).
- A board with it (a csv of the board folder, columns type, ref, pin; more columns such as note are ignored): the
  report's messages and the list's rows must be the same, one for one. A row matches a message of its type that names
  the pin (an item `Symbol <ref> Pin <pin>`); each row takes one message. A message no row takes is "extra", a row no
  message takes is "missing": either fails, each named.

`isolated_pin_label` (a label on one pin only) is set to ignore in the project file by project.make_project for a board
with `[schematic] single_pin_nets`, its single-pin nets being checked by schematic.check against that list instead.
Such messages in the report mean the project file is older than the list: the gate says to run the project step.

Exit codes: 0 pass; 1 a message extra or missing (or any message without a list); 2 the report or the list cannot be
read (no report, a row without type / ref / pin, the report's count not the messages read).
"""
import collections, csv, os, re, sys

from Tools.KiCadDesignTools.core import config

HEAD = re.compile(r"^\[(\w+)\]: (.*)$")
ITEM = re.compile(r"^\s+@\(([^)]*)\): (.*)$")
PIN = re.compile(r"\bSymbol (\S+) Pin (\S+)")
SHEET = re.compile(r"^\*\*\*\*\* Sheet (.*)$")
COUNT = re.compile(r"\*\* ERC messages: (\d+)")


class Message:
    def __init__(self, kind, text, sheet):
        self.kind, self.text, self.sheet = kind, text, sheet
        self.severity, self.items = "", []

    def pins(self):
        """{(ref, pin)} of the items that are symbol pins."""
        return {m.groups() for m in (PIN.search(t) for t in self.items) if m}

    def __str__(self):
        return "[%s] %s；%s；页 %s" % (self.kind, " / ".join(self.items) or self.text, self.severity, self.sheet)


def read_report(path):
    """-> ([Message], the count the report states or None)."""
    msgs, sheet, cur, count = [], "", None, None
    for line in open(path, encoding="utf-8", errors="replace").read().splitlines():
        m = SHEET.match(line)
        if m:
            sheet, cur = m.group(1).strip(), None
            continue
        m = HEAD.match(line)
        if m:
            cur = Message(m.group(1), m.group(2), sheet)
            msgs.append(cur)
            continue
        m = COUNT.search(line)
        if m:
            count, cur = int(m.group(1)), None
            continue
        if cur is None:
            continue
        s = line.strip()
        if s.startswith(";"):
            cur.severity = s[1:].strip()
        elif not s:
            cur = None
        elif line[:1].isspace():                     # an item: "    @(x mm, y mm): Symbol U1 Pin A4 [...]"
            m = ITEM.match(line)
            cur.items.append(m.group(2).strip() if m else s)
    return msgs, count


def read_expected(path):
    """-> [(type, ref, pin)] from the csv; ConfigError naming each bad row."""
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    if rows and not {"type", "ref", "pin"} <= set(rows[0]):
        raise config.ConfigError("%s: the columns are type, ref, pin (found %s)" % (path, ", ".join(rows[0])))
    out, bad = [], []
    for k, r in enumerate(rows, 2):
        t, ref, pin = ((r.get(c) or "").strip() for c in ("type", "ref", "pin"))
        if not (t and ref and pin):
            bad.append("line %d: type, ref and pin are all needed (%s)" % (k, ",".join((t, ref, pin))))
        out.append((t, ref, pin))
    if bad:
        raise config.ConfigError("%s: %s" % (path, "; ".join(bad)))
    return out


def judge(msgs, expected):
    """-> (extra [Message], missing [(type, ref, pin)]): each expected row takes one message of its type naming its
    pin, in report order."""
    left = list(expected)
    extra = []
    for m in msgs:
        pins = m.pins()
        k = next((i for i, (t, ref, pin) in enumerate(left) if t == m.kind and (ref, pin) in pins), None)
        if k is None:
            extra.append(m)
        else:
            left.pop(k)
    return extra, left


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        cfg = config.load(argv[0])
        lst = cfg.get("schematic.erc_expected")
        expected = read_expected(cfg.path(lst)) if lst else None
    except (config.ConfigError, OSError) as e:
        print("erc_gate: %s" % e)
        return 2
    if not os.path.isfile(argv[1]):
        print("erc_gate: no ERC report %s (run the sch step)" % argv[1])
        return 2
    msgs, count = read_report(argv[1])
    if count is None or count != len(msgs):
        print("erc_gate: %s states %s messages, %d read: the report's format is not the one this tool reads" % (
            argv[1], count, len(msgs)))
        return 2
    by_type = collections.Counter(m.kind for m in msgs)
    kinds = "，".join("%s %d" % kv for kv in sorted(by_type.items())) or "无"
    if expected is None:
        print("ERC 关口：报告 %d 条（%s）；没有预期消息名单（[schematic] erc_expected），要求 0 条" % (len(msgs), kinds))
        extra, missing = msgs, []
    else:
        print("ERC 关口：报告 %d 条（%s）；预期消息名单 %s %d 条" % (len(msgs), kinds, lst, len(expected)))
        extra, missing = judge(msgs, expected)
    for m in extra[:60]:
        print("   多出：%s" % m)
    if len(extra) > 60:
        print("   多出的另 %d 条略" % (len(extra) - 60))
    for t, ref, pin in missing:
        print("   缺少：[%s] %s %s（名单里有，报告里没有）" % (t, ref, pin))
    if by_type.get("isolated_pin_label") and cfg.get("schematic.single_pin_nets"):
        print("   isolated_pin_label：板子有 [schematic] single_pin_nets，工程文件却没有忽略它：先跑 project 一步（make_project）")
    bad = len(extra) + len(missing)
    print("%s：%d 处不符（多出 %d、缺少 %d）" % ("FAIL" if bad else "OK", bad, len(extra), len(missing)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
