# MT41K256M16TW-107:P, 96-ball FBGA (TW): package numbers and ball coordinates

Source: Micron "4Gb: x4, x8, x16 DDR3L SDRAM", file 4Gb_DDR3L.pdf, Micron doc 09005aef85af8fa8, Rev. P 5/17 EN. Copy from the TI E2E forum (not the Micron site). Page numbers are PDF page numbers; they equal the printed page numbers on these pages.

## Package numbers

| Item | Value | Page | Dimension label on the drawing | Notes |
|---|---|---|---|---|
| Package | 96-ball FBGA, x16, marking TW = 8 x 14 mm, Rev. P | p.27 (Figure 13); options table p.1 | "Figure 13: 96-Ball FBGA - x16 (TW)"; options row "96-ball (8mm x 14mm) Rev. P" with marking TW | HA (Figure 11, p.25) is 9 x 14 mm; LY (Figure 12, p.26) is 7.5 x 13.5 mm. Not used here. |
| Body width, X | 8 +/-0.1 mm | p.27 | "8 ±0.1" (bottom dimension) | |
| Body length, Y | 14 +/-0.1 mm | p.27 | "14 ±0.1" (left dimension) | |
| Ball pitch, X | 0.8 mm (typical) | p.27 | "0.8 TYP" (bottom, between column 9 and column 8) | |
| Ball pitch, Y | 0.8 mm (typical) | p.27 | "0.8 TYP" (left, between row R and row T) | |
| Array span, X | 6.4 mm centre to centre (column 1 to column 9) | p.27 | "6.4 CTR" | |
| Array span, Y | 12 mm centre to centre (row A to row T) | p.27 | "12 CTR" | |
| Ball diameter | Ø0.47 mm, post-reflow | p.27 | "96X Ø0.47" with note "Dimensions apply to solder balls post-reflow on Ø0.42 SMD ball pads." | No pre-reflow diameter given. |
| Ball pad | Ø0.42 mm, SMD (solder-mask defined) | p.27 | "...on Ø0.42 SMD ball pads." | Only pad information on the drawing; no recommended land pattern is printed on p.27. |
| Package height | 1.1 +/-0.1 mm | p.27 | "1.1 ±0.1" (side view) | Arrow runs from the seating plane to the top of the body (read from a zoomed render). |
| Ball height | 0.34 +/-0.05 mm | p.27 | "0.34 ±0.05" (side view) | Arrow runs from the underside of the substrate to the seating plane (read from render). |
| Seating plane | profile 0.12 to datum A | p.27 | "0.12 A" in a profile-of-surface frame; "Seating plane"; datum "A" | |
| Substrate thickness (not labelled) | 0.155 mm, no tolerance printed | p.27 | "0.155" (side view, top left) | Arrows span the thin strip under the body; reading is an inference. |
| Overmold width | 1.8 mm centre to centre | p.27 | "1.8 CTR" with "Nonconductive overmold" | Spans the ball-free gap between the two ball groups in the side view. |
| Array offset from package centre | none printed | p.27 | none; dashed centre lines pass through the middle of the array | Taken as 0, 0 (array centred). |
| Column 3 to column 7 spacing | 3.2 mm centre to centre | p.17 (ball map), p.27 | none printed | Derived: columns 4, 5, 6 are empty, so 4 x 0.8 mm. |
| A1 corner | Top-left in the top view (Figure 7 orientation) | p.17, p.27 | "Ball A1 ID (covered by SR)" in the ball-side view (top right); "Ball A1 ID" circle at top left of the top view | SR = solder resist. |
| Units; solder alloy | millimetres; Pb-free SAC302 (96.8% Sn, 3% Ag, 0.2% Cu) | p.27 | Notes 1 and 2 | |
| Crosshair marks | 5 balls: column 9 row A, column 9 row R, column 9 row T, column 8 row T, column 1 row T | p.27 | crosshair symbols; no legend printed | Not interpreted. The ball map gives these balls as A9 VSS, R9 VDD, T9 VSS, T8 A8, T1 VSS. |

