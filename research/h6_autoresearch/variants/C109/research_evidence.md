# C109 (H6-AR-SCC) — Research Evidence

## 1. Manual target identity (verified read-only)

- Source branch: `candidate/H6-AR-SymmetricConflict` (fetched read-only into
  `refs/remotes/origin/candidate/H6-AR-SymmetricConflict`).
- Source commit: `57dd9d829f077b90cc83b89af66510c5b863b66c` (11 commits ahead of
  `fc93a035577de87e73ad7814a860ec5af2c2dfea`; 0 behind).
- Ported blobs (verified with `git hash-object` == `git rev-parse 57dd9d82:<path>`):
  - `src/approach/h6_symmetric_conflict.py` → `8ffcdeea25b053296a604a36c21beb97cd3676ee`
  - `src/approach/bicyc_apg.py` → `f94bf74588e805d15cd6617971e6953b62d01db7`
  - `tests/test_h6_symmetric_conflict.py` base blob → `4978c6ec…` (adapted config test).
- Manual branch docs (read-only, NOT copied into this worktree because
  `research/analysis/` is outside the Worker mutable scope):
  `research/analysis/H6_AR_SCC_BRAIN_DESIGN.md`,
  `research/analysis/H6_AR_SCC_EXECUTOR_TASKBOOK.md`.
- Base tree check: `git diff fc93a035 1981cd9b -- src/approach tests` is empty, so the
  manual branch source files apply to the task base `1981cd9b` without source conflict.

## 2. Task and failure context (raw observations)

- Task `candidate_C109_01_cbe0d948`, kind `candidate`, dual-variant bundle
  `variant_candidates=[C109, C110]`, base `1981cd9b34d5489f92705acefa54ce5f01f13887`
  (C074 `3e2b5361` + harness sync), generation 1.
- `task.failure_context`: auto candidate **C101 (PVQ readout, sha 08d06ee8)** failed
  200ep coverage (P0 6/10 seed0, 6/10 seed1; P3 9/20, 10/20) with positive aggregate
  deltas. This is a **different algorithm** from the manual C101 SCC (strict manual
  target rule) and is NOT used as evidence about SCC.
- Parent C074 reference: 10ep P0 +1.99/+0.767/+1.74 cov 8/10; P3 +1.78/+0.924/+0.68
  cov 16/20; 30ep fail (P0 d_F_last -0.23 cov 7/10; P3 cov 14/20); 200ep fail
  (P0 A_last -0.16 cov 6/10; P3 F_last +5.19 cov 9-10/20, late-task acquisition collapse).

## 3. Historical mechanism evidence used (snapshot `ms_ffe9c2808b7bf9c0`)

- C099 (ParetoFeature, auto sha 6a7d402f) 10ep seed0: P0 +1.540/+0.196/+1.950 cov 6/10;
  P3 +1.910/+0.912/+0.340 cov 15/20; telemetry `pareto_active` max 1.0,
  `pareto_norm_ratio` ~1, `pareto_cos` mean +0.049 (P0) / +0.063 (P3), `pareto_alpha_ce`
  0.701 / 0.965. (The manual requirement text quotes different α_CE P0 0.365 and mean
  conflict cosine −0.058/−0.044 from its own analysis; the discrepancy is recorded
  honestly: both indicate a norm-ratio-dependent mixture coefficient and protocol
  dependence, which SCC removes by construction.)
- C100 (MSKD, sha dba21753) 10ep: P3 collapsed (-1.450/-0.661/-2.250, cov 8/20); the
  paired anchor is load-bearing.
- C065 (FGC, sha a2b55c39) 10ep: per-sample PCGrad-style projection of the routed
  stability gradient away from acquisition kept six positive deltas
  (P0 +1.30/+0.4555/+1.53; P3 +1.60/+0.927/+0.35) but coverage 6/10 and 13/20 → failed.
- C034 (TCP-APG) 10ep: per-sample half-space projection failed coverage (7/10, 13/20).
- C096 (fixed-unit MRAA control) 10ep: P0 +1.86/+0.756/+1.75 cov 8/10; P3 +1.58/+0.941/+0.59
  cov 15/20; C094/C095 MRAA family 15/20 P3.
- C099/C100 do-not-repeat: "Do not re-submit C099's Pareto CE/KD feature-gradient merge
  without a materially new mechanism" — SCC is a materially different operator
  (symmetric orthogonal projection of both objectives + norm restoration, no convex
  coefficient), supplied and mandated by the user's manual research request, and must
  be implemented/evaluated before any fallback clause is considered.

