# Candidate C110

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `independent sibling hypothesis: objective fidelity of H6's new-task learning obj`  gate_policy: `v3_strict`
- parent: `C074` (C110)  parent_sha: `3e2b536147e6`
- branch: `ar/C110-10ep`  candidate_code_sha: `6389063a75e360162c69e0bb32b3248bd0ca0dcd`
- hypothesis: H6-AR's new-task objective is not faithful to the class-conditional geometry of the deployed Gaussian readout: the task-local linear-head cross-entropy on the APG-routed view has a feature gradient in the row span of the local head (rank <= local_C: 10 on P0, 5 on P3), so it shapes at most local_C directions of the 64-D raw tensor per batch, while the readout consumes L2-normalised full 64-D raw features and per-class Gaussians; the KD anchor only constrains pointwise old-model responses and the global label-blind anti-collapse term is saturated above beta=1. A label-aware, scale-free, full-rank class-conditional angular Fisher objective on the raw readout view (within-class angular compactness plus between-class mean angular separation) supplies the missing new-task learning signal protocol-invariantly and should improve new-class prototype quality and reduce overlap with stored old classes without touching the load-bearing KD anchor, transport, APG operator or readout.
- created_utc: None  updated_utc: 2026-12-29T06:36:30Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `6389063a75e3` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `6389063a75e3` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: -7.7681
- deltas: `{"P0": {"d_A_inc": -1.399404761904762, "d_A_last": -1.4500000000000028, "d_F_last": -5.52}, "P3": {"d_A_inc": -3.159298639183312, "d_A_last": -2.0, "d_F_last": -33.08}}`
- coverage: `{"P0": "3/10", "P3": "4/20"}`
- vector: `{"P0.d_A_inc": -1.399404761904762, "P0.d_A_last": -1.4500000000000028, "P0.d_F_last": -5.52, "P3.d_A_inc": -3.159298639183312, "P3.d_A_last": -2.0, "P3.d_F_last": -33.08}`

## Failure reason
10ep screening gate failed: P0.d_A_inc not > 0 (-1.3994); P0.d_A_last not > 0 (-1.4500); P0.d_F_last not > 0 (-5.5200); P3.d_A_inc not > 0 (-3.1593); P3.d_A_last not > 0 (-2.0000)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `6389063a75e3` | keep_or_complete | -7.7681 | ALGORITHM_GATE_FAILED | native Executor candidate |

