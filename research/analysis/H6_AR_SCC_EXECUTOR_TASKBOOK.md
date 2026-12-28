# C101 — H6-AR-SCC Executor Taskbook

## 0. Identity and scope

- Brain candidate: **C101 — Symmetric Conflict-Component Removal (SCC)**.
- Branch: `candidate/H6-AR-SymmetricConflict`.
- Controller-facing variant: `H6-AR-SCC`.
- Base: H6-AR / C074 foundation at `fc93a035577de87e73ad7814a860ec5af2c2dfea`.
- Code snapshot at handoff: helper `h6_symmetric_conflict.py` blob `8ffcdeea25b053296a604a36c21beb97cd3676ee`; APG `bicyc_apg.py` blob `f94bf74588e805d15cd6617971e6953b62d01db7`; test `test_h6_symmetric_conflict.py` blob `4978c6ec3cd1c9ea9e93fc5b87a8365b55d2fad6`.
- The branch contains 10 commits ahead of the base and 0 behind at handoff.
- Design: `research/analysis/H6_AR_SCC_BRAIN_DESIGN.md`.
- Scope: Stage 0 CPU validation, then **10ep seed0 P0/P3 only**.
- No 30ep or 200ep without a separate Brain decision.
- Do not interrupt or rewrite the live Controller, C097, or unrelated queued work.
- Keep Executor infrastructure including `executor/h6-infrastructure-v1@b54ff770`.

## 1. Evidence that motivates C101

C099/C100 report: `evidence/PARETO-C099-C100-10ep` @ `521baf11`.

All results below are 10ep seed0 vs B0-H6WEIGHT, not Official-B0.

C099 H6-AR-PARETO:
- P0: d_A_inc +0.1960 / d_A_last +1.54 / d_F_last +1.95 / coverage 6/10.
- P3: +0.9119 / +1.91 / +0.34 / coverage 15/20.
- Conflict incidence 98.4% P0 / 95.1% P3; mean cosine -0.0580 / -0.0441.
- Mean Pareto alpha_CE 0.365 P0 versus 0.701 P3.
- P3 t10/t14/t19 own-task train-end accuracy improved, but t13 post-boundary relative erosion worsened (-4.8 to -7.2pp); P0 own-task acquisition was broadly weaker (mean I -0.780pp), and coverage fell to 6/10.

C100 W² anchor is closed: P3 all three canonical deltas negative and coverage 8/20.

Interpretation: CE/KD conflict is real, but C099's minimum-norm convex combination changes relative CE/KD weights according to their norm ratio. Despite mild conflict angles, it yielded strongly different alpha distributions in P0/P3. C101 removes only the opposing components symmetrically and does not introduce an alpha or reweight the objectives.

## 2. Exact implementation

For actual routed shared-feature gradients `g_c` and `g_k`, if dot >= 0 preserve the original sum.

If dot < 0:
```python
g_c_perp = g_c - dot(g_c, g_k) / ||g_k||^2 * g_k
g_k_perp = g_k - dot(g_c, g_k) / ||g_c||^2 * g_c
g_s = g_c_perp + g_k_perp
g_new = g_s * ||g_c + g_k|| / ||g_s||
```

The correction removes each gradient's component opposing the other. Each removed norm fraction equals `abs(cosine)`; no relative-norm-derived convex mixture coefficient exists. Near-antiparallel/degenerate, zero, and non-conflicting cases fail closed to the original sum.

Only the shared feature tensor is changed with the correction:
`incoming - g_c - g_k + g_new`.
Auxiliary feature gradients (e.g. AC), classifier parameter gradients, distiller/adapter parameter gradients, global clipping, optimizer and all H6 mechanisms remain untouched.

## 3. Changed files

