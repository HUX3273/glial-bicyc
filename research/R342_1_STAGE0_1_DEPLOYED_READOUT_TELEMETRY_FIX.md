# R342.1 — R341 Stage-0.1 Deployed-Readout Telemetry Parity

**Status:** Brain taskbook; diagnostics-only preflight.  
**Purpose:** correct the R341 per-class telemetry so it measures the actual primary H6 readout after LEBT activation.  
**No training authorization. No PGQ/QMC-GC algorithm change.**

## 0. Decision

R341 Stage 0 is otherwise accepted:
- implementation commit e254b015;
- 66/66 tests pass;
- 12/12 matched B0-H6WEIGHT baselines verified;
- config identity differs from frozen H6 base only by GLIA_H6_VARIANT;
- PGQ/QMC-GC birth and first-hop identity confirmed;
- no training was started.

However, the current telemetry in src/approach/pgq_state.py computes normalized official Mahalanobis scores for every stage. That is not the deployed primary H6 readout after LEBT activates. Fix this diagnostics mismatch before relying on Stage-1/2 per-class margins.

This taskbook does **not** authorize changing PGQ state transport, the QMC design, adapter, backbone, losses, optimizers, covariance state, or the primary readout.

## 1. Source-grounded readout contract

The frozen configuration FROZEN_H6_EFF in src/approach/glia61/config.py sets:
- GLIA_VAR=lebt;
- GLIA_LEBT_START_TASK=5;
- GLIA_EVAL_PRIMARY=official;
- GLIA_LEBT_SCOPE is not explicitly set, so src/approach/bicyc_lebt.py defaults it to full.

The actual primary evaluation branch is src/approach/bicyc_lebt.py::Appr.eval:
- if LEBT is inactive, or lebt_scope == "train", it returns the official superclass eval;
- otherwise it calls _evaluate_raw_gate and returns that as primary; official superclass eval is computed only as secondary history.

The active LEBT primary score in _evaluate_raw_gate is:
\[
d_c(z)=(z-\mu_c)^TQ_c(z-\mu_c),\qquad Q_c=\texttt{covs\_inverted}[c],
\]
\[
g_c=\operatorname{clip}(1-\beta\,\operatorname{minmax}(Ca_c),0.5,1.0),
\qquad \beta=\texttt{GLIA\_ASG\_PROT}\text{ (default }0.08\text{)},
\]
\[
s_c^{LEBT}(z)=-d_c(z)g_c.
\]
If GLIA_EVAL_HYBRID_EARLY_TASKS > 0, the first configured task classes are blended with the normalized Mahalanobis distance exactly as _evaluate_raw_gate does. Defaults are zero hybrid tasks and hybrid weight 1.0.

The current R341 telemetry always normalizes features and means and uses s_c=-d_c, without Ca gate. It is therefore:
- the primary official readout before LEBT onset;
- an official-normalized **counterfactual** after LEBT onset under scope full/readout;
- not the deployed primary H6 readout for active LEBT tasks.

The test loop in src/main_incremental.py calls eval(u, train_loader_copy) first and eval(u, test_loader[u]) second. The current second-call telemetry selection is correct; do not alter its split/call-count logic.

## 2. Required code change — diagnostics only

Implement a readout selector for telemetry, using the exact same branch conditions and score formulas as the existing primary eval:

1. Determine primary readout:
   - official branch if not appr.lebt_active or appr.lebt_scope == "train";
   - LEBT branch otherwise (scope full or readout).
2. Official branch:
   - retain current normalized-feature/normalized-mean Mahalanobis score using appr.covs_inverted;
   - score is negative squared Mahalanobis distance, exactly matching OfficialAppr.eval predictions.
3. LEBT branch:
   - use raw, unnormalized features and means;
   - compute distances with the exact existing covs_inverted;
   - clamp distances at zero as _evaluate_raw_gate does;
   - call the exact ca_protect_gate implementation or a numerically identical helper with appr.class_ca_states[:n_seen] and beta from GLIA_ASG_PROT (default 0.08);
   - score = -(distance * gate);
   - implement the optional early-task hybrid with exactly the same _n_early and weight logic as _evaluate_raw_gate.
