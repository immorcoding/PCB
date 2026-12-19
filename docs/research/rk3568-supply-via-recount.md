# Supply / ground vias per ball under the RK3568: official boards vs version F, and what the fan-out tool controls

2026-12-19. Read only: no repo file changed, no KiCad, no solver. Scripts and outputs in this folder (`scripts/`,
`out/`, `dl/` = the two HDG PDFs taken out of git for reading). Ball names only; no reference-board coordinates here.

## Part 1 — sources and method

**Files.** The original 12-04 measurement (`research/rk3568-official-fanout-measured@41fbc7c`,
`docs/research/rk3568-soc-fanout-official-vs-ours.md`) committed only its scripts; its `data/` (JSON exports) did not
survive in any temp folder. The same exports do survive, made with byte-identical `dump.py` / `norm.py` (diffed
against the research branch): `.claude/worktrees/rk3568-tools/rk3568_ddr3_core/out/stage4j/compare/data/lp4x_n.json`
and `evb1_n.json` (2026-12-07; `file` = `../decap2/official/lp4x.brd` / `evb1.brd`, i.e. the two Allegro boards
`rk3568_minsys/refs/official/.../RK3568_Template_LP4XD200P132SD6_43x28_1600MHz_V10_20210201.brd` and
`refs/evb1/RK_EVB1_RK3568_DDR4P216SD6_V10_20200908GXL.brd` on the archive branch `integration-rk3568`, imported once
by KiCad's Allegro importer and dumped to JSON). Format: SoC-centre frame (x east, y south, ball (r, c) at
((c−13.5)·0.65, (r−13.5)·0.65)), layers renamed L1..L6 (TOP/GND1/POWER/S1/GND2/BOTTOM), rigid fit residual
0.0002 / 0.00008 mm; balls with board net names, vias (net, pad, drill), track segments, parts, zones.
**Check that the data is the same as the wiki's:** my "ground balls that reach an in-field via along L1 within
0.55 mm without passing another pad" = LP4X 170, EVB1 174, exactly the wiki's `SoC实测 2b`.

Ours: `rk3568-tools` worktree `rk3568_ddr3_core/core/fan_geom.json` (U1 vias with role, tracks) + `fan_assign.json`
(ball nets, planned vias, ties, `planes`, `shared`, `fill`) = version F (products commit 9709cef).

**Method** (`scripts/vias.py`, built on the research branch's `graph.py`): L1 copper graph per net (track ends joined
within 0.004 mm, T-joins, pad radius 0.15, via radius w/2). Ball classes from our `fan_assign.json` (same chip):
the five large supplies = our [[plane]] nets, GND, "small" = our 41 `track` balls (18 nets). For every ball:
(i) "direct" = shortest L1 path from pad centre to each via centre that passes no other ball's pad;
(ii) "any" = shortest L1 path that may pass through other pads. Field = |x|,|y| ≤ 9.1; ring = up to one pitch
outside (≤ 9.75). **Stacked duplicates:** EVB1 has 3 pairs of coincident VCC_DDR vias (same net, centres
< 0.001 mm apart, both 0.4/0.2, L1–L6); counted once (15 via objects → 12 vias). LP4X has none.

**Definitions of "its own via"** (all paths on L1 only):
- **D1 bone**: the ball has a via within 0.55 mm whose path passes no other ball's pad (other balls may use the same
  via). This is the original study's "直接狗骨".