- `src/approach/h6_symmetric_conflict.py`: symmetric projection, norm restoration, degeneracy fallback and scalar telemetry.
- `src/approach/bicyc_apg.py`: opt-in routed feature-gradient hook and per-batch `h6_symmetric_conflict` events.
- `src/approach/h6_invariant_ops.py`: default-false `use_symmetric_conflict_merge`.
- `src/approach/glia61/config.py`: independent `H6-AR-SCC` config clone; original H6-AR unchanged.
- `src/approach/pgq_state.py`: QMC-GC mode identity.
- `tests/test_h6_symmetric_conflict.py`: algebra, symmetry, common descent, degenerate fallback, hook isolation and config identity.

## 4. Stage 0 — mandatory CPU validation

Run on the exact branch HEAD recorded at handoff:

```bash
python -m unittest discover -s tests -p 'test_h6_symmetric_conflict.py' -v
python -m unittest discover -s tests -p 'test_h6_ar_foundation.py' -v
python -m unittest discover -s tests -p 'test_*.py'
```

Also run a minimal production-path autograd integration test or CPU/mock train step proving:
1. The captured CE/KD gradients are the actual routed gradients at the same shared feature tensor.
2. On active batches, both post-merge dot products are positive.
3. `scc_ce_removed_ratio` and `scc_kd_removed_ratio` each equal `abs(scc_cos)` within floating-point tolerance.
4. `scc_norm_ratio` is approximately 1.
5. AC/auxiliary feature gradients are preserved.
6. classifier, distiller and adapter parameter gradients are bit-identical to the unmodified path.
7. Non-conflict and degenerate paths preserve the original sum.
8. Hook handles are removed after every batch and no hook accumulates.
9. All emitted telemetry is finite and labelled with correct task/epoch/batch.

Do not start GPU runs until Stage 0 passes.

## 5. Stage 1 — 10ep seed0 P0/P3

Only after Stage 0 passes:

```bash
python tools/autoresearch/h6_verify.py --stage 10ep --variant H6-AR-SCC
```

Run P0 and P3 at seed0 only. Preserve full task matrices, exact code/config/runtime identity, source manifest, diag JSONL and SHA-256 checks.

Strict gate:
- P0 and P3 all three canonical signed deltas strictly positive.
- P0 terminal task coverage >=8/10.
- P3 terminal task coverage >=16/20.
- Any failure stops the candidate. No tuning, no 30ep/200ep.

## 6. Required analysis

Compare C101 against both C099 and C096 (C096 is the fixed MRAA control; same B0-H6WEIGHT diagnostic reference).

Report:
- Canonical A_last, A_inc, F_last and coverage for P0/P3.
- Full taskwise I/R/D matrices.
- Own-task `epoch_end.train_acc` curves for every task.
- P0 weak tasks t1/t5/t8/t9 and P3 t5/t8/t10/t13/t14/t19.
- Per-batch conflict rate, cosine distribution, CE/KD norms, removed norm ratios, projected/merged norms, norm ratio and post-merge dot products.
- Verify removal ratios equal `abs(cosine)`; contrast with C099's alpha_CE distribution.
- Specifically test whether P0 acquisition recovers relative to C099 without losing C099's P3 t10/t14/t19 improvements; test whether P3 t13 post-boundary erosion is less severe than C099's -7.2pp.
- Do not equate training accuracy with diagonal evaluation accuracy; report both.

Interpretation rule:
- If P0 still loses acquisition despite small symmetric projection, the conflict-removal hypothesis is insufficient.
- If P3 late-task acquisition falls back to C096 while P0 recovers, the C099 benefit depended on objective reweighting; do not tune a coefficient.
- If taskwise changes are inconsistent with telemetry, treat the mechanism as unvalidated.

## 7. Baseline identity boundary

Current inspected `h6_verify.py` / `b0_10ep.json` use B0-H6WEIGHT, not Official-B0. Runs against that reference are diagnostic screening only. Do not relabel them Official-B0 or claim formal promotion. If Controller has independently corrected the baseline, record exact protocol/budget/seed-matched Official-B0 identity and SHA before formal gating.

## 8. Stop policy

- Any Stage 0 failure: no GPU.
- Any 10ep P0/P3 metric or coverage failure: close C101.
- No coefficient tuning or in-place rescue.
- No 30ep/200ep without explicit Brain authorization.