4. Record explicit fields:
   - readout_kind: official_normalized_mahalanobis or lebt_raw_ca_gate (or lebt_raw_ca_hybrid);
   - lebt_active, lebt_scope;
   - beta, hybrid_tasks, hybrid_weight;
   - per-class count, correct count, mean/median true-class margin;
   - old-query all-prototype accuracy, old-query old-prototype accuracy, new-query all-prototype accuracy;
   - old-vs-new confusion.
5. If useful, preserve the official-normalized score after LEBT onset under a clearly separate official_counterfactual namespace. Never mix its margins or accuracy with the primary-readout fields.
6. Do not change the returned output of appr.eval, acc_tag, acc_taw, the canonical task matrix, or the actual H6 classifier.

Implementation preference:
- Keep the telemetry helper read-only and under torch.no_grad().
- Avoid importing bicyc_lebt from pgq_state.py at module import time because bicyc_lebt already imports pgq_state (circular import risk). Either pass a score callback from Appr, or duplicate the short ca_protect_gate formula locally and add a parity test against the canonical function.
- Do not refactor _evaluate_raw_gate unless the regression test proves bit-identical predictions and unchanged canonical accuracy. A telemetry-only duplicate is safer for this patch.

## 3. Required Stage-0.1 tests

Add focused tests; do not rerun the entire benchmark.

1. **Official branch parity:** with LEBT inactive, telemetry predictions and margins match the official normalized Mahalanobis calculation.
2. **LEBT raw+Ca parity:** with LEBT active and scope full, telemetry predictions exactly match _evaluate_raw_gate on a deterministic synthetic batch.
3. **Scope parity:** scope train selects official; scope readout selects LEBT raw+Ca, matching the existing eval condition.
4. **Hybrid parity:** nonzero early-task count and non-default weight reproduce the exact _evaluate_raw_gate blend.
5. **Margin correctness:** independently recompute true-class score minus maximum non-true score and match telemetry mean/median.
6. **No mutation:** telemetry leaves means, covs, covs_inverted, class_ca_states, model parameters/buffers, and all RNG states unchanged.
7. **Split selection:** the main_incremental test-loop order records only the second (test) call for each (stage, eval_task).
8. **Regression:** all existing 66 tests remain passing; canonical eval outputs are unchanged.

No GPU training, no smoke training, no 10ep/30ep/200ep.

## 4. R341 state-consistency check

The resolved Stage-0 config already establishes:
- N=10000, S=64, adaptation_strategy=full;
- shrink=0.0;
- use_cov_shrinkage=false;
- no other covariance hook enabled.

Thus the current PGQ cloud versus stored covariance discrepancy is only the 1e-8 I state floor. Do not add Bures reconditioning to the active R341 candidate. Log this as negligible and keep the candidate unchanged.

The Sobol design uses N=10000 (not a power of two) and full covariance whitening. Do not claim a theoretical QMC error rate. Stage 0's matched PGQ/QMC-GC control and three run-seed-derived designs remain the planned mechanism contrast; no extra QMC arm is authorized here.

## 5. Deliverables

On a clean branch based on current Executor HEAD:
- minimal diagnostics-only code diff;
- new test file or focused additions;
- test log and source hashes;
- a short Stage-0.1 report confirming exact primary-readout parity and no training;
- append one factual R342.1 entry to ITERATION_LOG.md.

Do not alter the R341 taskbook, experiment protocol, candidate registry, baseline registry, PGQ/QMC-GC state code, or canonical metric code.

## 6. Handoff boundary

After Stage 0.1 passes, stop and return the report to Brain. Brain will then decide whether to release the already-planned Stage-1 10ep matrix (PGQ/QMC-GC × P0/P3 × seeds 0/1/2). This taskbook itself does not authorize Stage 1.
