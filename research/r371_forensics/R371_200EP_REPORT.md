# R371 200ep × 3 seeds — final report

**Authorization.** User explicitly selected `R371 200ep×3`, overriding the registered Stage 1
failure. No algorithm change, no threshold tuning, no baseline rerun. Six runs completed rc=0
on exact candidate HEAD `91e770d405b23bce40eca71f30a82d5a5b7e99e3`. The two mistagged 14-second
seed0 attempts were archived as `*_MISTAG_ABORTED` and excluded.

## 1. Canonical results (paired B0-H6WEIGHT 200ep, same protocol/seed)

All metrics from complete `acc_tag` task×task matrices via `official_metrics.py`; B0 sources:
`runs/B0H6W_200ep_20261213` (P0) and `runs/ALIGNED200_P3_20261214` (P3).

| protocol | seed | A_last Δ | A_inc Δ | F_last Δ | terminal positive tasks |
|---|---:|---:|---:|---:|---:|
| P0 | 0 | −1.55 | −0.206 | −0.88 | 4/10 |
| P0 | 1 | −1.42 | −0.183 | −0.79 | 2/10 |
| P0 | 2 | −0.77 | −0.207 | −1.72 | 5/10 |
| P3 | 0 | −0.10 | −0.916 | −4.82 | 10/20 |
| P3 | 1 | +0.31 | −0.634 | −6.03 | 11/20 |
| P3 | 2 | −0.87 | −0.749 | −5.25 | 9/20 |

Mean ± std over three seeds:
- P0: `A_last −1.247 ± 0.418`, `A_inc −0.199 ± 0.014`, `F_last −1.130 ± 0.513`; coverage 4/2/5.
- P3: `A_last −0.220 ± 0.599`, `A_inc −0.767 ± 0.142`, `F_last −5.367 ± 0.613`; coverage 10/11/9.

**Verdict:** at the 200ep formal budget, R371 does **not** improve accuracy on either protocol.
P0 loses all three seeds on A_last and A_inc; P3 has mixed A_last but consistently loses A_inc.
F_last improves (especially P3), but this is a gap-compression pattern rather than a final-accuracy
gain. Coverage is far below the 70% registered gate on both protocols. The 10ep narrow P3
`F_last` gap (+0.06) did not translate into a 200ep benefit.

## 2. SGCP runtime diagnostics at 200ep

| run | records | conflict fraction | gate mean | plastic norm before → after |
|---|---:|---:|---:|---:|
| P0 s0 | 1,980 | 0.647 | 0.290 | 0.02522 → 0.02412 |
| P0 s1 | 1,980 | 0.661 | 0.290 | 0.02512 → 0.02382 |
| P0 s2 | 1,980 | 0.655 | 0.286 | 0.02513 → 0.02398 |
| P3 s0 | 5,940 | 0.619 | 0.247 | 0.02055 → 0.01928 |
| P3 s1 | 5,940 | 0.611 | 0.240 | 0.02059 → 0.01953 |
| P3 s2 | 5,940 | 0.622 | 0.246 | 0.02056 → 0.01923 |

KD norms unchanged; zero-norm fraction 0. The operator was strongly and consistently active,
but the stronger 200ep gate (0.24–0.29 vs 0.20–0.24 at 10ep) coincided with accuracy loss.

## 3. Artifacts

- Raw matrices, per-seed deltas, summaries, manifests, logs and SGCP diagnostics:
  `research/r371_forensics/outputs/` and server `runs/R371_SGCP200_{P0,P3}_s{0,1,2}/`,
  `r371_runs/logs/`.
- No further training launched; all jobs complete and GPU1/GPU2 released.
- Return to Brain with this formal-budget falsification of R371 as an accuracy candidate.
