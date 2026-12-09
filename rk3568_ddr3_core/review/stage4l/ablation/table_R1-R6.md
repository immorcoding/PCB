# abl1: fan-out ablation R1-R6 (worktree agent-a3666d355e2b0c958, 8a75d72; data t204/var/r2.toml -> var/full.toml; variants by mkvar.py)

R1 and R2 ran in batch 1 (all.log). That batch was stopped during R3 because the system was low on memory: a fourth heavy job, another agent's full regress, was running. R3-R6 ran again on the coordinator's request (all2.log). No t204 run equals any variant, so nothing was reused.

Deviation (accepted by the coordinator): "no lanes" in R1 and R2 is `small_first = "must"`. With the key removed the data does not load: "track ['V17', 'V18']: thin, must belong to the small supplies' level".

| | R1 all off | R2 +ring_out | R3 +lanes | R4 +neck_by ball | R5 R4+pair | R6 R4+weight |
|---|---|---|---|---|---|---|
| real balls | 118/119 (R22 lost) | 119 | 119 | 119 | 119 | 119 |
| pairs as pairs | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| placeholders | 245/253 (P25 Y22 AA11 AA20 AB20 AC20 AD17 AD20) | 245 (P24 P25 Y22 AA11 AA20 AB20 AC20 AD20) | 252 (AA11) | 253 | 253 | 253 |
| parts / 0603 | 54, 3/5 | 54, 3/5 | 53, 4/5 | 56, 4/5 | 56, 3/5 | 55, 4/5 |
| unplaced | C37 C42 C59 C63 C75 C91 C100 C102 R8 | C37 C42 C56 C61 C74 C75 C91 C102 R8 | C42 C65 C67 C75 C91 C95 C99 C100 C102 R8 | C37 C65 C92 C95 C100 C102 R8 | C30 C42 C65 C91 C95 C100 C102 | C36 C42 C65 C91 C95 C100 C102 R8 |
| placing model (after lanes) -> back-off | 55 -> 54 | 55 -> 54 | 54 -> 53 | 57 -> 56 | 56 -> 56 | 57 -> 55 |
| gave way to (culprit) | U19 (C91) | U19 (C91) | U19 (C65) | U19 (C65) | none (AA11, AA25 rounds, no culprit) | M15 (C36) x2, U19 (C64) |
| placing-model bound (all hit their time limit, none proven) | 63 | 63 | 63 | 57 | 59 | 62 |
| ground vias serving 1 / 2 parts | 54/0 | 54/0 | 53/0 | 56/0 | 48/4 | 55/0 |
| ways out per via, DDR/CPU/GPU/LOGIC/NPU | .600/.75/.614/.75/.75 | .75/.75/.614/.75/.75 | .75/.75/.614/.75/.75 | .75/.75/.614/.369/.75 | .600/.75/.614/.369/.75 | .600/.75/.614/.369/.75 |
| ways out per ball | n/a | n/a | n/a | 0.75 x5 | 0.75 x5 | 0.75 x5 |
| must at class width | 97.2 % (V19 0.09) | 97.4 % (V19 0.09) | 100 % | 100 % | 100 % | 100 % |
| U1 self-check | 0 | 0 | 0 | 0 | 0 | 0 |
| closest pair with an 0603 | C45-C46 .224 | C46-C67 .250 | C45-C46 .224 | C45-C46 .224 | C45-C46 .255 | C37-C46 .250 |
| minutes (assign / geometry) | 19.2 (18.8/0.4) | 25.3 (24.9/0.4) | 19.8 (19.5/0.3) | 13.2 (12.9/0.3) | 14.3 (14.0/0.3) | 16.4 (16.1/0.3) |
| parts phase s (placing model) | 330 (210) | 530 (236) | 339 (224) | 216 (144) | 277 (164) | 240 (141) |
| small level / lanes + check s | 3 | 5 | 18 + 24 | 12 + 11 | 12 + 11 | 12 + 10 |
| placeholders s; U2 s; U3 s | 11; 181 (time limit); 20 | 27; 181 (time limit); 51 | 14; 151; 32 | 6; 164; 33 | 12; 165; 33 | 7; 152; 31 |
| neck guard ("round 0 ... s") | 876 | 1200 | 936 | 541 | 603 | 748 |

Rows the same in every run: GND vias on U1 178 (>= 178). The real-ball levels proved their bound. The placeholders' count was optimal, but their via/layer solve stopped at its time limit. U2 and U3 were optimal, except U2 in R1 and R2, which stopped at its time limit (181 s).

Not readable from the products:
- Ways out per ball: only written with neck_by = "ball".
- Per-phase times do not add up to the assign total. The neck guard's seconds look like elapsed time at its round. The time waiting in the heavy queue is not logged (abl2 was running at the same time).
- The 1 / 2-part ground-via counts with pair off are counted from the placed parts' ground sites. On t204/r2c this count matches the report (42 / 6).
- R5's placing-model step returned status 1 (time limit), while the same step ended at once in the other runs.
- R1 and R2 have no lanes stage, so their "placing model" figure is the only count before back-off.
