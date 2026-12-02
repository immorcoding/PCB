"""The rule fixture cases of skeleton's own rules (Tools.KiCadDesignTools.rules.fixture, RUL-2): each rule of the
board's rule file that is not the profile's (bus widths, lengths, via counts, pairs) broken once and obeyed once. The
profile's rules are tested by templates/<[board] template>/rules_cases.py; the fixture calls the two hooks below from
there, in its case order. None yet: no hook, no case.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.rules.fixture templates/skeleton <out dir>

Hooks (both optional), called with the fixture board f (layers by L name, mm), the board's config and X (the x of the
cases outside the rule areas):
    def widths(f, cfg, X):   after the profile's width cases: the widths of the bus classes (y 35 and 36 at x = X)
    def cases(f, cfg, X):    after the holes: pairs (y 68 to 76 at x = X), lengths and via counts (rows from y = 80
                             down at x = 5)
A case: f.case(id, text, {(violation type, rule name or None)}, window set or None), then its objects: f.trk(net, p, q,
width, layer), f.via(net, x, y, ...), f.pad(...), f.pair(...), f.run(net, length, x, y); a net of a net class:
f.class_net("<class>"). Lists the fixture also reads: VIA_LENGTHS, LEN_RULES, POUR_GAPS, PAD_CONNECTIONS,
MEASURED_RULES, and WHAT = {profile case id: this board's wording}. Format and examples: rules/fixture.py and
templates/demo_board/rules_cases.py.
"""