## 4. Source-level facts

- `bicyc_apg.Appr.train_backbone` (base 1981cd9b lines 917–978): `features =
  self.model(images)`; `features_cls, features_kd, probe_cls, probe_kd, handles =
  self._route_features(features, t, P_np)`; `cls_loss, logits = criterion(features_cls,
  targets)`; `total_loss, kd_loss = self.distill_bidirectional(t=..., base_loss=cls_loss,
  features=features_kd, ...)`; AC on `features_cls`; `total_loss.backward()`; handles
  removed in `finally`.
- `bicyc_lebt._distill_routed`: the only KD term carrying backbone gradient is
  `L_new2old = F.mse_loss(D_g(z_new), z_old)` with `z_old = self.old_model(images)`
  under `no_grad`; `L_old2new`, cycles, pair (pair_preserve=False), TCTC, engram do not
  reach the backbone.
- `bicyc_apg._route_features` (plastic mode): `features_cls = route_gradient(features, P,
  probe_cls)` (custom autograd multiplies incoming grad by `P.T`), `features_kd =
  features.view_as(features)` (identity backward). Thus `autograd.grad(cls_loss,
  features)` is the routed CE feature gradient `P^T ∂CE/∂(P z)`, and
  `autograd.grad(kd_loss, features)` is the identity-path KD feature gradient.
- `H6InvariantConfig` is a dataclass; new field appended last preserves layout.
- `pgq_state.validate_quadrature_config` requires a variant registered in
  `VARIANT_TO_MODE` and `GLIA_H6_RUN_SEED` set; `run_h6_reset.py` sets that env only for
  the variant allowlist tuple, which is why `"H6-AR-SCC"` was added there.

## 5. Mechanism dedup check (7-field comparison)

| Field | C099 Pareto | C065 FGC | C034 TCP-APG | **C109 SCC (manual target)** |
| --- | --- | --- | --- | --- |
| failure_source | CE/KD directional conflict | per-sample KD-vs-acquisition conflict | routed plastic vs transport half-space | same CE/KD conflict premise, but C099's failure is attributed to norm-ratio reweighting |
| core_hypothesis | min-norm convex combination | one-sided per-sample PCGrad | one-sided plastic projection | symmetric removal of both opposing components, no convex coefficient |
| intervened mechanism | feature hook + `h6_pareto_feature` | per-sample feature gradient | APG routed plastic gradient | feature hook + `h6_symmetric_conflict` |
| key math | `a g_c + (1-a) g_k`, norm restored | `g_k - proj_{g_ce} g_k` | `g_c - proj_{g_k} g_c` | `g_c^⊥ + g_k^⊥`, norm restored; removed ratio = |cos| |
| expected path | common descent at fixed norm | protect acquisition from KD | protect transport direction | preserve both objectives' non-conflicting parts and magnitude balance |
| falsifier | 10ep coverage | 10ep coverage | 10ep coverage | 10ep strict gate; active but any delta ≤0 or coverage miss |
| verification_result | failed 10ep coverage | failed 10ep coverage | failed 10ep coverage | pending Controller |

## 6. Engineering verification (this round)

- Local AST: all changed Python files parse (no bytecode written).
- Local unit test: `test_h6_symmetric_conflict.py` 11/11 OK (0.36s).
- Server CPU isolated verification (fresh exact dir `/tmp/h6_c109task_c109_r1`,
  base `1981cd9b` via git archive + 7-file payload overlay):
  - payload SHA256: 7 files, 0 mismatches; remote AST rc=0.
  - new tests: `test_h6_symmetric_conflict` 11/11 OK, rc=0 (0.062s).
  - related regression (17 modules incl. `test_h6_ar_foundation`): 115 tests,
    114 pass + 1 pre-existing failure `test_variant_registered_and_equal_to_clean_foundation`
    (H6-AR stack differs from clean QMC-GC-C003 foundation on the evolved base; not
    caused by this change), rc=1.
  - remote dir removed (rc=0); evidence saved at `_evidence_C109/server_test_C109_r1.json`.

## 7. Missing / limitations

- No formal GPU result yet (Controller-owned).
- The manual text's baseline-identity remark (B0-H6WEIGHT vs Official-B0) is not
  resolved here; formal gate uses the live Controller reference.
- Auto C099 telemetry (`pareto_cos` positive mean) differs from the manual text's
  negative conflict cosine; both are recorded, and the SCC operator is evaluated on its
  own `h6_symmetric_conflict` telemetry (`scc_cos`, active fraction) rather than on
  either prior estimate.
