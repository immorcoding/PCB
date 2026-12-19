# Three shared-via pad pairs on the back side under U1

Three places on B.Cu under the SoC U1 where two capacitors share one via: one pad of each, same net, the via between the two pads, pad edges 0.175 mm apart.

| # | pads | net | shared via (mm) |
|---|---|---|---|
| 1 | C58 pad 2 + C59 pad 2 | GND | (127.450, 130.375) |
| 2 | C94 pad 1 + C95 pad 1 | VDDA0V9_PMU | (129.725, 129.075) |
| 3 | C98 pad 1 + C102 pad 1 | VDDA_0V9 | (131.025, 127.775) |

## Files

- `overview.png`: B.Cu under U1 (the ball field plus 1.2 mm). Shows B.Cu pads and tracks in blue, vias in gold, and U1's balls as faint grey outlines for orientation (they are on F.Cu). Back-side references are labelled. The three places are ringed in red and numbered 1–3, each with its two references and net.
- `pair1.png`, `pair2.png`, `pair3.png`: 3 × 3 mm close-ups. The two pads are gold and the shared via is dark grey. Green dashed outlines are the B.Mask openings. Each picture also has the pad gap dimensioned in red, the mask-opening overlap in green, and labels for the references, pad numbers, net and via. Other pads nearby are light grey with `ref.pad` labels.
- `draw_pad_pairs.py`: the script that drew all four. It reads `../../../rk3568_ddr3_core.kicad_pcb` as text and does not start KiCad, so it is not a heavy job. Run it with `E:/Anaconda/Anaconda3/python draw_pad_pairs.py`. It prints the numbers below.

Zone fills are not drawn in any picture.

## View convention (all four pictures)

The pictures show the board **from the top, looking through it (not mirrored)**. X goes right and Y goes down, in board millimetres. This matches KiCad's default view and its X/Y readout, so the coordinates on the axes are the ones KiCad shows. If you flip the board in KiCad (View → Flip Board View), left and right swap compared with these pictures.

## Numbers (computed from the board file)

| | place 1 | place 2 | place 3 |
|---|---|---|---|
| pads face each other along | X | Y | Y |
| pad edge to pad edge | 0.1750 mm | 0.1750 mm | 0.1750 mm |
| via | Ø0.30 / drill 0.15 | Ø0.30 / drill 0.15 | Ø0.30 / drill 0.15 |
| via centre to each pad edge | 0.0875 / 0.0875 | 0.0875 / 0.0875 | 0.0875 / 0.0875 |
| B.Mask openings (pad + 0.1016 each side) | overlap by 0.0282 mm | overlap by 0.0282 mm | overlap by 0.0282 mm |

- `pad_to_mask_clearance` is 0.1016 mm, from the board's `(setup)`. None of these pads or their footprints set their own margin. 0.175 − 2 × 0.1016 = −0.0282, so the two mask openings run into each other and leave no mask web between the pads. The board's `solder_mask_min_width` is 0.08128 mm.
- The via is centred in the gap. Its 0.15 mm radius is larger than the 0.0875 mm half-gap, so the via copper overlaps each pad by 0.0625 mm (via in pad). The board's `(tenting (back yes))` means mask covers the via itself.
- Pads: places 1 and 2 are 0201 pads, 0.25 × 0.3 mm roundrect (ratio 0.25). C102 pad 1 is 0.55 × 0.55 mm.

## Finding them in KiCad (PCB editor)

1. Press Ctrl+F and type a reference, e.g. `C58`, then press Find. KiCad zooms to and selects the part. Try `C94` for place 2 and `C98` for place 3.
2. In the Appearance panel → Layers, switch on `B.Cu` and `B.Mask`. Switch the others off, or set `F.Cu` and the inner layers to dim. With "Inactive layers: Dim/Hide" set, choose `B.Cu` as the active layer (in AD this is like switching to Bottom Layer with single-layer mode).
3. To see the mask openings: B.Mask shows each pad's opening grown by the mask clearance. Board Setup → Board Stackup → Solder Mask/Paste shows the 0.1016 value (in AD, the Solder Mask Expansion rule).
4. To check a via position, hover over it and read X/Y in the status bar at the bottom. The numbers should match the table above.