- **D2 distinct**: maximum matching ball → via over D1 edges: how many balls can each be credited a *different* via.
  This is the strict reading of "每球一个过孔". (D2' same with 0.75 mm.)
- **D3 exclusive**: the ball has a via that no other ball reaches without passing a pad (a private dog-bone).
- **D4 any**: some via within 1.0 mm along L1, through other pads allowed.

## Part 1 — table

vias = field + ring (one pitch outside). "vias by balls ≤0.55" = how many vias are reached (D1) by 0/1/2/3/4 balls.
"no via" = balls with no D1 path at all, their D4 path length and the pad they pass.

| board | supply (board's net names) | balls | vias | D1 | D2 (D2') | D3 | D4 | vias by balls ≤0.55 (0/1/2/3/4) | balls with >1 via ≤0.55 | balls without a via ≤0.55 |
|---|---|---|---|---|---|---|---|---|---|---|
| LP4X | VDD_CPU | 10 | 10+0 | 10 | 9 (9) | 1 | 10 | 0/1/3/3/3 | 8 | 0 |
| LP4X | VDD_LOGIC | 10 | 10+0 | 10 | 10 | 1 | 10 | 0/1/9/0/0 | 8 | 0 |
| LP4X | VDD_GPU | 5 | 5+0 | 5 | 5 | 0 | 5 | 0/0/4/1/0 | 3 | 0 |
| LP4X | VDD_NPU | 5 | 5+0 | 5 | 5 | 1 | 5 | 0/1/2/2/0 | 4 | 0 |
| LP4X | VCC_DDR (VCC_DDR 8 balls + VCC0V6_DDR 6) | 14 | 17+0 (11+6) | 14 | 13 | 6 | 14 | 1/10/6/0/0 | 5 | 0 |
| LP4X | GND | 209 | 179+19 | 173 (field only 170) | 141 (154) | 40 | 192 | 40/71/52/21/14 | 79 | 36; 6 with no direct via at all |
| LP4X | 41 small (18 nets) | 41 | 40+0 | 37 | 37 (38) | 31 | 38 | 3/32/5 | 5 | P10 2.14, U9 1.11, W19 1.11, V21 0.65 |
| EVB1 | VDD_CPU | 10 | 10+0 | 10 | 9 (9) | 1 | 10 | 0/1/3/3/3 | 8 | 0 |
| EVB1 | VDD_LOGIC | 10 | 10+0 | 10 | 10 | 1 | 10 | 0/1/9/0/0 | 8 | 0 |
| EVB1 | VDD_GPU | 5 | 5+0 | 5 | 5 | 0 | 5 | 0/0/4/1/0 | 3 | 0 |
| EVB1 | VDD_NPU | 5 | 5+0 | 5 | 5 | 1 | 5 | 0/1/2/2/0 | 4 | 0 |
| EVB1 | VCC_DDR | 14 | **12**+0 (15 objects, 3 stacked duplicates) | 14 | 12 | 4 | 14 | 0/4/6/1/1 | 6 | 0 |
| EVB1 | GND (GND 208 + TVSS 1) | 209 | 188+18 | 180 (field only 174) | 154 (163) | 50 | 194 | 30/77/58/27/14 | 100 | 29; 7 with no direct via at all |
| EVB1 | 41 small (36 nets) | 41 | 40+0 | 37 | 37 (38) | 31 | 38 | 3/32/5 | 5 | P10 1.38, U9 1.11, W19 1.11, V21 0.65 |
| ours F | VDD_CPU | 10 | 9+0 (4 assigned + 5 fill) | 9 | 8 (9) | 0 | 9 | 1/0/4/1/3 | 7 | **M17**: no direct via; 1.38 mm through L17's pad |
| ours F | VDD_LOGIC | 10 | 7+0 (no fill) | 10 | 7 | 1 | 10 | 0/1/6/0/0 | 3 | 0 |
| ours F | VDD_GPU | 5 | 4+0 (no fill) | 5 | 4 | 1 | 5 | 0/1/3/0/0 | 2 | 0 |
| ours F | VDD_NPU | 5 | 4+0 (2 + 2 fill) | 5 | 4 | 0 | 5 | 0/0/2/2/0 | 3 | 0 |
| ours F | VCC_DDR | 14 | 12+0 (7 + 5 fill) | 13 | 10 (12) | 1 | 14 | 2/1/8/0/1 | 6 | H9: nearest via 0.73 (bent bone to a position via) |
| ours F | GND | 209 | 173+8 (136 + 45 fill) | 174 | 143 (161) | 41 | 192 | 21/72/57/20/11 | 75 | 35; 9 with no direct via at all |
| ours F | 41 small | 41 | 44+0 (4 more_vias of parts) | 41 | 41 | 40 | 41 | 0/43/1 | 4 | 0 |

**Stub shapes.** Official large supplies: every D1 path is one straight 45° half-diagonal, 0.459–0.460 mm (EVB1
VCC_DDR 0.45–0.47 at three slightly off-grid vias); no orthogonal stub, no stub longer than the half-diagonal.
Ours the same 0.4596, except J15 (VDD_CPU) and H9 (VCC_DDR): 0.727 mm bent bones to a via on a ball-less position.

**Via groups, large supplies** (each {…} is one via and the balls whose D1 path reaches it, mm):
- LP4X and EVB1 identical for the four core supplies:
  - VDD_CPU {K15 K16 L15 L16} {K16 K17 L16 L17} {K17 K18 L17 L18} {J15 K15 K16} {L16 L17 M17} {L17 L18 M17} {K16 K17} {K17 K18} {K18 L18} {K18} — all 0.46. J15 and L15 reach one via each and K15 reaches only those two, hence D2 = 9.
  - VDD_LOGIC {L12 M12} {M12 N13} {N13 P13} {N16 P16} {P13 R12} {P16 R16} {R12 T12} {R12 T12} {R16 T16} {T16}.
  - VDD_GPU {T13 U12 U13} {R13 T13} {T13 U13} {U11 U12} {U12 U13}.
  - VDD_NPU {N19 P18 P19} {N19 P19 P20} {M19 N19} {M19 N19} {P20}.
- VCC_DDR LP4X: {H14 H15} {H9 J9}×2 {J11, K10 1.38} {J14, J12 1.38} {J9, L9 1.38}×2 {K10 L10} {L10 M10} {L9 M9}, singles H11 H12 H14 H9 J12 M10, plus 1 VCC_DDR via no ball reaches on L1.
- VCC_DDR EVB1 (deduplicated): {H11 0.46, J11 0.47, H9 1.34, J9 1.34} {J11 K10 0.46, H9 J9 1.38} {L9 L10 M9 M10} {K10 L9 L10} {H12 J12} {H14 J14} {H9 J9} {J9 K10}, singles H15 J12 J9 L9.
- Ours F: VDD_CPU {K15 K16 L15 L16 fill} {K16 K17 L16 L17} {K17 K18 L17 L18 fill} {J15 K15 K16 fill} {K16 K17 fill; J15 2.30} {K15 L15} {K17 K18} {L15 L16 fill} {J15 0.73}; VDD_LOGIC {L12 M12} {N13 P13} {N16 P16} {P16 R16} {R12 T12} {R16 T16} {L12}; VDD_GPU {R13 T13} {T13 U13} {U11 U12} {U13}; VDD_NPU {N19 P18 P19} {N19 P19 P20 fill} {M19 N19} {M19 N19 fill}; VCC_DDR {K10 0.65, H11 H9 J11 J9 0.92} {H11 H12 J11 J12} {J9 K10 fill, L9 L10 1.38} {H12 J12 fill, H14 1.38} {H14 H15 fill} {H14 J14} {J11 J12 fill} {J11 K10 fill} {L10 M10} {L9 M9} {H9 0.73} {J14}.
- Ours F in the product's own terms (`fan_assign.json`): balls with an assigned dog-bone / tied (no assigned via) — VDD_CPU 6 / 4 (K15 K16 L18 M17; shared L16+L17, K17+K18), VDD_LOGIC 8 / 2 (M12 P13; shared R12+T12, N16+P16, R16+T16), VDD_GPU 4 / 1 (U12; shared R13+T13), VDD_NPU 4 / 1 (P20; shared M19+N19, P18+P19), VCC_DDR 9 / 5 (H15 J9 J11 L9 L10; H11+H12+J12 on one via), GND 161 / 48. After the fill every tied large-supply ball except VDD_CPU M17 has a 0.46 half-diagonal to some via (D1).

**Via sizes.** Official: every supply and ground via in and around the field 0.4 / 0.2 mm (the HDG's 0.5 × 0.3 power
via is not used inside the field). Ours: 0.3 / 0.15.

**Does the wiki sentence hold?** "大电源每球一个过孔；小电源 41 个球 40 个过孔。两块板相同。"
- Four core supplies: holds as a **count** (vias = balls on both boards) and as **D1** (every ball has a 0.46
  half-diagonal to a via). It does **not** hold as "each ball its own via": the vias sit on the lattice and serve
  2–4 balls each (D3 0–1 per net); as distinct assignment (D2) VDD_CPU is 9 / 10 on both boards.
- VCC_DDR: LP4X 17 vias for 14 balls (two nets in LPDDR4X mode: VCC_DDR 8 balls / 11 vias, VCC0V6_DDR 6 / 6), D2 13;
  **EVB1 12 distinct vias for 14 balls** (15 only if the 3 stacked duplicates count), D2 12. So "两块板相同" is wrong
  for VCC_DDR, and "每球一个" fails on EVB1 by count once duplicates are merged.
- Small: 41 balls / 40 vias holds on both boards (the four two-ball vias: V10+V11, R20+R21, U20+U21, R9+U9 with U9 on a
  1.11 mm track; V17+V18 share two vias).

**HDG wording** (V1.2, read from the PDFs on `integration-rk3568:rk3568_minsys/refs/`). Wiki records: VDD_CPU /
VDD_LOGIC / VDD_GPU / VDD_NPU / VCC_DDR "每球一个过孔，顶层以“井”字交叉连接" (`HDG p.164/166/168/170/172`), GND
"每 1.5 个球至少 1 个过孔，尽量每球一个" (`HDG p.175`). Original text: EN "each ball requires a via, they are in a
"井" shape on the top layer, cross-connected, and the recommended line width is 10mil" (PDF p.183/185/187/189/191 =
footer 164–172); CN "每个Ball需要对应一个过孔，并且顶层走“井”字形，交叉连接，建议走线线宽10mil" (CN PDF p.147, 149,
150, 152, 153). "需要 / requires" — not "必须", not "建议"; "建议" applies to the 10 mil width only. GND: EN "ensure
that every 1.5 ball correspond to a vias at least, and try to match a via to each ball" (footer 175); CN "至少保证每1.5个
ball需要对应一个过孔，尽量每个Ball对应一个过孔" (CN p.155), and the thermal section (EN footer 224, CN p.192) repeats
it as "建议尽量保证每个ball都有对应一个地过孔，至少保证每1.5个ball对应一个过孔". **Nothing in either version says
whether several balls may share one via**; the figures (3-21 … 3-33) were not read. The vendor's own two boards
implement "每个Ball对应一个过孔" as a 45° lattice where the via count equals the ball count and each via is joined to
2–4 balls.

