# U1's small supplies drawn alone (version F, stage 4o)

The 18 small supplies of the SoC U1 are the nets of `core/fan.toml` `[[bga.U1.track]]`. They are drawn apart from everything else, as they are on the board file `rk3568_ddr3_core.kicad_pcb` (version F draw, commit 4ef30ea).

## Files

- `u1_small_supplies.png`: L1, L3, L4 and L6 overlaid.
- `u1_small_supplies_L1.png`, `_L3.png`, `_L4.png`, `_L6.png`: one layer each. The grey shows that layer's other tracks, every via, and the pads on that layer.
- `u1_small_supplies.py`: the script that draws all five. It reads the board file and `core/fan.toml` as text and does not start KiCad, so it is not a heavy job. Run it with `E:/Anaconda/Anaconda3/python u1_small_supplies.py`. It also prints, per net and layer, the length of track narrower than 0.2 mm.

## How to read the pictures

- **View.** The pictures look at the board **from the top**, with X to the right and Y down, as KiCad shows it. The axes are in mm from U1's centre, so board coordinates are 126.475 + x and 126.475 + y.
  - Ball rows (A–AH) are labelled at the left and right edges, and columns (1–28) at the top and bottom.
  - The dotted square is the outermost row of via sites (±9.1 mm). The dashed square is the rule area BGA_SOC (±10.5 mm).
- **Colour.** Each net has one colour. The legend gives each net's U1 balls.
- **Small-supply copper:**
  - U1 balls are filled circles with the ball name above.
  - Vias are filled circles with a white drill hole.
  - Tracks are drawn **to scale**, with round ends.
- **Layer.** The fill style shows the layer:
  - L1: dotted hatch (the dog-bones).
  - L3: diagonal hatch.
  - L4: solid fill.
  - L6: dashed outline only (the capacitor stubs).

  Each chain of segments also carries a small layer tag. Short L1 dog-bones have no tag.
- **Thin stretches.** A track narrower than 0.2 mm has a black dotted centre line on top of it.
- **Capacitors.** On a back-side part on a small supply (L6):
  - the pad on the supply is filled in the net's colour;
  - its other pad (GND) has a dotted outline;
  - the part's reference is written below.
- **Grey.** All other nets are light grey: tracks are thin lines (not to scale), vias are circles, and pads are outlines. Zone fills are not drawn.
- **Hidden tracks.** In the overlaid picture, an L3 track can sit right on top of an L4 track. On the east side:
  - VCCA1V8_PMU (L3) covers VCC3V3_PMU W19 (L4) at y = 3.525.
  - VDDA0V9_PMU V21 (L3) covers VCCA_1V8 U22 (L4) at y = 2.325.

  Use the per-layer pictures to see both.

## Thin stretches (printed by the script; mm of track below 0.2 mm inside the view)

| net | layer | mm |
|---|---|---|
| MIPI_AVDD_0V9 | L4 | 2.312 |
| MIPI_AVDD_1V8 | L6 | 0.142 |
| VCC3V3_PMU (Y20) | L3 | 3.762 |
| VCC3V3_PMU (W19) | L4 | 1.242 |
| VCCA1V8_IMAGE | L4 | 2.810 |
| VCCA_1V8 (R22) | L4 | 2.901 |
| VDDA0V9_PMU (V19) | L4 | 0.460 |

These agree with `core/fan_geom.json` → `practice.small_first.balls.<ball>.thin`. For example, Y20 has 3.762 mm at 0.09 and R22 has 2.901 mm.
