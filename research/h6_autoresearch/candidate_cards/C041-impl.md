# C041 — Cross-Prototype Angular Separation (XPAS)

## Scientific Hypothesis
Canonical `acc_tag` is a task-agnostic argmax over ALL seen classes using L2-normalized
Mahalanobis distance to stored prototype means and correlation precision matrices
(`OfficialAppr.eval`, enforced by `patch_eval_official`). Task-local CE is computed only
over the current task's `local_C` classes with a fresh linear head and never penalizes
new-task features for becoming angularly close to old prototypes. Consequently, new-task
tag accuracy lags B0 even with zero forgetting (C015 newest-task deltas `-2.0` on P0 t9,
`-2.6` on P3 t19) while multiple mid-chain tasks pass by only `0.2–0.4pp`. XPAS adds a
bounded, temperature-normalized cross-set log-mean-exp angular potential between current
batch features and current-frame transported old prototype means, reducing cross-task
prototype crowding without touching LEBT routing, QMC state transport, or APG operators.

## Difference from C040 and Historical Failures
- C040 scaled APG `blend` (effective lever `0.25*blend ≈ 0.025` inside `P`) and never
  touched backbone training losses or prototype targets; its newest-task deficits stayed
  `-2.0`/`-2.8` and P3 `d_F_last` margin narrowed `+0.74 → +0.41`.
- C031/C040 were global scalar strength gates on APG routing; C034 projected APG plastic
  gradients onto a transport half-space; C027 changed cycle gradient graphs. XPAS instead
  adds an independent smooth potential on normalized features against stored prototype
  means (no gradient projection, no routing-weight change, no scalar dose schedule).
- C035/C036 edited `_evaluate_raw_gate`, which `patch_eval_official` bypasses for
  `lebt_active` stages (bit-identical matrices to C015 at both budgets). C041 does not
  touch readout code at all; it changes what backbone features are learned.

## Mathematical Mechanism
Let `u_i = normalize(z_i)` and `m_c = normalize(A_g(mu_c))` (detached, `A_g` = current
`ctl.wrap(adapter, "A")` or `adapter` when `P_A` absent). With fixed `tau=0.1`,
`lambda_x=0.5`:

`L_xpas = (1/B) Σ_i tau * (logsumexp_c(u_i^T m_c / tau) - log n_old) ∈ [-1, 1]`.

`∂L_xpas/∂s_{ic} = p_{ic}/(B tau)` where `p_{i,:} = softmax(s_i/tau)`, hence
`Σ_c ∂(B L_xpas)/∂s_{ic} = 1` independent of `n_old` (protocol-generic budget invariant),
and softmax mass focuses on the most confusable old prototypes. Total loss returned is
`total_parent + lambda_x * L_xpas`; `kd_parent` unchanged. Gradient flows only into
backbone features (`proto_cur` is detached; `A_g(mu_c)` computed under `no_grad`).

## Changed Files
- `src/approach/h6_invariant_ops.py` (config fields)
- `src/approach/glia61/config.py` (enable in H6-AR only)
- `src/approach/bicyc_lebt_apg.py` (`compute_xpas_potential`, `distill_bidirectional`
  override, task-summary telemetry via `_apg_emit`)
- `research/h6_autoresearch/variants/C041/` (four research files)
- `research/h6_autoresearch/candidate_cards/C041-impl.md`
- `tests/test_h6_c041_xpas.py`

## Falsifiable Predictions and Gate Plan (Controller-scheduled)
- 10ep seed0 P0/P3 (`v3_strict`): target coverage `>= 8/10` (P0) and `>= 16/20` (P3) with
  all six signed deltas strictly > 0. Falsified by any coverage shortfall or non-positive
  delta.
- Mechanism telemetry: `c041_xpas_summary` records per task in `apg_s<seed>.jsonl` with
  `xpas_task_active > 0`, non-zero `unit_grad_norm_mean`, and `mean_max_cos` declining
  relative to C015 while newest-task terminal delta improves. Falsified if active with no
  latest-task gain and worsened `F_last`.
- Long-horizon (if promoted): 30ep seed0 and 200ep seeds [0,1] must keep P0 `F_last > 0`
  and >=80% coverage on both protocols.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Task-local CE leaves new-task features unpenalized for angular crowding with old prototypes in the task-agnostic normalized-Mahalanobis readout; a temperature-normalized cross-set log-mean-exp angular repulsion against current-frame old prototype means reduces cross-task confusion and improves per-task terminal coverage.", "falsifier": "XPAS activations and nonzero feature gradients occur while 10ep P0 coverage <8/10 or P3 coverage <16/20, or mean max cosine to old prototypes decreases but newest-task terminal deltas do not improve and F_last margin worsens.", "activation_counts": ["apg", "pgq"], "effect_counters": {}} -->

## Engineering Verification Record

- Worktree `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/worktrees/evolve_C041_01_ec750c39_g1`,
  detached at base `8d02c33f52c9a61e3924dad9af0e6237fdbb2c82`. Diff vs base includes
  `src/approach/bicyc_lebt_apg.py`, `src/approach/glia61/config.py`,
  `src/approach/h6_invariant_ops.py` plus the candidate card, four research files and tests.
- Local AST parse OK for all changed Python files; JSON schema keys validated for
  `scientific_fields.json`. No forbidden guard patterns added to `src/approach`.
- Server CPU (jittor_env python, `CUDA_VISIBLE_DEVICES=''`), round 1 in fresh
  `/tmp/h6_c041_ec750c39_g1_c041_r1`: base `8d02c33f` archive + 9 payload files,
  0 SHA256 mismatches, AST OK, new suite 11 tests → 9 OK / 2 ERROR caused by a test
  fixture calling with `adapter=None` (defensive `mapper is None` guard added in
  `bicyc_lebt_apg.py` and fixtures switched to real `torch.nn.Linear` adapter).
- Round 2 in fresh `/tmp/h6_c041_ec750c39_g1_c041_r2` (exact independent snapshot, 0 SHA
  mismatches): new suite **11/11 OK** (`test_h6_c041_xpas`), regression set of all other
  test modules except the two pre-existing-broken base modules
  (`test_h6_autoresearch_reliability.py`, `test_h6_ar_foundation.py`) → **153/153 OK**.
- Base snapshot check (8d02c33f full `unittest discover`): 186 tests with 14 failures +
  1 error **pre-existing at base** in those two harness/foundation test modules; C041
  adds no new failures on the previously passing 153-module regression set.
- Logs and manifests: `D:/Desktop/H6 generalization/_evidence_evolve_C041_01_ec750c39/server_test_C041_g1_r1.json`,
  `server_test_C041_g1_r2.json`; remote temp dirs removed after tests.
- No formal GPU training was launched by the Worker. Canonical 10ep/30ep/200ep formal
  experiments, Gate verdicts and Evidence archiving are Controller-side only.