## Part 2 — what the tool offers (code at `integ-merge` 2563e53, `Tools/KiCadDesignTools/planning/fanout/`)

### 1. Keys that decide sharing or going without a via

| key | scope | allows / forbids | default | RK3568 (core/fan.toml) |
|---|---|---|---|---|
| `[share] mode / balls / max` (data.py:168-171, defaults :977) | global; only plane balls of **no** [[plane]] entry (data.py:529-535 "[share] does not apply to these nets") | never: one via per ball (hard, model.py:6880 share = 1); auto: a second pass with `balls` per via only if something is left; always | auto, 2, no cap | `never` (fan.toml:77-79) — no effect on U1: every U1 plane ball is in an entry; acts on the DRAMs' plane balls |
| [[plane]] `ratio` (data.py:532; parsed :2142-2145; floor in `need_vias` :1199-1208) | per entry | vias of each net ≥ ceil(balls/ratio): soft gain in the placing model (model.py:1855-1858), then hard floor at min(want, what the placing model reached) in the main model (model.py:2012, 2960-2963); shortfall listed, not refused | 1.0 — **but with `[caps] more_vias = true` an entry without `ratio` has no floor at all** (data.py:2560-2561 `B.no_floor`; doc data.py:388-392) | not written in either entry |
| [[plane]] `per_via` (data.py:534; model.py:996-998) | per entry | at most N balls' dog-bones (and more-bones) on one via: hard in the model; the same number limits the lattice's ball-to-neighbour's-via half-diagonals and links (geometry.py:2024, 3166-3168, 3593, 3806) and the check's per_via fault (check.py:1084-1087; fill vias exempt) | 1 | 4 for GND and for the five supplies (fan.toml:102, 121 "K146: only the geometry and the check") |
| [[plane]] `reach` (data.py:536; model.py:1012-1048) | per entry | 0: every ball its own dog-bone; 1–2: a ball may have no dog-bone if tied on L1 within N steps to a ball with one | 0 | 1 / 1 |
| [[plane]] `mesh` (data.py:541-553) | per entry | after the assignment, L1 joins (lattice = 45° half-diagonals ball↔site); a half-diagonal to a neighbour's via counts as that ball's dog-bone within per_via | false | "lattice" both |
| [[plane]] `link` (data.py:557) | per entry | thin straight joins of pieces; a ball-to-via link counts in per_via | false | true both |
| [[plane]] `thin` (data.py:554) | per entry | widths for lattice pieces | [] | GND [0.127, 0.1016]; supplies false |
| [[plane]] `fill` (data.py:565-580; fill.py:15-42) | per entry | after everything, empty sites of the net take a via where it fits (balls without own via first, fill.py:29); never a per_via/ratio fault | false | true both |
| `[cost] share` (data.py:173), `tied` (:178), `plane_via` (:188), `tie_gain` (:196); defaults data.py:791-793 | global | price per extra ball on a via (50), per ball without dog-bone (20), per plane via (None = off), per tie (0) | 50 / 20 / None / 0 | 50 (default) / 20 / **30** / 0.2 |
| `[caps] more_vias` (data.py:382-392; model.py:986-992) | global | a part's via beyond the balls' own (a ball's "more dog-bone", counts in per_via); **side effect: removes the via floor of every [[plane]] entry without `ratio`** | false | true (fan.toml:421) |
| `[caps] per_via`, `per_via_free`, `[cost] cap_share` (data.py:285, 305, 424) | global, by role | capacitor pads per via, not balls | {rail 1, ground 2} | {2, 3}, {1, 3}, 100 |
| [[track]] `join` (data.py:681, 700-707) | per entry (small supplies) | "ball": two neighbours on one via; "via"/true: a track to the other's via; false: own via each ("a via per ball (never shared)", :662) | false | V17+V18 "ball", V10+V11 "ball", R9+U9 "via" |

### 2. Per-net "own via, never shared" vs "sharing up to N"

Entries are per net, so it can be written:

```toml
[[bga.U1.plane]]              # GND: sharing allowed
nets = ["GND"]
per_via = 4
reach = 1
ratio = 1.5                   # optional floor; without it (and more_vias on) there is none
[[bga.U1.plane]]              # the five large supplies: one via per ball
nets = ["VCC_DDR", "VDD_CPU", "VDD_LOGIC", "VDD_GPU", "VDD_NPU"]
ratio = 1                     # must be written while [caps] more_vias = true (data.py:2560-2561)
per_via = 1                   # hard in the model (model.py:996-998)
reach = 0                     # every ball its own dog-bone
```

What stops this from being the official picture: `per_via` is one number for both the model and the lattice/check.
per_via = 1 forbids the lattice's half-diagonal from a ball to a neighbour's via (geometry.py:2024, 3593, 3806) and
the check would fault a via that two balls' copper reaches (check.py:1086) — the official boards join every supply
via to 2–4 balls. That is why fan.toml set per_via = 4 (K146) and relied on the default ratio 1 to keep the count.
There is no key that says "each ball its own assigned via, but the lattice may still join neighbours' vias".
Also neither floor is absolute: reach = 0 only binds the balls the placing model covered, and the ratio floor is
min(want, what the placing model reached) (model.py:2012).

**Why version F has fewer vias than balls on the large supplies.** The supply entry never had a `ratio` key; its
1:1 came from the default ratio 1.0. Version F (`c5dc52e`, 2026-12-18) turned on `[caps] more_vias = true`; since
tool commit `d77bcf3` (2026-12-16, issue 252) that puts every plane entry without `ratio` into `B.no_floor`, so
`need_vias` returns 0 for all six nets (product `planes.*.need` = 0). The commit message meant this only for GND
("GND without ratio (252, K349)"). With no floor the costs decide: a ball on its own via costs plane_via 30, a tied
ball costs tied 20, a second ball on a via costs share 50 more. So the solver drops large-supply vias down to what
reach = 1 coverage needs (VDD_CPU 4, VDD_LOGIC 7, VDD_GPU 4, VDD_NPU 2, VCC_DDR 7) and shares where no tie fits;
per_via = 4 allows the sharing and `[share] never` does not apply. The fill then adds VCC_DDR +5, VDD_CPU +5,
VDD_NPU +2, VDD_GPU 0, VDD_LOGIC 0 (12 / 9 / 4 / 7 / 4).

**Was it ever enforced?** Products before F (`fan_assign.json` history on `probe/rk3568-tools`): a7bbbef … 57e26b7
(2026-12-04 … 2026-12-11, version E): all five supplies need = vias = balls, per_via histogram all 1, tied 0. How:
- adb96d2 (12-04): supplies in no entry → `[share] never` → hard one via per ball;
- 58ff59d (12-04): supply entry with per_via 1 (default), ratio 1 (default), reach 1 → still hard (no sharing, floor = balls);
- f601798 (12-07): per_via = 4 (K146) → sharing allowed in the model; 1:1 kept by the ratio-1 floor plus share cost
  (soft as a per-ball rule, but it held through version E);
- c5dc52e (12-18, version F): floor dropped through more_vias → 1:1 lost.
The fan.toml comments at lines 12-13, 78 and 114-122 ("one via per ball, never shared", "the model keeps one via per
ball (ratio 1)") are stale since c5dc52e.

### 3. What a reader is told today

- `fan_assign.json` `planes[net]` (product.py:700-720): balls, need, vias, short, ratio (balls per via), every (the
  entry's ratio: shows **1.0 even when the floor is off**), per_via_max, reach, boned, tied [balls], none, per_via
  histogram, rings; plus `shared` (two or more balls on one via), `ties`, `more_vias`, `fill.nets[net]`.
- `fan_assign.txt` (product.py:1794-1813), e.g. VDD_CPU: "平面网络 VDD_CPU（每 1 球至少 1 孔，一孔至多 4 球…）：球 10，要过孔
  >= 0，有 4，比例 2.5 球 / 孔", "靠连线的球 4：K15 K16 L18 M17", the 共用位 list, and "过孔数（不设下限，[caps]
  more_vias）：分配 4…补孔后 9；手册每 1.5 球 1 孔：7". The header's "每 1 球至少 1 孔" contradicts "要过孔 >= 0"; the
  handbook line uses the GND rule (`HDG_RATIO = 1.5`, product.py:137) for the supplies, so 9 ≥ 7 reads as fine.
- `fan_geom.txt`: fill per net (VDD_CPU 4 → 9) and lattice pieces.
- The fan-out check: `ratio` fault only below need (0), `per_via` only above 4, `no_via` only beyond reach → **no
  finding**. `review/stage4o/supply_table.md` gives vias before / after fill per net, no "balls without own via" column.
- So a careful reader can see the shortfall (ratio 2.5, tied list, shared list, 9 < 10), but nothing flags it, and
  two lines (the header's "每 1 球至少 1 孔" and the 1.5 handbook comparison) point the other way.

## Not determined

- Whether the original 12-04 JSON files were these exact files: they did not survive; these are the same scripts on
  the same boards, and the ground count 170 / 174 matches the wiki exactly.
- Whether EVB1's three stacked VCC_DDR via pairs are in the Allegro file or come from the importer (no KiCad run).
- The HDG figures 3-21 … 3-33 (images) were not read; the text says nothing about sharing.
- Coverage depends on the graph: a track that crosses a pad without ending in it is not treated as passing it (same
  as the original script).
- Which single VDD_CPU ball on the official boards is "the one without a distinct via" is a matter of choice
  (J15, K15 or L15); only the count 9 is fixed.
