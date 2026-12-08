"""Page soc: U1, the RK3568, every one of its 636 balls (DESIGN 2.1, 2.3; issue 97).

The symbol RK3568 is made from lib/rk3568_pins.csv (board.toml [[schematic.table_symbols]]: 23 units, the official
pin-out list's parts A..W); the nets come from ../nets_u1.csv (ball -> net, conventions of issue 97): the DDR3 balls
on the DDR_ nets, every supply and ground ball on the AIoT schematic's ball-side net (lib/rk3568_power_balls.csv), the 11 ECC
balls an empty net, i.e. a no-connect mark, every other ball a net of its own named
after its pin: the pin name's first function name, upper case, `_` for other characters (issue 99; the DDR3 balls DDR3_A15, DDR3_ODT1, DDR3_CS1N too; the list is
review/stage4k/nc_nets.txt). Two units to a page: this page and soc_2 .. soc_12.

VDD_CPU_COM (M15) is the VDD_CPU feedback ball, its own net (issue 97); with no regulator on this board nothing drives
it, so it carries a power flag here, on the page of its unit (A, the first; docs/tools.md K78).
"""


def build(sh):
    sh.title("U1 RK3568: every ball by the official pin table (lib/rk3568_pins.csv); nets: nets_u1.csv", 6, 5)
    sh.note("No-connect marks: the 11 ECC balls only. Balls this board does not use are on nets named after their pins (issue 99).", 6, 7)
    sh.flag("VDD_CPU_COM", 70, 9)
    sh.table_part("RK3568", "U1", "nets_u1.csv", 6, 20, per_page=2, value="RK3568",
                  fields={"MPN": "RK3568", "Manufacturer": "Rockchip"})