## Ball coordinates

Origin: centre of the package body, which is also the centre of the ball array (see the offset row above).
Frame: top view of Figure 7 (p.17). Column 1 is at the left, row A is at the top, x runs right, y runs up, in mm.
Figure 13 (p.27) is the ball-side view, so its column labels run 9 8 7 3 2 1 from left to right. Do not read coordinates from it.

- x = (c - 5) x 0.8, where c is the column number (1, 2, 3, 7, 8, 9).
- y = (8.5 - r) x 0.8, where r is the row index: A=1, B=2, C=3, D=4, E=5, F=6, G=7, H=8, J=9, K=10, L=11, M=12, N=13, P=14, R=15, T=16.

Checks: x runs from -3.2 to +3.2 (6.4 mm span, matches "6.4 CTR"). y runs from +6.0 to -6.0 (12 mm span, matches "12 CTR"). A1 = (-3.2, +6.0).
For KiCad, whose Y axis points down, use y_kicad = -y.

```csv
ball,x_mm,y_mm
A1,-3.2,6.0
A2,-2.4,6.0
A3,-1.6,6.0
A7,1.6,6.0
A8,2.4,6.0
A9,3.2,6.0
B1,-3.2,5.2
B2,-2.4,5.2
B3,-1.6,5.2
B7,1.6,5.2
B8,2.4,5.2
B9,3.2,5.2
C1,-3.2,4.4
C2,-2.4,4.4
C3,-1.6,4.4
C7,1.6,4.4
C8,2.4,4.4
C9,3.2,4.4
D1,-3.2,3.6
D2,-2.4,3.6
D3,-1.6,3.6
D7,1.6,3.6
D8,2.4,3.6
D9,3.2,3.6
E1,-3.2,2.8
E2,-2.4,2.8
E3,-1.6,2.8
E7,1.6,2.8
E8,2.4,2.8
E9,3.2,2.8
F1,-3.2,2.0
F2,-2.4,2.0
F3,-1.6,2.0
F7,1.6,2.0
F8,2.4,2.0
F9,3.2,2.0
G1,-3.2,1.2
G2,-2.4,1.2
G3,-1.6,1.2
G7,1.6,1.2
G8,2.4,1.2
G9,3.2,1.2
H1,-3.2,0.4
H2,-2.4,0.4
H3,-1.6,0.4
H7,1.6,0.4
H8,2.4,0.4
H9,3.2,0.4
J1,-3.2,-0.4
J2,-2.4,-0.4
J3,-1.6,-0.4
J7,1.6,-0.4
J8,2.4,-0.4
J9,3.2,-0.4
K1,-3.2,-1.2
K2,-2.4,-1.2
K3,-1.6,-1.2
K7,1.6,-1.2
K8,2.4,-1.2
K9,3.2,-1.2
L1,-3.2,-2.0
L2,-2.4,-2.0
L3,-1.6,-2.0
L7,1.6,-2.0
L8,2.4,-2.0
L9,3.2,-2.0
M1,-3.2,-2.8
M2,-2.4,-2.8
M3,-1.6,-2.8
M7,1.6,-2.8
M8,2.4,-2.8
M9,3.2,-2.8
N1,-3.2,-3.6
N2,-2.4,-3.6
N3,-1.6,-3.6
N7,1.6,-3.6
N8,2.4,-3.6
N9,3.2,-3.6
P1,-3.2,-4.4
P2,-2.4,-4.4
P3,-1.6,-4.4
P7,1.6,-4.4
P8,2.4,-4.4
P9,3.2,-4.4
R1,-3.2,-5.2
R2,-2.4,-5.2
R3,-1.6,-5.2
R7,1.6,-5.2
R8,2.4,-5.2
R9,3.2,-5.2
T1,-3.2,-6.0
T2,-2.4,-6.0
T3,-1.6,-6.0
T7,1.6,-6.0
T8,2.4,-6.0
T9,3.2,-6.0
```
