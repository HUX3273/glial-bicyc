# CYCLE-02 structural-operator wiring plan (R165 blocker — awaiting Brain authorization)

## Problem (measured, not inferred)

At the same commit `5a89cd9` and seed 0, C002/C003/C004 produce the identical
`acc_tag_sha256 = cdca45e2b5f3ddb27a2d` and identical metrics 19.330/31.212/7.970,
despite distinct `run_config_hash` values. Whole-tree `grep` confirms why: the training
path calls only `task_gates`, `effective_lambda_bi`, `adaptive_old_k`, and
`shrink_covs` (telemetry-only, result discarded). `spectral_masks`, `angular_scc`,
`bi_isometry_loss`, `calibrated_logits`, `fuse_logits` have **no call site**.
C002/C003/C004 are therefore C001 plus inert objects; their 30ep/200ep would be
invalid compute. Auto-promotion was withheld; the 10ep x3 screens are being allowed
to finish purely as the evidence of this.

## Key discovery: the required discriminative basis ALREADY EXISTS in the tree

`src/approach/lebt_controller.py::fisher_discriminative_basis(means, covs, ...)`
(line 51) implements exactly the regularised between-class scatter operator that
C002/C003 ask for (`S_w`, `S_b`, whitened Fisher eigenbasis). It is currently used
only under the ECAF switch (`self.ecaf`, line 501 / 780), not under `h6_variant`.
`build()` at line 747 computes the *unsupervised* `U_old = eigh(Sig_n)` that feeds
all downstream masks `P_A/P_D/M_A/M_D`. Replacing that `U_old` with the Fisher basis
when `spectral_basis_mode != "raw_svd"` is the minimal, real wiring for C002/C003 —
no new operator, no new parameter group.

## Proposed surgical wiring (NOT applied; awaiting authorization)

1. **C002/C003 — spectral basis.** In `lebt_controller.build()`, after line 748,
   if `appr._h6_hooks.cfg.spectral_basis_mode == "class_centered_sb"`, call the
   existing `fisher_discriminative_basis(appr.means[:n_old], appr.covs_raw[:n_old])`
   and use its `U_F` as `U_old`; if `"efm_grad"`, use the classifier-gradient
   EFM basis. Cap the retained rank at `cfg.max_rank` (12) and renormalise the
   `e_old` energy profile. Legacy/off keeps the existing `eigh(Sig_n)` verbatim.
   This is the single point where the unsupervised-vs-discriminative choice enters
   every downstream projection, so it is both minimal and causally complete.

2. **C004 — covariance shrink (must alter training state, not just telemetry).**
   In `bicyc_lebt._adapt_routed`, the `self.covs[c] = cov_new` assignment (line
   ~1128) is the real state write. When `cfg.use_cov_shrinkage`, route `cov_new`
   through `self._h6_hooks.cov.transport_and_shrink_covariances` with the actual
   `A_g` transform and per-class hop counts derived from `self.task_offset`, then
   assign the shrunk matrix. The current R144 call at line 1125 computes a shrink
   into a local `_shrunk` used only by telemetry — it must be removed or replaced
   so there is exactly one authoritative write. `use_angular_scc` adds a
   norm-independent term to the routed distillation loss at `_distill_routed`.

3. **C006 (readout half) — Bayes temperature / entropy fusion.** The Bayes
   readout lives in the official base (`bicyc.py::eval`, Mahalanobis `dist`), not
   in APG. Wiring `calibrated_logits`/`fuse_logits` requires either (i) a small
   opt-in branch in `OfficialAppr.eval` guarded by the hooks' presence, or
   (ii) accepting that only `adaptive_old_k` (already wired) represents C006 and
   narrowing the candidate's claim. Brain must choose; (i) touches the shared
   base class and must be proven inert for legacy before any run.

## Invariance requirement

All three edits are guarded by `_h6_hooks.enabled` / cfg switches. After wiring,
re-run the R146 byte-identity smoke (`--h6-variant legacy`, U20 10ep P0 s0) and
require `acc_tag_sha256 == 53c0a114aea46a27d1eba442...` before any candidate runs.

## Consequence if authorized

C002/C003/C004 must restart from 10ep (mechanism changed => new candidate identity,
§4.1/§6.4). Their current inert 10ep rows stay in the registry as the negative
control that discovered the wiring gap; nothing is deleted.
