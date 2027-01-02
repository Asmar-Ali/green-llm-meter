# Full run

50 questions, 5 versions, 3 runs. Each figure is the median of the runs. Energy and carbon are estimates (middle of the EcoLogits range); the Wh range is lowest to highest run. Router calls are included; judge calls are not. Correct means a score of 4 or more.

| Version | Wh per answer (range) | vs baseline | Wh per correct answer | gCO2e | Quality (1–5) | Correct | Input tokens | Output tokens | List price USD | Latency s |
|---|---|---|---|---|---|---|---|---|---|---|
| Baseline | 2.314 (2.267–2.338) | – | 2.314 | 0.918 | 4.94 | 100% | 2478 | 518 | 0.02027 | 5.6 |
| Routing | 1.244 (1.195–1.273) | -46% | 1.244 | 0.493 | 4.98 | 100% | 3230 | 543 | 0.01082 | 5.0 |
| Trimming | 2.008 (2.007–2.017) | -13% | 2.092 | 0.797 | 4.80 | 96% | 1375 | 449 | 0.01448 | 5.1 |
| Cache | 2.215 (2.165–2.263) | -4% | 2.215 | 0.879 | 4.96 | 100% | 2314 | 496 | 0.01917 | 5.5 |
| Short answers | 0.839 (0.820–0.874) | -64% | 0.856 | 0.337 | 4.94 | 100% | 2491 | 184 | 0.01364 | 2.8 |

## Against the baseline, question by question

| Version | Quality better | same | worse | Mean quality change | Median energy change |
|---|---|---|---|---|---|
| Routing | 3 | 43 | 4 | -0.01 | -64% |
| Trimming | 2 | 46 | 2 | -0.14 | -13% |
| Cache | 2 | 47 | 1 | +0.01 | +1% |
| Short answers | 1 | 44 | 5 | -0.03 | -62% |

## Checks

- Router: 81 of 150 routing answers to questions labelled easy were judged easy (all runs).
- Cache: 9 hits (0 false) with 30 paraphrases asked.
- Answers cut off by the token cap: none.
- Answers refused: none.
- Answers without a readable judge score: 1.
