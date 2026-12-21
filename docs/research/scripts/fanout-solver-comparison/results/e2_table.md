| run | solver | status | out | bound | first solution s | first all-out s | proof s | presolve s | root ends s | nodes | peak MB | read+build s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e2_a1 | scipy-highs | 0 | 251.0 | 251.0 | 151.0 | 151.0 | 151.41 | 17.25 | 151.0 | 1 | 1325.5 | 3.03 |
| e2_a2 | scipy-highs | 0 | 251.0 | 251.0 | 151.0 | 151.0 | 151.41 | 17.19 | 151.0 | 1 | 1323.5 | 3.01 |
| e2_b1 | highspy | HighsModelStatus.kOptimal | 251.0 | 251.0 | 50.4 | 1064.0 | 1064.47 | 51.81 | 1064.0 | 1 | 1703.3 | 1.53 |
| e2_b2 | highspy | HighsModelStatus.kOptimal | 251.0 | 251.0 | 51.5 | 1074.9 | 1075.5 | 52.94 | 1074.9 | 1 | 1730.2 | 1.51 |

curves (solver seconds: balls out of 251)

- e2_a1: 151.0: 251.0
- e2_a2: 151.0: 251.0
- e2_b1: 50.4: 218.0, 151.4: 249.0, 1064.0: 251.0
- e2_b2: 51.5: 218.0, 155.0: 249.0, 1074.9: 251.0
