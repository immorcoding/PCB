"""The fixture's one page: U1 (the table symbol BGA16) from nets.csv, two units here and the third on main_2, the
power flags of the three rails and a test point on each of GPIO0 and GPIO1."""
NETS = "nets.csv"            # the ball -> net table the page draws from (the bench's swapped case points elsewhere)


def build(sh):
    sh.title("BGA16: three units from pins.csv, nets from nets.csv", 4, 4)
    sh.table_part("BGA16", "U1", NETS, 10, 12, per_page=2)
    # a rail's flag on a page where the rail has pins: GND's pins are on main_2 (ERC: a PWR_FLAG whose net has no other
    # pin on its page is "pin not connected", although power symbols join the pages)
    for k, (page, net) in enumerate(((sh, "+3V3"), (sh, "+1V8"), (sh.more[0], "GND"))):
        page.flag(net, 12 + 8 * k, 100)
    for k, net in enumerate(("GPIO0", "GPIO1")):          # a second pin on the two open signals (ERC: a label on one pin)
        sh.tp("TP%d" % (k + 1), net, 60 + 8 * k, 100, kind="TP")
