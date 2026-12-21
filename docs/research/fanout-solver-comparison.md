# Fan-out count model: solver comparison (2026-12-20)

Measurement only; no tool code was changed. Scripts and raw results: `scripts/fanout-solver-comparison/`.

## Question

Does another MIP solver shorten the fan-out solver's low-priority solves on the RK3568 + DDR3 core board?

## Set-up

- Data: version G of the board (board branch `probe/rk3568-tools` at 2828f2e, tools `integration/fanout-tools` at 0234f6a). The runs used a `git archive` snapshot of 0234f6a.
- Machine limits: every run through `core/heavy` (4 logical processors, low priority), one at a time, each after a check that no other python or KiCad process was busy.
- Solvers:
  - a: HiGHS 1.2.0, the one bundled with scipy 1.13.1, called through `scipy.optimize.milp` exactly as the tool does.
  - b: HiGHS 1.16.1 (highspy), default settings, threads 4, seed 1.
  - c: CP-SAT (ortools 9.15), 4 workers. Its 55,679 continuous flow variables became integers; with all variables integer HiGHS still proves the same optimum (264 s, 114 nodes), so the model is equivalent here.
- Models:
  - 1: G's level-3 strict count (`solve_014`): 303,956 variables (248,277 integer), 98,448 rows, 1,357,204 non-zeros. Optimum 371 = 251 low-priority balls + 120 fixed high-priority terms. Rebuilt from the dump and compared: identical arrays; MPS round trip identical.
  - 2: model 1 with the ground layer L5 allowed as one more signal layer for the low-priority balls: non-zeros x 1.014. A timing model only: the plan's reserves, corridors and lanes were not redone for L5 and no high-priority ball uses it, so it says nothing about what L5 would get out.
  - 3: G's whole low-priority cost model (`least`, `solve_041`; in G it is not solved, the 2 x 2 squares replace it): 292,873 variables, 95,797 rows, 1,311,763 non-zeros (0.97 x model 1).
- Run labels: `e<experiment>_<solver><run>`, for example `e2_b1` = experiment 2, HiGHS 1.16, first run.

## Results

Model 1 (all 251 balls out, proven):

| run | solver | first solution | all out | proof | presolve | nodes | peak MB |
|---|---|---|---|---|---|---|---|
| e1_a1 | HiGHS 1.2.0 | 116.1 s | 116.1 s | 116.5 s | 17.8 s | 1 | 1195 |
| e1_a2 | HiGHS 1.2.0 | 113.1 s | 113.1 s | 113.5 s | 18.0 s | 1 | 1181 |
| e1_b1 | HiGHS 1.16.1 | 49.2 s (198 out) | 149.0 s | 149.5 s | 47.5 s | 1 | 1589 |
| e1_b2 | HiGHS 1.16.1 | 45.7 s (198 out) | 141.5 s | 142.1 s | 44.0 s | 1 | 1600 |
| e1_c1 | CP-SAT, limit 449 s | 30.8 s (35 out) | never (229 at 445 s) | none | about 30 s | 7.0 M branches | 2033 |

CP-SAT's limit was 3 x the slower HiGHS's proof time. Its bound stayed at 329 balls. It was dropped from experiments 2 and 3.

Model 2 (L5 allowed):

| run | solver | first solution | all out | proof | presolve | peak MB |
|---|---|---|---|---|---|---|
| e2_a1 | HiGHS 1.2.0 | 151.0 s | 151.0 s | 151.4 s | 17.3 s | 1326 |
| e2_a2 | HiGHS 1.2.0 | 151.0 s | 151.0 s | 151.4 s | 17.2 s | 1324 |
| e2_b1 | HiGHS 1.16.1 | 50.4 s (218) | 1064.0 s | 1064.5 s | 51.8 s | 1703 |
| e2_b2 | HiGHS 1.16.1 | 51.5 s (218) | 1074.9 s | 1075.5 s | 52.9 s | 1730 |

Model 3 (limit 1800 s, one run each): neither proves optimality, both end at 28235 against a bound of 28234.

| run | solver | first solution | best | bound reached | nodes | peak MB |
|---|---|---|---|---|---|---|
| e3_a1 | HiGHS 1.2.0 | 360.5 s | 28235 at 360.5 s | 28234 at 377 s | 1912 | 1585 |
| e3_b1 | HiGHS 1.16.1 | 1340.6 s (28488, then 28236) | 28235 at 1801.7 s | 28234 at 661 s | 1530 | 3761 |

`results/e3_table.md` prints the raw objective under the balls-out column headings; read experiment 3 from this table or the JSON files.

## Where the time goes

- Both HiGHS versions solve the count models at the root (1 node). The LP bound is at the optimum after about 21 s (1.2); the rest is the search for a feasible all-out solution.
- HiGHS 1.16 on model 1: its presolve probes about 25,000 binaries and takes 44-48 s against 18 s, and the presolved model is no smaller (about 45,000 rows x 132,000 columns in both). After presolve the two take about the same time.
- HiGHS 1.16 on model 2: at 151 s it has 249 balls, then restarts the root (`0.9% inactive integer columns, restarting`). The first LP after the restart runs from 160 s to 1021 s (about 295,000 iterations; the first root LP took about 11,000 iterations in 6 s). 40 s later it has 251. Both runs behave the same. The cause of the slow LP was not investigated (a degenerate stall is a guess); other seeds and settings were not tried.
- CP-SAT: its relaxation is far weaker on this model (bound 329 against 251).

## Findings

1. No solver in the test beats the HiGHS 1.2.0 the tool already uses, on any of the three models. Nothing is gained by a switch.
2. One low-priority count solve takes about 2 minutes. Version G's assign step took 8078 s over 47 solves, so the run time is in the number of solves, not in one solve.
3. One more layer raises the count solve's time by 32 % with HiGHS 1.2.0 (115 s to 151 s).
4. scipy 1.13's `milp` warns `Unrecognized options detected: {'random_seed', 'mip_abs_gap', 'threads'}`: the tool's seed, thread count and absolute gap never reach HiGHS. No effect on the count models (integral objective, solved at node 1); the effect on other solve classes was not checked.
5. The tool has an `engine = "highspy"` hook (`planning/fanout/highs.py`), used only for the placing model's count and `one_more`; the `low` and `least` classes would need a small change to use it. CP-SAT has no hook.

## Not kept in the repo

The model files (`model1..3.mps`, `.pkl`, about 190 MB) and the code snapshot stay in the scratch folder `temp\pcb-scratch\solver-exp\` on the work machine; `rebuild.py` and `mps_io.py` rebuild them from version G's dump.
