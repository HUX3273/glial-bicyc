# C110 (H6-AR-RGF) — Research Evidence

## 1. Task and constraints (raw observations)

- Task `candidate_C109_01_cbe0d948`, variant index 1 / B, candidate `C110`, base
  `1981cd9b34d5489f92705acefa54ce5f01f13887` (C074 `3e2b5361` + harness sync),
  generation 1, manual research `MR-20261229T005135Z-821278` binding.
- Manual target SCC (C109) is variant A; C110 is the independent sibling exploring the
  requirement's stated objective-fidelity question, not a replacement.
- `task.gates` v3_strict: 10ep seed0 P0/P3 six signed deltas > 0 and terminal coverage
  ≥ 8/10 (P0), ≥ 16/20 (P3); 30ep seed0 same; 200ep seeds [0,1] mean deltas > 0 and
  per-seed coverage ≥ 80%.

## 2. Source-level facts (base `1981cd9b`)

- `bicyc_apg.Appr.train_backbone`:
  - `features = self.model(images)`; `features_cls, features_kd, ... =
    self._route_features(features, t, P_np)`. For the H6-AR `plastic` fusion mode,
    `features_cls = route_gradient(features, P, probe_cls)` (backward multiplies by
    `P.T`) and `features_kd = features.view_as(features)` (identity).
  - `cls_loss, logits = criterion(features_cls, targets)`; `criterion = CE(local_C, S)`
    is a fresh `nn.Linear(S, local_C)` per task (`src/approach/criterions/ce.py`).
  - `total_loss, kd_loss = self.distill_bidirectional(t=..., base_loss=cls_loss,
    features=features_kd, ...)`; AC is `loss_ac(features_cls, beta=1.0)`.
- CE feature gradient: `g_ce = P^T W^T (softmax(W P z) - y) / B` lies in `rowspan(W)`,
  rank ≤ `local_C` (10 on P0, 5 on P3; 40 only in task-0 rotation). Hence the new-task
  objective can shape at most `local_C` directions of the 64-D raw feature space per
  batch, and P3 has half the rank of P0 while accumulating twice the boundaries.
- `bicyc_lebt._distill_routed`: only `L_new2old = F.mse_loss(D_g(z_new), z_old)` carries
  KD gradient into the backbone; `z_old = self.old_model(images)` is a pointwise old
  response on the current batch; `L_old2new`, cycles, pair (pair_preserve=False), TCTC
  and engram terms do not reach the backbone.
- `bicyc.Appr.eval` (with C074 TTFC): L2-normalised query features and prototypes,
  per-class precision `inv(norm_cov(shrink_cov(cov, 3)))`; `create_distributions`
  builds new-class means/covariances from pooled two-view raw features of the final
  model. The readout consumes the full 64-D normalised raw view `z`.
- `loss_ac(features, beta=1.0) = -mean(clamp(diag(cholesky(cov + 1e-6 I)), max=1.0))`
  is a global, label-blind regulariser on the routed view (C055 showed its gradient is
  dead above beta=1; C104 relocated it to raw z).
- `bicyc_lebt_apg.Appr.__init__` sets `self._h6_cfg = candidate_h6_config(variant)`;
  `bicyc_apg` can read it via `getattr(self, "_h6_cfg", None)`.

## 3. Historical mechanism dedup (why C110 is not a re-run)

| Prior family | What it did | Difference from C110 |
| --- | --- | --- |
| C099 Pareto / C065 FGC / C034 TCP-APG / C109 SCC | gradient-direction merging / projection between CE and KD (or plastic/transport) | C110 does not merge or project gradients; it adds a new label-aware objective term on the raw view. |
| C041 XPAS | softmax over normalised old+new prototypes (angular repulsion from old classes) | C110 uses only current-task labels and class means; it has no old-prototype competition term and no softmax prototype head. |
| C092 CMG | one-sided hinge margin `relu(d_own - d_old_min)` vs old prototypes in canonical readout geometry | C110 is a symmetric within/between class-conditional scatter objective on current classes only; no old-class distance, no hinge margin. |
| C053 RAH | cosine/radial-equalised CE head on routed features | C110 leaves the CE head, loss and routed view untouched; adds an objective on raw z. |
| C055 USIA / C104 UAC | global covariance isotropy (routed) / relocation of the global Cholesky anti-collapse to raw z | C110 is class-conditional (uses labels and per-class means), bounded on the unit sphere, with both within-class compactness and between-class mean separation; it does not modify or replace loss_ac. |
| C102/C100/C103/C094-C098 | KD anchor metric / moment / decision-margin / cosine-profile edits | C110 leaves the KD anchor and retention terms untouched; it targets the new-task learning objective's fidelity to the readout. |
| C074 TTFC / C101 PVQ / C106 2VBR | readout two-view conventions and boundary-refit pair pooling | C110 is a training-time label-aware objective on the raw feature view; it changes no readout, prototype or transport arithmetic. |

No fingerprint entry targets the CE objective's feature-gradient rank limit or adds a
label-aware class-conditional angular Fisher objective on the raw readout view.

## 4. Engineering verification (this round)

- Local AST: all changed files parse.
- Local unit test: `tests/test_h6_c110_rgf.py` 9/9 OK (12.2s CPU).
- Server CPU isolated verification (fresh exact dir `/tmp/h6_c109task_c110_r1`,
  base `1981cd9b` via git archive + 7-file payload overlay):
  - payload SHA256: 7 files, 0 mismatches; remote AST rc=0.
  - new tests: `test_h6_c110_rgf` 9/9 OK, rc=0 (0.111s).
  - related regression (17 modules incl. `test_h6_ar_foundation`): 115 tests,
    114 pass + 1 pre-existing failure `test_variant_registered_and_equal_to_clean_foundation`
    (evolved H6-AR stack differs from clean QMC-GC-C003 foundation on the base; not
    caused by this change), rc=1.
  - remote dir removed (rc=0); evidence saved at `_evidence_C109/server_test_C110_r1.json`.

## 5. Limitations / honest boundaries

- Weight `rgf_weight=1.0` is a frozen a priori constant (dimensionless bounded loss);
  no tuning will be done after a gate result.
- The hypothesis that better class-conditional angular geometry lifts P3 thin cells is
  unvalidated; C074 passes 10ep but fails 30ep/200ep, so no long-horizon claim is made.
- Auto C101 PVQ (different algorithm) failed 200ep coverage; irrelevant to SCC target
  but noted as context that readout/view-side candidates have not cleared long horizon.
